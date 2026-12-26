"""Optional static requirements in compare; no host compatibility guarantees."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import catalog
from scripts.evidence_index import render_files

ROOT = catalog.ROOT


class SelectionRequirementsTests(unittest.TestCase):
    def setUp(self):
        self.sid = "example/repo@fixture"
        self.source = {"repository": "example/repo", "skill_path": "skill",
                       "verified_commit_sha": "a"*40, "verified_blob_sha": "b"*40}
        self.skill = {"id": self.sid, "source": self.source}
        self.rev = {"skill_id": self.sid, "commit": "a"*40, "manifest_blob": "b"*40,
                    "directory_tree": "c"*40, "source": {"repository": "Example/Repo", "skill_path": "skill"}}
        self.req = {"skill_id": self.sid, "commit": "a"*40, "directory_tree": "c"*40,
                    "requirements": [{"capability": "runtime.example", "necessity": "conditional",
                                      "condition": "When using example", "source_path": "SKILL.md",
                                      "source_blob": "b"*40}]}
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def index(self, revisions=None, observations=None):
        files = render_files({"skills": [self.skill]},
                             {"records": [self.rev] if revisions is None else revisions},
                             {"records": []},
                             {"records": [self.req] if observations is None else observations})
        for name, raw in files.items():
            (self.path/name).write_bytes(raw)

    def lookup(self):
        return catalog.selected_requirements([self.skill], self.path)[self.sid]

    def test_current_partial_observation_and_conflicting_reports(self):
        other = copy.deepcopy(self.req)
        other["requirements"][0]["necessity"] = "required"
        del other["requirements"][0]["condition"]
        self.index(observations=[self.req, other])
        result = self.lookup()
        self.assertEqual(result["status"], "recorded")
        self.assertEqual(len(result["observations"]), 2)
        self.assertEqual(result["host_compatibility"], "unknown")
        self.assertFalse(result["runtime_verified"])
        self.assertEqual(result["directory_tree"], "c"*40)

    def test_absence_unknown_and_stale_not_inherited(self):
        self.index(observations=[])
        self.assertEqual(self.lookup()["status"], "unavailable")
        for field, value in (("commit", "d"*40), ("directory_tree", "d"*40)):
            with self.subTest(field=field):
                old = dict(self.req, **{field: value})
                self.index(observations=[old])
                result = self.lookup()
                self.assertEqual(result["status"], "historical-or-unmatched")
                self.assertEqual(result["observations"], [])
                self.assertEqual(result["unmatched_observation_count"], 1)

    def test_current_only_with_exact_path_and_manifest(self):
        for revision in (dict(self.rev, source={"repository": "example/repo", "skill_path": "different"}),
                         dict(self.rev, manifest_blob="d"*40),
                         {k: v for k, v in self.rev.items() if k != "source"}):
            self.index(revisions=[revision])
            self.assertEqual(self.lookup()["status"], "historical-or-unmatched")
            self.assertIsNone(self.lookup()["directory_tree"])

    def test_conflicting_trees_fail_closed(self):
        self.index(revisions=[self.rev, dict(self.rev, directory_tree="d"*40)])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.lookup()

    def test_tampered_bucket_and_unsafe_route(self):
        self.index()
        name = hashlib.sha256(self.sid.encode()).hexdigest()[:2]+".json"
        (self.path/name).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.lookup()
        self.index()
        routes = json.loads((self.path/"routes.json").read_text())
        routes["skills"][self.sid] = "../else.json"
        (self.path/"routes.json").write_text(json.dumps(routes))
        with self.assertRaisesRegex(ValueError, "invalid evidence route"):
            self.lookup()

    def test_mismatched_requirements_manifest_rejected(self):
        bad = copy.deepcopy(self.req)
        bad["requirements"][0]["source_blob"] = "f"*40
        self.index(observations=[bad])
        with self.assertRaisesRegex(ValueError, "manifest blob mismatch"):
            self.lookup()

    def test_cli_selection_regression_and_opt_in(self):
        ids = ["mattpocock/skills@code-review", "getsentry/skills@code-review",
               "wshobson/agents@godot-gdscript-patterns", "tszones/heroui-editor@heroui-editor"]
        cmd = [sys.executable, str(ROOT/"scripts/catalog.py"), "compare"]
        legacy = json.loads(subprocess.check_output(cmd+ids, text=True))
        enriched = json.loads(subprocess.check_output(cmd+["--include-requirements"]+ids, text=True))
        self.assertNotIn("requirements_evidence", legacy)
        self.assertEqual(enriched["warnings"], legacy["warnings"])
        self.assertEqual(enriched["skills"], legacy["skills"])
        self.assertTrue(any("potential installation collision" in w for w in enriched["warnings"]))
        expected = ["recorded", "unavailable", "recorded", "recorded"]
        self.assertEqual([enriched["requirements_evidence"][sid]["status"] for sid in ids], expected)
        self.assertTrue(all(r["host_compatibility"]=="unknown" for r in enriched["requirements_evidence"].values()))
