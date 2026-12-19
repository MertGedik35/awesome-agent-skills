"""Produce a reviewed registry candidate from existing and incoming observations."""
import argparse
import json
from pathlib import Path

if __package__:
    from .validate_evidence import ROOT, read_json, validate_documents
else:
    from validate_evidence import ROOT, read_json, validate_documents


def merge(catalog, existing, incoming, evaluations):
    validate_documents(catalog, existing, evaluations)
    validate_documents(catalog, incoming, {"schema_version":"1.0.0","records":[]})
    unique = {}
    for record in existing["records"] + incoming["records"]:
        unique[json.dumps(record, sort_keys=True)] = record
    result = {"schema_version":"1.0.0","records":sorted(unique.values(),
              key=lambda r:(r["skill_id"],r["observed_on"],r["commit"],json.dumps(r,sort_keys=True)))}
    validate_documents(catalog, result, evaluations)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--incoming", type=Path, required=True)
    parser.add_argument("--existing", type=Path, default=ROOT/"evidence/revisions.json")
    parser.add_argument("--catalog", type=Path, default=ROOT/"skills.json")
    parser.add_argument("--evaluations", type=Path, default=ROOT/"evidence/evaluations.json")
    parser.add_argument("--output", type=Path, help="Write JSON to a new UTF-8 file instead of stdout")
    args = parser.parse_args()
    try:
        from jsonschema.exceptions import ValidationError
    except ImportError:
        parser.exit(2,"Install requirements-dev.txt first.\n")
    try:
        result = merge(*map(read_json,(args.catalog,args.existing,args.incoming,args.evaluations)))
    except (ValueError,KeyError,TypeError,OSError,ValidationError) as exc:
        parser.exit(1,"Revision merge failed: "+str(exc)+"\n")
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as target:
                json.dump(result, target, indent=2)
                target.write("\n")
        except OSError as exc:
            parser.exit(1, "Cannot write new output file: " + str(exc) + "\n")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
