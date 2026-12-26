#!/usr/bin/env python3
"""Board claims for IstiFactory runs: an issue an agent works on is In progress with Session = run id.

A claim is written by the run's heartbeat (run_status.py heartbeat --issue N), not by the agent's own
discipline, and it is read back from the board before it counts. Session is a text field, Status a
single-select field; both are found by name in `gh project field-list`, so no ids are hard-coded.
Only the claim of an issue held by another session is refused, never overwritten.
"""
import json
import subprocess
from pathlib import Path

IN_PROGRESS = "In progress"
# gh pages through the board up to this many items; a lower cap hides the newest issues without any error.
ITEM_LIMIT = "10000"


class ClaimError(RuntimeError):
    pass


def gh(args):
    """Run gh and return stdout. Raises ClaimError with gh's stderr on failure."""
    out = subprocess.run(["gh", *args], capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    if out.returncode != 0:
        raise ClaimError(out.stderr.strip() or f"gh {args[0]} failed")
    return out.stdout


def fetch_items(cfg, runner=None):
    runner = runner or gh
    return json.loads(runner(["project", "item-list", str(cfg["projectNumber"]), "--owner", cfg["owner"],
                              "--format", "json", "--limit", ITEM_LIMIT]))["items"]


def find_item(items, issue):
    for item in items:
        if (item.get("content") or {}).get("number") == issue:
            return item
    return None


def project_meta(cfg, runner=None, cache_path=None):
    """Project node id, the Status field and its In progress option, and the Session text field.

    Cached in cache_path (the ids never change), so a claim costs no project or field query."""
    if cache_path and Path(cache_path).is_file():
        return json.loads(Path(cache_path).read_text(encoding="utf-8"))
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
    meta = {"project": project_id, "status": status["id"], "in_progress": option["id"], "session": session["id"]}
    if cache_path:
        Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
        Path(cache_path).write_text(json.dumps(meta), encoding="utf-8")
    return meta


def claim_holds(item, run):
    return item is not None and item.get("status") == IN_PROGRESS and item.get("session") == run


def claim(cfg, run, issue, runner=None, meta_cache=None):
    """Set In progress and Session for the issue, then read the board back. Returns 'claimed' or 'already'."""
    runner = runner or gh
    items = fetch_items(cfg, runner)
    item = find_item(items, issue)
    if item is None:
        raise ClaimError(f"#{issue} is not on the board")
    if claim_holds(item, run):
        return {"result": "already", "itemId": item["id"]}
    if item.get("session") and item.get("session") != run:
        raise ClaimError(f"#{issue} is held by session {item.get('session')}; not overwritten")
    meta = project_meta(cfg, runner, meta_cache)
    runner(["project", "item-edit", "--id", item["id"], "--project-id", meta["project"],
            "--field-id", meta["status"], "--single-select-option-id", meta["in_progress"]])
    runner(["project", "item-edit", "--id", item["id"], "--project-id", meta["project"],
            "--field-id", meta["session"], "--text", run])
    after = read_item(item["id"], runner)  # one small node query, not a board scan
    if not claim_holds(after, run):
        raise ClaimError(f"#{issue} read back as status={after and after.get('status')} "
                         f"session={after and after.get('session')}")
    return {"result": "claimed", "itemId": item["id"]}


READ_ITEM_QUERY = """query($id: ID!) {
  node(id: $id) {
    ... on ProjectV2Item {
      s: fieldValueByName(name: "Status") { ... on ProjectV2ItemFieldSingleSelectValue { name } }
      t: fieldValueByName(name: "Session") { ... on ProjectV2ItemFieldTextValue { text } }
    }
  }
}"""


def read_item(item_id, runner=None):
    """The Status and Session of one board item, read with a single small GraphQL query."""
    runner = runner or gh
    node = json.loads(runner(["api", "graphql", "-f", f"query={READ_ITEM_QUERY}", "-f", f"id={item_id}"]))["data"]["node"]
    return {"status": (node.get("s") or {}).get("name"), "session": (node.get("t") or {}).get("text")}
