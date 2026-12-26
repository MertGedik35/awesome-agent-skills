"""Public-safe aggregate summary; full review remains local to maintainer."""
import json
import sys
from pathlib import Path
from .intake_acceptance import classify_report
from .revision_source import checked_sha

SAFE_FILE_BLOCKS = {
    "unreviewed_binary": "unreviewed_binary",
    "unreviewed_budget": "unreviewed_budget",
    "privacy_review_required": "privacy_review_required",
}


def block_reasons(report, reviews):
    """Return public-safe blocked-inspection reasons; never copy paths or payloads."""
    found = set()
    if isinstance(report, dict) and report.get("error_type"):
        found.add("metadata_privacy_review" if report.get("error_type") == "MetadataPrivacyReview"
                  else "inspection_error")
    if not isinstance(reviews, list):
        found.add("inspection_blocked")
        return sorted(found)
    for review in reviews:
        if not isinstance(review, dict):
            found.add("inspection_error")
            continue
        if "error_type" in review:
            found.add("review_error")
            continue
        licenses = review.get("licenses")
        if (not isinstance(licenses, dict) or licenses.get("status") == "license_unknown"
                or not licenses.get("candidates")):
            found.add("license_unknown")
        static = review.get("static")
        files = static.get("files") if isinstance(static, dict) else None
        if not isinstance(files, list):
            found.add("incomplete_static_review")
            continue
        for item in files:
            status = item.get("status") if isinstance(item, dict) else None
            if status != "static_review":
                found.add(SAFE_FILE_BLOCKS.get(status, "incomplete_static_review"))
    if not found:
        found.add("inspection_blocked")
    return sorted(found)


def public_summary(bundle):
    report = bundle["report"]
    status = report.get("status")
    if status not in ("blocked", "human_review_required"):
        status = "blocked"
    reviews = report.get("reviews", [])
    classified = dict(report)
    classified["status"] = status
    classification = classify_report(classified)
    if classification["acceptance_class"] == "blocked":
        status = "blocked"
    result = {
        "status": status,
        "base_sha": checked_sha(report["base_sha"]),
        "head_sha": checked_sha(report["head_sha"]),
        "skills_reviewed": sum(isinstance(r, dict) and "error_type" not in r for r in reviews),
        "review_errors": sum(isinstance(r, dict) and "error_type" in r for r in reviews),
        "warnings": len(report.get("warnings", [])),
        "runtime_verified": False,
        "publication_authorized": False,
        "acceptance_class": classification["acceptance_class"],
        "acceptance_reasons": classification["acceptance_reasons"],
        "signal_rules": classification["signal_rules"],
    }
    # Never disclose token values, raw response headers or upstream payloads.
    if status == "blocked":
        result["block_reasons"] = block_reasons(report, reviews)
        if "privacy_review_required" in classification["acceptance_reasons"]:
            result["block_reasons"] = sorted(set(result["block_reasons"]) | {"privacy_review_required"})
        reasons = {"shared_quota_reserve", "quota_unknown", "rate_limited",
                   "access_or_rate_limit", "server_retry_after", "request_budget", "time_budget"}
        reason = report.get("pause_reason")
        if isinstance(reason, str) and reason in reasons:
            result["pause_reason"] = reason
            details = report.get("pause_details", {})
            for key in ("rate_limit_reset_epoch", "retry_after_seconds"):
                value = details.get(key) if isinstance(details, dict) else None
                if type(value) is int and 0 <= value <= 999999999999:
                    result[key] = value
    return result


if __name__ == "__main__":
    print(json.dumps(public_summary(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))),
                     sort_keys=True))
