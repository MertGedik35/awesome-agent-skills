"""Validate experimental requirements against pinned revision identities."""
from pathlib import Path

if __package__:
    from .validate_evidence import read_json
else:
    from validate_evidence import read_json

ROOT = Path(__file__).resolve().parents[1]


def validate_requirements(catalog, revisions, requirements):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = read_json(ROOT / "schemas/requirements.schema.json")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(requirements)
    ids = {skill["id"] for skill in catalog["skills"]}
    pinned = {(r["skill_id"], r["commit"], r["directory_tree"]): r["manifest_blob"]
              for r in revisions["records"] if r.get("source")}
    for record in requirements["records"]:
        key = (record["skill_id"], record["commit"], record["directory_tree"])
        if key[0] not in ids or key not in pinned:
            raise ValueError("Requirements lack a path-bound catalog revision: " + str(key))
        for requirement in record["requirements"]:
            if requirement["source_path"] == "SKILL.md" and requirement["source_blob"] != pinned[key]:
                raise ValueError("Requirements manifest blob mismatch: " + str(key))


if __name__ == "__main__":
    validate_requirements(read_json(ROOT / "skills.json"),
                          read_json(ROOT / "evidence/revisions.json"),
                          read_json(ROOT / "evidence/requirements.json"))
    print("Requirements schema and pinned revision links validated; supporting blobs and claims require source review.")
