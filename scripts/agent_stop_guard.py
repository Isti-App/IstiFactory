#!/usr/bin/env python3
"""IstiFactory SubagentStop guard.

Keeps an agent working while the board still has eligible issues. It only acts in a
project that has `.istifactory/board.json`; elsewhere it allows the stop at once.

Decision (Claude Code Stop-hook protocol):
- exit 0: allow the stop (no config, nothing eligible, board unreadable, or the guard
  already forced MAX_CONSECUTIVE_BLOCKS continuations in a row, so a stuck agent ends
  and is reported instead of looping forever);
- exit 2: block the stop; stderr is fed back to the agent with the remaining issues.

Every decision in a configured project is appended to `.istifactory/events.jsonl`
(see scripts/run_status.py `status`), so the manager can see when and why an agent stopped.

Eligible = Status in `eligibleStatuses` (default ["Ready"]), no `Session` value, not in
`ownerBlocked`. A blocked issue is moved to Backlog with a comment, so it stops being
eligible without an edit to the config.

Test hook: `ISTIFACTORY_BOARD_FILE=<path>` reads a saved `gh project item-list --format json`
snapshot instead of calling `gh`.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_CONSECUTIVE_BLOCKS = 5
DEFAULT_ELIGIBLE = ["Ready"]


def read_hook_input():
    try:
        return json.load(sys.stdin)
    except Exception:
        return {}


def load_config(cwd):
    path = Path(cwd) / ".istifactory" / "board.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_items(cfg):
    snapshot = os.environ.get("ISTIFACTORY_BOARD_FILE")
    if snapshot:
        return json.loads(Path(snapshot).read_text(encoding="utf-8"))["items"]
    out = subprocess.run(
        ["gh", "project", "item-list", str(cfg["projectNumber"]), "--owner", cfg["owner"],
         "--format", "json", "--limit", "500"],
        capture_output=True, text=True, timeout=180,
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "gh project item-list failed")
    return json.loads(out.stdout)["items"]


def eligible_numbers(items, cfg):
    statuses = set(cfg.get("eligibleStatuses", DEFAULT_ELIGIBLE))
    blocked = set(cfg.get("ownerBlocked", []))
    numbers = []
    for item in items:
        number = (item.get("content") or {}).get("number")
        if number is None or number in blocked:
            continue
        if item.get("status") not in statuses or item.get("session"):
            continue
        numbers.append(number)
    return sorted(numbers)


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
        remaining = eligible_numbers(load_items(cfg), cfg)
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


def main():
    data = read_hook_input()
    cwd = data.get("cwd") or os.getcwd()
    root = Path(cwd)
    cfg = load_config(cwd)
    if cfg is None:
        return 0
    code, decision, reason, remaining = decide(data, root, cfg)
    log_event(root, data, decision, reason, remaining)
    return code


if __name__ == "__main__":
    sys.exit(main())
