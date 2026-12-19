"""Collect pinned revision observations without modifying the catalog."""
import argparse
import datetime
import json
import sys
from pathlib import Path
from urllib.error import URLError

if __package__:
    from .catalog import github_json
    from .revision_source import resolve_revision
else:
    from catalog import github_json
    from revision_source import resolve_revision


def collect(skills, request, observed_on):
    records, failures = [], []
    cache = {}
    def cached(path):
        if path not in cache:
            cache[path] = request(path)
        return cache[path]
    for skill in sorted(skills, key=lambda s: s["id"]):
        try:
            commit, blob, tree = resolve_revision(skill["source"], cached)
        except (ValueError, KeyError, TypeError, OSError, URLError) as exc:
            failures.append({"skill_id": skill["id"], "error_type": type(exc).__name__})
            continue
        records.append(dict(skill_id=skill["id"], commit=commit, manifest_blob=blob,
                            directory_tree=tree, declared_version=None, observed_on=observed_on))
    return {"schema_version": "1.0.0", "records": records}, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("skills.json"))
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--skill", action="append", help="Exact catalog skill ID; repeat for multiple skills")
    scope.add_argument("--all", action="store_true", help="Collect all catalog skills")
    parser.add_argument("--allow-partial", action="store_true", help="Emit successful records even on failure; exit 1 and report failures on stderr")
    args = parser.parse_args()
    skills = json.loads(args.catalog.read_text(encoding="utf-8"))["skills"]
    selected = skills if args.all else [s for s in skills if s["id"] in args.skill]
    if not args.all and {s["id"] for s in selected} != set(args.skill):
        parser.error("Unknown skill ID")
    result, failures = collect(selected, github_json, datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    if failures:
        print(json.dumps(failures), file=sys.stderr)
        if not args.allow_partial:
            return 1
    print(json.dumps(result, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
