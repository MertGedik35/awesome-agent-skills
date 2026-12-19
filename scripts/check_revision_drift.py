"""Compare recorded skill revisions with current upstream refs."""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path

if __package__:
    from .bounded_requests import BoundedRequests, CollectionPaused, CachedRequestError
    from .catalog import github_json
    from .collect_revisions import binding, reviewed_binding_trees, load_reviewed, positive
    from .revision import classify
    from .revision_source import resolve_current, resolve_ref, resolve_at_commit
    from .validate_evidence import read_json
else:
    from bounded_requests import BoundedRequests, CollectionPaused, CachedRequestError
    from catalog import github_json
    from collect_revisions import binding, reviewed_binding_trees, load_reviewed, positive
    from revision import classify
    from revision_source import resolve_current, resolve_ref, resolve_at_commit
    from validate_evidence import read_json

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


IDENTITY = ("commit", "manifest_blob", "directory_tree")
STATUSES = ("unchanged", "commit_only", "manifest_changed", "directory_changed",
            "unavailable", "baseline_unavailable", "deferred")


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def audit(skills, records, request, *, request_budget=None, time_budget_seconds=None,
          clock=time.monotonic):
    """Observe each moving ref once per batch; never persist or advance its pin."""
    known = reviewed_binding_trees(records)
    if len({s["id"] for s in skills}) != len(skills):
        raise ValueError("Duplicate catalog skill ID")
    cached = BoundedRequests(request, request_budget=request_budget,
                             time_budget_seconds=time_budget_seconds, clock=clock)
    started_at = utc_now()
    results = []
    for skill in sorted(skills, key=lambda s: s["id"]):
        result = {"skill_id": skill["id"]}
        results.append(result)
        try:
            source = skill["source"]
            key = binding(skill["id"], source["repository"], source["skill_path"],
                          source["verified_commit_sha"], source["verified_blob_sha"])
            result["source"] = {"repository": key[1], "skill_path": key[2], "ref": source["ref"]}
            if key not in known:
                result["status"] = "baseline_unavailable"
                continue
            previous = (key[3], key[4], known[key])
            result["previous"] = dict(zip(IDENTITY, previous))
            commit = resolve_ref(source, cached)
            if commit == previous[0]:
                # Previously observed exact immutable path binding, not a fresh pinned tree read.
                current = previous
                method = "same_commit_bound_identity"
            else:
                current = resolve_at_commit(source, cached, commit)
                method = "current_tree_traversal"
            result.update(status=classify(previous, current), current=dict(zip(IDENTITY, current)),
                          method=method)
        except CollectionPaused:
            result["status"] = "deferred"
        except CachedRequestError as exc:
            result.update(status="unavailable", error_type=exc.error_type)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            # No upstream content or arbitrary exception message in diagnostics.
            result.update(status="unavailable", error_type=type(exc).__name__)

    counts = {name: 0 for name in STATUSES}
    for r in results:
        counts[r["status"]] += 1
    complete = not any(counts[s] for s in ("unavailable", "baseline_unavailable", "deferred"))
    changed = counts["manifest_changed"] + counts["directory_changed"]
    report = {
        "schema_version": "1.0.0", "started_at": started_at, "finished_at": utc_now(),
        "selected": len(skills), "counts": counts,
        "requests": cached.requests, "cache_hits": cached.cache_hits,
        "request_budget": request_budget, "time_budget_seconds": time_budget_seconds,
        "pause_reason": cached.pause.reason if cached.pause else None,
        "pause_details": cached.pause.details if cached.pause else {},
        "deferred_skill_ids": [r["skill_id"] for r in results if r["status"] == "deferred"],
        "complete": complete, "review_required": bool(changed or not complete),
    }
    return results, report


def resume_ids(path):
    """A prior report is only a selection hint, never proof of source identity."""
    previous = read_json(path)
    ids = previous["deferred_skill_ids"]
    if (previous["schema_version"] != "1.0.0" or not isinstance(ids, list) or not ids
            or any(not isinstance(s, str) for s in ids) or len(set(ids)) != len(ids)):
        raise ValueError("Invalid or empty deferred skill list")
    return ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--skill", action="append", help="Exact catalog skill ID; repeat")
    scope.add_argument("--all", action="store_true", help="Audit every catalog entry")
    scope.add_argument("--resume-from", type=Path, help="Select deferred IDs from a prior report")
    parser.add_argument("--catalog", type=Path, default=ROOT / "skills.json")
    parser.add_argument("--revisions", type=Path, default=ROOT / "evidence/revisions.json")
    parser.add_argument("--request-budget", type=positive)
    parser.add_argument("--time-budget-seconds", type=positive)
    parser.add_argument("--report", type=Path, help="Write summary to a new file")
    parser.add_argument("--fail-on-change", action="store_true",
                        help="Exit nonzero also for manifest or supporting-directory changes")
    parser.add_argument("--output", type=Path, help="Write JSON to a new UTF-8 file instead of stdout")
    args = parser.parse_args()
    if args.output and (args.output.exists() or args.output.is_symlink() or not args.output.parent.is_dir() or (args.report and args.output.resolve() == args.report.resolve())):
        parser.error("Output must be a new file distinct from the report in an existing directory")
    try:
        from jsonschema.exceptions import ValidationError
    except ImportError:
        parser.exit(2, "Install requirements-dev.txt first.\n")
    try:
        catalog = read_json(args.catalog)
        all_skills = catalog["skills"]
        if len({s["id"] for s in all_skills}) != len(all_skills):
            raise ValueError("Duplicate catalog skill ID")
        requested = set(resume_ids(args.resume_from) if args.resume_from else args.skill or [])
        selected = all_skills if args.all else [s for s in all_skills if s["id"] in requested]
        if not args.all and {s["id"] for s in selected} != requested:
            raise ValueError("Unknown skill ID in selection")
        if args.report:
            inputs = {p.resolve() for p in (args.catalog, args.revisions, args.resume_from) if p}
            if (args.report.resolve() in inputs or args.report.exists() or args.report.is_symlink()
                    or not args.report.parent.is_dir()):
                raise ValueError("Report path must be a new file in an existing directory")
        records = load_reviewed(catalog, [args.revisions])
        results, report = audit(selected, records, github_json, request_budget=args.request_budget,
                                time_budget_seconds=args.time_budget_seconds)
        if args.report:
            with args.report.open("x", encoding="utf-8") as target:
                json.dump(report, target, indent=2)
                target.write("\n")
    except (ValueError, KeyError, TypeError, OSError, ValidationError) as exc:
        parser.exit(1, "Drift audit input or output error: " + type(exc).__name__ + "\n")
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as target:
                json.dump(results, target, indent=2)
                target.write("\n")
        except OSError as exc:
            parser.exit(1, "Cannot write new output file: " + str(exc) + "\n")
    else:
        print(json.dumps(results, indent=2))
    if not args.report and not report["complete"]:
        print(json.dumps({"pause_reason": report["pause_reason"], "counts": report["counts"]}),
              file=sys.stderr)
    return int(not report["complete"] or (args.fail_on_change and report["review_required"]))


if __name__ == "__main__":
    raise SystemExit(main())
