import hashlib
import unittest

from scripts.evidence_index import build


class EvidenceIndexTests(unittest.TestCase):
    def test_records_preserved(self):
        ids = ["example/repo@alpha", "example/repo@beta"]
        catalog = {"skills": [{"id": sid} for sid in ids]}
        revisions = {"records": [{"skill_id": sid, "commit": "a" * 40} for sid in ids]}
        evaluations = {"records": [{"skill_id": ids[0], "run_id": "one"}]}
        result = build(catalog, revisions, evaluations)
        flat = {sid: value for bucket in result.values() for sid, value in bucket["skills"].items()}
        self.assertEqual(set(flat), set(ids))
        self.assertEqual(flat[ids[0]]["evaluations"], evaluations["records"])
        self.assertEqual(flat[ids[1]]["evaluations"], [])
        self.assertEqual(sum(len(v["revisions"]) for v in flat.values()), 2)

    def test_deterministic_bucket_assignment_and_collisions(self):
        ids = ["example/repo@skill-" + str(i) for i in range(300)]
        empty = {"records": []}
        result = build({"skills": [{"id": sid} for sid in ids]}, empty, empty)
        reverse = build({"skills": [{"id": sid} for sid in reversed(ids)]}, empty, empty)
        self.assertEqual(result, reverse)
        self.assertLess(len(result), len(ids))
        for sid in ids:
            key = hashlib.sha256(sid.encode()).hexdigest()[:2]
            self.assertIn(sid, result[key]["skills"])

    def test_unknown_record_rejected(self):
        with self.assertRaises(KeyError):
            build({"skills": []}, {"records": [{"skill_id": "unknown/repo@skill"}]}, {"records": []})

    def test_record_order_independent(self):
        sid = "example/repo@alpha"
        catalog = {"skills": [{"id": sid}]}
        rows = [{"skill_id": sid, "commit": c * 40} for c in "ba"]
        empty = {"records": []}
        self.assertEqual(build(catalog, {"records": rows}, empty),
                         build(catalog, {"records": list(reversed(rows))}, empty))
