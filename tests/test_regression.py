import copy
import unittest
from scripts.regression import compare_runs


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.a = dict(skill_id="owner/repo@skill", run_id="a", kind="functional",
                      commit="a"*40, directory_tree="b"*40, application_mode="native",
                      task_fixture={"sha256":"c"*64}, rubric={"sha256":"d"*64},
                      environment=dict(host="host", host_version="1", model="model",
                                       model_version="1", os="linux", tools=["python 3.12"]),
                      method="fixed protocol", outcome="pass")
        self.b = copy.deepcopy(self.a)
        self.b.update(run_id="b", commit="e"*40, directory_tree="f"*40, outcome="fail")

    def test_revision_regression(self):
        self.assertEqual(compare_runs(self.a,self.b), ("revision","regression"))

    def test_changed_rubric_incomparable(self):
        self.b["rubric"]["sha256"]="a"*64
        self.assertEqual(compare_runs(self.a,self.b)[0], "incomparable")

    def test_unknown_environment_incomparable(self):
        self.b["environment"]["model_version"]=None
        self.assertEqual(compare_runs(self.a,self.b)[0], "incomparable")

    def test_multiple_axes_incomparable(self):
        self.b["environment"]["model_version"]="2"
        self.assertEqual(compare_runs(self.a,self.b)[0], "incomparable")

    def test_duplicate_run_incomparable(self):
        self.b["run_id"]="a"
        self.assertEqual(compare_runs(self.a,self.b)[0], "incomparable")

    def test_unknown_outcome_inconclusive(self):
        self.b["outcome"]="unknown"
        self.assertEqual(compare_runs(self.a,self.b), ("revision","inconclusive"))

    def test_optional_environment_asymmetry_incomparable(self):
        self.b["directory_tree"]=self.a["directory_tree"]
        self.b["environment"]["os_version"]="2"
        self.assertEqual(compare_runs(self.a,self.b)[0],"incomparable")

    def test_known_environment_change(self):
        self.b["directory_tree"]=self.a["directory_tree"]
        self.a["environment"]["os_version"]="1"
        self.b["environment"]["os_version"]="2"
        self.assertEqual(compare_runs(self.a,self.b),("environment","regression"))

    def test_null_and_absent_optional_metadata_equivalent(self):
        self.b["environment"]["runtime"]=None
        self.assertEqual(compare_runs(self.a,self.b),("revision","regression"))

    def test_changed_method_incomparable(self):
        self.b["method"]="different protocol"
        self.assertEqual(compare_runs(self.a,self.b)[0],"incomparable")

    def test_missing_method_incomparable(self):
        del self.b["method"]
        self.assertEqual(compare_runs(self.a,self.b)[0],"incomparable")
