"""Collect pinned revision observations without modifying the catalog."""
import argparse
import datetime
import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError

if __package__:
    from .catalog import github_json
    from .evidence import validate_links
    from .revision_source import checked_sha, resolve_revision, source_location
    from .validate_evidence import read_json, validate_documents
else:
    from catalog import github_json
    from evidence import validate_links
    from revision_source import checked_sha, resolve_revision, source_location
    from validate_evidence import read_json, validate_documents


class CollectionPaused(Exception):
    def __init__(self, reason, **details):
        super().__init__(reason)
        self.reason = reason
        self.details = details


class CachedRequestError(Exception):
    def __init__(self, error_type):
        self.error_type = error_type


def binding(skill_id, repository, skill_path, commit, manifest_blob):
    repo, path = source_location(repository, skill_path)
    if repo != skill_id.split("@", 1)[0]:
        raise ValueError("Repository does not match skill ID")
    return skill_id, repo, path, checked_sha(commit), checked_sha(manifest_blob)


def reusable_bindings(records):
    """Only exact observed path bindings may be reused; legacy records are not upgraded."""
    known = {}
    for record in records:
        if "source" not in record:
            continue
        source = record["source"]
        key = binding(record["skill_id"], source["repository"], source["skill_path"],
                      record["commit"], record["manifest_blob"])
        tree = checked_sha(record["directory_tree"])
        if key in known and known[key] != tree:
            raise ValueError("Conflicting reusable directory tree: " + record["skill_id"])
        known[key] = tree
    return set(known)


def numeric_header(headers, name):
    value = headers.get(name) if headers is not None else None
    # Never include arbitrary error payloads or header strings in reports.
    return int(value) if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 12 else None


def pause_from_http(exc):
    headers = exc.headers
    retry_after = numeric_header(headers, "Retry-After")
    reset = numeric_header(headers, "X-RateLimit-Reset")
    remaining = numeric_header(headers, "X-RateLimit-Remaining")
    if exc.code == 429 or (exc.code == 403 and (remaining == 0 or headers and headers.get("Retry-After") is not None)):
        reason = "rate_limited"
    elif exc.code in (401, 403):
        reason = "access_or_rate_limit"
    elif exc.code == 503 and headers and headers.get("Retry-After") is not None:
        reason = "server_retry_after"
    else:
        return None
    return CollectionPaused(reason, http_status=exc.code, retry_after_seconds=retry_after,
                            rate_limit_reset_epoch=reset)


def collect(skills, request, observed_on, *, reviewed_records=(), request_budget=None,
            time_budget_seconds=None, report=None, clock=time.monotonic):
    """Return newly observed records only; defer work safely when requests are exhausted."""
    records, failures, deferred = [], [], []
    cache, errors = {}, {}
    known = reusable_bindings(reviewed_records)
    if request_budget is not None and request_budget < 1:
        raise ValueError("Request budget must be positive")
    if time_budget_seconds is not None and time_budget_seconds < 1:
        raise ValueError("Time budget must be positive")
    deadline = clock() + time_budget_seconds if time_budget_seconds is not None else None
    requests = cache_hits = reused = attempted = 0
    pause = None

    def cached(path):
        nonlocal requests, cache_hits
        if path in cache:
            cache_hits += 1
            return cache[path]
        if path in errors:
            cache_hits += 1
            raise CachedRequestError(errors[path])
        if request_budget is not None and requests >= request_budget:
            raise CollectionPaused("request_budget")
        if deadline is not None and clock() >= deadline:
            raise CollectionPaused("time_budget")
        requests += 1
        try:
            cache[path] = request(path)
        except HTTPError as exc:
            stop = pause_from_http(exc)
            exc.close()
            if stop is not None:
                raise stop from None
            errors[path] = type(exc).__name__
            raise CachedRequestError(errors[path]) from None
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors[path] = type(exc).__name__
            raise CachedRequestError(errors[path]) from None
        return cache[path]

    for skill in sorted(skills, key=lambda s: s["id"]):
        sid = skill["id"]
        try:
            source = skill["source"]
            key = binding(sid, source["repository"], source["skill_path"],
                          source["verified_commit_sha"], source["verified_blob_sha"])
        except (ValueError, KeyError, TypeError) as exc:
            failures.append({"skill_id": sid, "error_type": type(exc).__name__})
            continue
        if key in known:
            reused += 1
            continue
        if pause is not None:
            deferred.append(sid)
            continue
        attempted += 1
        try:
            commit, blob, tree = resolve_revision(source, cached)
        except CollectionPaused as exc:
            pause = exc
            deferred.append(sid)
            continue
        except CachedRequestError as exc:
            failures.append({"skill_id": sid, "error_type": exc.error_type})
            continue
        except (ValueError, KeyError, TypeError, OSError, URLError) as exc:
            failures.append({"skill_id": sid, "error_type": type(exc).__name__})
            continue
        records.append(dict(skill_id=sid, commit=commit, manifest_blob=blob,
                            directory_tree=tree, declared_version=None, observed_on=observed_on,
                            source={"repository": source["repository"], "skill_path": source["skill_path"]}))

    if report is not None:
        report.update(selected=len(skills), reused=reused, attempted=attempted, collected=len(records),
                      failed=len(failures), deferred=len(deferred), requests=requests, cache_hits=cache_hits,
                      request_budget=request_budget, time_budget_seconds=time_budget_seconds,
                      pause_reason=pause.reason if pause else None,
                      pause_details=pause.details if pause else {}, failures=failures,
                      deferred_skill_ids=deferred, complete=not failures and not deferred)
    elif deferred:
        # Keep the legacy two-value interface fail-closed for callers not requesting a report.
        failures.extend({"skill_id": sid, "error_type": "CollectionDeferred"} for sid in deferred)
    return {"schema_version": "1.0.0", "records": records}, failures


def load_reviewed(catalog, paths):
    """Operator-reviewed registry/checkpoint input; schema checks do not authenticate claims."""
    records = []
    empty = {"schema_version": "1.0.0", "records": []}
    for path in paths:
        doc = read_json(path)
        validate_documents(catalog, doc, empty)
        records.extend(doc["records"])
    # Reject inconsistent observations across inputs as well as within each file.
    validate_links({skill["id"] for skill in catalog["skills"]}, records, [])
    return records


def positive(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("skills.json"))
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--skill", action="append", help="Exact catalog skill ID; repeat for multiple skills")
    scope.add_argument("--all", action="store_true", help="Collect all catalog skills")
    parser.add_argument("--reuse-reviewed", type=Path, action="append", default=[],
                        help="Trusted reviewed registry or reviewed prior collection checkpoint; repeat if needed")
    parser.add_argument("--request-budget", type=positive, help="Maximum actual requests per invocation")
    parser.add_argument("--time-budget-seconds", type=positive, help="Soft elapsed-time budget checked before new requests")
    parser.add_argument("--report", type=Path, help="Write structured accounting and deferred IDs")
    parser.add_argument("--allow-partial", action="store_true",
                        help="Emit successful new records on failure or pause; exit 1 if incomplete")
    args = parser.parse_args()
    try:
        catalog = read_json(args.catalog)
        skills = catalog["skills"]
        if len({s["id"] for s in skills}) != len(skills):
            parser.error("Duplicate catalog skill ID")
        requested = set(args.skill or [])
        selected = skills if args.all else [s for s in skills if s["id"] in requested]
        if not args.all and {s["id"] for s in selected} != requested:
            parser.error("Unknown skill ID")
        if args.report:
            inputs = {path.resolve() for path in [args.catalog, *args.reuse_reviewed]}
            if args.report.resolve() in inputs or args.report.exists() or args.report.is_symlink() or not args.report.parent.is_dir():
                parser.error("Report path must be a new file in an existing directory")
        if args.reuse_reviewed:
            try:
                from jsonschema.exceptions import ValidationError
            except ImportError:
                parser.exit(2, "Install requirements-dev.txt to validate reviewed input.\n")
            try:
                reviewed = load_reviewed(catalog, args.reuse_reviewed)
            except ValidationError as exc:
                parser.exit(1, "Invalid reviewed input: " + str(exc) + "\n")
        else:
            reviewed = []
        report = {}
        result, failures = collect(selected, github_json, datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                                   reviewed_records=reviewed, request_budget=args.request_budget,
                                   time_budget_seconds=args.time_budget_seconds, report=report)
        if args.report:
            with args.report.open("x", encoding="utf-8") as target:
                json.dump(report, target, indent=2)
                target.write("\n")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(1, "Collection input or output error: " + str(exc) + "\n")
    if failures:
        print(json.dumps(failures), file=sys.stderr)
    if report["deferred"] and not args.report:
        print(json.dumps({"pause_reason": report["pause_reason"], "deferred": report["deferred"],
                          "pause_details": report["pause_details"]}), file=sys.stderr)
    if not report["complete"] and not args.allow_partial:
        return 1
    print(json.dumps(result, indent=2))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
