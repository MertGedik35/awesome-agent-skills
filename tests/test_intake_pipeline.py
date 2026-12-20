"""Synthetic immutable GitHub source, independent of real contributor PRs."""
import base64
import copy
import hashlib
import unittest
from unittest.mock import patch
from scripts.intake_pipeline import inspect_contribution


def blob(raw):
    return hashlib.sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest()


class PipelineTests(unittest.TestCase):
    def test_new_skill_and_missing_license(self):
        manifest = b"---\nname: sample\ndescription: Sample skill\n---\nUse local text.\n"
        license_text = b"MIT License\n"
        m, l = blob(manifest), blob(license_text)
        commit, root, subtree = "c"*40, "d"*40, "e"*40
        prefix = "/repos/example/sample/git/"
        def entry(path, sha, kind, mode, size=0):
            return dict(path=path, sha=sha, type=kind, mode=mode, size=size)
        root_entries = [entry("sample", subtree, "tree", "040000"),
                        entry("LICENSE", l, "blob", "100644", len(license_text))]
        responses = {
            prefix+"commits/"+commit: dict(sha=commit, tree=dict(sha=root)),
            prefix+"trees/"+root: dict(sha=root, tree=root_entries, truncated=False),
            prefix+"trees/"+subtree: dict(sha=subtree, truncated=False,
                tree=[entry("SKILL.md", m, "blob", "100644", len(manifest))]),
        }
        for sha, raw in ((m, manifest), (l, license_text)):
            responses[prefix+"blobs/"+sha] = dict(sha=sha, size=len(raw),
                encoding="base64", content=base64.b64encode(raw).decode())
        base = dict(schema_version="1.0.0", skills=[], sources=[], categories=[], description="Test")
        proposed = copy.deepcopy(base)
        proposed["sources"].append(dict(repository="example/sample"))
        proposed["skills"].append(dict(id="example/sample@sample", source=dict(
            repository="example/sample", skill_path="sample", ref="main",
            verified_commit_sha=commit, verified_blob_sha=m, verified_on="2099-01-01")))
        def run():
            return inspect_contribution(base, proposed, base_sha="a"*40, head_sha="b"*40,
                observed_on="2026-01-01", request=lambda path: responses[path])
        report, candidate, evidence = run()
        self.assertEqual(report["status"], "human_review_required", report)
        self.assertEqual(candidate["skills"][0]["source"]["verified_on"], "2026-01-01")
        self.assertEqual(proposed["skills"][0]["source"]["verified_on"], "2099-01-01")
        self.assertEqual(evidence["records"][0]["directory_tree"], subtree)
        self.assertFalse(report["publication_authorized"])
        self.assertEqual(report["inventory_bytes"], len(manifest))
        self.assertEqual(report["inventory_entries"], 1)
        with patch("scripts.intake_pipeline.MAX_INTAKE_REVIEW_BYTES", len(manifest)-1):
            self.assertEqual(run()[0]["status"], "blocked")
        with patch("scripts.intake_pipeline.MAX_INTAKE_ENTRIES", 0):
            self.assertEqual(run()[0]["status"], "blocked")
        root_entries.pop()
        self.assertEqual(run()[0]["status"], "blocked")
