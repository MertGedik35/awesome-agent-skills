import unittest
from scripts.query_evidence import lookup


class QueryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.skill = "owner/repo@skill"
        self.catalog = {"skills":[{"id":self.skill,"source":{"verified_commit_sha":"a"*40}}]}
        self.revisions = {"records":[{"skill_id":self.skill,"commit":"a"*40}]}
        self.evaluations = {"records":[{"skill_id":self.skill,"commit":"b"*40,"outcome":"pass"}]}

    def test_pinned_revision_does_not_inherit_historical_evaluation(self):
        result = lookup(self.catalog,self.revisions,self.evaluations,self.skill)
        self.assertEqual(result["revision_status"],"recorded")
        self.assertEqual(result["evaluation_status"],"unavailable")
        self.assertEqual(result["evaluations"],[])

    def test_unknown_skill_rejected(self):
        with self.assertRaises(ValueError):
            lookup(self.catalog,self.revisions,self.evaluations,"other/repo@skill")

    def test_missing_revision_unavailable(self):
        result = lookup(self.catalog,self.revisions,self.evaluations,self.skill,"c"*40)
        self.assertEqual(result["revision_status"],"unavailable")
        self.assertEqual(result["evaluation_status"],"unavailable")

    def test_superseded_observation_is_historical(self):
        original = dict(skill_id=self.skill,commit="a"*40,run_id="old",outcome="fail")
        correction = dict(original,run_id="new",supersedes="old",outcome="unknown")
        result = lookup(self.catalog,self.revisions,{"records":[original,correction]},self.skill)
        self.assertEqual(result["evaluations"],[correction])
        self.assertEqual(result["superseded_evaluations"],[original])
