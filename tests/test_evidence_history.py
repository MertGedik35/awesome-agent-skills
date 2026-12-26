import unittest
from scripts.check_evidence_history import check_history


class HistoryTests(unittest.TestCase):
    def doc(self,*records):
        return {"schema_version":"1.0.0","records":list(records)}
    def test_append_and_reorder(self):
        check_history(self.doc({"id":1},{"id":2}),self.doc({"id":3},{"id":2},{"id":1}))
    def test_removal_rejected(self):
        with self.assertRaises(ValueError):
            check_history(self.doc({"id":1}),self.doc())
    def test_mutation_rejected(self):
        with self.assertRaises(ValueError):
            check_history(self.doc({"id":1,"outcome":"fail"}),self.doc({"id":1,"outcome":"pass"}))
    def test_schema_migration_rejected(self):
        with self.assertRaises(ValueError):
            check_history(self.doc(),{"schema_version":"2.0.0","records":[]})

    def test_requirements_history_is_append_only(self):
        original = {"schema_version": "0.1.0", "records": [{"skill_id": "owner/repo@skill",
                    "requirements": [{"capability": "runtime.example", "necessity": "conditional"}]}]}
        append = {"schema_version": "0.1.0", "records": original["records"] + [{"skill_id": "other/repo@skill"}]}
        check_history(original, append)
        removed = {"schema_version": "0.1.0", "records": []}
        with self.assertRaises(ValueError):
            check_history(original, removed)
