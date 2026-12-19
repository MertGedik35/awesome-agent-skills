"""Validate revision and evaluation documents against schemas and catalog links."""
import argparse
import json
from pathlib import Path

if __package__:
    from .evidence import validate_links
else:
    from evidence import validate_links

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result
    def reject_constant(value):
        raise ValueError("Non-standard JSON constant: " + value)
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=reject_constant)


def validate_documents(catalog, revisions, evaluations):
    from jsonschema import Draft202012Validator, FormatChecker
    for name, document in (("revision", revisions), ("evaluation", evaluations)):
        schema = read_json(ROOT / "schemas" / (name + ".schema.json"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(document)
    validate_links({skill["id"] for skill in catalog["skills"]},
                   revisions["records"], evaluations["records"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "skills.json")
    parser.add_argument("--revisions", type=Path, required=True)
    parser.add_argument("--evaluations", type=Path, required=True)
    args = parser.parse_args()
    try:
        from jsonschema.exceptions import ValidationError
    except ImportError:
        parser.exit(2, "Install requirements-dev.txt first.\n")
    try:
        validate_documents(read_json(args.catalog), read_json(args.revisions), read_json(args.evaluations))
    except (ValueError, KeyError, TypeError, OSError, ValidationError) as exc:
        parser.exit(1, "Validation failed: " + str(exc) + "\n")
    print("Evidence structure and catalog links validated; claims are not independently verified.")


if __name__ == "__main__":
    main()
