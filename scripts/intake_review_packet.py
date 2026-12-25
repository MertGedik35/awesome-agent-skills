"""Group public-safe intake receipts by acceptance class.

This is review sorting only. It never authorizes publication or merge and never
copies untrusted report text.
"""
import argparse
import json
from pathlib import Path

from .intake_summary import public_summary

CLASSES = ("blocked", "exceptional", "elevated", "routine")


def _summary(item):
    if not isinstance(item, dict):
        raise ValueError("Invalid receipt")
    if "report" in item:
        return public_summary(item)
    if item.get("acceptance_class") in CLASSES:
        return item
    raise ValueError("Receipt is missing a public-safe acceptance class")


def review_packet(items):
    if not isinstance(items, list):
        raise ValueError("Review packet requires a list of receipts")
    groups = {name: [] for name in CLASSES}
    for item in items:
        summary = _summary(item)
        klass = summary.get("acceptance_class")
        if klass not in groups:
            klass = "blocked"
        groups[klass].append({
            "pr": summary.get("pr") if type(summary.get("pr")) is int else None,
            "base_sha": summary.get("base_sha"),
            "head_sha": summary.get("head_sha"),
            "status": summary.get("status"),
            "acceptance_class": klass,
            "acceptance_reasons": list(summary.get("acceptance_reasons") or []),
            "signal_rules": list(summary.get("signal_rules") or []),
            "publication_authorized": False,
            "merge_authorized": False,
        })
    return {
        "groups": groups,
        "counts": {name: len(groups[name]) for name in CLASSES},
        "publication_authorized": False,
        "merge_authorized": False,
        "next_action": "owner_review",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", nargs="+", type=Path)
    args = parser.parse_args()
    items = [json.loads(path.read_text(encoding="utf-8")) for path in args.receipts]
    print(json.dumps(review_packet(items), sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
