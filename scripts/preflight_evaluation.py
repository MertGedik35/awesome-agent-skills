"""Review an untrusted evaluation JSON file against a trusted catalog checkout.

No submitted code, URL, or artifact is executed or fetched. A clean receipt
is a request for human review, not a verified evaluation or merge approval.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .review_public_evidence import (
        ROOT, ScanBudget, ReviewRejected, resolve_under_root,
        open_regular_file, review_text, load_json_document,
    )
    from .validate_evidence import read_json, validate_documents
else:
    from review_public_evidence import (
        ROOT, ScanBudget, ReviewRejected, resolve_under_root,
        open_regular_file, review_text, load_json_document,
    )
    from validate_evidence import read_json, validate_documents


def receipt(status, reason=None, digest=None, count=0, findings=None):
    return {
        "schema_version": "1.0.0",
        "status": status,
        "reason": reason,
        "submission_sha256": digest,
        "record_count": count,
        "findings": findings or [],
        "claims_independently_verified": False,
        "publication_authorized": False,
        "merge_authorized": False,
    }


def public_url(value):
    try:
        parts = urlsplit(value)
        return (parts.scheme == "https" and bool(parts.hostname)
                and parts.username is None and parts.password is None
                and not parts.query and not any(c.isspace() for c in value))
    except ValueError:
        return False


def preflight(path, root=ROOT):
    from jsonschema import Draft202012Validator, FormatChecker
    from jsonschema.exceptions import ValidationError

    digest = None
    try:
        safe_path = resolve_under_root(path, root)
        budget = ScanBudget()
        budget.reserve_file()
        text = open_regular_file(safe_path, budget)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        findings = review_text(text, require_json=True)
        if findings:
            return receipt("blocked", "redaction-review", digest, findings=findings)
        submitted = load_json_document(text)
        # Catalog, revision registry, schema and existing evaluations come only
        # from the trusted script checkout, never from the submission.
        catalog = read_json(ROOT / "skills.json")
        revisions = read_json(ROOT / "evidence/revisions.json")
        existing = read_json(ROOT / "evidence/evaluations.json")
        schema = read_json(ROOT / "schemas/evaluation.schema.json")
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(submitted)
        records = submitted["records"]
        if not records:
            return receipt("blocked", "empty-submission", digest)
        if any(not r.get("run_id") for r in records):
            return receipt("blocked", "missing-run-id", digest)
        if any(not public_url(url) for r in records for url in (
            [r["evidence_url"]] +
            [r[k]["url"] for k in ("task_fixture", "rubric") if k in r]
        )):
            return receipt("blocked", "unsafe-evidence-url", digest)
        # Duplicate run IDs and corrections are checked against historical
        # records as well as against other proposed records.
        combined = dict(existing, records=existing["records"] + records)
        validate_documents(catalog, revisions, combined)
        return receipt("human-review-required", digest=digest, count=len(records))
    except ReviewRejected as exc:
        return receipt("blocked", exc.reason, digest)
    except (ValidationError, ValueError, KeyError, TypeError, OSError, RecursionError):
        # Schema errors may include the untrusted value, so never echo them.
        return receipt("blocked", "invalid-schema-or-revision-link", digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT,
                        help="Directory holding copied, untrusted input only")
    args = parser.parse_args()
    result = preflight(args.submission, args.root)
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    return 0 if result["status"] == "human-review-required" else 1


if __name__ == "__main__":
    raise SystemExit(main())
