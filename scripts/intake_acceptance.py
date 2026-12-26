"""Risk-based intake classification. Never authorizes publication or merge."""
import argparse
import json
from pathlib import Path

from .intake_static_signals import RULES
from .review_public_evidence import PATTERNS as PRIVACY_RULES

EXCEPTIONAL_RULES = frozenset({
    "remote-installer", "credential-transfer", "paid-operation",
    "persistent-configuration", "third-party-processing",
    "authority-override", "privileged-shell", "mutable-dependency", "unapproved-transmission",
    "executable-file",
})
ELEVATED_RULES = frozenset({
    "mutable-instruction-url", "external-side-effect",
})
KNOWN_RULES = frozenset(RULES) | frozenset(PRIVACY_RULES) | {"executable-file"}


def _reviews(report):
    reviews = report.get("reviews") if isinstance(report, dict) else None
    return reviews if isinstance(reviews, list) else []


def signal_rules(report):
    """Return unique public-safe static rule IDs; never copy untrusted text."""
    found = set()
    for review in _reviews(report):
        if not isinstance(review, dict) or "error_type" in review:
            continue
        static = review.get("static")
        files = static.get("files") if isinstance(static, dict) else None
        if not isinstance(files, list):
            continue
        for item in files:
            if not isinstance(item, dict):
                continue
            for signal in item.get("signals") or []:
                rule = signal.get("rule") if isinstance(signal, dict) else None
                if isinstance(rule, str) and rule in KNOWN_RULES:
                    found.add(rule)
    return sorted(found)


def privacy_blocked(report):
    for review in _reviews(report):
        static = review.get("static") if isinstance(review, dict) else None
        files = static.get("files") if isinstance(static, dict) else None
        if isinstance(files, list) and any(
                isinstance(item, dict) and item.get("status") == "privacy_review_required"
                for item in files):
            return True
    return False


def classify_report(report):
    """Classify a trusted inspection report without authorizing any write."""
    result = {
        "acceptance_class": "blocked",
        "acceptance_reasons": [],
        "signal_rules": signal_rules(report) if isinstance(report, dict) else [],
        "publication_authorized": False,
        "merge_authorized": False,
        "next_action": "maintainer_investigation",
    }
    if not isinstance(report, dict):
        result["acceptance_reasons"] = ["invalid_report"]
        return result
    status = report.get("status")
    reviews = _reviews(report)
    if set(result["signal_rules"]) & PRIVACY_RULES.keys() or privacy_blocked(report):
        result["acceptance_reasons"] = ["privacy_review_required"]
        return result
    if status == "blocked" or any(
            isinstance(review, dict) and "error_type" in review for review in reviews):
        result["acceptance_reasons"] = ["inspection_blocked"]
        return result
    if status != "human_review_required" or not reviews:
        result["acceptance_class"] = "exceptional"
        result["acceptance_reasons"] = ["incomplete_review"]
        result["next_action"] = "owner_review"
        return result

    reasons = []
    incomplete = False
    unknown_license = False
    for review in reviews:
        if not isinstance(review, dict):
            incomplete = True
            continue
        licenses = review.get("licenses")
        static = review.get("static")
        if not isinstance(licenses, dict) or not isinstance(static, dict):
            incomplete = True
            continue
        if licenses.get("status") == "license_unknown" or not licenses.get("candidates"):
            unknown_license = True
        files = static.get("files")
        if not isinstance(files, list) or any(
                not isinstance(item, dict) or item.get("status") != "static_review"
                for item in files):
            incomplete = True
    if incomplete:
        reasons.append("incomplete_review")
    if unknown_license:
        reasons.append("license_unknown")
    rules = set(result["signal_rules"])
    exceptional = sorted(rules & EXCEPTIONAL_RULES)
    elevated = sorted(rules & ELEVATED_RULES)
    reasons.extend(exceptional)
    if incomplete or unknown_license or exceptional:
        result["acceptance_class"] = "exceptional"
        result["acceptance_reasons"] = reasons
        result["next_action"] = "owner_review"
        return result
    if elevated:
        result["acceptance_class"] = "elevated"
        result["acceptance_reasons"] = elevated
        result["next_action"] = "owner_review"
        return result
    result["acceptance_class"] = "routine"
    result["acceptance_reasons"] = ["catalog_addition_ready_for_owner_digest"]
    result["next_action"] = "owner_review"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    payload = json.loads(args.report.read_text(encoding="utf-8"))
    report = payload["report"] if isinstance(payload, dict) and "report" in payload else payload
    print(json.dumps(classify_report(report), sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
