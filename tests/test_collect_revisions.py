import unittest
from scripts.collect_revisions import collect


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.commit, self.root, self.tree, self.blob = (c*40 for c in "abcd")
        base = "/repos/owner/repo/git/"
        self.responses = {
            base+"commits/"+self.commit: {"sha": self.commit, "tree": {"sha": self.root}},
            base+"trees/"+self.root: {"sha": self.root, "tree": [
                {"path": name, "type": "tree", "mode": "040000", "sha": self.tree}
                for name in ("one", "two")]},
            base+"trees/"+self.tree: {"sha": self.tree, "tree": [
                {"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": self.blob}]},
        }
        self.calls = []
    def request(self, path):
        self.calls.append(path)
        return self.responses[path]
    def skill(self, name):
        return {"id": "owner/repo@"+name, "source": {"repository": "owner/repo",
                "skill_path": name, "verified_commit_sha": self.commit,
                "verified_blob_sha": self.blob}}
    def test_records_sorted_and_cached(self):
        result, failures = collect([self.skill("two"), self.skill("one")], self.request, "2026-12-19")
        self.assertEqual(failures, [])
        self.assertEqual([r["skill_id"] for r in result["records"]], ["owner/repo@one", "owner/repo@two"])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(result["records"][0]["directory_tree"], self.tree)
        self.assertIsNone(result["records"][0]["declared_version"])
    def test_failed_source_not_fabricated(self):
        result, failures = collect([self.skill("missing"), self.skill("one")], self.request, "2026-12-19")
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(failures, [{"skill_id": "owner/repo@missing", "error_type": "ValueError"}])
