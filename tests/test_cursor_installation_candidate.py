"""Validate the owner-reported installation pilot without claiming activation."""
import unittest

from scripts.validate_evidence import ROOT, read_json, validate_documents


class CursorInstallationCandidateTests(unittest.TestCase):
    def test_candidate_and_existing_registry(self):
        catalog = read_json(ROOT / "skills.json")
        revisions = read_json(ROOT / "evidence/revisions.json")
        existing = read_json(ROOT / "evidence/evaluations.json")
        candidate = read_json(ROOT / "evidence/pilots/cursor-installation-candidate.json")
        validate_documents(catalog, revisions, candidate)
        combined = {"schema_version": "1.0.0", "records": existing["records"] + [
            record for record in candidate["records"] if record not in existing["records"]
        ]}
        validate_documents(catalog, revisions, combined)
        self.assertEqual(len(candidate["records"]), 4)
        bindings = {(r["skill_id"], r["commit"], r["directory_tree"])
                    for r in revisions["records"] if "source" in r}
        for record in candidate["records"]:
            self.assertIn((record["skill_id"], record["commit"], record["directory_tree"]), bindings)
            self.assertEqual(record["kind"], "installation")
            self.assertEqual(record["outcome"], "pass")
            self.assertEqual(record["affiliation"], "maintainer")
            self.assertEqual(record["application_mode"], "not_applicable")
            self.assertTrue(record["limitations"])


if __name__ == "__main__":
    unittest.main()
