"""Return validated evidence for an exact catalog skill and revision."""
import argparse
import json
from pathlib import Path

if __package__:
    from .validate_evidence import ROOT, read_json, validate_documents
else:
    from validate_evidence import ROOT, read_json, validate_documents


def lookup(catalog, revisions, evaluations, skill_id, commit=None):
    skill = next((s for s in catalog["skills"] if s["id"] == skill_id), None)
    if skill is None:
        raise ValueError("Unknown skill ID: " + skill_id)
    commit = commit or skill["source"]["verified_commit_sha"]
    records = [r for r in revisions["records"] if r["skill_id"] == skill_id and r["commit"] == commit]
    observations = [r for r in evaluations["records"] if r["skill_id"] == skill_id and r["commit"] == commit]
    superseded = {r["supersedes"] for r in observations if "supersedes" in r}
    historical = [r for r in observations if r.get("run_id") in superseded]
    observations = [r for r in observations if r.get("run_id") not in superseded]
    return dict(superseded_evaluations=historical, skill_id=skill_id, commit=commit, revisions=records, evaluations=observations,
                revision_status="recorded" if records else "unavailable",
                evaluation_status="recorded" if observations else "unavailable",
                independently_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", required=True)
    parser.add_argument("--commit")
    parser.add_argument("--catalog", type=Path, default=ROOT/"skills.json")
    parser.add_argument("--revisions", type=Path, default=ROOT/"evidence/revisions.json")
    parser.add_argument("--evaluations", type=Path, default=ROOT/"evidence/evaluations.json")
    args = parser.parse_args()
    try:
        from jsonschema.exceptions import ValidationError
    except ImportError:
        parser.exit(2, "Install requirements-dev.txt first.\n")
    try:
        catalog, revisions, evaluations = map(read_json,(args.catalog,args.revisions,args.evaluations))
        validate_documents(catalog,revisions,evaluations)
        result = lookup(catalog,revisions,evaluations,args.skill,args.commit)
    except (ValueError,KeyError,TypeError,OSError,ValidationError) as exc:
        parser.exit(1,"Evidence lookup failed: "+str(exc)+"\n")
    print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    main()
