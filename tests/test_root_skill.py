"""Repository-root manifests remain subject to the full immutable review boundary."""
import base64
import copy
import hashlib
import json
import unittest
from unittest.mock import patch

from scripts import catalog
from scripts.intake_candidate_revision import inspect_revised_skills
from scripts.intake_finalize import prepare_candidate
from scripts.intake_pipeline import inspect_contribution
from scripts.revision_source import manifest_path, resolve_revision, source_location


def blob(raw):
    return hashlib.sha1((f"blob {len(raw)}\0").encode() + raw).hexdigest()


class RootSkillTests(unittest.TestCase):
    def setUp(self):
        self.repo = "example/root-skill"
        self.commit, self.tree, self.sub = ("a" * 40, "b" * 40, "c" * 40)
        self.base = catalog.load(catalog.CATALOG)
        self.metrics = catalog.load(catalog.METRICS)
        self.proposed = copy.deepcopy(self.base)
        self.skill = copy.deepcopy(self.base["skills"][0])
        self.skill.update(id=self.repo + "@sample", name="sample", description="Root fixture",
                          license="MIT", compatibility="Python", publisher_type="community")
        self.source = dict(repository=self.repo, repository_url="https://github.com/" + self.repo,
                           skill_path=".", skill_url=f"https://github.com/{self.repo}/blob/main/SKILL.md",
                           ref="main", verified_commit_sha=self.commit,
                           verified_on="2026-12-20")
        self.skill["source"] = self.source
        self.proposed["skills"].append(self.skill)
        self.proposed["sources"].append(dict(repository=self.repo, repository_license="MIT",
                                             license_url=f"https://github.com/{self.repo}/blob/main/LICENSE"))
        self.prefix = "/repos/" + self.repo + "/git/"
        self.responses = {}
        self.entries = [self.entry("SKILL.md", b"---\nname: sample\ndescription: Root sample\n---\nUse Python.\n"),
                        self.entry("LICENSE", b"MIT License\n")]
        self.source["verified_blob_sha"] = self.entries[0]["sha"]
        self.support = self.entry("helper.txt", b"Local text\n")
        self.entries.append(dict(path="support", sha=self.sub, type="tree", mode="040000"))
        self.responses.update({
            self.prefix + "commits/" + self.commit: dict(sha=self.commit, tree=dict(sha=self.tree)),
            self.prefix + "trees/" + self.tree: dict(sha=self.tree, tree=self.entries, truncated=False),
            self.prefix + "trees/" + self.sub: dict(sha=self.sub, tree=[self.support], truncated=False),
        })

    def entry(self, path, raw):
        sha = blob(raw)
        self.responses[self.prefix + "blobs/" + sha] = dict(
            sha=sha, size=len(raw), encoding="base64", content=base64.b64encode(raw).decode())
        return dict(path=path, sha=sha, size=len(raw), type="blob", mode="100644")

    def inspect(self):
        return inspect_contribution(self.base, self.proposed, base_sha="d"*40, head_sha="e"*40,
                                    observed_on="2026-12-20", request=self.responses.__getitem__)

    def test_canonical_root_and_alias_rejection(self):
        import jsonschema
        schema_paths = [
            catalog.load(catalog.ROOT / "catalog.schema.json")["properties"]["skills"]["items"]["properties"]["source"]["properties"]["skill_path"],
            catalog.load(catalog.ROOT / "schemas/revision.schema.json")["properties"]["records"]["items"]["properties"]["source"]["properties"]["skill_path"],
        ]
        self.assertEqual(manifest_path("."), "SKILL.md")
        self.assertEqual(manifest_path("skills/Foo"), "skills/Foo/SKILL.md")
        for schema in schema_paths:
            jsonschema.validate(".", schema)
            jsonschema.validate("skills/Foo", schema)
        for path in ("", "/", "./", "./skill", "skill/.", "skill/../other", "..", "a//b", "a\\b", "%2e", "skill\n"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    source_location(self.repo, path)
                for schema in schema_paths:
                    with self.assertRaises(jsonschema.ValidationError):
                        jsonschema.validate(path, schema)

    def test_catalog_links_and_duplicate_root(self):
        self.assertEqual(catalog.validate(self.proposed, self.metrics), len(self.base["skills"]) + 1)
        page = catalog.render_categories(self.proposed, self.metrics)[catalog.CATEGORY_DIR / (self.skill["category"] + ".md")]
        self.assertIn(f"/{self.repo}/blob/{self.commit}/SKILL.md", page)
        self.assertNotIn("/./SKILL.md", page)
        duplicate = copy.deepcopy(self.skill)
        duplicate.update(id=self.repo + "@other", name="other")
        self.proposed["skills"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "Duplicate source path"):
            catalog.validate(self.proposed, self.metrics)
        self.proposed["skills"].pop()
        self.source["skill_url"] = f"https://github.com/{self.repo}/blob/main/./SKILL.md"
        with self.assertRaisesRegex(ValueError, "Unexpected skill link"):
            catalog.validate(self.proposed, self.metrics)

    def test_root_intake_generation_and_revision_inspection(self):
        report, candidate, evidence = self.inspect()
        self.assertEqual(report["status"], "human_review_required", report)
        self.assertFalse(report["publication_authorized"])
        self.assertEqual(evidence["records"][0]["directory_tree"], self.tree)
        self.assertEqual(evidence["records"][0]["source"]["skill_path"], ".")
        review = report["reviews"][0]
        self.assertEqual({f["path"] for f in review["inventory"]}, {"SKILL.md", "LICENSE", "support/helper.txt"})
        self.assertEqual([f["path"] for f in review["licenses"]["candidates"]], ["LICENSE"])
        self.assertEqual({s["source_path"] for s in review["requirements"]["signals"]}, {"SKILL.md"})
        args = (report, candidate, self.metrics, catalog.load(catalog.ROOT / "evidence/revisions.json"),
                evidence, catalog.load(catalog.ROOT / "evidence/evaluations.json"),
                catalog.load(catalog.ROOT / "evidence/requirements.json"))
        files, approval = prepare_candidate(*args)
        self.assertEqual((files, approval), prepare_candidate(*args))
        self.assertEqual(json.loads(files["evidence/revisions.json"])["records"][-1]["source"]["skill_path"], ".")
        self.assertEqual(inspect_revised_skills(candidate, [self.skill["id"]], evidence["records"],
                                                self.responses.__getitem__), [review])

    def test_root_manifest_type_and_identity(self):
        self.assertEqual(resolve_revision(self.source, self.responses.__getitem__),
                         (self.commit, self.source["verified_blob_sha"], self.tree))
        self.entries[0]["mode"] = "120000"
        with self.assertRaises(ValueError):
            resolve_revision(self.source, self.responses.__getitem__)
        self.assertEqual(self.inspect()[0]["status"], "blocked")

    def test_root_wrong_blob_is_blocked(self):
        self.source["verified_blob_sha"] = "f" * 40
        self.assertEqual(self.inspect()[0]["status"], "blocked")

    def test_root_supporting_files_fail_closed(self):
        self.entries.append(self.entry("binary.dat", b"\xff"))
        report, _, _ = self.inspect()
        self.assertEqual(report["status"], "blocked")
        self.assertIn("unreviewed_binary", {f["status"] for f in report["reviews"][0]["static"]["files"]})
        self.entries.pop()
        with patch("scripts.intake_pipeline.MAX_INTAKE_ENTRIES", 2):
            self.assertEqual(self.inspect()[0]["status"], "blocked")
        self.entries.append(dict(path="large.txt", sha="f"*40, size=256*1024+1, type="blob", mode="100644"))
        report, _, _ = self.inspect()
        self.assertEqual(report["status"], "blocked")
        self.assertIn("unreviewed_budget", {f["status"] for f in report["reviews"][0]["static"]["files"]})

    def test_upstream_root_path(self):
        import sys
        # The standalone verifier imports catalog from its script directory.
        sys.path.insert(0, str(catalog.ROOT / "scripts"))
        try:
            import verify_upstream
        finally:
            sys.path.pop(0)
        subset = {"skills": [self.skill]}
        def fetch(path, *, recursive=False):
            self.assertTrue(recursive)
            return {"truncated": False, "tree": self.entries}
        self.assertEqual(verify_upstream.verify(subset, fetch), [])
        self.entries[0]["path"] = "nested/SKILL.md"
        self.assertEqual({f["status"] for f in verify_upstream.verify(subset, fetch)},
                         {"missing-or-not-regular-file"})
