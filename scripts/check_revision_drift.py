"""Compare recorded skill revisions with current upstream refs."""
import argparse
import json
from pathlib import Path

if __package__:
    from .catalog import github_json
    from .revision import classify
    from .revision_source import resolve_current
else:
    from catalog import github_json
    from revision import classify
    from revision_source import resolve_current

ROOT = Path(__file__).resolve().parents[1]


def compare(skill, baseline, request):
    previous = tuple(baseline[k] for k in ("commit", "manifest_blob", "directory_tree"))
    try:
        current = resolve_current(skill["source"], request)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return {"skill_id": skill["id"], "status": "unavailable", "error_type": type(exc).__name__}
    return {"skill_id": skill["id"], "status": classify(previous, current),
            "previous": dict(zip(("commit", "manifest_blob", "directory_tree"), previous)),
            "current": dict(zip(("commit", "manifest_blob", "directory_tree"), current))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", action="append", required=True)
    args = parser.parse_args()
    catalog = json.loads((ROOT / "skills.json").read_text(encoding="utf-8"))
    registry = json.loads((ROOT / "evidence/revisions.json").read_text(encoding="utf-8"))
    skills = {s["id"]: s for s in catalog["skills"]}
    results = []
    for skill_id in sorted(set(args.skill)):
        if skill_id not in skills:
            parser.error("Unknown skill: " + skill_id)
        skill = skills[skill_id]
        matches = [r for r in registry["records"] if r["skill_id"] == skill_id
                   and r["commit"] == skill["source"]["verified_commit_sha"]
                   and r["manifest_blob"] == skill["source"]["verified_blob_sha"]]
        if not matches or len({r["directory_tree"] for r in matches}) != 1:
            parser.error("Missing or ambiguous reviewed revision: " + skill_id)
        results.append(compare(skill, matches[0], github_json))
    print(json.dumps(results, indent=2))
    return int(any(r["status"] == "unavailable" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
