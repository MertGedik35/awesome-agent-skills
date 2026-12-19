import unittest
from scripts.evidence import validate_links

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.skill = 'owner/repo@skill'
        self.rev = dict(skill_id=self.skill, commit='a'*40, directory_tree='b'*40, manifest_blob='c'*40)
        self.ev = {k:self.rev[k] for k in ('skill_id','commit','directory_tree')}
    def test_matching_revision(self):
        validate_links({self.skill}, [self.rev], [self.ev])
    def test_unknown_skill(self):
        with self.assertRaises(ValueError):
            validate_links(set(), [self.rev], [])
    def test_wrong_tree(self):
        with self.assertRaises(ValueError):
            validate_links({self.skill}, [self.rev], [dict(self.ev,directory_tree='d'*40)])
    def test_conflicting_revision(self):
        with self.assertRaises(ValueError):
            validate_links({self.skill}, [self.rev,dict(self.rev,manifest_blob='d'*40)], [])

    def test_duplicate_run_id_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate run ID"):
            validate_links({self.skill}, [self.rev], [dict(self.ev,run_id="run-1"),dict(self.ev,run_id="run-1")])
    def test_distinct_run_ids_accepted(self):
        validate_links({self.skill}, [self.rev], [dict(self.ev,run_id="run-1"),dict(self.ev,run_id="run-2")])
