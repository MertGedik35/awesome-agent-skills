"""Compare two recorded runs without executing external skills."""
import argparse
import json
from pathlib import Path

if __package__:
    from .validate_evidence import ROOT, read_json, validate_documents
    from .regression import compare_runs
else:
    from validate_evidence import ROOT, read_json, validate_documents
    from regression import compare_runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "skills.json")
    parser.add_argument("--revisions", type=Path, default=ROOT / "evidence/revisions.json")
    parser.add_argument("--evaluations", type=Path, default=ROOT / "evidence/evaluations.json")
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    args = parser.parse_args()
    try:
        from jsonschema.exceptions import ValidationError
    except ImportError:
        parser.exit(2, "Install requirements-dev.txt first.\n")
    try:
        evaluations = read_json(args.evaluations)
        validate_documents(read_json(args.catalog), read_json(args.revisions), evaluations)
        runs = {}
        for record in evaluations["records"]:
            if "run_id" in record:
                key = record["run_id"]
                if key in runs:
                    raise ValueError("Duplicate run ID: " + key)
                runs[key] = record
        superseded = {r["supersedes"] for r in evaluations["records"] if "supersedes" in r}
        if args.before in superseded or args.after in superseded:
            raise ValueError("Superseded observation cannot be used for regression comparison")
        axis, signal = compare_runs(runs[args.before], runs[args.after])
    except (ValueError, KeyError, TypeError, OSError, ValidationError) as exc:
        parser.exit(1, "Comparison failed: " + str(exc) + "\n")
    print(json.dumps(dict(before=args.before, after=args.after, axis=axis, signal=signal,
                          independently_verified=False), sort_keys=True))
    return 0 if axis != "incomparable" else 2


if __name__ == "__main__":
    raise SystemExit(main())
