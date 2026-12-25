import unittest
from pathlib import Path

from scripts.intake_publication import revision_branch
from scripts.intake_revision_workflow import load_request
from scripts.intake_workflow_publish import owner_context

ROOT = Path(__file__).resolve().parents[1]


class RevisionWorkflowTests(unittest.TestCase):
    def test_owner_context_required(self):
        self.assertFalse(owner_context({}))
        self.assertTrue(owner_context({
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_REPOSITORY": "MertGedik35/awesome-agent-skills",
            "GITHUB_ACTOR": "MertGedik35",
            "GITHUB_TRIGGERING_ACTOR": "MertGedik35"}))
        self.assertFalse(owner_context({
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_REPOSITORY": "MertGedik35/awesome-agent-skills",
            "GITHUB_ACTOR": "other",
            "GITHUB_TRIGGERING_ACTOR": "MertGedik35"}))

    def test_revision_branch_and_request_limits(self):
        branch = revision_branch(59, "a" * 40, "b" * 40, "c" * 64)
        self.assertTrue(branch.startswith("maintainer/revision-59-"))
        with self.assertRaises(ValueError):
            load_request("")
        with self.assertRaises(ValueError):
            load_request('{"schema_version":"1.0.0"}')

    def test_workflow_least_privilege_and_no_merge(self):
        text = (ROOT / ".github/workflows/contributor-revise.yml").read_text(encoding="utf-8")
        self.assertIn("permissions: {}", text)
        self.assertIn("github.actor == 'MertGedik35'", text)
        self.assertIn("contents: write", text)
        self.assertNotIn("contents: write\n      pull-requests: write", text)
        self.assertNotIn("auto-merge", text)
        self.assertIn("intake-review", text)
        self.assertIn("Never merge", (ROOT / "scripts/intake_revision_review.py").read_text(encoding="utf-8"))
