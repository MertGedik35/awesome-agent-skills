"""Offline CLI output regression tests for all revision maintenance tools."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EMPTY = {"schema_version": "1.0.0", "records": []}


class RevisionOutputTests(unittest.TestCase):
    def test_output_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            incoming = root / "incoming.json"
            incoming.write_text(json.dumps(EMPTY), encoding="utf-8")
            # Empty selection exercises the CLI contract without upstream requests.
            # Live source resolution is covered separately, not by this offline test.
            catalog = root / "catalog.json"
            catalog.write_text(json.dumps({"skills": []}), encoding="utf-8")
            cases = [
                ("collect_revisions.py", ["--all", "--catalog", str(catalog)]),
                ("merge_revisions.py", ["--incoming", str(incoming)]),
                ("check_revision_drift.py", ["--all", "--revisions", str(incoming)]),
            ]
            for script, args in cases:
                with self.subTest(script=script):
                    command = [sys.executable, str(ROOT / "scripts" / script), *args]
                    expected_status = 1 if script == "check_revision_drift.py" else 0
                    stdout = subprocess.run(command, cwd=ROOT, capture_output=True)
                    self.assertEqual(stdout.returncode, expected_status, stdout.stderr)
                    output = root / (script + ".json")
                    result = subprocess.run(command + ["--output", str(output)], cwd=ROOT, capture_output=True)
                    self.assertEqual(result.returncode, expected_status, result.stderr)
                    self.assertEqual(result.stdout, b"")
                    data = output.read_bytes()
                    self.assertNotIn(b"\r", data)
                    self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
                    self.assertTrue(data.endswith(b"\n"))
                    self.assertEqual(json.loads(data.decode("utf-8")), json.loads(stdout.stdout))
                    rejected = subprocess.run(command + ["--output", str(output)], cwd=ROOT, capture_output=True)
                    self.assertNotEqual(rejected.returncode, 0)
                    self.assertEqual(output.read_bytes(), data)
                    if script != "merge_revisions.py":
                        collision = root / (script + ".collision.json")
                        rejected = subprocess.run(command + ["--output", str(collision), "--report", str(collision)], cwd=ROOT, capture_output=True)
                        self.assertNotEqual(rejected.returncode, 0)
                        self.assertFalse(collision.exists())


if __name__ == "__main__":
    unittest.main()
