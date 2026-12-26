#!/usr/bin/env python3
"""Check pinned and current public GitHub manifest paths without running skills."""
from __future__ import annotations

import argparse
import collections
import json
import sys
import urllib.parse

from catalog import CATALOG, METRICS, github_json, load, validate, manifest_path


def verify(catalog, fetch=github_json):
    groups = collections.defaultdict(list)
    for skill in catalog["skills"]:
        groups[skill["source"]["repository"]].append(skill)
    issues = []
    for repo, skills in sorted(groups.items()):
        trees = {}
        for skill in skills:
            src = skill["source"]
            for ref in {src["ref"], src["verified_commit_sha"]}:
                if ref in trees:
                    continue
                try:
                    tree = fetch(f"/repos/{repo}/git/trees/{urllib.parse.quote(ref, safe='')}", recursive=True)
                    if tree.get("truncated") is not False:
                        raise ValueError("Incomplete tree")
                    trees[ref] = {x["path"]: x for x in tree["tree"] if x.get("type") == "blob"}
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    trees[ref] = None
                    issues.append({"repository": repo, "ref": ref, "status": "unavailable",
                                   "detail": type(exc).__name__})
            path = manifest_path(src["skill_path"])
            for ref in sorted({src["ref"], src["verified_commit_sha"]}):
                if trees[ref] is None:
                    continue
                entry = trees[ref].get(path)
                if not entry or entry.get("mode") not in {"100644", "100755"}:
                    issues.append({"id": skill["id"], "ref": ref, "status": "missing-or-not-regular-file"})
                elif entry.get("sha") != src["verified_blob_sha"]:
                    issues.append({"id": skill["id"], "ref": ref, "status": "manifest-changed",
                                   "expected": src["verified_blob_sha"], "observed": entry.get("sha")})
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print structured findings")
    args = parser.parse_args()
    catalog, metrics = load(CATALOG), load(METRICS)
    validate(catalog, metrics)
    issues = verify(catalog)
    result = {"entries_checked": len(catalog["skills"]), "issues": issues,
              "status": "review-required" if issues else "all-manifest-paths-match"}
    print(json.dumps(result, indent=2) if args.json else
          f"{result['status']}: {result['entries_checked']} entries; {len(issues)} findings")
    if not args.json and issues:
        print(json.dumps(issues, indent=2), file=sys.stderr)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
