import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.preflight_evaluation import ROOT, preflight


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "submitted.json"
        self.record = copy.deepcopy(json.loads(
            (ROOT / "evidence/evaluations.json").read_text(encoding="utf-8")
        )["records"][0])
        self.record["run_id"] = "unit-test-new-submission"

    def check(self, records=None):
        self.path.write_text(json.dumps({"schema_version": "1.0.0",
            "records": [self.record] if records is None else records}), encoding="utf-8")
        return preflight(self.path, self.root)

    def test_valid_claim_is_not_verified_or_authorized(self):
        result = self.check()
        self.assertEqual(result["status"], "human-review-required")
        self.assertEqual(result["record_count"], 1)
        self.assertEqual(len(result["submission_sha256"]), 64)
        for field in ("claims_independently_verified", "publication_authorized",
                      "merge_authorized"):
            self.assertFalse(result[field])

    def test_wrong_revision(self):
        self.record["directory_tree"] = "0" * 40
        self.assertEqual(self.check()["status"], "blocked")

    def test_existing_run_id_rejected(self):
        self.record["run_id"] = "static-manifest-20261219-obra/superpowers@test-driven-development"
        self.assertEqual(self.check()["status"], "blocked")

    def test_missing_run_id_and_empty(self):
        del self.record["run_id"]
        self.assertEqual(self.check()["reason"], "missing-run-id")
        self.assertEqual(self.check([])["reason"], "empty-submission")

    def test_secret_signal_does_not_echo(self):
        secret = "ghp_" + "x" * 36
        self.record["method"] = secret
        result = self.check()
        self.assertEqual(result["reason"], "redaction-review")
        self.assertNotIn(secret, json.dumps(result))

    def test_invalid_schema_does_not_echo_input(self):
        self.record["outcome"] = "arbitrary-private-value"
        result = self.check()
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("arbitrary-private-value", json.dumps(result))

    def test_duplicate_key_rejected(self):
        self.path.write_text('{"records":[],"records":[]}', encoding="utf-8")
        self.assertEqual(preflight(self.path, self.root)["reason"], "duplicate-json-key")

    def test_unsafe_url(self):
        self.record["evidence_url"] = "https://example.org/file?token=test"
        self.assertEqual(self.check()["reason"], "unsafe-evidence-url")

    def test_oversize_and_outside_root(self):
        self.path.write_bytes(b"x" * 1_048_577)
        self.assertEqual(preflight(self.path, self.root)["reason"], "too-large")
        self.assertEqual(preflight(ROOT / "skills.json", self.root)["reason"], "path-escape")

    def test_correction_against_history(self):
        previous = self.record["run_id"] = (
            "static-manifest-20261219-obra/superpowers@test-driven-development")
        self.record["run_id"] = "unit-test-correction"
        self.record["supersedes"] = previous
        self.record["correction_reason"] = "test correction"
        self.assertEqual(self.check()["status"], "human-review-required")


if __name__ == "__main__":
    unittest.main()
