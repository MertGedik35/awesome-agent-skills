"""Prepare a bound maintainer revision bundle; never publish or merge."""
import argparse
import datetime
import json
import os
import subprocess
from pathlib import Path

from .bounded_requests import BoundedRequests
from .catalog import github_json
from .contributor_intake import MAX_BYTES, parse_catalog, plan
from .intake_candidate_revision import (
    prepare_revision, canonical_request, candidate_diff_base, inspect_revised_skills,
    revised_catalog, require_maintainer_candidate, require_original_pins)
from .intake_git_reconcile import reconcile_git
from .intake_github import live_metadata, current_main, gh_request
from .intake_quota import SharedQuotaGuard
from .revision_source import checked_sha


def load_json(path):
    raw = Path(path).read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds size limit")
    return json.loads(raw)


def git(root, *args):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                          check=True, capture_output=True, timeout=60).stdout


def git_json(root, sha, path):
    raw = git(root, "show", checked_sha(sha) + ":" + path)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Git blob exceeds size limit")
    return parse_catalog(raw) if path == "skills.json" else json.loads(raw)


def git_files(root, sha):
    files = {}
    listing = git(root, "ls-tree", "-r", "--name-only", "-z", checked_sha(sha))
    for name in listing.decode("utf-8").split("\0"):
        if not name:
            continue
        if name in ("skills.json", "README.md", "evidence/revisions.json") or name.startswith(
                ("docs/categories/", "evidence/index/")):
            files[name] = git(root, "show", sha + ":" + name).decode("utf-8")
    if not {"skills.json", "README.md", "evidence/revisions.json"} <= files.keys():
        raise ValueError("Candidate is missing generated catalog files")
    return files


def contributor_login(repository, number, request=gh_request):
    obj = request("/repos/" + repository + "/pulls/" + str(number))
    login = (obj.get("user") or {}).get("login")
    if obj.get("number") != number or obj.get("state") != "open" or not isinstance(login, str):
        raise ValueError("Original contribution is not open")
    return login, obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path("."))
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--previous-bundle", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists")
    root = args.checkout.resolve()
    request = canonical_request(load_json(args.request))
    repository = request["repository"]
    metadata = live_metadata(repository, request["original_pr"])
    if metadata["base_sha"] != current_main(repository):
        parser.error("Trusted main changed")
    login, original = contributor_login(repository, request["original_pr"])
    live = {
        "base_sha": metadata["base_sha"],
        "original_head_sha": metadata["head_sha"],
        "contributor": login,
        "original_open": original.get("state") == "open",
    }
    candidate_sha = request.get("candidate_sha")
    previous_bundle = load_json(args.previous_bundle) if args.previous_bundle else None
    if candidate_sha:
        git(root, "cat-file", "-e", candidate_sha + "^{commit}")
        live["candidate_sha"] = git(root, "rev-parse", candidate_sha).decode("ascii").strip()
        parents = git(root, "rev-list", "--parents", "-n", "1", candidate_sha).decode("ascii").split()
        changed = git(root, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z",
                      candidate_diff_base(parents), candidate_sha)
        previous_files = git_files(root, candidate_sha)
        candidate_catalog = git_json(root, candidate_sha, "skills.json")
        candidate_revisions = git_json(root, candidate_sha, "evidence/revisions.json")
    elif previous_bundle is not None:
        changed = None
        previous_files = previous_bundle["files"]
        candidate_catalog = parse_catalog(previous_files["skills.json"].encode("utf-8"))
        candidate_revisions = json.loads(previous_files["evidence/revisions.json"])
    else:
        parser.error("Published candidate SHA or previous bundle required")
    if request.get("candidate_pr") is not None:
        candidate_meta = live_metadata(repository, request["candidate_pr"])
        require_maintainer_candidate(request["original_pr"], repository, candidate_meta)
        live["candidate_pr"] = request["candidate_pr"]
        live["candidate_open"] = True
        if candidate_sha and candidate_meta["head_sha"] != candidate_sha:
            parser.error("Candidate revision changed")
        if candidate_sha:
            ancestor_check = subprocess.run(
                ["git", "--no-replace-objects", "merge-base", "--is-ancestor",
                 request["original_head_sha"], candidate_sha],
                cwd=root, capture_output=True, timeout=60)
            if ancestor_check.returncode != 0:
                parser.error("Candidate is not descended from the original contribution")
    today = request.get("observed_on") or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    ancestor, _, _ = reconcile_git(
        root, request["base_sha"], request["original_head_sha"], today)
    original_catalog = git_json(root, request["original_head_sha"], "skills.json")
    original_ids = plan(git_json(root, ancestor, "skills.json"),
                        original_catalog,
                        base_sha=ancestor, head_sha=request["original_head_sha"],
                        observed_on=today)["skill_ids"]
    require_original_pins(original_catalog, candidate_catalog, original_ids)
    base_catalog = git_json(root, request["base_sha"], "skills.json")
    kwargs = dict(original_skill_ids=original_ids,
        live=live, base_catalog=base_catalog, candidate_catalog=candidate_catalog,
        previous_files=previous_files, metrics=git_json(root, request["base_sha"], "metrics.json"),
        main_revisions=git_json(root, request["base_sha"], "evidence/revisions.json"),
        candidate_revisions={"schema_version": candidate_revisions["schema_version"],
                             "records": [record for record in candidate_revisions["records"]
                                         if record["skill_id"] not in
                                         {row["skill_id"] for row in git_json(
                                             root, request["base_sha"], "evidence/revisions.json")["records"]}]},
        evaluations=git_json(root, request["base_sha"], "evidence/evaluations.json"),
        requirements=git_json(root, request["base_sha"], "evidence/requirements.json"),
        changed_paths=changed, metadata=metadata,
        observed_on=today,
    )
    if previous_bundle is not None:
        kwargs["previous_report"] = previous_bundle["report"]
        kwargs["previous_approval"] = previous_bundle["approval_payload"]
    try:
        quota = SharedQuotaGuard()
        transport = BoundedRequests(
            lambda path: quota.request(github_json, path),
            request_budget=200, time_budget_seconds=120, retries=2)
        patched, skill_ids = revised_catalog(
            base_catalog, candidate_catalog, request, original_ids)
        kwargs["reviews"] = inspect_revised_skills(
            patched, skill_ids, candidate_revisions["records"], transport)
        result = prepare_revision(request, **kwargs)
    except Exception as exc:
        parser.error(type(exc).__name__ + ": " + str(exc))
    payload = {
        "report": result["report"],
        "files": result["files"],
        "approval_payload": result["approval_payload"],
        "repository": repository,
        "pr": request["original_pr"],
        "route": "maintainer",
        "decision_digest": result["decision_digest"],
        "publication_authorized": False,
        "merge_authorized": False,
    }
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(args.output, flags, 0o600), "w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=True)
        stream.write("\n")
    print(json.dumps({"decision_digest": result["decision_digest"],
                      "publication_authorized": False, "merge_authorized": False},
                     sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
