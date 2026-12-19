"""Reject removal or mutation of previously committed evidence observations."""
import argparse
import json
from pathlib import Path

if __package__:
    from .validate_evidence import read_json
else:
    from validate_evidence import read_json


def check_history(previous, current):
    if previous["schema_version"] != current["schema_version"]:
        raise ValueError("Schema migration requires explicit review")
    def identities(doc):
        return {json.dumps(record,sort_keys=True,separators=(",",":")) for record in doc["records"]}
    missing = identities(previous) - identities(current)
    if missing:
        raise ValueError(f"{len(missing)} historical observations removed or modified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous",type=Path)
    parser.add_argument("current",type=Path)
    args = parser.parse_args()
    try:
        check_history(read_json(args.previous),read_json(args.current))
    except (ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(1,str(exc)+"\n")
    print("Historical observations preserved")


if __name__ == "__main__":
    main()
