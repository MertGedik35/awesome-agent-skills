"""Public-safe aggregate summary; full review remains local to maintainer."""
import json
import sys
from pathlib import Path
from .intake_acceptance import classify_report
from .revision_source import checked_sha


def public_summary(bundle):
    report = bundle["report"]
    status = report.get("status")
    if status not in ("blocked", "human_review_required"):
        status = "blocked"
    reviews = report.get("reviews", [])
    classified = dict(report)
    classified["status"] = status
    classification = classify_report(classified)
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
