"""Tests for gate progress: the wrapper records log growth; status flags a gate silent too long.
Run: python -m unittest tests.test_gate_progress"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import run_status  # noqa: E402


class GateProgressTest(unittest.TestCase):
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

    def test_finished_gate_records_exit_and_log_size(self):
        code, _ = self.cli("gate", "--run", "run-9", "--name", "ok", "--",
                           sys.executable, "-c", "print('hello')")
        self.assertEqual(code, 0)
        rec = json.loads((self.root / ".istifactory/gates/run-9-ok.json").read_text(encoding="utf-8"))
        self.assertEqual(rec["exitCode"], 0)
        self.assertGreater(rec["logBytes"], 0)
        self.assertIsNotNone(rec["logChangedAt"])

    def test_running_gate_silent_too_long_is_flagged(self):
        gates = self.root / ".istifactory/gates"
        gates.mkdir(parents=True)
        old = (datetime.now(timezone.utc) - timedelta(minutes=45)).isoformat(timespec="seconds")
        rec = {"run": "run-9", "name": "slow", "wrapperPid": os.getpid(), "childPid": None,
               "startedAt": old, "endedAt": None, "exitCode": None, "log": "x",
               "idleMinutes": 20, "logBytes": 0, "logChangedAt": old, "lastSeen": old}
        (gates / "run-9-slow.json").write_text(json.dumps(rec), encoding="utf-8")
        rows = run_status.gate_status(self.root, "run-9")
        self.assertIn("SILENT", rows[0][1])

    def test_running_gate_with_recent_output_is_not_silent(self):
        gates = self.root / ".istifactory/gates"
        gates.mkdir(parents=True)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rec = {"run": "run-9", "name": "busy", "wrapperPid": os.getpid(), "childPid": None,
               "startedAt": now, "endedAt": None, "exitCode": None, "log": "x",
               "idleMinutes": 20, "logBytes": 10, "logChangedAt": now, "lastSeen": now}
        (gates / "run-9-busy.json").write_text(json.dumps(rec), encoding="utf-8")
        rows = run_status.gate_status(self.root, "run-9")
        self.assertEqual(rows[0][1], "running")


if __name__ == "__main__":
    unittest.main()
