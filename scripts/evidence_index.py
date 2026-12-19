"""Generate deterministic selective evidence buckets from validated registries."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

if __package__:
    from .validate_evidence import ROOT, read_json, validate_documents
else:
    from validate_evidence import ROOT, read_json, validate_documents


def build(catalog, revisions, evaluations):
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
    for bucket in buckets.values():
        for entry in bucket.values():
            for records in entry.values():
                records.sort(key=lambda record: json.dumps(record, sort_keys=True, separators=(",", ":")))
    return {key: {"schema_version": "1.0.0", "skills": value}
            for key, value in sorted(buckets.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    catalog, revisions, evaluations = map(read_json, (
        ROOT / "skills.json", ROOT / "evidence/revisions.json",
        ROOT / "evidence/evaluations.json"))
    validate_documents(catalog, revisions, evaluations)
    args.output.mkdir(parents=True, exist_ok=True)
    for key, bucket in build(catalog, revisions, evaluations).items():
        (args.output / (key + ".json")).write_text(
            json.dumps(bucket, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8")


if __name__ == "__main__":
    main()
