"""Apply an explicitly bound maintainer metadata revision to an intake candidate.

This module never publishes, merges, closes pull requests or executes upstream
skill instructions. Callers supply already loaded catalogs, registries and
exact live identities.
"""
from copy import deepcopy
import json
import re

from .catalog import validate
from .contributor_intake import indexed
from .intake_approval import approval_payload, digest, verify_approval
from .intake_bound_approval import bound_approval
from .intake_changed_paths import generated_only_delta
from .intake_generate import generate_candidate
from .revision_source import checked_sha, source_location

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
    "previous_decision_digest", "previous_report_sha256",
}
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
    return result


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


def revision_report(request, files, previous_files, skill_ids, observed_on):
    request = canonical_request(request)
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
        "reviews": [{"skill_id": skill_id} for skill_id in skill_ids],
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
        if live.get("candidate_open") is False:
            raise ValueError("Candidate PR is not open")
    return request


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
                     original_skill_ids=None):
    """Return regenerated files and a new decision; never reuse prior approval."""
    request = bind_live(request, live)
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
    validate(revised_catalog, metrics)
    files = generate(revised_catalog, metrics, main_revisions, candidate_revisions,
                     evaluations, requirements)
    revised_revisions = json.loads(files["evidence/revisions.json"])
    preserve_history(main_revisions, revised_revisions)
    preserve_history(candidate_revisions, revised_revisions)
    if digest(files) == digest(previous_files):
        raise ValueError("Revision did not change candidate content")
    report = revision_report(request, files, previous_files, skill_ids, observed_on)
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
