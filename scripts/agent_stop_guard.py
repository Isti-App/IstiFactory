#!/usr/bin/env python3
"""IstiFactory SubagentStop guard.

Keeps an IstiFactory worker agent working while the board still has eligible issues.

It acts only when BOTH hold, so other subagents (search, grep, web-fetch helpers) are never trapped:
- the project has `.istifactory/board.json`, and
- an IstiFactory run is registered: a `.istifactory/run-status/run-*.json` file that is not
  `done` and was touched in the last RUN_FRESH_MINUTES (written by run_status.py heartbeat and
  by the PostToolUse `touch`).

Decision (Claude Code Stop-hook protocol):
- exit 0: allow the stop (out of scope, nothing eligible, board unreadable, or MAX_CONSECUTIVE_BLOCKS
  forced continuations in a row, so a stuck run ends and is reported instead of looping);
- exit 2: block the stop; stderr is fed back to the agent with the remaining issues.

Board reads are cached for BOARD_CACHE_SECONDS in `.istifactory/board-cache.json`, so a stop
storm costs one GitHub query, not one per attempt.

Every decision for a configured project is appended to `.istifactory/events.jsonl`, and the raw
hook input of the latest call is kept in `.istifactory/last-hook-input.json` (to verify fields).

Eligible = Status in `eligibleStatuses` (default ["Ready"]), no `Session` value, not in
`ownerBlocked`. A blocked issue is moved to Backlog with a comment.

Test hook: `ISTIFACTORY_BOARD_FILE=<path>` reads a saved `gh project item-list --format json`
snapshot instead of calling `gh`.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import board_claim  # noqa: E402

MAX_CONSECUTIVE_BLOCKS = 5
DEFAULT_ELIGIBLE = ["Ready"]
PRIORITIES = ["P0", "P1", "P2"]
SIZES = ["XS", "S", "M", "L", "XL"]
RUN_FRESH_MINUTES = 120
BOARD_CACHE_SECONDS = 300


def read_hook_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def load_config(root):
    path = root / ".istifactory" / "board.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def istifactory_run_active(root):
    """True when a non-done IstiFactory run touched its status file recently."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=RUN_FRESH_MINUTES)
    for path in (root / ".istifactory" / "run-status").glob("run-*.json"):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if rec.get("state") == "done" or not rec.get("updatedAt"):
            continue
        if datetime.fromisoformat(rec["updatedAt"]) >= cutoff:
            return True
    return False


def end_active_runs(root, note):
    """Mark every non-done run as done when the guard lets it stop, so telemetry never shows a dead run as working."""
    for path in (root / ".istifactory" / "run-status").glob("run-*.json"):
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if rec.get("state") == "done":
            continue
        rec.update({"state": "done", "note": note, "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        path.write_text(json.dumps(rec, indent=2), encoding="utf-8")


def fetch_board(cfg):
    snapshot = os.environ.get("ISTIFACTORY_BOARD_FILE")
    if snapshot:
        return json.loads(Path(snapshot).read_text(encoding="utf-8"))["items"]
    out = subprocess.run(
        ["gh", "project", "item-list", str(cfg["projectNumber"]), "--owner", cfg["owner"],
         "--format", "json", "--limit", board_claim.ITEM_LIMIT],
        capture_output=True, encoding="utf-8", errors="replace", timeout=180,
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "gh project item-list failed")
    return json.loads(out.stdout)["items"]


def load_items(root, cfg):
    if os.environ.get("ISTIFACTORY_BOARD_FILE"):
        return fetch_board(cfg)  # tests read a snapshot directly: no cache
    cache = root / ".istifactory" / "board-cache.json"
    try:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if time.time() - saved["fetchedAt"] < BOARD_CACHE_SECONDS:
            return saved["items"]
    except Exception:
        pass
    items = fetch_board(cfg)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"fetchedAt": time.time(), "items": items}), encoding="utf-8")
    return items


def rank(order, value):
    """Position in the order; an empty or unknown value goes last."""
    return order.index(value) if value in order else len(order)


def eligible_numbers(items, cfg):
    """In the order they are to be worked: priority, then smallest size, then oldest (issue numbers grow with creation)."""
    statuses = set(cfg.get("eligibleStatuses", DEFAULT_ELIGIBLE))
    blocked = set(cfg.get("ownerBlocked", []))
    found = []
    for item in items:
        number = (item.get("content") or {}).get("number")
        if number is None or number in blocked:
            continue
        if item.get("status") not in statuses or item.get("session"):
            continue
        found.append((rank(PRIORITIES, item.get("priority")), rank(SIZES, item.get("size")), number))
    return [number for _, _, number in sorted(found)]


def load_state(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def log_event(root, data, decision, reason, remaining):
    path = root / ".istifactory" / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "session": data.get("session_id"), "decision": decision,
              "reason": reason, "remaining": remaining}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def decide(data, root, cfg):
    """Return (exit_code, decision, reason, remaining)."""
    state_path = root / ".istifactory" / "guard-state.json"
    key = data.get("session_id") or "default"
    state = load_state(state_path)

    try:
        remaining = eligible_numbers(load_items(root, cfg), cfg)
    except Exception as exc:  # never trap an agent because the tooling failed
        print(f"istifactory guard: board unreadable, stop allowed ({exc})", file=sys.stderr)
        return 0, "allowed", f"board unreadable: {exc}", []

    if not remaining:
        state.pop(key, None)
        save_state(state_path, state)
        return 0, "allowed", "queue empty", []

    blocks = state.get(key, 0) + 1
    if blocks > MAX_CONSECUTIVE_BLOCKS:
        state.pop(key, None)
        save_state(state_path, state)
        end_active_runs(root, "guard released the stop with %d eligible issue(s) left" % len(remaining))
        print(
            "istifactory guard: forced to continue %d times with issues still eligible "
            "(%s); stop allowed so the run is reported." % (MAX_CONSECUTIVE_BLOCKS, remaining[:15]),
            file=sys.stderr,
        )
        return 0, "allowed", f"gave up after {MAX_CONSECUTIVE_BLOCKS} forced continuations", remaining

    state[key] = blocks
    save_state(state_path, state)
    listed = ", ".join("#%d" % n for n in remaining[:15])
    print(
        "istifactory guard: %d eligible issue(s) remain on the board: %s. Do not stop. "
        "Claim the next one (Status In progress, Session = your run id), deliver it or move it "
        "to Backlog with a comment saying what blocks it, then go on. Stop only when no issue "
        "is eligible." % (len(remaining), listed),
        file=sys.stderr,
    )
    return 2, "refused", f"{len(remaining)} eligible", remaining


TRACE = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".istifactory" / "guard-trace.log"


def trace(data, note):
    """Every invocation, before any scope check, in a file outside the project: a silent exit is visible."""
    try:
        TRACE.parent.mkdir(parents=True, exist_ok=True)
        with TRACE.open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} "
                     f"session={data.get('session_id')} cwd={data.get('cwd')} {note}\n")
    except OSError:
        pass


def main():
    data = read_hook_input()
    root = Path(data.get("cwd") or os.getcwd())
    trace(data, "invoked")
    cfg = load_config(root)
    if cfg is None:
        return 0
    (root / ".istifactory").mkdir(parents=True, exist_ok=True)
    (root / ".istifactory" / "last-hook-input.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    if not istifactory_run_active(root):
        return 0  # not an IstiFactory run: other subagents are never trapped
    code, decision, reason, remaining = decide(data, root, cfg)
    log_event(root, data, decision, reason, remaining)
    return code


if __name__ == "__main__":
    sys.exit(main())
