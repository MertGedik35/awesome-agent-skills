"""Apply an explicitly bound maintainer metadata revision to an intake candidate.

This module never publishes, merges, closes pull requests or executes upstream
skill instructions. Callers supply already loaded catalogs, registries and
exact live identities.
"""
from copy import deepcopy
import datetime
import json
import re

from .catalog import validate
from .contributor_intake import indexed
from .intake_approval import approval_payload, digest, verify_approval
from .intake_bound_approval import bound_approval
from .intake_changed_paths import generated_only_delta
from .intake_generate import generate_candidate
from .intake_inventory import inventory
from .intake_license import license_candidates
from .intake_pipeline import MAX_INTAKE_ENTRIES, MAX_INTAKE_REVIEW_BYTES
from .intake_requirements import requirement_signals
from .intake_privacy import require_skill_metadata
from .intake_review import review_inventory, verified_blob
from .revision_source import checked_sha, source_location, manifest_path

SCHEMA = "1.0.0"
SKILL_FIELDS = ("name", "description", "category", "publisher_type", "license",
                "compatibility", "notes")
SOURCE_FIELDS = ("repository_license", "license_url")
REQUEST_KEYS = {
    "schema_version", "repository", "original_pr", "contributor",
    "original_head_sha", "base_sha", "patch",
}
OPTIONAL_REQUEST_KEYS = {
    "candidate_sha", "candidate_pr", "candidate_sha256",
    "previous_decision_digest", "previous_report_sha256", "observed_on",
}
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
PATCH_KEYS = {"schema_version", "skill_id", "skill"}
OPTIONAL_PATCH_KEYS = {"source"}
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
DIGEST = re.compile(r"[0-9a-f]{64}")
MAX_PATCH_FIELDS = 16
MAX_TEXT = 4000


def require_digest(value, label):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError("Invalid " + label)
    return value


def require_login(value):
    if not isinstance(value, str) or not LOGIN.fullmatch(value):
        raise ValueError("Invalid contributor identity")
    return value


def require_text(value, field):
    if value is None and field in ("license", "compatibility", "notes",
                                   "repository_license", "license_url"):
        return None
    if not isinstance(value, str) or not value or len(value) > MAX_TEXT:
        raise ValueError("Invalid metadata value for " + field)
    if any(ord(char) < 32 and char not in "\t" for char in value):
        raise ValueError("Control characters are not allowed in " + field)
    return value


def patch_digest(patch):
    return digest(canonical_patch(patch))


def canonical_patch(patch):
    if not isinstance(patch, dict) or set(patch) - OPTIONAL_PATCH_KEYS != PATCH_KEYS:
        raise ValueError("Invalid metadata patch")
    if patch.get("schema_version") != SCHEMA:
        raise ValueError("Unsupported patch schema")
    skill_id = patch.get("skill_id")
    if not isinstance(skill_id, str) or "@" not in skill_id:
        raise ValueError("Invalid patch skill identity")
    skill = canonical_changes(patch.get("skill"), SKILL_FIELDS, "skill")
    source = canonical_changes(patch.get("source", {}), SOURCE_FIELDS, "source")
    if not skill and not source:
        raise ValueError("Empty metadata patch")
    result = {"schema_version": SCHEMA, "skill_id": skill_id, "skill": skill}
    if source:
        result["source"] = source
    return result


def canonical_changes(changes, allowed, label):
    if changes in (None, {}):
        return {}
    if not isinstance(changes, dict) or not changes or len(changes) > MAX_PATCH_FIELDS:
        raise ValueError("Invalid " + label + " patch")
    unknown = set(changes) - set(allowed)
    if unknown:
        raise ValueError("Unauthorized metadata field")
    result = {}
    for field in allowed:
        if field not in changes:
            continue
        item = changes[field]
        if not isinstance(item, dict) or set(item) != {"from", "to"}:
            raise ValueError("Patch fields must bind previous and replacement values")
        previous = item["from"]
        replacement = item["to"]
        if previous is not None:
            require_text(previous, field)
        require_text(replacement, field) if replacement is not None or field in (
            "license", "compatibility", "notes", "repository_license", "license_url"
        ) else require_text(replacement, field)
        result[field] = {"from": previous, "to": replacement}
    if set(result) != set(changes):
        raise ValueError("Unauthorized metadata field")
    return result


def canonical_request(request):
    if not isinstance(request, dict):
        raise ValueError("Invalid revision request")
    keys = set(request)
    if not REQUEST_KEYS <= keys or keys - REQUEST_KEYS - OPTIONAL_REQUEST_KEYS:
        raise ValueError("Invalid revision request fields")
    if request.get("schema_version") != SCHEMA:
        raise ValueError("Unsupported revision schema")
    repository, _ = source_location(request["repository"], "metadata")
    number = request["original_pr"]
    if type(number) is not int or number < 1:
        raise ValueError("Invalid original PR")
    candidate_pr = request.get("candidate_pr")
    if candidate_pr is not None and (type(candidate_pr) is not int or candidate_pr < 1
                                     or candidate_pr == number):
        raise ValueError("Invalid candidate PR")
    if "candidate_sha" not in request and "candidate_sha256" not in request:
        raise ValueError("Exact candidate revision required")
    result = {
        "schema_version": SCHEMA,
        "repository": repository,
        "original_pr": number,
        "contributor": require_login(request["contributor"]),
        "original_head_sha": checked_sha(request["original_head_sha"]),
        "base_sha": checked_sha(request["base_sha"]),
        "patch": canonical_patch(request["patch"]),
    }
    if "candidate_sha" in request:
        result["candidate_sha"] = checked_sha(request["candidate_sha"])
    if "candidate_sha256" in request:
        result["candidate_sha256"] = require_digest(request["candidate_sha256"],
                                                    "candidate content hash")
    if candidate_pr is not None:
        result["candidate_pr"] = candidate_pr
    if "previous_decision_digest" in request:
        result["previous_decision_digest"] = require_digest(
            request["previous_decision_digest"], "previous decision digest")
    if "previous_report_sha256" in request:
        result["previous_report_sha256"] = require_digest(
            request["previous_report_sha256"], "previous report hash")
    if "observed_on" in request:
        result["observed_on"] = require_date(request["observed_on"])
    return result


def require_date(value):
    if not isinstance(value, str) or not DATE.fullmatch(value):
        raise ValueError("Invalid observation date")
    if datetime.date.fromisoformat(value).isoformat() != value:
        raise ValueError("Invalid observation date")
    return value


def require_maintainer_candidate(original_pr, repository, metadata):
    """Bind a revision source to this repository's maintainer candidate branch."""
    if type(original_pr) is not int or original_pr < 1:
        raise ValueError("Invalid original PR")
    repo, _ = source_location(repository, "metadata")
    if not isinstance(metadata, dict):
        raise ValueError("Candidate PR is not bound to this contribution")
    fork, _ = source_location(metadata.get("fork_repository", ""), "metadata")
    if fork != repo:
        raise ValueError("Candidate PR must use a maintainer branch in this repository")
    branch = metadata.get("fork_branch")
    prefixes = (f"maintainer/intake-{original_pr}-", f"maintainer/revision-{original_pr}-")
    if (not isinstance(branch, str) or not branch.startswith(prefixes)
            or not re.fullmatch(r"[A-Za-z0-9_./-]+", branch)
            or any(part in ("", ".", "..") for part in branch.split("/"))):
        raise ValueError("Candidate PR is not bound to this contribution")
    return metadata


def require_original_pins(original_catalog, candidate_catalog, skill_ids):
    """Revision may change metadata, never the original contribution pins."""
    original = indexed(original_catalog["skills"], "id")
    candidate = indexed(candidate_catalog["skills"], "id")
    for skill_id in skill_ids:
        if skill_id not in original or skill_id not in candidate:
            raise ValueError("Candidate is missing the original contribution")
        before, after = original[skill_id]["source"], candidate[skill_id]["source"]
        if (before.get("verified_commit_sha") != after.get("verified_commit_sha")
                or before.get("verified_blob_sha") != after.get("verified_blob_sha")
                or before.get("repository") != after.get("repository")
                or before.get("skill_path") != after.get("skill_path")):
            raise ValueError("Candidate pins differ from the original contribution")
    return True


def candidate_diff_base(parents):
    """Return the Git parent used to bound a candidate delta.

    `parents` is the split output of `git rev-list --parents -n 1`.
    Merge candidates use the first parent, which is the publication base.
    Follow-up single-parent commits use that sole parent.
    """
    if not isinstance(parents, list) or len(parents) < 2:
        raise ValueError("Candidate commit has no parent")
    if len(parents) > 3:
        raise ValueError("Ambiguous candidate ancestry")
    return checked_sha(parents[1])


REVIEW_KEYS = {"skill_id", "inventory", "static", "licenses", "requirements"}


def contribution_ids(base_catalog, candidate_catalog, original_ids=None):
    base_skills = indexed(base_catalog["skills"], "id")
    candidate_skills = indexed(candidate_catalog["skills"], "id")
    if original_ids is None:
        added = sorted(set(candidate_skills) - set(base_skills))
        if any(candidate_skills[skill_id] != skill for skill_id, skill in base_skills.items()
               if skill_id in candidate_skills):
            raise ValueError("Unrelated catalog records changed")
        if set(base_skills) - set(candidate_skills):
            raise ValueError("Existing catalog records removed")
    else:
        added = sorted(original_ids)
        if any(skill_id not in candidate_skills for skill_id in added):
            raise ValueError("Candidate is missing the original contribution")
        if any(skill_id in base_skills for skill_id in added):
            raise ValueError("Concurrent catalog identity conflict")
    if not added:
        raise ValueError("Candidate does not add a contribution")
    return added


def rebase_contribution(base_catalog, candidate_catalog, skill_ids):
    """Keep current main records and the candidate's contribution metadata."""
    revised = deepcopy(base_catalog)
    candidate_skills = indexed(candidate_catalog["skills"], "id")
    candidate_sources = indexed(candidate_catalog["sources"], "repository")
    live_skills = indexed(revised["skills"], "id")
    live_sources = indexed(revised["sources"], "repository")
    for skill_id in skill_ids:
        if skill_id in live_skills:
            raise ValueError("Concurrent catalog identity conflict")
        skill = deepcopy(candidate_skills[skill_id])
        revised["skills"].append(skill)
        repository = skill["source"]["repository"]
        if repository not in live_sources:
            if repository not in candidate_sources:
                raise ValueError("Missing source record")
            revised["sources"].append(deepcopy(candidate_sources[repository]))
            live_sources[repository] = candidate_sources[repository]
        elif repository in candidate_sources and live_sources[repository] != candidate_sources[repository]:
            # Source metadata may itself be part of an authorized patch.
            pass
    return revised


def revised_catalog(base_catalog, candidate_catalog, request, original_skill_ids=None):
    """Return the patched contribution catalog without generating files."""
    request = canonical_request(request)
    skill_ids = contribution_ids(base_catalog, candidate_catalog, original_skill_ids)
    catalog = rebase_contribution(base_catalog, candidate_catalog, skill_ids)
    return apply_patch(catalog, request["patch"], set(skill_ids)), skill_ids


def apply_patch(catalog, patch, allowed_ids):
    patch = canonical_patch(patch)
    skill_id = patch["skill_id"]
    if skill_id not in allowed_ids:
        raise ValueError("Patch skill is not part of the bound contribution")
    revised = deepcopy(catalog)
    skills = indexed(revised["skills"], "id")
    skill = skills[skill_id]
    for field, change in patch["skill"].items():
        current = skill.get(field)
        if current != change["from"]:
            raise ValueError("Conflicting metadata edit")
        if change["to"] is None:
            skill.pop(field, None)
        else:
            skill[field] = change["to"]
    if patch.get("source"):
        repository = skill["source"]["repository"]
        sources = indexed(revised["sources"], "repository")
        if repository not in sources:
            raise ValueError("Missing source record")
        source = sources[repository]
        for field, change in patch["source"].items():
            if source.get(field) != change["from"]:
                raise ValueError("Conflicting metadata edit")
            source[field] = change["to"]
    return revised


def require_reviews(reviews, skill_ids):
    if not isinstance(reviews, list) or [item.get("skill_id") for item in reviews] != list(skill_ids):
        raise ValueError("Revision inspection required")
    if any(not isinstance(item, dict) or not REVIEW_KEYS <= item.keys() for item in reviews):
        raise ValueError("Incomplete revision inspection")
    if any(f.get("status") != "static_review"
           for item in reviews for f in item["static"]["files"]):
        raise ValueError("Revision inspection is incomplete")
    return reviews


def revision_report(request, files, previous_files, skill_ids, observed_on, reviews):
    request = canonical_request(request)
    reviews = require_reviews(reviews, skill_ids)
    report = {
        "schema_version": SCHEMA,
        "kind": "maintainer_revision",
        "status": "human_review_required",
        "base_sha": request["base_sha"],
        "head_sha": request["original_head_sha"],
        "original_pr": request["original_pr"],
        "contributor": request["contributor"],
        "skill_ids": list(skill_ids),
        "observed_on": observed_on,
        "patch_sha256": patch_digest(request["patch"]),
        "previous_candidate_sha256": digest(previous_files),
        "candidate_sha256": digest(files),
        "publication_authorized": False,
        "merge_authorized": False,
        "runtime_verified": False,
        "absence_of_signals_proves_safety": False,
        "reviews": reviews,
        "warnings": [],
    }
    if "candidate_sha" in request:
        report["previous_candidate_sha"] = request["candidate_sha"]
    if "candidate_pr" in request:
        report["candidate_pr"] = request["candidate_pr"]
    if "previous_decision_digest" in request:
        report["previous_decision_digest"] = request["previous_decision_digest"]
        report["previous_approval_reusable"] = False
    return report


def bind_live(request, live):
    request = canonical_request(request)
    required = ("base_sha", "original_head_sha", "contributor", "original_open")
    if any(key not in live for key in required):
        raise ValueError("Incomplete live revision context")
    if live.get("original_open") is not True:
        raise ValueError("Original contribution is not open")
    if checked_sha(live["base_sha"]) != request["base_sha"]:
        raise ValueError("Stale base SHA")
    if checked_sha(live["original_head_sha"]) != request["original_head_sha"]:
        raise ValueError("Original contribution HEAD changed")
    if require_login(live["contributor"]) != request["contributor"]:
        raise ValueError("Contributor identity mismatch")
    if "candidate_sha" in request:
        if checked_sha(live.get("candidate_sha", "")) != request["candidate_sha"]:
            raise ValueError("Candidate revision changed")
    if request.get("candidate_pr") is not None:
        if live.get("candidate_pr") != request["candidate_pr"]:
            raise ValueError("Candidate PR mismatch")
        if live.get("candidate_open") is not True:
            raise ValueError("Candidate PR is not open")
    return request


def pinned_revision_record(records, skill):
    """Select the latest historical observation that matches the catalog pin."""
    if not isinstance(records, list):
        raise ValueError("Revision inspection is missing pinned evidence")
    source = skill["source"]
    matches = []
    for record in records:
        if not isinstance(record, dict) or record.get("skill_id") != skill["id"]:
            continue
        if (record.get("commit") != source["verified_commit_sha"]
                or record.get("manifest_blob") != source["verified_blob_sha"]):
            continue
        record_source = record.get("source")
        if record_source and (record_source.get("repository") != source["repository"]
                              or record_source.get("skill_path") != source["skill_path"]):
            continue
        matches.append(record)
    if not matches:
        raise ValueError("Revision inspection is missing pinned evidence")
    record = matches[-1]
    checked_sha(record.get("directory_tree", ""))
    return record


def inspect_revised_skills(catalog, skill_ids, revision_records, request):
    """Re-inspect pinned contribution blobs. Findings are review signals only."""
    skills = indexed(catalog["skills"], "id")
    reviews = []
    total_bytes = total_entries = 0
    for skill_id in skill_ids:
        if skill_id not in skills:
            raise ValueError("Revision inspection is missing pinned evidence")
        skill = skills[skill_id]
        record = pinned_revision_record(revision_records, skill)
        source = skill["source"]
        files = inventory(source["repository"], record["directory_tree"], request)
        total_entries += len(files)
        total_bytes += sum(item["size"] for item in files)
        if total_entries > MAX_INTAKE_ENTRIES or total_bytes > MAX_INTAKE_REVIEW_BYTES:
            raise ValueError("Aggregate intake inventory budget exceeded")
        manifest = next(item for item in files if item["path"] == "SKILL.md")
        if manifest["blob"] != record["manifest_blob"] or manifest["blob"] != source["verified_blob_sha"]:
            raise ValueError("Manifest inventory mismatch")
        static = review_inventory(source["repository"], files, request)
        licenses = license_candidates(source, request)
        raw = verified_blob(source["repository"], manifest["blob"], request)
        requirements = requirement_signals(
            raw.decode("utf-8"), source_path=manifest_path(source["skill_path"]),
            source_blob=manifest["blob"])
        if licenses.get("status") == "license_unknown" or any(
                item["status"] != "static_review" for item in static["files"]):
            raise ValueError("Revision inspection is incomplete")
        reviews.append({"skill_id": skill_id, "inventory": files, "static": static,
                        "licenses": licenses, "requirements": requirements})
    return reviews


def preserve_history(previous, revised):
    known = {digest(record) for record in revised["records"]}
    missing = [record for record in previous["records"] if digest(record) not in known]
    if missing:
        raise ValueError("Evidence history was not preserved")
    return True


def prepare_revision(request, *, live, base_catalog, candidate_catalog, previous_files,
                     metrics, main_revisions, candidate_revisions, evaluations,
                     requirements, changed_paths=None, previous_report=None,
                     previous_approval=None, metadata=None, route="maintainer",
                     generate=generate_candidate, observed_on="1970-01-01",
                     original_skill_ids=None, reviews=None):
    """Return regenerated files and a new decision; never reuse prior approval."""
    request = bind_live(request, live)
    if request.get("observed_on"):
        observed_on = request["observed_on"]
    if changed_paths is not None:
        if not generated_only_delta(changed_paths):
            raise ValueError("Unrelated candidate path modification")
    if "candidate_sha256" in request and digest(previous_files) != request["candidate_sha256"]:
        raise ValueError("Candidate content hash mismatch")
    if previous_report is not None and previous_approval is not None:
        if not verify_approval(previous_approval, previous_report, previous_files):
            raise ValueError("Previous approval does not match candidate")
        if request.get("previous_decision_digest"):
            if metadata is None:
                raise ValueError("Previous decision context required")
            expected = bound_approval(previous_report, previous_files, request["repository"],
                                      request["original_pr"], metadata, route)
            if request["previous_decision_digest"] != expected:
                raise ValueError("Stale or replayed previous decision")
        if request.get("previous_report_sha256") not in (None, digest(previous_report)):
            raise ValueError("Previous report hash mismatch")
    elif request.get("previous_decision_digest") or request.get("previous_report_sha256"):
        raise ValueError("Previous decision context required")
    skill_ids = contribution_ids(base_catalog, candidate_catalog, original_skill_ids)
    revised_catalog = rebase_contribution(base_catalog, candidate_catalog, skill_ids)
    revised_catalog = apply_patch(revised_catalog, request["patch"], set(skill_ids))
    require_skill_metadata(revised_catalog, set(skill_ids))
    validate(revised_catalog, metrics)
    files = generate(revised_catalog, metrics, main_revisions, candidate_revisions,
                     evaluations, requirements)
    revised_revisions = json.loads(files["evidence/revisions.json"])
    preserve_history(main_revisions, revised_revisions)
    preserve_history(candidate_revisions, revised_revisions)
    if digest(files) == digest(previous_files):
        raise ValueError("Revision did not change candidate content")
    report = revision_report(request, files, previous_files, skill_ids, observed_on,
                             require_reviews(reviews, skill_ids))
    approval = approval_payload(report, files)
    decision = None
    if metadata is not None:
        decision = bound_approval(report, files, request["repository"],
                                  request["original_pr"], metadata, route)
        if previous_approval is not None and decision == request.get("previous_decision_digest"):
            raise ValueError("Previous approval was reused")
    if previous_approval is not None and verify_approval(previous_approval, report, files):
        raise ValueError("Previous approval still matches revised content")
    return {
        "request": request,
        "report": report,
        "files": files,
        "approval_payload": approval,
        "decision_digest": decision,
        "route": route,
        "publication_authorized": False,
        "merge_authorized": False,
        "previous_approval_reusable": False,
    }


def replay_revision(previous_result, request, **kwargs):
    """Identical retries must reproduce the same files and digest."""
    again = prepare_revision(request, **kwargs)
    if (again["files"] != previous_result["files"]
            or again["approval_payload"] != previous_result["approval_payload"]
            or again["decision_digest"] != previous_result["decision_digest"]):
        raise ValueError("Revision retry was not deterministic")
    return again


def reject_reused_approval(previous_digest, revised):
    if not previous_digest:
        raise ValueError("Missing previous digest")
    if revised.get("decision_digest") == previous_digest:
        raise ValueError("Previous approval reused")
    if revised.get("merge_authorized") is not False:
        raise ValueError("Revision must not authorize merge")
    return True
