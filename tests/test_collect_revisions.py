import unittest
from scripts.collect_revisions import collect


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.commit, self.root, self.tree, self.blob = (c*40 for c in "abcd")
        base = "/repos/owner/repo/git/"
        self.responses = {
            base+"commits/"+self.commit: {"sha": self.commit, "tree": {"sha": self.root}},
            base+"trees/"+self.root: {"sha": self.root, "tree": [
                {"path": name, "type": "tree", "mode": "040000", "sha": self.tree}
                for name in ("one", "two")]},
            base+"trees/"+self.tree: {"sha": self.tree, "tree": [
                {"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": self.blob}]},
        }
        self.calls = []
    def request(self, path):
        self.calls.append(path)
        return self.responses[path]
    def skill(self, name):
        return {"id": "owner/repo@"+name, "source": {"repository": "owner/repo",
                "skill_path": name, "verified_commit_sha": self.commit,
                "verified_blob_sha": self.blob}}
    def test_records_sorted_and_cached(self):
        result, failures = collect([self.skill("two"), self.skill("one")], self.request, "2026-12-19")
        self.assertEqual(failures, [])
        self.assertEqual([r["skill_id"] for r in result["records"]], ["owner/repo@one", "owner/repo@two"])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(result["records"][0]["directory_tree"], self.tree)
        self.assertIsNone(result["records"][0]["declared_version"])
    def test_failed_source_not_fabricated(self):
        result, failures = collect([self.skill("missing"), self.skill("one")], self.request, "2026-12-19")
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(failures, [{"skill_id": "owner/repo@missing", "error_type": "ValueError"}])


class CollectorCliTests(CollectorTests):
    def test_all_and_partial_failure(self):
        import contextlib
        import io
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from scripts.collect_revisions import main
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory)/"skills.json"
            catalog.write_text(json.dumps({"skills":[self.skill("one"),self.skill("missing")]}),encoding="utf-8")
            for partial in (False,True):
                args = ["collect_revisions","--catalog",str(catalog),"--all"]
                if partial:
                    args.append("--allow-partial")
                out, err = io.StringIO(),io.StringIO()
                with patch("sys.argv",args), patch("scripts.collect_revisions.github_json",self.request), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(main(),1)
                self.assertEqual(json.loads(err.getvalue())[0]["skill_id"],"owner/repo@missing")
                if partial:
                    self.assertEqual(len(json.loads(out.getvalue())["records"]),1)
                else:
                    self.assertEqual(out.getvalue(),"")


class IncrementalCollectorTests(unittest.TestCase):
    setUp = CollectorTests.setUp
    request = CollectorTests.request
    skill = CollectorTests.skill

    def bound(self, name):
        return {"skill_id": "owner/repo@" + name, "commit": self.commit,
                "manifest_blob": self.blob, "directory_tree": self.tree,
                "declared_version": None, "observed_on": "2026-12-18",
                "source": {"repository": "Owner/Repo", "skill_path": name}}

    def test_reuse_preserves_original_observation_and_needs_no_requests(self):
        old = self.bound("one")
        report = {}
        result, failures = collect([self.skill("one")], self.request, "2026-12-19",
                                   reviewed_records=[old], report=report)
        self.assertEqual(result["records"], [])
        self.assertEqual(failures, [])
        self.assertEqual(self.calls, [])
        self.assertEqual(old["observed_on"], "2026-12-18")
        self.assertEqual(report["reused"], 1)
        self.assertTrue(report["complete"])

    def test_legacy_or_different_path_never_skipped(self):
        legacy = self.bound("one")
        legacy.pop("source")
        moved = self.bound("one")
        moved["source"]["skill_path"] = "elsewhere"
        for record in (legacy, moved):
            with self.subTest(record=record):
                self.calls.clear()
                report = {}
                result, _ = collect([self.skill("one")], self.request, "2026-12-19",
                                    reviewed_records=[record], report=report)
                self.assertEqual(len(self.calls), 3)
                self.assertEqual(report["reused"], 0)
                self.assertEqual(result["records"][0]["source"],
                                 {"repository": "owner/repo", "skill_path": "one"})

    def test_changed_commit_or_manifest_requires_request(self):
        for field in ("commit", "manifest_blob"):
            with self.subTest(field=field):
                self.calls.clear()
                old = self.bound("one")
                old[field] = "e" * 40
                result, _ = collect([self.skill("one")], self.request, "2026-12-19",
                                    reviewed_records=[old])
                self.assertEqual(len(self.calls), 3)
                self.assertEqual(len(result["records"]), 1)

    def test_budget_pause_and_resume_only_new_observations(self):
        # Different subtree for the second skill requires a new request.
        base = "/repos/owner/repo/git/trees/"
        self.responses[base + self.root]["tree"][1]["sha"] = "f" * 40
        self.responses[base + "f" * 40] = {"sha": "f" * 40, "tree": [
            {"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": self.blob}]}
        report = {}
        first, failures = collect([self.skill("one"), self.skill("two")], self.request,
                                  "2026-12-19", request_budget=3, report=report)
        self.assertEqual(failures, [])
        self.assertEqual(report["requests"], 3)
        self.assertEqual(report["deferred_skill_ids"], ["owner/repo@two"])
        self.assertFalse(report["complete"])
        self.assertEqual(report["pause_reason"], "request_budget")
        self.assertEqual(len(first["records"]), 1)
        self.calls.clear()
        second_report = {}
        second, _ = collect([self.skill("one"), self.skill("two")], self.request,
                            "2026-12-20", reviewed_records=first["records"], report=second_report)
        self.assertEqual(second_report["reused"], 1)
        self.assertTrue(second_report["complete"])
        self.assertEqual(second["records"][0]["skill_id"], "owner/repo@two")
        self.assertEqual(first["records"][0]["observed_on"], "2026-12-19")

    def test_rate_limit_stops_globally_and_preserves_reuse_accounting(self):
        from urllib.error import HTTPError
        for status, headers, reason in (
            (429, {"Retry-After": "30"}, "rate_limited"),
            (403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1234"}, "rate_limited"),
            (403, {}, "access_or_rate_limit"),
            (401, {}, "access_or_rate_limit"),
            (503, {"Retry-After": "10"}, "server_retry_after"),
        ):
            with self.subTest(status=status, headers=headers):
                self.calls.clear()
                def limited(path):
                    self.calls.append(path)
                    raise HTTPError("https://api.github.com" + path, status, "ignored", headers, None)
                report = {}
                result, failures = collect([self.skill("one"), self.skill("two"), self.skill("three")],
                                           limited, "2026-12-19", reviewed_records=[self.bound("two")],
                                           report=report)
                self.assertEqual(result["records"], [])
                self.assertEqual(failures, [])
                self.assertEqual(len(self.calls), 1)
                self.assertEqual(report["pause_reason"], reason)
                self.assertEqual(report["selected"], report["reused"] + report["deferred"])
                self.assertEqual(report["reused"], 1)
                self.assertFalse(report["complete"])

    def test_cached_failed_git_object_not_retried_within_run(self):
        from urllib.error import HTTPError
        def missing(path):
            self.calls.append(path)
            raise HTTPError("https://api.github.com" + path, 404, "ignored", {}, None)
        report = {}
        result, failures = collect([self.skill("one"), self.skill("two")], missing,
                                   "2026-12-19", report=report)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(failures), 2)
        self.assertEqual(report["cache_hits"], 1)
        self.assertEqual(result["records"], [])
        self.assertFalse(report["complete"])

    def test_conflicting_reviewed_binding_is_rejected_before_requests(self):
        first = self.bound("one")
        second = dict(first, directory_tree="e" * 40)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            collect([self.skill("one")], self.request, "2026-12-19",
                    reviewed_records=[first, second])
        self.assertEqual(self.calls, [])

    def test_legacy_interface_does_not_report_paused_collection_as_success(self):
        result, failures = collect([self.skill("one")], self.request, "2026-12-19",
                                   request_budget=1)
        self.assertEqual(result["records"], [])
        self.assertEqual(failures[0]["error_type"], "CollectionDeferred")

    def test_cli_report_is_valid_json_and_fails_closed_on_pause(self):
        import contextlib
        import io
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from scripts.collect_revisions import main
        with tempfile.TemporaryDirectory() as directory:
            catalog = Path(directory) / "skills.json"
            catalog.write_text(json.dumps({"skills": [self.skill("one"), self.skill("two")]}))
            reviewed = Path(directory) / "reviewed.json"
            reviewed.write_text(json.dumps({"schema_version":"1.0.0","records":[self.bound("one")]}))
            report = Path(directory) / "report.json"
            args = ["collect_revisions","--catalog",str(catalog),"--all","--reuse-reviewed",str(reviewed),
                    "--request-budget","1","--report",str(report),"--allow-partial"]
            out = io.StringIO()
            with patch("sys.argv",args), patch("scripts.collect_revisions.github_json",self.request), contextlib.redirect_stdout(out):
                self.assertEqual(main(),1)
            self.assertEqual(json.loads(out.getvalue())["records"], [])
            details = json.loads(report.read_text())
            self.assertEqual(details["reused"],1)
            self.assertEqual(details["deferred_skill_ids"],["owner/repo@two"])
            self.assertFalse(details["complete"])


    def test_soft_time_budget_stops_before_next_request(self):
        times = iter([0, 0, 10])
        report = {}
        result, failures = collect([self.skill("one"), self.skill("two")], self.request,
                                   "2026-12-19", time_budget_seconds=5,
                                   clock=lambda: next(times), report=report)
        self.assertEqual(result["records"], [])
        self.assertEqual(failures, [])
        self.assertEqual(report["requests"], 1)
        self.assertEqual(report["pause_reason"], "time_budget")
        self.assertEqual(report["deferred"], 2)

    def test_rate_limit_after_completed_skill_keeps_partial_record(self):
        from urllib.error import HTTPError
        base = "/repos/owner/repo/git/trees/"
        self.responses[base + self.root]["tree"][1]["sha"] = "f" * 40
        def limited(path):
            if path == base + "f" * 40:
                raise HTTPError("https://api.github.com" + path, 429, "ignored",
                                {"Retry-After":"30"}, None)
            return self.request(path)
        report = {}
        result, failures = collect([self.skill("one"), self.skill("two")], limited,
                                   "2026-12-19", report=report)
        self.assertEqual([r["skill_id"] for r in result["records"]], ["owner/repo@one"])
        self.assertEqual(failures, [])
        self.assertEqual(report["deferred_skill_ids"], ["owner/repo@two"])
        self.assertEqual(report["pause_details"]["retry_after_seconds"], 30)
        self.assertEqual(report["requests"], 4)


class CommittedRegistryReuseTests(unittest.TestCase):
    def test_all_exact_current_registry_bindings_reuse_without_network(self):
        import json
        from pathlib import Path
        from scripts.collect_revisions import binding, reusable_bindings

        root = Path(__file__).resolve().parents[1]
        catalog = json.loads((root / "skills.json").read_text(encoding="utf-8"))
        registry = json.loads((root / "evidence/revisions.json").read_text(encoding="utf-8"))
        known = reusable_bindings(registry["records"])
        eligible = []
        for skill in catalog["skills"]:
            source = skill["source"]
            key = binding(skill["id"], source["repository"], source["skill_path"],
                          source["verified_commit_sha"], source["verified_blob_sha"])
            if key in known:
                eligible.append(skill)
        # New entries need not have revision evidence yet.
        self.assertTrue(eligible)
        def reject_network(path):
            self.fail("Unexpected request for a reviewed pinned source: " + path)
        report = {}
        result, failures = collect(eligible, reject_network, "2026-12-19",
                                   reviewed_records=registry["records"], report=report)
        self.assertEqual(failures, [])
        self.assertEqual(result["records"], [])
        self.assertEqual(report["reused"], len(eligible))
        self.assertEqual(report["requests"], 0)
        self.assertTrue(report["complete"])
