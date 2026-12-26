"""Policy-based routine acceptance. Classification alone never authorizes writes.

Publication and merge are separate gates. Each gate re-reads the versioned
policy, live identities and independently recomputed classification.
"""
import hashlib
import json
import os
import re
from pathlib import Path

from .intake_acceptance import classify_report
from .intake_approval import approval_payload
from .intake_bound_approval import bind_payload
from .revision_source import checked_sha

REPO = "mertgedik35/awesome-agent-skills"
POLICY_PATH = Path("governance/acceptance-policy.json")
SCHEMA_VERSION = "1.0.0"
POLICY_ID = "routine-acceptance-v1"
GATES = ("publication", "merge")
REQUIRED_JOBS = ("validate (3.10)", "validate (3.12)", "validate-windows")
OWNER_EVENTS = ("workflow_dispatch",)
POLICY_EVENTS = ("workflow_run", "schedule", "workflow_dispatch")
MAX_PRS = 4
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def require_digest(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError("Invalid explicit approval digest")
    return value


def policy_bytes(path=POLICY_PATH):
    raw = Path(path).read_bytes()
    if not raw or len(raw) > 16 * 1024:
        raise ValueError("Policy record exceeds budget")
    return raw


def policy_digest(path=POLICY_PATH):
    return hashlib.sha256(policy_bytes(path)).hexdigest()


def load_policy(path=POLICY_PATH):
    payload = json.loads(policy_bytes(path).decode("utf-8"))
    expected = {
        "schema_version", "policy_id", "enabled", "revoked", "emergency_disable",
        "automatic_intake", "automatic_publication", "automatic_merge",
        "eligible_class", "max_prs_per_run", "max_publications_per_run",
        "max_merges_per_run", "required_ci_jobs", "revoked_prs", "revoked_digests",
    }
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("Unexpected policy fields")
    if payload["schema_version"] != SCHEMA_VERSION or payload["policy_id"] != POLICY_ID:
        raise ValueError("Unsupported policy identity")
    if payload["eligible_class"] != "routine":
        raise ValueError("Only routine contributions are policy-eligible")
    for key in ("enabled", "revoked", "emergency_disable", "automatic_intake",
                "automatic_publication", "automatic_merge"):
        if type(payload[key]) is not bool:
            raise ValueError("Invalid policy flag")
    for key, ceiling in (("max_prs_per_run", MAX_PRS),
                         ("max_publications_per_run", MAX_PRS),
                         ("max_merges_per_run", 1)):
        value = payload[key]
        if type(value) is not int or not 1 <= value <= ceiling:
            raise ValueError("Invalid policy bound")
    if payload["required_ci_jobs"] != list(REQUIRED_JOBS):
        raise ValueError("Required CI jobs changed")
    prs = payload["revoked_prs"]
    if (not isinstance(prs, list) or len(prs) > 100
            or any(type(n) is not int or n < 1 for n in prs)
            or len(prs) != len(set(prs))):
        raise ValueError("Invalid revoked PR list")
    digests = payload["revoked_digests"]
    if (not isinstance(digests, list) or len(digests) > 100
            or any(not isinstance(d, str) or not SHA256.fullmatch(d) for d in digests)
            or len(digests) != len(set(digests))):
        raise ValueError("Invalid revoked digest list")
    return payload


def automation_disabled(env=None):
    env = os.environ if env is None else env
    return str(env.get("ACCEPTANCE_AUTOMATION", "")).strip().casefold() == "disabled"


def policy_active(policy, env=None, *, gate=None):
    if automation_disabled(env) or policy["emergency_disable"] or policy["revoked"] or not policy["enabled"]:
        return False
    if gate == "intake":
        return policy["automatic_intake"] is True
    if gate == "publication":
        return policy["automatic_publication"] is True
    if gate == "merge":
        return policy["automatic_merge"] is True
    if gate is None:
        return True
    raise ValueError("Unknown policy gate")


def contributor_head(ref):
    return (isinstance(ref, str) and ref and not ref.startswith("maintainer/")
            and ".." not in ref and not any(ord(c) < 32 for c in ref))


def eligible_original(pr, repository=REPO):
    if not isinstance(pr, dict):
        return False
    head = pr.get("head") or {}
    base = pr.get("base") or {}
    repo = ((head.get("repo") or {}).get("full_name") or "")
    return (type(pr.get("number")) is int and pr["number"] > 0
            and pr.get("state") == "open" and pr.get("draft") is False
            and base.get("ref") == "main"
            and ((base.get("repo") or {}).get("full_name") or "").casefold() == repository.casefold()
            and contributor_head(head.get("ref"))
            and isinstance(repo, str) and bool(repo))


def receipt(*, gate, authorized, reasons, policy, policy_sha256, pr, base, head,
            digest=None, candidate=None, candidate_pr=None, acceptance_class="blocked"):
    if gate not in GATES:
        raise ValueError("Unknown authorization gate")
    return {
        "schema_version": SCHEMA_VERSION,
        "policy_id": policy["policy_id"],
        "policy_sha256": policy_sha256,
        "gate": gate,
        "authorized": authorized is True,
        "reasons": list(reasons),
        "pr": pr,
        "base_sha": base,
        "head_sha": head,
        "decision_digest": digest,
        "candidate": candidate,
        "candidate_pr": candidate_pr,
        "acceptance_class": acceptance_class,
        "publication_authorized": gate == "publication" and authorized is True,
        "merge_authorized": gate == "merge" and authorized is True,
    }


def _deny(gate, reasons, policy, policy_sha256, pr, base, head, **extra):
    return receipt(gate=gate, authorized=False, reasons=reasons, policy=policy,
                   policy_sha256=policy_sha256, pr=pr, base=base, head=head, **extra)


def recompute_class(report):
    """Ignore any caller-supplied class; only the trusted report is classified."""
    return classify_report(report if isinstance(report, dict) else None)


def authorize_publication(*, policy, policy_sha256, report, files, repository, number,
                          metadata, approved_digest, env=None):
    classification = recompute_class(report)
    klass = classification["acceptance_class"]
    base = checked_sha(metadata["base_sha"])
    head = checked_sha(metadata["head_sha"])
    extra = dict(digest=approved_digest if isinstance(approved_digest, str) else None,
                 acceptance_class=klass)
    reasons = []
    if not policy_active(policy, env, gate="publication"):
        reasons.append("policy_inactive")
    if type(number) is not int or number < 1:
        reasons.append("invalid_pr")
    if number in policy["revoked_prs"]:
        reasons.append("pr_revoked")
    if isinstance(approved_digest, str) and approved_digest in policy["revoked_digests"]:
        reasons.append("digest_revoked")
    if klass != "routine":
        reasons.append("not_routine")
    if classification["publication_authorized"] or classification["merge_authorized"]:
        reasons.append("classification_forged_authorization")
    if not isinstance(report, dict) or report.get("status") != "human_review_required":
        reasons.append("inspection_incomplete")
    elif report.get("base_sha") != base or report.get("head_sha") != head:
        reasons.append("stale_identities")
    try:
        payload = approval_payload(report, files)
        bound = bind_payload(payload, repository, number, metadata, "maintainer")
        require_digest(approved_digest)
        if bound != approved_digest:
            reasons.append("stale_digest")
    except (KeyError, TypeError, ValueError):
        reasons.append("digest_unverified")
        bound = None
    if reasons:
        return _deny("publication", reasons, policy, policy_sha256, number, base, head, **extra)
    return receipt(gate="publication", authorized=True, reasons=["routine_publication_gate"],
                   policy=policy, policy_sha256=policy_sha256, pr=number, base=base, head=head,
                   digest=bound, acceptance_class="routine")


def authorize_merge(*, policy, policy_sha256, publication, report, metadata, number,
                    candidate, candidate_pr, ci_jobs, native_jobs, env=None):
    classification = recompute_class(report)
    klass = classification["acceptance_class"]
    base = checked_sha(metadata["base_sha"])
    head = checked_sha(metadata["head_sha"])
    extra = dict(digest=(publication or {}).get("decision_digest"),
                 candidate=candidate, candidate_pr=candidate_pr, acceptance_class=klass)
    reasons = []
    if not policy_active(policy, env, gate="merge"):
        reasons.append("policy_inactive")
    if not isinstance(publication, dict) or publication.get("gate") != "publication":
        reasons.append("missing_publication_receipt")
    elif (publication.get("authorized") is not True
          or publication.get("publication_authorized") is not True
          or publication.get("merge_authorized") is not False
          or publication.get("pr") != number
          or publication.get("base_sha") != base
          or publication.get("head_sha") != head
          or publication.get("policy_sha256") != policy_sha256
          or publication.get("policy_id") != policy["policy_id"]):
        reasons.append("publication_receipt_mismatch")
    if number in policy["revoked_prs"]:
        reasons.append("pr_revoked")
    digest = extra["digest"]
    if isinstance(digest, str) and digest in policy["revoked_digests"]:
        reasons.append("digest_revoked")
    if klass != "routine":
        reasons.append("not_routine")
    if classification["merge_authorized"] or classification["publication_authorized"]:
        reasons.append("classification_forged_authorization")
    if not isinstance(report, dict) or report.get("status") != "human_review_required":
        reasons.append("inspection_incomplete")
    elif report.get("base_sha") != base or report.get("head_sha") != head:
        reasons.append("stale_identities")
    try:
        checked_sha(candidate)
    except (TypeError, ValueError):
        reasons.append("invalid_candidate")
    if type(candidate_pr) is not int or candidate_pr < 1 or candidate_pr == number:
        reasons.append("invalid_candidate_pr")
    required = set(policy["required_ci_jobs"])
    if not _jobs_passed(ci_jobs, required):
        reasons.append("candidate_ci_unverified")
    if not _jobs_passed(native_jobs, required):
        reasons.append("native_ci_unverified")
    if reasons:
        return _deny("merge", reasons, policy, policy_sha256, number, base, head, **extra)
    return receipt(gate="merge", authorized=True, reasons=["routine_merge_gate"],
                   policy=policy, policy_sha256=policy_sha256, pr=number, base=base, head=head,
                   digest=digest, candidate=candidate, candidate_pr=candidate_pr,
                   acceptance_class="routine")


def _jobs_passed(jobs, required):
    if not isinstance(jobs, list) or {row.get("name") for row in jobs if isinstance(row, dict)} != required:
        return False
    return all(isinstance(row, dict) and row.get("conclusion") == "success" for row in jobs)


def plan_originals(rows, policy, *, merged_originals=()):
    if not policy_active(policy, gate="intake") and not policy_active(policy, gate="publication"):
        return []
    chosen = []
    blocked = set(merged_originals) | set(policy["revoked_prs"])
    for pr in rows:
        if not eligible_original(pr) or pr["number"] in blocked:
            continue
        # The bounded automatic queue is for fork contributions, not internal
        # maintainer implementation PRs. Same-repository catalog proposals can
        # still use the explicit owner intake/publication path.
        head_repo = pr["head"]["repo"]["full_name"]
        if head_repo.casefold() == REPO.casefold():
            continue
        chosen.append({"pr": pr["number"], "head": checked_sha(pr["head"]["sha"])})
        if len(chosen) >= policy["max_prs_per_run"]:
            break
    return chosen


def owner_dispatch(env):
    return (env.get("GITHUB_ACTOR", "").casefold() == "mertgedik35"
            and env.get("GITHUB_TRIGGERING_ACTOR", "").casefold() == "mertgedik35")


def policy_publication_context(env):
    event = env.get("GITHUB_EVENT_NAME")
    if (env.get("GITHUB_REF") != "refs/heads/main"
            or env.get("GITHUB_REPOSITORY", "").casefold() != REPO
            or env.get("INTAKE_POLICY_GATE") != "publication"
            or event not in POLICY_EVENTS):
        return False
    if event in OWNER_EVENTS:
        return owner_dispatch(env)
    return True


def policy_merge_context(env):
    event = env.get("GITHUB_EVENT_NAME")
    if (env.get("GITHUB_REF") != "refs/heads/main"
            or env.get("GITHUB_REPOSITORY", "").casefold() != REPO
            or env.get("INTAKE_POLICY_GATE") != "merge"
            or event not in POLICY_EVENTS):
        return False
    if event in OWNER_EVENTS:
        return owner_dispatch(env)
    return True


def owner_context(env):
    return (env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_REPOSITORY", "").casefold() == REPO
            and owner_dispatch(env))


def publication_context(env):
    if owner_context(env):
        return "owner"
    if policy_publication_context(env):
        return "policy"
    return None
