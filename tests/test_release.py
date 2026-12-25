"""Cross-stack catalog regression and safety checks; no upstream instructions execute."""
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import catalog
import verify_upstream


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = catalog.load(catalog.CATALOG)
        cls.metrics = catalog.load(catalog.METRICS)

    def test_json_schemas(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("Install requirements-dev.txt for schema tests")
        for file, schema in ((catalog.CATALOG, "catalog.schema.json"), (catalog.METRICS, "metrics.schema.json")):
            definition = catalog.load(ROOT / schema)
            jsonschema.Draft202012Validator.check_schema(definition)
            jsonschema.Draft202012Validator(definition, format_checker=jsonschema.FormatChecker()).validate(catalog.load(file))

    def test_generated_pages(self):
        for path, expected in catalog.render_categories(self.data, self.metrics).items():
            self.assertEqual(path.read_text(encoding="utf-8"), expected)
            self.assertIn("verified revision", expected)

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"duplicate":1,"duplicate":2}')
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                catalog.load(path)

    def test_source_path_collision_rejected(self):
        c = copy.deepcopy(self.data)
        a = c["skills"][0]
        b = copy.deepcopy(a)
        b["name"] = "duplicate-path"
        b["id"] = a["source"]["repository"].lower() + "@duplicate-path"
        c["skills"].append(b)
        with self.assertRaisesRegex(ValueError, "Duplicate source path"):
            catalog.validate(c, self.metrics)

    def test_duplicate_blob_rejected(self):
        c = copy.deepcopy(self.data)
        a, b = c["skills"][:2]
        b["source"]["verified_blob_sha"] = a["source"]["verified_blob_sha"]
        with self.assertRaisesRegex(ValueError, "Duplicate manifest"):
            catalog.validate(c, self.metrics)

    def test_malicious_path_rejected(self):
        c = copy.deepcopy(self.data)
        c["skills"][0]["source"]["skill_path"] = "skills/%2e%2e"
        with self.assertRaisesRegex(ValueError, "Invalid directory"):
            catalog.validate(c, self.metrics)

    def test_metric_scope_and_precision(self):
        m = copy.deepcopy(self.metrics)
        identity = next(iter(m["skills"]))
        m["skills"][identity]["source"] = "https://skills.sh/"
        with self.assertRaisesRegex(ValueError, "scope"):
            catalog.validate(self.data, m)
        m = copy.deepcopy(self.metrics)
        m["skills"][identity]["installs_display"] = "999999999999"
        with self.assertRaisesRegex(ValueError, "Display count mismatch"):
            catalog.validate(self.data, m)

    def test_missing_metric_is_null_in_search(self):
        m = copy.deepcopy(self.metrics)
        m["skills"].pop("duckdb/duckdb-skills@query", None)
        found = catalog.search(self.data, m, query="duckdb", sort="installs", limit=100)
        self.assertTrue(found)
        self.assertIsNone(next(s for s in found if s["id"] == "duckdb/duckdb-skills@query")["metrics"]["skill"])

    def test_multiple_stacks_and_non_software(self):
        cases = [
            ("rust", "languages", "rust-async-patterns"),
            ("go concurrency", "languages", "go-concurrency-patterns"),
            ("java spring boot", "backend", "java-springboot"),
            ("fastapi", "backend", "fastapi-templates"),
            ("angular", "frontend", "angular-developer"),
            ("vue", "frontend", "vue-best-practices"),
            ("winui", "desktop", "winui-app"),
            ("expo", "mobile", "expo-native-ui"),
            ("kubernetes", "cloud", "k8s-manifest-generator"),
            ("mongodb", "databases", "mongodb-schema-design"),
            ("duckdb", "databases", "query"),
            ("godot", "games", "godot-gdscript-patterns"),
            ("literature", "research", "literature-review"),
            ("statistical", "data", "statistical-analysis"),
            ("marketing", "marketing", "marketing-plan"),
        ]
        for query, category, expected in cases:
            with self.subTest(query=query, category=category):
                results = catalog.search(self.data, self.metrics, query=query, category=category, limit=100)
                self.assertIn(expected, {s["name"] for s in results})

    def test_compare_reports_overlap_without_installing(self):
        command = [sys.executable, str(ROOT / "scripts/catalog.py"), "compare",
                   "mattpocock/skills@code-review", "getsentry/skills@code-review"]
        result = json.loads(subprocess.check_output(command, text=True))
        self.assertEqual(result["status"], "review-required")
        self.assertTrue(any("collision" in w for w in result["warnings"]))
        self.assertTrue(all(s["source"]["verified_commit_sha"] in s["verified_manifest_url"] for s in result["skills"]))

    def test_local_first_party_discovery_skill_staging(self):
        # Only the catalog-owned manifest is copied to an isolated test location.
        # No native agent is present, and no instructions execute.
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / ".project-skills" / "discover-agent-skills"
            shutil.copytree(ROOT / "skills/discover-agent-skills", dest)
            self.assertEqual((dest / "SKILL.md").read_bytes(), (ROOT / "skills/discover-agent-skills/SKILL.md").read_bytes())
            self.assertTrue((dest / "SKILL.md").read_text(encoding="utf-8").startswith("---\nname: discover-agent-skills\n"))
            with self.assertRaises(FileExistsError):
                shutil.copytree(ROOT / "skills/discover-agent-skills", dest)

    def test_upstream_batched_per_ref(self):
        c = copy.deepcopy(self.data)
        c["skills"] = [s for s in c["skills"] if s["source"]["repository"] == "angular/skills"]
        entries = [{"type": "blob", "mode": "100644", "path": s["source"]["skill_path"] + "/SKILL.md",
                    "sha": s["source"]["verified_blob_sha"]} for s in c["skills"]]
        calls = []
        def fetch(path, *, recursive=False):
            self.assertTrue(recursive)
            calls.append(path)
            return {"truncated": False, "tree": entries}
        self.assertEqual(verify_upstream.verify(c, fetch), [])
        self.assertEqual(len(calls), 2)
        entries[0]["sha"] = "0" * 40
        self.assertEqual({i["status"] for i in verify_upstream.verify(c, fetch)}, {"manifest-changed"})
        entries[0]["mode"] = "120000"
        self.assertEqual({i["status"] for i in verify_upstream.verify(c, fetch)}, {"missing-or-not-regular-file"})

    def test_upstream_unavailable_is_distinct_from_missing(self):
        c = copy.deepcopy(self.data)
        c["skills"] = c["skills"][:1]
        def fetch(path, **kwargs):
            raise OSError("offline")
        findings = verify_upstream.verify(c, fetch)
        self.assertEqual({f["status"] for f in findings}, {"unavailable"})

    def test_metric_refresh_keeps_old_on_failure(self):
        repo = "example/offline-metrics"
        previous = {
            "stars": 7, "forks": 1, "stars_display": "7", "forks_display": "1",
            "precision": "exact", "source": f"https://api.github.com/repos/{repo}",
            "observed_on": "2026-12-18", "archived": False,
        }
        catalog_data = {"skills": [{"source": {"repository": repo}}]}
        metrics = {"repositories": {repo: copy.deepcopy(previous)}}
        stderr = io.StringIO()
        with patch.object(catalog, "github_json", side_effect=OSError("offline")), redirect_stderr(stderr):
            self.assertEqual(catalog.github_metrics(catalog_data, metrics), 1)
        self.assertEqual(metrics["repositories"][repo], previous)
        self.assertIn(f"Could not refresh {repo}: OSError.", stderr.getvalue())
        self.assertNotIn("A7s-AI/a7s", stderr.getvalue())

    def test_reject_cross_origin_redirect(self):
        self.assertIsNone(catalog.NoRedirect().redirect_request(None, None, 302, "redirect", {}, "https://example.org"))


if __name__ == "__main__":
    unittest.main()
