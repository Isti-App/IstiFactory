#!/usr/bin/env python3
"""IstiFactory run telemetry: what the agent is doing and what it is waiting for.

Files (under <project>/.istifactory/, gitignored):
- run-status/<run>.json   written by the agent at every step (`heartbeat`), and by each
                          gate wrapper (`gate`). `updatedAt` is the last sign of life.
- gates/<run>-<name>.json start, wrapper PID, child PID, end time and exit code of a gate.
- gates/<run>-<name>.log  stdout and stderr of the gate.
- events.jsonl            one line per SubagentStop decision (time, allowed or refused, why).

Subcommands:
  heartbeat --run run-NN --state working|waiting-gate|done --issue N [--note TEXT]
  gate      --run run-NN --name NAME -- <command...>   runs the command, records it all
  status    [--project DIR] [--stale-minutes 30]       what the manager reads
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_claim  # noqa: E402

STATE_DIR = ".istifactory"
GATE_POLL_SECONDS = 15
DEFAULT_IDLE_MINUTES = 20  # a gate whose log has not grown for this long is reported as SILENT


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def project_dir(arg=None):
    return Path(arg or os.getcwd())


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def pid_alive(pid):
    if not pid:
        return False
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                             capture_output=True, encoding="utf-8", errors="replace")
        return str(pid) in (out.stdout or "")
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def cmd_heartbeat(args, root):
    path = root / STATE_DIR / "run-status" / f"{args.run}.json"
    record = read_json(path) or {}
    if args.state == "working" and args.issue is not None and record.get("claimedIssue") != args.issue:
        cfg = read_json(root / STATE_DIR / "board.json")
        if cfg:  # a project with a board: the claim is written to the board or the heartbeat fails
            try:
                done = board_claim.claim(cfg, args.run, args.issue,
                                         meta_cache=root / STATE_DIR / "board-meta.json")
            except board_claim.ClaimError as exc:
                print(f"claim failed for {args.run} #{args.issue}: {exc}", file=sys.stderr)
                return 3
            print(f"board claim {done['result']}: #{args.issue} In progress, Session {args.run}")
            record["claimedIssue"] = args.issue
            record["claimedItemId"] = done["itemId"]
    record.update({
        "run": args.run,
        "state": args.state,
        "issue": args.issue,
        "note": args.note or "",
        "updatedAt": now_iso(),
    })
    record.setdefault("startedAt", record["updatedAt"])
    write_json(path, record)
    print(f"heartbeat {args.run}: {args.state} #{args.issue}")
    return 0


def read_hook_stdin():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def cmd_touch(args, root):
    """PostToolUse hook: stamp every run that is not done, so liveness needs no action from the agent.

    The project is the `cwd` the hook receives (not the hook's own folder). The raw input is kept
    in .istifactory/last-touch-input.json so the field names can be verified in a real run."""
    data = read_hook_stdin()
    if data.get("cwd") and not args.project:
        root = Path(data["cwd"])
    if not (root / STATE_DIR).is_dir():
        return 0  # not an IstiFactory project: nothing to record
    (root / STATE_DIR / "last-touch-input.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    for path in (root / STATE_DIR / "run-status").glob("run-*.json"):
        rec = read_json(path) or {}
        if rec.get("state") == "done":
            continue
        rec["updatedAt"] = now_iso()
        rec["lastTool"] = data.get("tool_name", "")
        write_json(path, rec)
    return 0


def live_processes():
    """Heavy processes that a gate may own, with their PIDs. Ownership is not known from the process."""
    names = ["python.exe", "dotnet.exe", "Unity.exe", "pytest.exe"] if os.name == "nt" else ["python", "dotnet", "Unity"]
    found = []
    for name in names:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH", "/FO", "CSV"],
                                 capture_output=True, encoding="utf-8", errors="replace").stdout or ""
            for line in out.splitlines():
                parts = [p.strip('"') for p in line.split('","')]
                if len(parts) >= 2 and parts[0].lower() == name.lower():
                    found.append((name, parts[1]))
        else:
            out = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True).stdout
            found += [(name, pid) for pid in out.split()]
    return found


def cmd_gate(args, root):
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("gate: no command given after --", file=sys.stderr)
        return 2
    gate_dir = root / STATE_DIR / "gates"
    gate_dir.mkdir(parents=True, exist_ok=True)
    base = f"{args.run}-{args.name}"
    log_path = gate_dir / f"{base}.log"
    status_path = gate_dir / f"{base}.json"
    env = dict(os.environ, PYTHONUNBUFFERED="1")  # so Python children write progress to the log as it happens
    with open(log_path, "w", encoding="utf-8") as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=str(root), env=env)
        now = now_iso()
        record = {"run": args.run, "name": args.name, "command": command,
                  "wrapperPid": os.getpid(), "childPid": child.pid,
                  "startedAt": now, "endedAt": None, "exitCode": None,
                  "log": str(log_path), "watch": args.watch or str(log_path), "idleMinutes": args.idle_minutes,
                  "lastSeen": now, "logBytes": 0, "logChangedAt": now}
        write_json(status_path, record)
        # Poll the child every GATE_POLL_SECONDS: record the log's growth, so "silent for X minutes"
        # is measured from the output, not guessed from a fixed timeout.
        while True:
            try:
                code = child.wait(timeout=GATE_POLL_SECONDS)
                break
            except subprocess.TimeoutExpired:
                watched = Path(args.watch) if args.watch else log_path
                size = watched.stat().st_size if watched.exists() else 0  # e.g. Unity's own -logFile
                stamp = now_iso()
                if size != record["logBytes"]:
                    record["logChangedAt"] = stamp
                record.update({"logBytes": size, "lastSeen": stamp})
                write_json(status_path, record)
    final = now_iso()
    size = log_path.stat().st_size
    if size != record["logBytes"]:  # a gate shorter than one poll still records its output
        record["logChangedAt"] = final
    record.update({"endedAt": final, "exitCode": code, "logBytes": size, "lastSeen": final})
    write_json(status_path, record)
    return code


def silent_minutes(rec):
    """Minutes since the gate's log last grew (None when the gate has finished)."""
    if rec.get("exitCode") is not None or not rec.get("logChangedAt"):
        return None
    then = datetime.fromisoformat(rec["logChangedAt"])
    return (datetime.now(timezone.utc) - then).total_seconds() / 60


def gate_status(root, run):
    rows = []
    for path in sorted((root / STATE_DIR / "gates").glob(f"{run}-*.json")):
        rec = read_json(path) or {}
        if rec.get("exitCode") is None:
            alive = pid_alive(rec.get("wrapperPid"))
            quiet = silent_minutes(rec)
            if not alive:
                state = "lost (wrapper gone, no exit code)"
            elif quiet is not None and quiet > rec.get("idleMinutes", DEFAULT_IDLE_MINUTES):
                state = f"running but SILENT for {quiet:.0f} min (log not growing: check it)"
            else:
                state = "running"
        else:
            state = f"finished, exit {rec['exitCode']}"
        rows.append((rec.get("name", path.stem), state, rec.get("startedAt"), rec.get("endedAt")))
    return rows


def last_event(root):
    path = root / STATE_DIR / "events.jsonl"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return json.loads(lines[-1]) if lines else None


def known_runs(root):
    """Runs with a heartbeat file or a gate record, so a gate is never hidden by a missing heartbeat."""
    runs = {}
    for path in sorted((root / STATE_DIR / "run-status").glob("run-*.json")):
        rec = read_json(path) or {}
        runs[rec.get("run", path.stem)] = rec
    for path in sorted((root / STATE_DIR / "gates").glob("*.json")):
        run = (read_json(path) or {}).get("run")
        if run and run not in runs:
            runs[run] = {}
    return runs


def board_claim_line(root, run, rec):
    """Whether the board agrees with the run: its claimed issue is In progress with this run's Session."""
    cfg = read_json(root / STATE_DIR / "board.json")
    if not cfg:
        return "  board: no board.json in this project (claims not checked)"
    if rec.get("state") == "done":
        return "  board claim: run ended"
    if not rec.get("claimedIssue"):
        return "  board claim: NONE (no issue claimed yet)"
    try:  # by the stored item id: one small query, no board scan
        item = board_claim.read_item(rec["claimedItemId"])
    except (board_claim.ClaimError, KeyError) as exc:
        return f"  board claim: UNKNOWN ({exc})"
    if board_claim.claim_holds(item, run):
        return f"  board claim: OK #{rec['claimedIssue']} In progress, Session {run}"
    got = item and (item.get("status"), item.get("session"))
    return f"  board claim: MISSING #{rec['claimedIssue']} (board has {got})"


def cmd_status(args, root):
    stale = args.stale_minutes
    runs = known_runs(root)
    if not runs:
        print("no run status files: no agent has reported in this project")
    for run, rec in runs.items():
        age = None
        if rec.get("updatedAt"):
            then = datetime.fromisoformat(rec["updatedAt"])
            age = (datetime.now(timezone.utc) - then).total_seconds() / 60
        gates = gate_status(root, run)
        running_gates = [g for g in gates if g[1] == "running"]
        silent_gates = [g for g in gates if g[1].startswith("running but SILENT")]
        if silent_gates:
            verdict = "SILENT (a gate has not written output for too long: check it before relaunching)"
        elif running_gates:
            verdict = "RUNNING (gate in progress)"
        elif age is not None and age > stale and rec.get("state") != "done":
            verdict = f"STALLED? no heartbeat for {age:.0f} min"
        elif rec.get("state") == "done":
            verdict = "DONE"
        else:
            verdict = "ALIVE (recent heartbeat)"
        print(f"{run}: {verdict}")
        print(f"  state={rec.get('state')} issue=#{rec.get('issue')} note={rec.get('note', '')!r}")
        print(f"  last heartbeat={rec.get('updatedAt')} agentPid={rec.get('agentPid')}")
        for name, state, started, ended in gates:
            print(f"  gate {name}: {state} (started {started}, ended {ended})")
        print(board_claim_line(root, run, rec))
    event = last_event(root)
    if event:
        print(f"last SubagentStop: {event.get('time')} {event.get('decision')} {event.get('reason', '')}")
    else:
        print("no SubagentStop event recorded")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", help="project root (default: current directory)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    hb = sub.add_parser("heartbeat")
    hb.add_argument("--run", required=True)
    hb.add_argument("--state", required=True, choices=["working", "waiting-gate", "done"])
    hb.add_argument("--issue", type=int, default=None)
    hb.add_argument("--note", default="")

    gt = sub.add_parser("gate")
    gt.add_argument("--run", required=True)
    gt.add_argument("--name", required=True)
    gt.add_argument("--watch", default=None,
                    help="file whose growth counts as progress (use it when the tool writes its own log file)")
    gt.add_argument("--idle-minutes", type=float, default=DEFAULT_IDLE_MINUTES,
                    help="minutes without new log output before the gate is reported SILENT")
    gt.add_argument("command", nargs=argparse.REMAINDER)

    st = sub.add_parser("status")
    st.add_argument("--stale-minutes", type=float, default=30)

    sub.add_parser("touch")

    args = parser.parse_args(argv)
    root = project_dir(args.project)
    if args.cmd == "heartbeat":
        return cmd_heartbeat(args, root)
    if args.cmd == "gate":
        return cmd_gate(args, root)
    if args.cmd == "touch":
        return cmd_touch(args, root)
    code = cmd_status(args, root)
    procs = live_processes()
    print("live heavy processes (ownership unknown): " +
          (", ".join(f"{n} pid {p}" for n, p in procs) if procs else "none"))
    return code


if __name__ == "__main__":
    sys.exit(main())
