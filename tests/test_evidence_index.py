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


class PublicEvidenceIndexTests(unittest.TestCase):
    def setUp(self):
        import json
        from pathlib import Path
        self.root = Path(__file__).resolve().parents[1]
        self.catalog, self.revisions, self.evaluations = (
            json.loads((self.root / name).read_text(encoding="utf-8"))
            for name in ("skills.json", "evidence/revisions.json", "evidence/evaluations.json"))

    def test_public_routes_and_bucket_contents_match_sources(self):
        import collections
        import json
        from scripts.evidence_index import encode, render_files
        files = render_files(self.catalog, self.revisions, self.evaluations)
        routes = json.loads(files["routes.json"])
        ids = {skill["id"] for skill in self.catalog["skills"]}
        self.assertEqual(set(routes["skills"]), ids)
        self.assertEqual(set(routes["bucket_sha256"]), set(files) - {"routes.json"})
        seen = set()
        records = {"revisions": [], "evaluations": []}
        for name, digest in routes["bucket_sha256"].items():
            self.assertEqual(hashlib.sha256(files[name]).hexdigest(), digest)
            bucket = json.loads(files[name])
            self.assertEqual(bucket["schema_version"], "1.0.0")
            for sid, entry in bucket["skills"].items():
                self.assertNotIn(sid, seen)
                seen.add(sid)
                self.assertEqual(routes["skills"][sid], name)
                self.assertEqual(name, hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2] + ".json")
                for kind in records:
                    self.assertTrue(all(r["skill_id"] == sid for r in entry[kind]))
                    records[kind].extend(entry[kind])
        self.assertEqual(seen, ids)
        for kind, document in (("revisions", self.revisions), ("evaluations", self.evaluations)):
            self.assertEqual(collections.Counter(map(encode, records[kind])),
                             collections.Counter(map(encode, document["records"])))

    def test_route_only_lookup_preserves_historical_evaluations_and_empty_entries(self):
        import json
        from scripts.evidence_index import render_files
        sid, empty_id = "example/repo@alpha", "example/repo@beta"
        catalog = {"skills": [{"id": sid}, {"id": empty_id}]}
        revisions = {"records": [{"skill_id": sid, "commit": "a" * 40}]}
        evaluations = {"records": [
            {"skill_id": sid, "commit": "a" * 40, "run_id": "older"},
            {"skill_id": sid, "commit": "a" * 40, "run_id": "newer", "supersedes": "older"},
        ]}
        files = render_files(catalog, revisions, evaluations)
        route = json.loads(files["routes.json"])["skills"]
        entry = json.loads(files[route[sid]])["skills"][sid]
        self.assertEqual({r["run_id"] for r in entry["evaluations"]}, {"older", "newer"})
        self.assertEqual(json.loads(files[route[empty_id]])["skills"][empty_id],
                         {"revisions": [], "evaluations": []})

    def test_rendering_is_deterministic_when_sources_reordered(self):
        from scripts.evidence_index import render_files
        def reverse(document, field):
            return {**document, field: list(reversed(document[field]))}
        self.assertEqual(render_files(self.catalog, self.revisions, self.evaluations),
                         render_files(reverse(self.catalog, "skills"), reverse(self.revisions, "records"),
                                      reverse(self.evaluations, "records")))

    def test_check_rejects_missing_changed_and_stale_files_and_regenerate_repairs(self):
        import tempfile
        from pathlib import Path
        from scripts.evidence_index import check_files, write_files
        files = {"routes.json": b"{}\n", "ab.json": b"{}\n"}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "index"
            with self.assertRaisesRegex(ValueError, "Missing"):
                check_files(output, files)
            write_files(output, files)
            check_files(output, files)
            (output / "ab.json").write_bytes(b"changed")
            (output / "cd.json").write_bytes(b"stale")
            with self.assertRaisesRegex(ValueError, "stale.*changed"):
                check_files(output, files)
            write_files(output, files)
            self.assertFalse((output / "cd.json").exists())
            check_files(output, files)

    def test_unexpected_files_and_symlinks_are_not_written_or_removed(self):
        import tempfile
        from pathlib import Path
        from scripts.evidence_index import write_files
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "index"
            output.mkdir()
            marker = output / "private.txt"
            marker.write_text("keep")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                write_files(output, {"routes.json": b"{}"})
            self.assertEqual(marker.read_text(), "keep")
            marker.unlink()
            outside = Path(tmp) / "outside"
            outside.write_text("keep")
            (output / "ab.json").symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                write_files(output, {"ab.json": b"new"})
            self.assertEqual(outside.read_text(), "keep")


class RequirementsIndexContractTests(unittest.TestCase):
    def test_existing_index_remains_legacy_readable(self):
        from scripts.evidence_index import render_files
        import json
        sid = "example/repo@alpha"
        files = render_files({"skills": [{"id": sid}]}, {"records": []}, {"records": []})
        route = json.loads(files["routes.json"])["skills"][sid]
        entry = json.loads(files[route])["skills"][sid]
        self.assertEqual(entry["revisions"], [])
        self.assertEqual(entry["evaluations"], [])
        self.assertIsNone(entry.get("requirements"))


    def test_sparse_requirements_preserve_unrelated_buckets(self):
        import json
        from scripts.evidence_index import render_files
        a, b = "example/repo@alpha", "example/repo@beta"
        catalog = {"skills": [{"id": a}, {"id": b}]}
        empty = {"records": []}
        records = {"records": [{"skill_id": a, "commit": "a" * 40},
                               {"skill_id": a, "commit": "b" * 40}]}
        old = render_files(catalog, empty, empty)
        new = render_files(catalog, empty, empty, records)
        routes = json.loads(new["routes.json"])
        entry = json.loads(new[routes["skills"][a]])["skills"][a]
        self.assertEqual(entry["requirements"], records["records"])
        self.assertNotIn("requirements", json.loads(new[routes["skills"][b]])["skills"][b])
        if routes["skills"][a] != routes["skills"][b]:
            self.assertEqual(old[routes["skills"][b]], new[routes["skills"][b]])
        for name, digest in routes["bucket_sha256"].items():
            self.assertEqual(hashlib.sha256(new[name]).hexdigest(), digest)
        self.assertEqual(new, render_files(catalog, empty, empty,
                         {"records": list(reversed(records["records"]))}))

    def test_unknown_requirements_skill_rejected(self):
        from scripts.evidence_index import build
        with self.assertRaises(KeyError):
            build({"skills": []}, {"records": []}, {"records": []},
                  {"records": [{"skill_id": "unknown/repo@skill"}]})
