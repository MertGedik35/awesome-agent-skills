"""Bounded, redacted review of new or revised catalog metadata."""
import json

if __package__:
    from .review_public_evidence import MAX_BYTES, ReviewRejected, review_text
else:
    from review_public_evidence import MAX_BYTES, ReviewRejected, review_text


class MetadataPrivacyReview(ValueError):
    """Never attach the submitted field, value or finding to the exception."""


def require_public_metadata(records):
    # Per-record bound avoids imposing a fixed catalog-wide size limit.
    for record in records:
        try:
            text = json.dumps(record, ensure_ascii=True, allow_nan=False)
            if len(text) > MAX_BYTES or review_text(text, require_json=True):
                raise MetadataPrivacyReview("Metadata requires private review")
        except (ReviewRejected, TypeError, ValueError, RecursionError):
            raise MetadataPrivacyReview("Metadata requires private review") from None


def require_skill_metadata(catalog, skill_ids):
    selected = [s for s in catalog["skills"] if s["id"] in skill_ids]
    repositories = {s["source"]["repository"] for s in selected}
    sources = [s for s in catalog["sources"] if s["repository"] in repositories]
    require_public_metadata(selected + sources)


def main():
    """Check all committed metadata by record, without printing submitted text."""
    from pathlib import Path
    if __package__:
        from .validate_evidence import read_json
    else:
        from validate_evidence import read_json
    try:
        catalog = read_json(Path(__file__).resolve().parents[1] / "skills.json")
        require_public_metadata(catalog["skills"] + catalog["sources"])
    except (MetadataPrivacyReview, ValueError, OSError, KeyError, TypeError, RecursionError):
        print("Catalog metadata requires private review")
        return 1
    print("Catalog metadata redaction signals checked; no privacy certification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
