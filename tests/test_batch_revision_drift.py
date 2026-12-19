import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.check_revision_drift import audit, main, resume_ids


class BatchDriftTests(unittest.TestCase):
    def setUp(self):
        self.old, self.new, self.root, self.tree, self.blob, self.newtree, self.newblob = (
            c * 40 for c in "1234567")
        self.skills = [self.skill(name) for name in ("one", "two", "three")]
        self.records = [self.record(s) for s in self.skills]
        self.ref = "/repos/owner/repo/commits/main"
        self.commit = "/repos/owner/repo/git/commits/" + self.new
        base = "/repos/owner/repo/git/trees/"
        self.objects = {
            self.ref: {"sha": self.new},
            self.commit: {"sha": self.new, "tree": {"sha": self.root}},
            base + self.root: {"sha": self.root, "tree": [
                {"path": name, "mode": "040000", "type": "tree", "sha": tree}
                for name, tree in (("one", self.tree), ("two", self.newtree), ("three", self.newblob))
            ]},
            base + self.tree: self.manifest(self.tree, self.blob),
            base + self.newtree: self.manifest(self.newtree, self.blob),
            base + self.newblob: self.manifest(self.newblob, self.newblob),
        }
        self.calls = []

    def manifest(self, tree, blob):
        return {"sha": tree, "tree": [{"path": "SKILL.md", "type": "blob",
                                      "mode": "100644", "sha": blob}]}

    def skill(self, name):
        return {"id": "owner/repo@" + name, "source": {"repository": "owner/repo",
                "skill_path": name, "ref": "main", "verified_commit_sha": self.old,
                "verified_blob_sha": self.blob}}

    def record(self, s):
        return {"skill_id": s["id"], "commit": self.old, "manifest_blob": self.blob,
                "directory_tree": self.tree, "declared_version": None,
                "observed_on": "2026-12-19", "source": {"repository": "owner/repo",
                "skill_path": s["source"]["skill_path"]}}

    def request(self, path):
        self.calls.append(path)
        return self.objects[path]

    def test_one_ref_and_shared_immutable_objects_per_batch(self):
        previous = copy.deepcopy(self.records)
        rows, report = audit(self.skills, self.records, self.request)
        self.assertEqual([r["status"] for r in rows], ["commit_only", "manifest_changed", "directory_changed"])
        self.assertEqual(self.calls.count(self.ref), 1)
        self.assertEqual(self.calls.count(self.commit), 1)
        self.assertEqual(report["requests"], 6)
        self.assertEqual(report["cache_hits"], 6)
        self.assertTrue(report["complete"])
        self.assertTrue(report["review_required"])
        self.assertEqual(previous, self.records)

    def test_ref_unchanged_requires_only_ref_read_and_exact_binding(self):
        self.objects[self.ref] = {"sha": self.old}
        self.records[1].pop("source")
        self.records[2]["source"]["skill_path"] = "THREE"
        rows, report = audit(self.skills, self.records, self.request)
        self.assertEqual([r["status"] for r in rows], ["unchanged", "baseline_unavailable", "baseline_unavailable"])
        self.assertEqual(rows[0]["method"], "same_commit_bound_identity")
        self.assertEqual(self.calls, [self.ref])
        self.assertFalse(report["complete"])

    def test_moving_ref_is_not_cached_across_runs(self):
        self.objects[self.ref] = {"sha": self.old}
        rows, _ = audit(self.skills, self.records, self.request)
        self.assertTrue(all(r["status"] == "unchanged" for r in rows))
        self.objects[self.ref] = {"sha": self.new}
        rows, _ = audit(self.skills, self.records, self.request)
        self.assertEqual(rows[0]["status"], "commit_only")
        self.assertEqual(self.calls.count(self.ref), 2)

    def test_truncated_or_symlink_is_unavailable(self):
        for mode in ("truncated", "symlink"):
            with self.subTest(mode=mode):
                self.objects["/repos/owner/repo/git/trees/" + self.tree] = self.manifest(self.tree, self.blob)
                obj = self.objects["/repos/owner/repo/git/trees/" + self.tree]
                if mode == "truncated":
                    obj["truncated"] = True
                else:
                    obj["tree"][0]["mode"] = "120000"
                rows, report = audit(self.skills, self.records, self.request)
                self.assertEqual(rows[0]["status"], "unavailable")
                self.assertFalse(report["complete"])

    def test_budget_partial_and_resume_selection(self):
        rows, report = audit(self.skills, self.records, self.request, request_budget=4)
        self.assertEqual([r["status"] for r in rows], ["commit_only", "deferred", "deferred"])
        self.assertEqual(report["requests"], 4)
        self.assertEqual(report["pause_reason"], "request_budget")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            path.write_text(json.dumps(report))
            ids = resume_ids(path)
            self.assertEqual(ids, ["owner/repo@three", "owner/repo@two"])
            self.calls.clear()
            next_rows, next_report = audit([s for s in self.skills if s["id"] in ids],
                                          self.records, self.request)
            self.assertTrue(next_report["complete"])
            self.assertEqual(self.calls.count(self.ref), 1)
            self.assertEqual(len(next_rows), 2)

    def test_rate_limit_stops_globally(self):
        def limited(path):
            self.calls.append(path)
            raise HTTPError("https://api.github.com" + path, 429, "ignored", {"Retry-After": "30"}, None)
        rows, report = audit(self.skills, self.records, limited)
        self.assertEqual([r["status"] for r in rows], ["deferred"] * 3)
        self.assertEqual(report["requests"], 1)
        self.assertEqual(report["pause_details"]["retry_after_seconds"], 30)

    def test_cached_unavailable_ref_does_not_retry(self):
        def missing(path):
            self.calls.append(path)
            raise HTTPError("https://api.github.com" + path, 404, "ignored", {}, None)
        rows, report = audit(self.skills, self.records, missing)
        self.assertEqual([r["status"] for r in rows], ["unavailable"] * 3)
        self.assertEqual(report["requests"], 1)
        self.assertEqual(report["cache_hits"], 2)

    def test_cli_fail_on_change_and_artifacts(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog, registry, report = (root / p for p in ("catalog.json", "revisions.json", "report.json"))
            catalog.write_text(json.dumps({"skills": self.skills}))
            registry.write_text(json.dumps({"schema_version": "1.0.0", "records": self.records}))
            args = ["check_revision_drift", "--all", "--catalog", str(catalog),
                    "--revisions", str(registry), "--report", str(report), "--fail-on-change"]
            output = io.StringIO()
            with patch("sys.argv", args), patch("scripts.check_revision_drift.github_json", self.request), contextlib.redirect_stdout(output):
                self.assertEqual(main(), 1)
            self.assertEqual(len(json.loads(output.getvalue())), 3)
            self.assertTrue(json.loads(report.read_text())["review_required"])

    def test_duplicate_input_or_conflicting_baseline_fails_closed(self):
        with self.assertRaises(ValueError):
            audit(self.skills + self.skills, self.records, self.request)
        with self.assertRaises(ValueError):
            audit(self.skills, self.records + [dict(self.records[0], directory_tree="e"*40)], self.request)
        self.assertEqual(self.calls, [])
