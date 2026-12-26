"""Regression tests for bound maintainer metadata revisions."""
import copy
import json
import unittest
from pathlib import Path

from scripts.intake_approval import approval_payload, digest, verify_approval
from scripts.intake_bound_approval import bound_approval
from scripts.intake_candidate_revision import (
    prepare_revision, replay_revision, reject_reused_approval, canonical_request,
    apply_patch, candidate_diff_base, require_date, pinned_revision_record,
    require_maintainer_candidate, require_original_pins)
from scripts.intake_finalize import publish_reviewed
from scripts.intake_generate import generate_candidate
from scripts.intake_publication import publication_plan

ROOT = Path(__file__).resolve().parents[1]
BASE, HEAD, CANDIDATE = "a" * 40, "b" * 40, "c" * 40
REPO = "owner/catalog"
SKILL_ID = "example/sample@sample"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def skill_entry():
    source = {
        "repository": "example/sample",
        "repository_url": "https://github.com/example/sample",
        "skill_path": "sample",
        "skill_url": "https://github.com/example/sample/blob/main/sample/SKILL.md",
        "ref": "main",
        "verified_commit_sha": "d" * 40,
        "verified_blob_sha": "e" * 40,
        "verified_on": "2026-12-20",
    }
    return {
        "id": SKILL_ID, "name": "sample", "description": "Original sample description",
        "category": "software", "source": source, "publisher_type": "community",
        "license": "MIT", "compatibility": "Local text", "notes": "Original notes",
    }


class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.base = load("skills.json")
        self.metrics = load("metrics.json")
        self.main_revisions = load("evidence/revisions.json")
        self.evaluations = load("evidence/evaluations.json")
        self.requirements = load("evidence/requirements.json")
        self.candidate = copy.deepcopy(self.base)
        self.candidate["skills"].append(skill_entry())
        self.candidate["sources"].append({
            "repository": "example/sample", "repository_license": "MIT",
            "license_url": "https://github.com/example/sample/blob/main/LICENSE"})
        self.new_revisions = {"schema_version": "1.0.0", "records": [{
            "skill_id": SKILL_ID, "commit": "d" * 40, "manifest_blob": "e" * 40,
            "directory_tree": "f" * 40, "declared_version": None,
            "observed_on": "2026-12-20",
            "source": {"repository": "example/sample", "skill_path": "sample"}}]}
        self.reviews = [{
            "skill_id": SKILL_ID,
            "inventory": [{"path": "SKILL.md", "blob": "e" * 40, "size": 12}],
            "static": {"files": [{"path": "SKILL.md", "status": "static_review"}],
                       "absence_of_signals_proves_safety": False, "runtime_verified": False},
            "licenses": {"status": "human_review_required", "candidates": []},
            "requirements": {"signals": [], "absence_of_signals_proves_no_requirements": False},
        }]
        self.previous_files = generate_candidate(
            self.candidate, self.metrics, self.main_revisions, self.new_revisions,
            self.evaluations, self.requirements)
        self.live = {"base_sha": BASE, "original_head_sha": HEAD, "contributor": "octocat",
                     "original_open": True, "candidate_sha": CANDIDATE, "candidate_pr": 68,
                     "candidate_open": True}
        self.metadata = {"base_sha": BASE, "head_sha": HEAD, "fork_repository": "other/catalog",
                         "fork_branch": "feature", "maintainer_can_modify": False}
        previous_report = {"status": "human_review_required", "base_sha": BASE, "head_sha": HEAD}
        self.previous_report = previous_report
        self.previous_approval = approval_payload(previous_report, self.previous_files)
        self.previous_digest = bound_approval(previous_report, self.previous_files, REPO, 59,
                                              self.metadata, "maintainer")

    def patch(self, **overrides):
        skill = {"notes": {"from": "Original notes", "to": "Maintainer disclosure notes"}}
        skill.update(overrides)
        return {"schema_version": "1.0.0", "skill_id": SKILL_ID, "skill": skill}

    def request(self, **overrides):
        value = {
            "schema_version": "1.0.0", "repository": REPO, "original_pr": 59,
            "contributor": "octocat", "original_head_sha": HEAD, "base_sha": BASE,
            "candidate_sha": CANDIDATE, "candidate_pr": 68,
            "candidate_sha256": digest(self.previous_files),
            "previous_decision_digest": self.previous_digest,
            "previous_report_sha256": digest(self.previous_report),
            "patch": self.patch(),
        }
        value.update(overrides)
        return value

    def run_revision(self, request=None, **overrides):
        args = dict(
            live=self.live, base_catalog=self.base, candidate_catalog=self.candidate,
            previous_files=self.previous_files, metrics=self.metrics,
            main_revisions=self.main_revisions, candidate_revisions=self.new_revisions,
            evaluations=self.evaluations, requirements=self.requirements,
            changed_paths=b"skills.json\0README.md\0evidence/revisions.json\0",
            previous_report=self.previous_report, previous_approval=self.previous_approval,
            metadata=self.metadata, observed_on="2026-12-25", reviews=self.reviews)
        args.update(overrides)
        return prepare_revision(request or self.request(), **args)

    def test_valid_authorized_metadata_revision(self):
        result = self.run_revision()
        catalog = json.loads(result["files"]["skills.json"])
        skill = next(item for item in catalog["skills"] if item["id"] == SKILL_ID)
        self.assertEqual(skill["notes"], "Maintainer disclosure notes")
        self.assertIn("Maintainer disclosure notes", result["files"]["docs/categories/software.md"])
        self.assertNotEqual(result["decision_digest"], self.previous_digest)
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["merge_authorized"])
        self.assertFalse(result["previous_approval_reusable"])
        self.assertEqual(result["report"]["contributor"], "octocat")
        self.assertEqual(result["report"]["original_pr"], 59)
        self.assertTrue(reject_reused_approval(self.previous_digest, result))

    def test_privacy_metadata_revision_does_not_generate_candidate(self):
        from scripts.intake_privacy import MetadataPrivacyReview
        from unittest.mock import Mock
        generate = Mock()
        request = self.request(patch=self.patch(notes={
            "from": "Original notes", "to": "ghp_" + "X" * 36}))
        with self.assertRaises(MetadataPrivacyReview):
            self.run_revision(request, generate=generate)
        generate.assert_not_called()

    def test_stale_base_sha(self):
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, base_sha="1" * 40))

    def test_changed_original_head(self):
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, original_head_sha="1" * 40))

    def test_changed_candidate_revision(self):
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, candidate_sha="1" * 40))

    def test_duplicate_and_replayed_request(self):
        first = self.run_revision()
        again = replay_revision(first, self.request(), live=self.live, base_catalog=self.base,
                                candidate_catalog=self.candidate, previous_files=self.previous_files,
                                metrics=self.metrics, main_revisions=self.main_revisions,
                                candidate_revisions=self.new_revisions, evaluations=self.evaluations,
                                requirements=self.requirements,
                                changed_paths=b"skills.json\0README.md\0evidence/revisions.json\0",
                                previous_report=self.previous_report,
                                previous_approval=self.previous_approval, metadata=self.metadata,
                                observed_on="2026-12-25", reviews=self.reviews)
        self.assertEqual(again["files"], first["files"])
        self.assertEqual(again["decision_digest"], first["decision_digest"])
        with self.assertRaises(ValueError):
            self.run_revision(self.request(previous_decision_digest="0" * 64))

    def test_invalid_and_unauthorized_patch(self):
        with self.assertRaises(ValueError):
            canonical_request(self.request(patch={"schema_version": "1.0.0"}))
        with self.assertRaises(ValueError):
            self.run_revision(self.request(patch=self.patch(id={"from": SKILL_ID, "to": "other/sample@sample"})))
        with self.assertRaises(ValueError):
            apply_patch(self.candidate, {"schema_version": "1.0.0", "skill_id": SKILL_ID,
                                         "skill": {"source": {"from": {}, "to": {}}}}, {SKILL_ID})

    def test_conflicting_metadata_edits(self):
        with self.assertRaises(ValueError):
            self.run_revision(self.request(patch=self.patch(
                notes={"from": "Different current notes", "to": "Maintainer disclosure notes"})))

    def test_unrelated_file_modification(self):
        with self.assertRaises(ValueError):
            self.run_revision(changed_paths=b"skills.json\0scripts/catalog.py\0")

    def test_contributor_attribution_and_original_pr(self):
        result = self.run_revision()
        self.assertEqual(result["report"]["contributor"], "octocat")
        self.assertEqual(result["request"]["original_pr"], 59)
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, contributor="someone-else"))
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, original_open=False))

    def test_evidence_history_preserved(self):
        result = self.run_revision()
        revised = json.loads(result["files"]["evidence/revisions.json"])
        previous = self.main_revisions["records"]
        self.assertEqual(revised["records"][:len(previous)], previous)
        ids = {record["skill_id"] for record in revised["records"]}
        self.assertIn(SKILL_ID, ids)

    def test_deterministic_regeneration(self):
        first = self.run_revision()
        second = self.run_revision()
        self.assertEqual(first["files"], second["files"])
        self.assertEqual(first["files"], generate_candidate(
            json.loads(first["files"]["skills.json"]), self.metrics, self.main_revisions,
            self.new_revisions, self.evaluations, self.requirements))

    def test_regeneration_failure_and_partial_recovery(self):
        def boom(*args, **kwargs):
            raise ValueError("generation failed")
        before = copy.deepcopy(self.candidate)
        with self.assertRaises(ValueError):
            self.run_revision(generate=boom)
        self.assertEqual(self.candidate, before)
        recovered = self.run_revision()
        self.assertIn(SKILL_ID, recovered["files"]["skills.json"])

    def test_new_digest_invalidates_previous_approval(self):
        result = self.run_revision()
        self.assertFalse(verify_approval(self.previous_approval, result["report"], result["files"]))
        self.assertFalse(verify_approval(self.previous_approval, self.previous_report, result["files"]))
        self.assertNotEqual(result["approval_payload"]["candidate_sha256"],
                            self.previous_approval["candidate_sha256"])
        self.assertNotEqual(result["decision_digest"], self.previous_digest)

    def test_unauthorized_publication_and_merge(self):
        result = self.run_revision()
        class Backend:
            def current_pr_identities(self, number):
                return BASE, HEAD
            def stage_commit(self, **kwargs):
                raise AssertionError("publication must not run")
        published = publish_reviewed(
            result["report"], result["files"], self.previous_approval,
            identity_request=lambda path: {"login": "owner"} if path == "/user" else {
                "full_name": REPO, "owner": {"login": "owner"}, "permissions": {"admin": True}},
            repository=REPO, expected_owner="owner", pr_number=59,
            fork_repository="other/catalog", fork_branch="feature",
            fork_write_authorized=False, backend=Backend())
        self.assertEqual(published["status"], "blocked_pending_review")
        plan = publication_plan(
            pr_number=59, base_sha=BASE, head_sha=HEAD, current_base_sha=BASE,
            current_head_sha=HEAD, fork_repository="other/catalog", fork_branch="feature",
            fork_write_authorized=False, owner_approved=False, report=result["report"])
        self.assertEqual(plan["status"], "blocked_pending_review")
        self.assertFalse(plan["merge_authorized"])
        approved = publication_plan(
            pr_number=59, base_sha=BASE, head_sha=HEAD, current_base_sha=BASE,
            current_head_sha=HEAD, fork_repository="other/catalog", fork_branch="feature",
            fork_write_authorized=False, owner_approved=True, report=result["report"])
        self.assertFalse(approved["merge_authorized"])

    def test_assertion_patch_regenerates_stale_outputs(self):
        stale_files = dict(self.previous_files)
        stale_files["docs/categories/software.md"] = "stale generated listing\n"
        request = self.request(candidate_sha256=digest(stale_files),
                               patch=self.patch(notes={"from": "Original notes",
                                                       "to": "Original notes"}))
        request.pop("previous_decision_digest")
        request.pop("previous_report_sha256")
        result = self.run_revision(request, previous_files=stale_files,
                                   previous_report=None, previous_approval=None)
        self.assertIn("Original notes", result["files"]["docs/categories/software.md"])
        self.assertNotEqual(result["files"]["docs/categories/software.md"],
                            stale_files["docs/categories/software.md"])

    def test_base_drift_rebases_candidate_metadata(self):
        metric_ids = set(self.metrics["skills"])
        stale_candidate = copy.deepcopy(self.candidate)
        removed = next(skill for skill in stale_candidate["skills"]
                       if skill["id"] not in metric_ids and skill["id"] != SKILL_ID)
        stale_candidate["skills"] = [skill for skill in stale_candidate["skills"]
                                     if skill["id"] != removed["id"]]
        used = {skill["source"]["repository"] for skill in stale_candidate["skills"]}
        stale_candidate["sources"] = [source for source in stale_candidate["sources"]
                                      if source["repository"] in used]
        result = self.run_revision(candidate_catalog=stale_candidate,
                                   original_skill_ids=[SKILL_ID])
        catalog = json.loads(result["files"]["skills.json"])
        ids = {item["id"] for item in catalog["skills"]}
        self.assertIn(removed["id"], ids)
        self.assertIn(SKILL_ID, ids)
        skill = next(item for item in catalog["skills"] if item["id"] == SKILL_ID)
        self.assertEqual(skill["notes"], "Maintainer disclosure notes")

    def test_concurrent_candidate_changes(self):
        with self.assertRaises(ValueError):
            self.run_revision(self.request(candidate_sha256="f" * 64))
        moved = copy.deepcopy(self.candidate)
        next(item for item in moved["skills"] if item["id"] == SKILL_ID)["notes"] = "Concurrent edit"
        with self.assertRaises(ValueError):
            self.run_revision(candidate_catalog=moved)

    def test_closed_candidate_pr_is_rejected(self):
        with self.assertRaises(ValueError):
            self.run_revision(live=dict(self.live, candidate_open=False))
        missing = dict(self.live)
        missing.pop("candidate_open")
        with self.assertRaises(ValueError):
            self.run_revision(live=missing)

    def test_observation_date_is_bound(self):
        result = self.run_revision(self.request(observed_on="2026-12-26"),
                                   observed_on="2026-12-25")
        self.assertEqual(result["report"]["observed_on"], "2026-12-26")
        with self.assertRaises(ValueError):
            require_date("2026-13-40")
        with self.assertRaises(ValueError):
            canonical_request(self.request(observed_on="25-12-2026"))

    def test_candidate_diff_base_and_required_inspection(self):
        self.assertEqual(candidate_diff_base(["c" * 40, "a" * 40]), "a" * 40)
        self.assertEqual(candidate_diff_base(["c" * 40, "a" * 40, "b" * 40]), "a" * 40)
        with self.assertRaises(ValueError):
            candidate_diff_base(["c" * 40])
        with self.assertRaises(ValueError):
            candidate_diff_base(["c" * 40, "a" * 40, "b" * 40, "d" * 40])
        with self.assertRaises(ValueError):
            self.run_revision(reviews=None)
        with self.assertRaises(ValueError):
            self.run_revision(reviews=[{"skill_id": SKILL_ID}])
        result = self.run_revision()
        self.assertEqual(result["report"]["reviews"][0]["static"]["files"][0]["status"],
                         "static_review")
        self.assertFalse(result["report"]["absence_of_signals_proves_safety"])

    def test_pinned_revision_record_allows_historical_duplicates(self):
        older = dict(self.new_revisions["records"][0], observed_on="2026-12-19")
        older.pop("source")
        current = self.new_revisions["records"][0]
        selected = pinned_revision_record([older, current], skill_entry())
        self.assertEqual(selected["observed_on"], "2026-12-20")
        with self.assertRaises(ValueError):
            pinned_revision_record([dict(current, commit="1" * 40)], skill_entry())

    def test_candidate_pr_must_be_bound_maintainer_branch(self):
        bound = {"fork_repository": REPO, "fork_branch": "maintainer/intake-59-bbbbbbbbbbbb-aaaaaaaaaaaa"}
        self.assertEqual(require_maintainer_candidate(59, REPO, bound)["fork_branch"],
                         bound["fork_branch"])
        revision = dict(bound, fork_branch="maintainer/revision-59-bbbbbbbbbbbb-aaaaaaaaaaaa-cccccccccccc")
        self.assertEqual(require_maintainer_candidate(59, REPO, revision)["fork_repository"], REPO)
        with self.assertRaises(ValueError):
            require_maintainer_candidate(59, REPO, dict(bound, fork_repository="attacker/catalog"))
        with self.assertRaises(ValueError):
            require_maintainer_candidate(59, REPO, dict(bound, fork_branch="add-uberllm"))
        with self.assertRaises(ValueError):
            require_maintainer_candidate(59, REPO, dict(bound, fork_branch="maintainer/intake-74-bbbbbbbbbbbb"))
        original = {"skills": [skill_entry()]}
        candidate = copy.deepcopy(original)
        self.assertTrue(require_original_pins(original, candidate, [SKILL_ID]))
        candidate["skills"][0]["source"]["verified_commit_sha"] = "1" * 40
        with self.assertRaises(ValueError):
            require_original_pins(original, candidate, [SKILL_ID])
