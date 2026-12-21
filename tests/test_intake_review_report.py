import unittest

from scripts.intake_review_report import (START, END, summarize, validate, format_report, replace_report)
from scripts.intake_review_candidate import sync_report, REPO, PREFIX
from scripts.intake_publication import maintainer_branch

BASE, HEAD, CANDIDATE = "a"*40, "b"*40, "c"*40
BRANCH = maintainer_branch(39, HEAD, BASE)
HASH = "d"*64


def fixture():
    report = {"status": "human_review_required", "base_sha": BASE, "head_sha": HEAD,
              "reviews": [{"inventory": [{"path": "private-marker"}],
                           "static": {"files": [{"signals": [{"secret": "private-marker"}]}]},
                           "licenses": {"candidates": [{"path": "private-marker"}]},
                           "requirements": {"signals": [{"path": "private-marker"}]}}],
              "warnings": [{"value": "private-marker"}]}
    return {"report": report, "revisions": {"records": [{}]}}, {
        "report": report, "approval_payload": {"report_sha256": HASH}, "files": {"skills.json": "{}"}}


class DecisionReportTests(unittest.TestCase):
    def setUp(self):
        self.summary = summarize(*fixture())
        self.pr = {"number": 99, "draft": True, "state": "open", "body": "Maintainer note",
                   "head": {"ref": BRANCH, "sha": CANDIDATE, "repo": {"full_name": REPO}},
                   "base": {"ref":"main","repo":{"full_name":REPO}}}
        self.writes = 0

    def api(self, path, *, body=None, patch=False):
        self.assertEqual(path, PREFIX + "/pulls/99")
        if patch:
            self.writes += 1
            self.pr["body"] = body["body"]
        return dict(self.pr)

    def sync(self, status, run=None):
        return sync_report(99,39,BASE,HEAD,CANDIDATE,BRANCH,self.summary,status,run,
                           request=self.api,check=lambda *args: None)

    def test_allowlisted_counts_not_raw_data(self):
        self.assertEqual(self.summary["static_signals"], 1)
        block = format_report(self.summary, 39, CANDIDATE, "passed", 12)
        self.assertNotIn("private-marker", block)
        self.assertIn("3/3 passed", block)
        self.assertIn("not granted", block)
        self.assertIn(CANDIDATE, block)
        self.assertIn("/evidence/revisions.json", block)
        for bad in (dict(self.summary, skills=True), dict(self.summary, raw="x"),
                    dict(self.summary, report_sha256="bad")):
            with self.assertRaises(ValueError):
                validate(bad, BASE, HEAD, HASH)

    def test_single_idempotent_report_preserves_notes(self):
        self.assertTrue(self.sync("pending"))
        self.assertFalse(self.sync("pending"))
        self.assertTrue(self.sync("passed",12))
        self.assertFalse(self.sync("pending"))
        self.assertFalse(self.sync("passed",12))
        self.assertEqual(self.writes, 2)
        self.assertEqual(self.pr["body"].count(START), 1)
        self.assertEqual(self.pr["body"].count(END), 1)
        self.assertIn("Maintainer note", self.pr["body"])
        self.assertTrue(self.sync("not_verified"))
        self.assertNotIn("3/3 passed", self.pr["body"])

    def test_no_update_on_stale_or_non_draft(self):
        self.pr["draft"] = False
        with self.assertRaises(ValueError):
            self.sync("pending")
        self.assertEqual(self.writes,0)
        self.pr["draft"] = True
        self.pr["head"]["sha"] = HEAD
        with self.assertRaises(ValueError):
            self.sync("pending")
        self.assertEqual(self.writes,0)
        with self.assertRaises(ValueError):
            replace_report(START, "replacement")

    def test_wrong_run_or_report_hash(self):
        with self.assertRaises(ValueError):
            format_report(self.summary,39,CANDIDATE,"passed",None)
        with self.assertRaises(ValueError):
            validate(self.summary, BASE, HEAD, "e"*64)
