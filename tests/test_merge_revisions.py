import importlib.util
import unittest
from scripts.merge_revisions import merge


@unittest.skipUnless(importlib.util.find_spec("jsonschema"), "schema dependency not installed")
class MergeRevisionTests(unittest.TestCase):
    def setUp(self):
        self.skill = "owner/repo@skill"
        self.catalog = {"skills":[{"id":self.skill}]}
        self.record = dict(skill_id=self.skill,commit="a"*40,manifest_blob="b"*40,
                           directory_tree="c"*40,declared_version=None,observed_on="2026-12-19")
        self.empty = self.doc()
    def doc(self,*records):
        return {"schema_version":"1.0.0","records":list(records)}
    def test_duplicate_observation_deduplicated(self):
        self.assertEqual(merge(self.catalog,self.doc(self.record),self.doc(self.record),self.empty),self.doc(self.record))
    def test_new_revision_preserves_history(self):
        new = dict(self.record,commit="d"*40,directory_tree="e"*40)
        result = merge(self.catalog,self.doc(self.record),self.doc(new),self.empty)
        self.assertEqual(result["records"],[self.record,new])
    def test_conflicting_identity_rejected(self):
        with self.assertRaises(ValueError):
            merge(self.catalog,self.doc(self.record),self.doc(dict(self.record,directory_tree="d"*40)),self.empty)
    def test_later_observation_preserved(self):
        later = dict(self.record,observed_on="2026-12-20")
        self.assertEqual(merge(self.catalog,self.doc(self.record),self.doc(later),self.empty)["records"],[self.record,later])
