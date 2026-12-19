import unittest
from scripts.revision_source import resolve_revision

class RevisionSourceTests(unittest.TestCase):
    def setUp(self):
        self.commit, self.root, self.sub, self.blob = (c*40 for c in "abcd")
        self.source = dict(repository="owner/repo", skill_path="skill", verified_commit_sha=self.commit, verified_blob_sha=self.blob)
        base = "/repos/owner/repo/git/"
        self.responses = {
            base+"commits/"+self.commit: dict(sha=self.commit, tree=dict(sha=self.root)),
            base+"trees/"+self.root: dict(sha=self.root, truncated=False, tree=[dict(path="skill", type="tree", mode="040000", sha=self.sub)]),
            base+"trees/"+self.sub: dict(sha=self.sub, truncated=False, tree=[dict(path="SKILL.md", type="blob", mode="100644", sha=self.blob)])
        }
    def resolve(self):
        return resolve_revision(self.source, self.responses.__getitem__)
    def test_pinned_subtree(self):
        self.assertEqual(self.resolve(), (self.commit,self.blob,self.sub))
    def test_wrong_manifest(self):
        self.source["verified_blob_sha"] = "e"*40
        with self.assertRaises(ValueError): self.resolve()
    def test_truncated_tree(self):
        self.responses["/repos/owner/repo/git/trees/"+self.sub]["truncated"] = True
        with self.assertRaises(ValueError): self.resolve()
    def test_symlink_manifest(self):
        self.responses["/repos/owner/repo/git/trees/"+self.sub]["tree"][0]["mode"] = "120000"
        with self.assertRaises(ValueError): self.resolve()
    def test_traversal(self):
        self.source["skill_path"] = "../skill"
        with self.assertRaises(ValueError): self.resolve()
    def test_manifest_directory_rejected(self):
        entry = self.responses["/repos/owner/repo/git/trees/"+self.sub]["tree"][0]
        entry.update(type="tree",mode="040000")
        with self.assertRaises(ValueError): self.resolve()
