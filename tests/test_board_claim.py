"""Tests for scripts/board_claim.py with a fake gh. Run: python -m unittest discover -s tests"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import board_claim  # noqa: E402
import run_status  # noqa: E402

CFG = {"owner": "Isti-App", "projectNumber": 1}
FIELDS = {"fields": [
    {"id": "F_STATUS", "name": "Status", "options": [{"id": "OPT_READY", "name": "Ready"},
                                                       {"id": "OPT_PROG", "name": "In progress"}]},
    {"id": "F_SESSION", "name": "Session"},
]}


class FakeGh:
    """Answers the gh calls board_claim makes. `items` is the board, mutated by item-edit."""

    def __init__(self, items, fail_edit=False):
        self.items = items
        self.fail_edit = fail_edit
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if args[:2] == ["project", "view"]:
            return json.dumps({"id": "PVT_1"})
        if args[:2] == ["project", "field-list"]:
            return json.dumps(FIELDS)
        if args[:2] == ["project", "item-list"]:
            limit = int(args[args.index("--limit") + 1])  # gh returns no more than this
            return json.dumps({"items": json.loads(json.dumps(self.items[:limit]))})
        if args[:2] == ["api", "graphql"]:
            item_id = args[args.index("id=") + 1][3:] if "id=" in args else args[-1][3:]
            item = next(i for i in self.items if i["id"] == item_id)
            return json.dumps({"data": {"node": {"s": {"name": item["status"]},
                                                 "t": {"text": item["session"]} if item["session"] else None}}})
        if args[:2] == ["project", "item-edit"]:
            if self.fail_edit:
                return ""  # accepted but not applied: the read-back must catch it
            item = next(i for i in self.items if i["id"] == args[args.index("--id") + 1])
            if "--text" in args:
                item["session"] = args[args.index("--text") + 1]
            else:
                item["status"] = "In progress"
            return ""
        raise AssertionError(f"unexpected gh call {args}")


def board(*rows):
    return [{"id": f"ITEM_{n}", "content": {"number": n}, "status": s, "session": sess}
            for n, s, sess in rows]


class ClaimTest(unittest.TestCase):
    def test_claim_sets_status_and_session_and_reads_back(self):
        gh = FakeGh(board((416, "Ready", None)))
        done = board_claim.claim(CFG, "run-112", 416, runner=gh)
        self.assertEqual((done["result"], done["itemId"]), ("claimed", "ITEM_416"))
        self.assertEqual(gh.items[0]["status"], "In progress")
        self.assertEqual(gh.items[0]["session"], "run-112")

    def test_claim_is_idempotent(self):
        gh = FakeGh(board((416, "In progress", "run-112")))
        self.assertEqual(board_claim.claim(CFG, "run-112", 416, runner=gh)["result"], "already")
        self.assertFalse(any(c[:2] == ["project", "item-edit"] for c in gh.calls))

    def test_claim_refuses_an_issue_held_by_another_session(self):
        gh = FakeGh(board((416, "In progress", "run-109")))
        with self.assertRaises(board_claim.ClaimError):
            board_claim.claim(CFG, "run-112", 416, runner=gh)
        self.assertEqual(gh.items[0]["session"], "run-109")

    def test_claim_fails_when_the_board_does_not_show_it(self):
        gh = FakeGh(board((416, "Ready", None)), fail_edit=True)
        with self.assertRaises(board_claim.ClaimError):
            board_claim.claim(CFG, "run-112", 416, runner=gh)

    def test_an_issue_past_the_five_hundredth_item_can_be_claimed(self):
        gh = FakeGh(board(*[(n, "Ready", None) for n in range(1, 602)]))
        self.assertEqual(board_claim.claim(CFG, "run-112", 601, runner=gh)["result"], "claimed")

    def test_unknown_issue_is_an_error(self):
        with self.assertRaises(board_claim.ClaimError):
            board_claim.claim(CFG, "run-112", 999, runner=FakeGh(board((416, "Ready", None))))


class HeartbeatClaimTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".istifactory").mkdir()
        (self.root / ".istifactory" / "board.json").write_text(json.dumps(CFG), encoding="utf-8")
        self.gh = FakeGh(board((417, "Ready", None)))
        self._orig = board_claim.gh
        board_claim.gh = self.gh  # the default runner is looked up at call time by the heartbeat

    def tearDown(self):
        board_claim.gh = self._orig
        self.tmp.cleanup()

    def heartbeat(self, issue):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = run_status.main(["--project", str(self.root), "heartbeat", "--run", "run-112",
                                    "--state", "working", "--issue", str(issue)])
        return code, out.getvalue()

    def test_heartbeat_with_issue_claims_it_on_the_board(self):
        code, _ = self.heartbeat(417)
        self.assertEqual(code, 0)
        self.assertEqual(self.gh.items[0]["session"], "run-112")
        rec = json.loads((self.root / ".istifactory/run-status/run-112.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["claimedIssue"], 417)

    def test_failed_claim_fails_the_heartbeat(self):
        self.gh.fail_edit = True
        code, _ = self.heartbeat(417)
        self.assertEqual(code, 3)
        self.assertFalse((self.root / ".istifactory/run-status/run-112.json").exists())

    def test_heartbeat_without_board_json_records_only(self):
        (self.root / ".istifactory" / "board.json").unlink()
        code, _ = self.heartbeat(417)
        self.assertEqual(code, 0)
        self.assertEqual(self.gh.calls, [])


if __name__ == "__main__":
    unittest.main()
