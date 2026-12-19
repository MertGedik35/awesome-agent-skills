"""Generate deterministic selective evidence buckets from validated registries."""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

if __package__:
    from .validate_evidence import ROOT, read_json, validate_documents
else:
    from validate_evidence import ROOT, read_json, validate_documents


def build(catalog, revisions, evaluations, requirements=None):
    buckets = defaultdict(dict)
    for skill in catalog["skills"]:
        sid = skill["id"]
        key = hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2]
        buckets[key][sid] = {"revisions": [], "evaluations": []}
    for name, document in (("revisions", revisions), ("evaluations", evaluations)):
        for record in document["records"]:
            sid = record["skill_id"]
            key = hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2]
            buckets[key][sid][name].append(record)
    if requirements is not None:
        for record in requirements["records"]:
            sid = record["skill_id"]
            key = hashlib.sha256(sid.encode("utf-8")).hexdigest()[:2]
            buckets[key][sid].setdefault("requirements", []).append(record)
    for bucket in buckets.values():
        for entry in bucket.values():
            for records in entry.values():
                records.sort(key=lambda record: json.dumps(record, sort_keys=True, separators=(",", ":")))
    return {key: {"schema_version": "1.0.0", "skills": value}
            for key, value in sorted(buckets.items())}


ROUTE_FILE = "routes.json"
BUCKET_FILE = re.compile(r"[0-9a-f]{2}\.json")


def encode(document):
    return (json.dumps(document, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def render_files(catalog, revisions, evaluations, requirements=None):
    """Return the complete public index, derived only from source registries."""
    buckets = build(catalog, revisions, evaluations, requirements)
    files = {key + ".json": encode(bucket) for key, bucket in buckets.items()}
    routes = {
        "schema_version": "1.0.0",
        "partition": "sha256-utf8-prefix-2",
        "skills": {sid: key + ".json"
                   for key, bucket in buckets.items() for sid in bucket["skills"]},
        "bucket_sha256": {name: hashlib.sha256(body).hexdigest()
                          for name, body in files.items()},
    }
    files[ROUTE_FILE] = encode(routes)
    return files


def allowed_file(name):
    return name == ROUTE_FILE or BUCKET_FILE.fullmatch(name) is not None


def existing_files(output):
    if output.is_symlink():
        raise ValueError("Index output must not be a symlink")
    if not output.exists():
        return set()
    if not output.is_dir():
        raise ValueError("Index output is not a directory")
    names = set()
    for path in output.iterdir():
        if not allowed_file(path.name) or path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected index path: " + path.name)
        names.add(path.name)
    return names


def check_files(output, files):
    names = existing_files(output)
    missing = set(files) - names
    stale = names - set(files)
    changed = {name for name in set(files) & names
               if (output / name).read_bytes() != files[name]}
    if missing or stale or changed:
        raise ValueError("Index out of date; regenerate with scripts/evidence_index.py. "
                         f"Missing: {sorted(missing)}; stale: {sorted(stale)}; "
                         f"changed: {sorted(changed)}")


def write_files(output, files):
    names = existing_files(output)
    output.mkdir(parents=True, exist_ok=True)
    # Preserve unchanged blobs and remove only obsolete generated index files.
    for name, body in files.items():
        path = output / name
        if name not in names or path.read_bytes() != body:
            path.write_bytes(body)
    for name in names - set(files):
        (output / name).unlink()
    check_files(output, files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/index")
    parser.add_argument("--check", action="store_true", help="Verify the published index without writing files")
    args = parser.parse_args()
    catalog, revisions, evaluations = map(read_json, (
        ROOT / "skills.json", ROOT / "evidence/revisions.json",
        ROOT / "evidence/evaluations.json"))
    validate_documents(catalog, revisions, evaluations)
    requirements = read_json(ROOT / "evidence/requirements.json")
    if __package__:
        from .validate_requirements import validate_requirements
    else:
        from validate_requirements import validate_requirements
    validate_requirements(catalog, revisions, requirements)
    files = render_files(catalog, revisions, evaluations, requirements)
    try:
        if args.check:
            check_files(args.output, files)
        else:
            write_files(args.output, files)
    except (OSError, ValueError) as exc:
        parser.exit(1, str(exc) + "\n")
    print(f"{'Verified' if args.check else 'Generated'} {len(files) - 1} evidence buckets "
          f"and {len(catalog['skills'])} routes.")


if __name__ == "__main__":
    main()
