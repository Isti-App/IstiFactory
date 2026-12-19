"""Tests for scripts/run_status.py and the stop-event log. Run: python -m unittest discover -s tests"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import run_status  # noqa: E402

RUN_STATUS = ROOT / "scripts" / "run_status.py"
GUARD = ROOT / "scripts" / "agent_stop_guard.py"


class RunStatusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_status.main(["--project", str(self.root), *args])
        return code, out.getvalue()

    def test_heartbeat_writes_state_and_time(self):
        self.cli("heartbeat", "--run", "run-7", "--state", "working", "--issue", "416", "--note", "x")
        rec = json.loads((self.root / ".istifactory/run-status/run-7.json").read_text(encoding="utf-8"))
        self.assertEqual((rec["state"], rec["issue"], rec["note"]), ("working", 416, "x"))
        self.assertIn("updatedAt", rec)

    def test_gate_records_exit_code_and_log(self):
        code, _ = self.cli("gate", "--run", "run-7", "--name", "ok", "--",
                           sys.executable, "-c", "print('hello gate')")
        self.assertEqual(code, 0)
        rec = json.loads((self.root / ".istifactory/gates/run-7-ok.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["exitCode"], 0)
        self.assertIn("hello gate", Path(rec["log"]).read_text(encoding="utf-8"))

    def test_gate_failure_is_recorded(self):
        code, _ = self.cli("gate", "--run", "run-7", "--name", "bad", "--",
                           sys.executable, "-c", "import sys; sys.exit(3)")
        self.assertEqual(code, 3)
        rec = json.loads((self.root / ".istifactory/gates/run-7-bad.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["exitCode"], 3)

    def test_status_reports_alive_then_stalled(self):
        self.cli("heartbeat", "--run", "run-7", "--state", "working", "--issue", "416")
        _, out = self.cli("status")
        self.assertIn("run-7: ALIVE", out)
        path = self.root / ".istifactory/run-status/run-7.json"
        rec = json.loads(path.read_text(encoding="utf-8"))
        rec["updatedAt"] = (datetime.now(timezone.utc) - timedelta(minutes=90)).isoformat(timespec="seconds")
        path.write_text(json.dumps(rec), encoding="utf-8")
        _, out = self.cli("status", "--stale-minutes", "30")
        self.assertIn("STALLED", out)

    def test_status_shows_gate_running_for_live_wrapper(self):
        gates = self.root / ".istifactory/gates"
        gates.mkdir(parents=True)
        (gates / "run-7-engine.json").write_text(json.dumps({
            "run": "run-7", "name": "engine", "wrapperPid": os.getpid(),
            "startedAt": "2026-01-01T00:00:00+00:00", "endedAt": None, "exitCode": None}), encoding="utf-8")
        _, out = self.cli("status")
        self.assertIn("gate engine: running", out)

    def test_status_reports_last_stop_event(self):
        (self.root / ".istifactory").mkdir(parents=True)
        (self.root / ".istifactory/events.jsonl").write_text(json.dumps({
            "time": "2026-01-01T00:00:00+00:00", "decision": "refused", "reason": "2 eligible"}) + "\n",
            encoding="utf-8")
        _, out = self.cli("status")
        self.assertIn("last SubagentStop: 2026-01-01T00:00:00+00:00 refused", out)


class GuardEventLogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".istifactory").mkdir()
        (self.root / ".istifactory/board.json").write_text(json.dumps(
            {"owner": "o", "projectNumber": 1}), encoding="utf-8")
        (self.root / ".istifactory/run-status").mkdir()
        (self.root / ".istifactory/run-status/run-1.json").write_text(json.dumps({
            "run": "run-1", "state": "working",
            "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}), encoding="utf-8")
        self.snapshot = self.root / "board.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_guard(self, items):
        self.snapshot.write_text(json.dumps({"items": items}), encoding="utf-8")
        env = dict(os.environ, ISTIFACTORY_BOARD_FILE=str(self.snapshot))
        payload = {"cwd": str(self.root), "session_id": "s-log"}
        return subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload),
                              capture_output=True, text=True, env=env).returncode

    def test_touch_stamps_running_runs_only(self):
        d = self.root / ".istifactory/run-status"
        d.mkdir(parents=True, exist_ok=True)
        (d / "run-2.json").write_text(json.dumps({"run": "run-2", "state": "done",
                                                  "updatedAt": "2020-01-01T00:00:00+00:00"}), encoding="utf-8")
        old = json.loads((d / "run-1.json").read_text(encoding="utf-8"))["updatedAt"]
        self.cli_touch()
        new = json.loads((d / "run-1.json").read_text(encoding="utf-8"))["updatedAt"]
        self.assertNotEqual(new, "2020-01-01T00:00:00+00:00")
        self.assertEqual(json.loads((d / "run-2.json").read_text(encoding="utf-8"))["updatedAt"],
                         "2020-01-01T00:00:00+00:00")
        self.assertGreaterEqual(new, old)

    def cli_touch(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            run_status.main(["--project", str(self.root), "touch"])

    def test_every_decision_is_logged(self):
        self.assertEqual(self.run_guard([{"content": {"number": 4}, "status": "Ready", "session": ""}]), 2)
        self.assertEqual(self.run_guard([]), 0)
        lines = (self.root / ".istifactory/events.jsonl").read_text(encoding="utf-8").splitlines()
        decisions = [json.loads(line)["decision"] for line in lines]
        self.assertEqual(decisions, ["refused", "allowed"])


if __name__ == "__main__":
    unittest.main()
