"""Read-only GitHub discovery over explicitly authorized public repository seeds.

No checkout, execution, catalog mutation, contributor messaging or publication.
"""
import argparse
import datetime
import json
import re
from collections import Counter
from pathlib import Path

from .bounded_requests import BoundedRequests, CollectionPaused
from .catalog import github_json
from .intake_license import license_candidates
from .intake_review import verified_blob
from .intake_quota import SharedQuotaGuard
from .intake_static_signals import operational_signals
from .review_public_evidence import review_text
from .revision_source import checked_sha, source_location, resolve_ref, resolve_at_commit
from .validate_evidence import read_json

ROOT = Path(__file__).resolve().parents[1]
SAFE_PATH = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_RECURSIVE_ENTRIES = 100_000


def public_coordinate(repo):
    return source_location(repo, "discovery")[0]


def known_paths(catalog):
    return {(public_coordinate(s["source"]["repository"]), s["source"]["skill_path"])
            for s in catalog["skills"]}


def select_paths(repo, entries, known):
    """Compute exact case-sensitive path delta, before any blob lookup."""
    seen = set()
    new, existing = [], 0
    for entry in entries:
        path = entry["path"]
        if not isinstance(path, str):
            raise ValueError("Invalid tree path")
        if path != "SKILL.md" and not path.endswith("/SKILL.md"):
            continue
        folder = path[:-len("/SKILL.md")] if path != "SKILL.md" else "."
        if folder in seen:
            raise ValueError("Ambiguous manifest path")
        seen.add(folder)
        if (repo, folder) in known:
            existing += 1
            continue
        new.append((folder, entry))
    return sorted(new, key=lambda x: x[0]), existing


def frontmatter_name(text):
    """Conservative subset only; unsupported YAML goes to human review."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = lines.index("---", 1)
    except ValueError:
        return None
    header = lines[1:end]
    names = [m.group(1) for line in header
             if (m := re.fullmatch(r"name:\s*([a-z0-9-]+)\s*", line))]
    all_names = [line for line in header if re.match(r"name\s*:", line)]
    descriptions = [line for line in header if re.match(r"description\s*:\s*\S", line)]
    if len(names) != 1 or len(all_names) != 1 or len(descriptions) != 1:
        return None
    return names[0] if len(names[0]) <= 64 and NAME.fullmatch(names[0]) else None


def candidate(repo, folder, entry, commit, ref, request, ids, blobs):
    row = {"repository": repo, "skill_path": folder,
           "commit": commit, "status": "blocked", "reasons": []}
    if folder == ".":
        row["reasons"] = ["root_manifest_requires_supported_intake"]
        return row
    if (not SAFE_PATH.fullmatch(folder) or any(p in (".", "..") for p in folder.split("/"))
            or entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755")):
        # Do not repeat an invalid upstream path in the report.
        return {"repository": repo, "commit": commit, "status": "blocked",
                "reasons": ["unsupported_manifest_path_or_type"]}
    source = {"repository": repo, "skill_path": folder, "ref": ref,
              "verified_commit_sha": commit}
    expected = checked_sha(entry["sha"])
    got_commit, blob, tree = resolve_at_commit(source, request, commit)
    if got_commit != commit or blob != expected:
        raise ValueError("Manifest tree identity mismatch")
    raw = verified_blob(repo, blob, request)
    text = raw.decode("utf-8")
    if "\x00" in text or review_text(text):
        row["reasons"] = ["manifest_privacy_or_binary_review"]
        return row
    name = frontmatter_name(text)
    if name is None:
        row["reasons"] = ["manifest_header_review"]
        return row
    sid = repo + "@" + name
    source["verified_blob_sha"] = blob
    licenses = license_candidates(source, request)
    if any(not SAFE_PATH.fullmatch(item["path"]) for item in licenses["candidates"]):
        raise ValueError("Unsupported license path")
    row.update(skill_id=sid, manifest_blob=blob, directory_tree=tree,
               license_candidates=licenses["candidates"],
               static_signal_rules=sorted({x["rule"] for x in operational_signals(text)}),
               manifest_only_review=True)
    if not licenses["candidates"]:
        row["reasons"].append("license_unknown")
    if sid in ids:
        row["reasons"].append("qualified_id_collision")
    if blob in blobs:
        row["reasons"].append("manifest_blob_overlap")
    row["status"] = "blocked" if not licenses["candidates"] or sid in ids else "human_review_required"
    return row


def discover(catalog, repositories, request, observed_on, *, request_budget=200,
             time_budget_seconds=120, max_candidates=20, max_per_repository=5):
    """Bounded discovery, not an admission or safety decision."""
    if datetime.date.fromisoformat(observed_on).isoformat() != observed_on:
        raise ValueError("Invalid observation date")
    if type(max_candidates) is not int or not 1 <= max_candidates <= 100:
        raise ValueError("Invalid candidate budget")
    if type(max_per_repository) is not int or not 1 <= max_per_repository <= 100:
        raise ValueError("Invalid per-repository budget")
    repos = sorted({public_coordinate(r) for r in repositories})
    if not repos:
        raise ValueError("No authorized repository seeds")
    known = known_paths(catalog)
    ids = {s["id"] for s in catalog["skills"]}
    blobs = {s["source"]["verified_blob_sha"] for s in catalog["skills"]}
    transport = BoundedRequests(request, request_budget=request_budget,
                                time_budget_seconds=time_budget_seconds, retries=1)
    results, failures, prepared = [], [], []
    skipped = deferred = 0
    for repo in repos:
        try:
            info = transport("/repos/" + repo)
            if info.get("private") is not False or info.get("visibility") != "public":
                raise ValueError("Not verified public")
            if public_coordinate(info["full_name"]) != repo:
                raise ValueError("Source identity changed")
            stars = info.get("stargazers_count")
            if type(stars) is not int or stars < 0:
                stars = None
            prepared.append((repo, info["default_branch"], stars, info.get("fork") is True))
        except CollectionPaused:
            deferred += 1
        except Exception:
            failures.append({"repository": repo, "reason": "repository_unavailable_or_not_public"})
    # Adoption is a queue-order hint only. Unknown metrics sort last; no minimum.
    for repo, ref, stars, fork in sorted(prepared, key=lambda x: (x[2] is None, -(x[2] or 0), x[0])):
        try:
            source = {"repository": repo, "skill_path": "discovery", "ref": ref}
            commit = resolve_ref(source, transport)
            prefix = "/repos/" + repo + "/git/"
            obj = transport(prefix + "commits/" + commit)
            if obj["sha"] != commit:
                raise ValueError("Commit mismatch")
            root = checked_sha(obj["tree"]["sha"])
            tree = transport(prefix + "trees/" + root + "?recursive=1")
            if (tree.get("sha") != root or tree.get("truncated") is not False
                    or not isinstance(tree.get("tree"), list)
                    or len(tree["tree"]) > MAX_RECURSIVE_ENTRIES):
                raise ValueError("Incomplete recursive tree")
            paths, count = select_paths(repo, tree["tree"], known)
            skipped += count
            for index, (folder, entry) in enumerate(paths):
                if index >= max_per_repository or len(results) >= max_candidates:
                    deferred += 1
                    continue
                try:
                    row = candidate(repo, folder, entry, commit, ref, transport, ids, blobs)
                    # Keep paths only for validated safe coordinates.
                    row.update(repository_stars=stars, repository_fork=fork)
                    if review_text(json.dumps(row), require_json=True):
                        row = {"repository": repo, "commit": commit, "status": "blocked",
                               "reasons": ["candidate_report_privacy_review"]}
                    results.append(row)
                    if row.get("skill_id"):
                        ids.add(row["skill_id"])
                    if row.get("manifest_blob"):
                        blobs.add(row["manifest_blob"])
                except CollectionPaused:
                    deferred += 1
                except Exception:
                    results.append({"repository": repo, "commit": commit,
                                    "status": "blocked", "reasons": ["candidate_inspection_incomplete"]})
        except CollectionPaused:
            deferred += 1
        except Exception:
            failures.append({"repository": repo, "reason": "repository_tree_unavailable"})
    collisions = Counter(row["skill_id"] for row in results if "skill_id" in row)
    for row in results:
        if collisions.get(row.get("skill_id"), 0) > 1:
            row["status"] = "blocked"
            if "qualified_id_collision" not in row["reasons"]:
                row["reasons"].append("qualified_id_collision")
    incomplete = sum(1 for row in results
                     if "candidate_inspection_incomplete" in row.get("reasons", []))
    return {"schema_version": "1.0.0", "observed_on": observed_on,
            "authorized_repository_seeds": len(repos), "existing_paths_skipped": skipped,
            "candidates": results, "failures": failures, "deferred": deferred,
            "incomplete": incomplete,
            "complete": not failures and deferred == 0 and incomplete == 0,
            "requests": transport.requests,
            "cache_hits": transport.cache_hits, "pause_reason": transport.pause.reason if transport.pause else None,
            "runtime_verified": False, "publication_authorized": False, "merge_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", required=True, help="Explicit public owner/repo seed; repeat")
    parser.add_argument("--request-budget", type=int, default=200)
    parser.add_argument("--max-candidates", type=int, default=20)
    parser.add_argument("--max-per-repository", type=int, default=5)
    args = parser.parse_args()
    quota = SharedQuotaGuard()

    def request(path):
        recursive = path.endswith("?recursive=1")
        return quota.request(lambda p, response_observer: github_json(
            p, recursive=recursive, response_observer=response_observer),
            path.removesuffix("?recursive=1"))

    try:
        report = discover(read_json(ROOT / "skills.json"), args.repo, request,
                          datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                          request_budget=args.request_budget, max_candidates=args.max_candidates,
                          max_per_repository=args.max_per_repository)
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(1, "Discovery rejected: invalid input.\n")
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
