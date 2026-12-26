"""Synthetic read-only discovery with immutable Git object fixtures."""
import base64
import hashlib
import unittest
from scripts.discover_candidates import discover, select_paths


def sha_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def fixture():
    repo = "example/sample"
    manifest = b"---\nname: sample\ndescription: Local fixture\n---\nUse local text."
    license_text = b"MIT License\n"
    m, license_sha = sha_blob(manifest), sha_blob(license_text)
    commit, root, subtree = "a"*40, "b"*40, "c"*40
    prefix = "/repos/" + repo
    entry = {"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": m}
    license_entry = {"path": "LICENSE", "type": "blob", "mode": "100644", "sha": license_sha}
    folder = {"path": "skills", "type": "tree", "mode": "040000", "sha": subtree}
    data = {
        prefix: {"full_name": repo, "private": False, "visibility": "public",
                 "default_branch": "main", "stargazers_count": 0, "fork": False},
        prefix+"/commits/main": {"sha": commit},
        prefix+"/git/commits/"+commit: {"sha": commit, "tree": {"sha": root}},
        prefix+"/git/trees/"+root+"?recursive=1": {"sha": root, "truncated": False,
            "tree": [folder, dict(entry, path="skills/SKILL.md"), license_entry]},
        prefix+"/git/trees/"+root: {"sha": root, "truncated": False, "tree": [folder, license_entry]},
        prefix+"/git/trees/"+subtree: {"sha": subtree, "truncated": False, "tree": [entry]},
    }
    for sha, raw in ((m, manifest), (license_sha, license_text)):
        data[prefix+"/git/blobs/"+sha] = {"sha": sha, "size": len(raw),
            "encoding": "base64", "content": base64.b64encode(raw).decode()}
    return repo, data, m


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.repo, self.data, self.blob = fixture()
        self.catalog = {"skills": []}
        self.calls = []

    def run_discovery(self, **kwargs):
        def request(path):
            self.calls.append(path)
            return self.data[path]
        return discover(self.catalog, ["Example/Sample", self.repo], request,
                        "2026-12-26", **kwargs)

    def test_exact_candidate_zero_stars_and_no_authority(self):
        report = self.run_discovery()
        row = report["candidates"][0]
        self.assertEqual(row["status"], "human_review_required")
        self.assertEqual(row["manifest_blob"], self.blob)
        self.assertEqual(row["directory_tree"], "c"*40)
        self.assertEqual(row["repository_stars"], 0)
        self.assertEqual(len(row["license_candidates"]), 1)
        self.assertEqual(report["authorized_repository_seeds"], 1)
        for key in ("publication_authorized", "merge_authorized", "runtime_verified"):
            self.assertFalse(report[key])

    def test_existing_path_skips_blob_reads(self):
        self.catalog["skills"] = [{"id": self.repo+"@sample", "source": {
            "repository": "EXAMPLE/SAMPLE", "skill_path": "skills", "verified_blob_sha": self.blob}}]
        r = self.run_discovery()
        self.assertEqual(r["existing_paths_skipped"], 1)
        self.assertEqual(r["candidates"], [])
        self.assertFalse(any("/blobs/" in p for p in self.calls))

    def test_private_repository_not_traversed(self):
        self.data["/repos/"+self.repo]["private"] = True
        self.assertFalse(self.run_discovery()["complete"])
        self.assertEqual(len(self.calls), 1)

    def test_truncated_tree_not_used(self):
        self.data["/repos/"+self.repo+"/git/trees/"+"b"*40+"?recursive=1"]["truncated"] = True
        r = self.run_discovery()
        self.assertFalse(r["complete"])
        self.assertFalse(r["candidates"])

    def test_wrong_blob_identity_blocked(self):
        self.data["/repos/"+self.repo+"/git/blobs/"+self.blob]["content"] = base64.b64encode(b"bad").decode()
        self.assertEqual(self.run_discovery()["candidates"][0]["status"], "blocked")

    def test_budget_deferred_not_silent_success(self):
        r = self.run_discovery(request_budget=1)
        self.assertFalse(r["complete"])
        self.assertEqual(r["pause_reason"], "request_budget")
        self.assertGreater(r["deferred"], 0)

    def test_missing_license_blocks(self):
        self.data["/repos/"+self.repo+"/git/trees/"+"b"*40]["tree"].pop()
        report = self.run_discovery()
        row = report["candidates"][0]
        self.assertEqual(row["status"], "blocked")
        self.assertIn("license_unknown", row["reasons"])
        self.assertTrue(report["complete"])
        self.assertEqual(report["incomplete"], 0)

    def _failing_blob_request(self, blob, error):
        attempts = []

        def request(path):
            self.calls.append(path)
            if path.endswith("/git/blobs/" + blob):
                attempts.append(path)
                raise error
            return self.data[path]

        return request, attempts

    def test_manifest_timeout_is_incomplete_not_complete(self):
        request, attempts = self._failing_blob_request(self.blob, TimeoutError("timeout"))
        report = discover(self.catalog, [self.repo], request, "2026-12-26")
        row = report["candidates"][0]
        self.assertEqual(row["status"], "blocked")
        self.assertEqual(row["reasons"], ["candidate_inspection_incomplete"])
        self.assertFalse(report["complete"])
        self.assertEqual(report["incomplete"], 1)
        self.assertEqual(report["deferred"], 0)
        self.assertEqual(report["failures"], [])
        self.assertEqual(len(attempts), 2)

    def test_license_retry_exhaustion_is_incomplete(self):
        license_blob = next(path.rsplit("/", 1)[1] for path in self.data
                            if "/git/blobs/" in path and not path.endswith(self.blob))
        request, attempts = self._failing_blob_request(license_blob, TimeoutError("timeout"))
        report = discover(self.catalog, [self.repo], request, "2026-12-26")
        self.assertEqual(report["candidates"][0]["reasons"], ["candidate_inspection_incomplete"])
        self.assertFalse(report["complete"])
        self.assertEqual(report["incomplete"], 1)
        self.assertEqual(len(attempts), 2)

    def test_partial_inspection_keeps_successful_candidate(self):
        other = b"---\nname: other\ndescription: Second fixture\n---\nUse local text."
        other_blob = sha_blob(other)
        other_tree = "d" * 40
        tree = self.data["/repos/"+self.repo+"/git/trees/"+"b"*40+"?recursive=1"]["tree"]
        tree.append({"path": "other", "type": "tree", "mode": "040000", "sha": other_tree})
        tree.append({"path": "other/SKILL.md", "type": "blob", "mode": "100644", "sha": other_blob})
        self.data["/repos/"+self.repo+"/git/trees/"+other_tree] = {
            "sha": other_tree, "truncated": False,
            "tree": [{"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": other_blob}]}
        self.data["/repos/"+self.repo+"/git/blobs/"+other_blob] = {
            "sha": other_blob, "size": len(other), "encoding": "base64",
            "content": base64.b64encode(other).decode()}

        def request(path):
            self.calls.append(path)
            if path.endswith("/git/blobs/" + other_blob):
                raise TimeoutError("timeout")
            return self.data[path]

        report = discover(self.catalog, [self.repo], request, "2026-12-26")
        statuses = {(row.get("skill_path"), row["status"], tuple(row["reasons"]))
                    for row in report["candidates"]}
        self.assertIn(("skills", "human_review_required", ()), statuses)
        self.assertTrue(any(row["reasons"] == ["candidate_inspection_incomplete"]
                            for row in report["candidates"]))
        self.assertFalse(report["complete"])
        self.assertEqual(report["incomplete"], 1)

    def test_root_and_link_not_admitted(self):
        tree = self.data["/repos/"+self.repo+"/git/trees/"+"b"*40+"?recursive=1"]["tree"]
        tree += [{"path": "SKILL.md", "type": "blob", "mode": "100644", "sha": self.blob},
                 {"path": "link/SKILL.md", "type": "blob", "mode": "120000", "sha": self.blob}]
        r = self.run_discovery()
        self.assertEqual(sum(x["status"] == "blocked" for x in r["candidates"]), 2)

    def test_per_repository_budget_reports_deferred(self):
        tree = self.data["/repos/"+self.repo+"/git/trees/"+"b"*40+"?recursive=1"]["tree"]
        tree.append({"path": "z/SKILL.md", "type": "blob", "mode": "120000", "sha": self.blob})
        r = self.run_discovery(max_per_repository=1)
        self.assertEqual(len(r["candidates"]), 1)
        self.assertEqual(r["deferred"], 1)
        self.assertFalse(r["complete"])

    def test_case_sensitive_paths_and_ambiguous_entries(self):
        entry = {"path": "Skill/SKILL.md"}
        self.assertEqual(select_paths(self.repo, [entry], {(self.repo, "skill")})[1], 0)
        with self.assertRaises(ValueError):
            select_paths(self.repo, [entry, entry], set())


if __name__ == "__main__":
    unittest.main()
