import unittest
from unittest.mock import patch

from scripts.intake_publication import maintainer_branch
from scripts.intake_review_candidate import (PREFIX, WORKFLOW, REPO, JOBS,
                                             draft, catalog_ci, verify_tree)

BASE, HEAD, CANDIDATE = "a"*40, "b"*40, "c"*40
BRANCH = maintainer_branch(39, HEAD, BASE)


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.original = {"number": 39, "state": "open", "head": {"sha": HEAD}}
        self.alternatives = []
        self.writes = []
        self.alt = {"number": 99, "state": "open", "merged_at": None,
                    "head": {"sha": CANDIDATE, "ref": BRANCH, "repo": {"full_name": REPO}},
                    "base": {"ref": "main", "repo": {"full_name": REPO}}}

    def api(self, path, *, fields=None, body=None):
        if path == PREFIX + "/pulls" and body is not None:
            self.writes.append(body)
            self.alternatives.append(self.alt)
            return self.alt
        if path == PREFIX + "/pulls":
            return self.alternatives
        if path == PREFIX + "/pulls/39":
            return self.original
        raise AssertionError(path)

    def run_draft(self, check=lambda *args: None):
        return draft(39, BASE, HEAD, CANDIDATE, BRANCH, self.api, check)

    def test_create_and_reuse_without_duplicate(self):
        self.assertEqual(self.run_draft(), 99)
        self.assertEqual(self.run_draft(), 99)
        self.assertEqual(len(self.writes), 1)
        self.assertTrue(self.writes[0]["draft"])
        self.assertEqual(self.writes[0]["base"], "main")
        self.assertNotIn("Closes", self.writes[0]["body"])

    def test_legacy_alternative_blocks(self):
        self.alternatives.append(dict(self.alt, head=dict(self.alt["head"],
                                 ref=maintainer_branch(39, HEAD))))
        with self.assertRaises(ValueError):
            self.run_draft()
        self.assertFalse(self.writes)

    def test_wrong_base_blocks(self):
        self.alternatives.append(dict(self.alt, base=dict(self.alt["base"], ref="other")))
        with self.assertRaises(ValueError):
            self.run_draft()
        self.assertFalse(self.writes)

    def test_stale_and_permission_denied(self):
        def stale(*args):
            raise ValueError("stale")
        with self.assertRaises(ValueError):
            self.run_draft(stale)
        self.assertFalse(self.writes)
        self.original["state"] = "closed"
        with self.assertRaises(ValueError):
            self.run_draft()
        self.assertFalse(self.writes)

    def test_versioned_branch(self):
        self.assertNotEqual(BRANCH, maintainer_branch(39, HEAD, CANDIDATE))
        self.assertNotEqual(BRANCH, maintainer_branch(39, HEAD))

    def test_ci_dispatch_once_and_reuse(self):
        runs, writes = [], []
        run = {"id": 10, "head_sha": CANDIDATE, "head_branch": BRANCH,
               "event": "workflow_dispatch", "status": "completed", "conclusion": "success"}
        def request(path, *, fields=None, body=None):
            if path == WORKFLOW + "/runs":
                return {"total_count": len(runs), "workflow_runs": runs}
            if path == WORKFLOW + "/dispatches":
                writes.append(body)
                runs.append(run)
                return None
            if path == PREFIX + "/actions/runs/10/jobs":
                return {"total_count": len(JOBS),
                        "jobs": [{"name": name, "conclusion": "success"} for name in JOBS]}
            raise AssertionError(path)
        for _ in range(2):
            self.assertEqual(catalog_ci(BRANCH, CANDIDATE, lambda: None, request), 10)
        self.assertEqual(writes, [{"ref": BRANCH}])
        run["conclusion"] = "failure"
        with self.assertRaises(ValueError):
            catalog_ci(BRANCH, CANDIDATE, lambda: None, request)
        self.assertEqual(len(writes), 1)
        run["conclusion"] = "success"
        run["head_sha"] = HEAD
        with self.assertRaises(ValueError):
            catalog_ci(BRANCH, CANDIDATE, lambda: None, request)

    def test_tree_only_regular_catalog_delta(self):
        responses = [(BASE+"\n").encode(), b"", (CANDIDATE+"\n").encode(),
                     (CANDIDATE+" "+BASE+" "+HEAD+"\n").encode(), b"skills.json\0",
                     b":100644 100644 aaa bbb M\0skills.json\0"]
        with patch("scripts.intake_review_candidate.git", side_effect=responses):
            verify_tree(39, BASE, HEAD, CANDIDATE, BRANCH)
        responses[-1] = b":100644 120000 aaa bbb M\0skills.json\0"
        with patch("scripts.intake_review_candidate.git", side_effect=responses):
            with self.assertRaises(ValueError):
                verify_tree(39, BASE, HEAD, CANDIDATE, BRANCH)
