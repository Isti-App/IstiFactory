"""Tests for scripts/agent_stop_guard.py. Run: python -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parent.parent / "scripts" / "agent_stop_guard.py"


def item(number, status="Ready", session=""):
    return {"content": {"number": number}, "status": status, "session": session}


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.snapshot = self.root / "board.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write_config(self, **extra):
        cfg = {"owner": "o", "projectNumber": 1, "ownerBlocked": [370]}
        cfg.update(extra)
        (self.root / ".istifactory").mkdir(exist_ok=True)
        (self.root / ".istifactory" / "board.json").write_text(json.dumps(cfg), encoding="utf-8")
        self.register_run()

    def register_run(self, state="working"):
        from datetime import datetime, timezone
        d = self.root / ".istifactory" / "run-status"
        d.mkdir(parents=True, exist_ok=True)
        (d / "run-1.json").write_text(json.dumps({
            "run": "run-1", "state": state,
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}), encoding="utf-8")

    def write_board(self, items):
        self.snapshot.write_text(json.dumps({"items": items}), encoding="utf-8")

    def run_guard(self, session="s1", env_extra=None):
        env = dict(os.environ, ISTIFACTORY_BOARD_FILE=str(self.snapshot))
        env.update(env_extra or {})
        payload = {"cwd": str(self.root), "session_id": session}
        return subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                              capture_output=True, text=True, env=env)

    def test_other_subagents_are_never_trapped(self):
        # no registered IstiFactory run: the guard stays out, even with eligible issues
        self.write_config()
        (self.root / ".istifactory" / "run-status" / "run-1.json").unlink()
        self.write_board([item(5)])
        self.assertEqual(self.run_guard().returncode, 0)

    def test_finished_run_is_out_of_scope(self):
        self.write_config()
        self.register_run(state="done")
        self.write_board([item(5)])
        self.assertEqual(self.run_guard().returncode, 0)

    def test_no_config_allows_stop(self):
        self.write_board([item(1)])
        self.assertEqual(self.run_guard().returncode, 0)

    def test_issues_are_listed_by_priority_then_size_then_age(self):
        self.write_config()
        def card(number, priority, size):
            return dict(item(number), priority=priority, size=size)
        self.write_board([card(1, "P2", "XS"), card(2, "P0", "L"), card(3, "P0", "S"), card(4, "P0", "S"), item(5)])
        self.assertIn("#3, #4, #2, #1, #5", self.run_guard().stderr)

    def test_eligible_issue_blocks_stop(self):
        self.write_config()
        self.write_board([item(5), item(6, status="Backlog")])
        r = self.run_guard()
        self.assertEqual(r.returncode, 2)
        self.assertIn("#5", r.stderr)
        self.assertNotIn("#6", r.stderr)

    def test_claimed_or_owner_blocked_or_done_do_not_block(self):
        self.write_config()
        self.write_board([
            item(1, session="run-100"),      # claimed by another run
            item(370),                       # owner-blocked
            item(2, status="In review"),
            item(3, status="Done"),
        ])
        self.assertEqual(self.run_guard().returncode, 0)

    def test_empty_queue_allows_stop(self):
        self.write_config()
        self.write_board([])
        self.assertEqual(self.run_guard().returncode, 0)

    def test_board_unreadable_allows_stop(self):
        self.write_config()
        env = dict(os.environ, ISTIFACTORY_BOARD_FILE=str(self.root / "missing.json"))
        payload = {"cwd": str(self.root), "session_id": "s1"}
        r = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("board unreadable", r.stderr)

    def test_gives_up_after_consecutive_blocks(self):
        self.write_config()
        self.write_board([item(7)])
        codes = [self.run_guard().returncode for _ in range(7)]
        # 6th forced stop is allowed; the run is then released (no run is active any more), so later stops are out of scope
        self.assertEqual(codes, [2, 2, 2, 2, 2, 0, 0])

    def test_queue_clear_resets_counter(self):
        self.write_config()
        self.write_board([item(7)])
        self.assertEqual(self.run_guard().returncode, 2)
        self.write_board([])
        self.assertEqual(self.run_guard().returncode, 0)
        self.write_board([item(7)])
        self.assertEqual(self.run_guard().returncode, 2)

    def test_custom_eligible_statuses(self):
        self.write_config(eligibleStatuses=["Backlog"])
        self.write_board([item(8, status="Ready"), item(9, status="Backlog")])
        r = self.run_guard()
        self.assertEqual(r.returncode, 2)
        self.assertIn("#9", r.stderr)
        self.assertNotIn("#8", r.stderr)


if __name__ == "__main__":
    unittest.main()
