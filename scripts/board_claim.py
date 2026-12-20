#!/usr/bin/env python3
"""Board claims for IstiFactory runs: an issue an agent works on is In progress with Session = run id.

A claim is written by the run's heartbeat (run_status.py heartbeat --issue N), not by the agent's own
discipline, and it is read back from the board before it counts. Session is a text field, Status a
single-select field; both are found by name in `gh project field-list`, so no ids are hard-coded.
Only the claim of an issue held by another session is refused, never overwritten.
"""
import json
import subprocess

IN_PROGRESS = "In progress"


class ClaimError(RuntimeError):
    pass


def gh(args):
    """Run gh and return stdout. Raises ClaimError with gh's stderr on failure."""
    out = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise ClaimError(out.stderr.strip() or f"gh {args[0]} failed")
    return out.stdout


def fetch_items(cfg, runner=None):
    runner = runner or gh
    return json.loads(runner(["project", "item-list", str(cfg["projectNumber"]), "--owner", cfg["owner"],
                              "--format", "json", "--limit", "500"]))["items"]


def find_item(items, issue):
    for item in items:
        if (item.get("content") or {}).get("number") == issue:
            return item
    return None


def project_meta(cfg, runner=None):
    """Project node id, the Status field and its In progress option, and the Session text field."""
    runner = runner or gh
    number, owner = str(cfg["projectNumber"]), cfg["owner"]
    project_id = json.loads(runner(["project", "view", number, "--owner", owner, "--format", "json"]))["id"]
    fields = json.loads(runner(["project", "field-list", number, "--owner", owner, "--format", "json"]))["fields"]
    status = next((f for f in fields if f.get("name") == "Status"), None)
    session = next((f for f in fields if f.get("name") == "Session"), None)
    if status is None or session is None:
        raise ClaimError("the board has no Status or Session field")
    option = next((o for o in status.get("options", []) if o.get("name") == IN_PROGRESS), None)
    if option is None:
        raise ClaimError("the Status field has no 'In progress' option")
    return {"project": project_id, "status": status["id"], "in_progress": option["id"], "session": session["id"]}


def claim_holds(item, run):
    return item is not None and item.get("status") == IN_PROGRESS and item.get("session") == run


def claim(cfg, run, issue, runner=None):
    """Set In progress and Session for the issue, then read the board back. Returns 'claimed' or 'already'."""
    runner = runner or gh
    items = fetch_items(cfg, runner)
    item = find_item(items, issue)
    if item is None:
        raise ClaimError(f"#{issue} is not on the board")
    if claim_holds(item, run):
        return "already"
    if item.get("session") and item.get("session") != run:
        raise ClaimError(f"#{issue} is held by session {item.get('session')}; not overwritten")
    meta = project_meta(cfg, runner)
    runner(["project", "item-edit", "--id", item["id"], "--project-id", meta["project"],
            "--field-id", meta["status"], "--single-select-option-id", meta["in_progress"]])
    runner(["project", "item-edit", "--id", item["id"], "--project-id", meta["project"],
            "--field-id", meta["session"], "--text", run])
    after = find_item(fetch_items(cfg, runner), issue)
    if not claim_holds(after, run):
        raise ClaimError(f"#{issue} read back as status={after and after.get('status')} "
                         f"session={after and after.get('session')}")
    return "claimed"
