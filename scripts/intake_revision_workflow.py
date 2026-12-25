"""Owner-dispatched revision publication; never merge or reuse prior approval."""
import argparse
import json
import os
import subprocess
from pathlib import Path

from .bounded_requests import BoundedRequests
from .catalog import github_json
from .contributor_intake import parse_catalog, plan
from .intake_approval import digest
from .intake_bound_approval import bind_payload
from .intake_candidate_revision import (
    canonical_request, prepare_revision, patch_digest, candidate_diff_base,
    inspect_revised_skills, revised_catalog, require_maintainer_candidate,
    require_original_pins)
from .intake_git_backend import GitBackend
from .intake_git_reconcile import reconcile_git
from .intake_github import live_metadata, gh_request
from .intake_quota import SharedQuotaGuard
from .intake_publication import publication_plan, revision_branch
from .intake_publish import publish_candidate
from .intake_workflow_publish import owner_context, require_digest, registry_only, REPO
from .revision_source import checked_sha

MAX_REQUEST = 32 * 1024


def load_request(raw):
    if not isinstance(raw, str) or not raw or len(raw.encode("utf-8")) > MAX_REQUEST:
        raise ValueError("Invalid revision request")
    return canonical_request(json.loads(raw))


def git(root, *args):
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                          check=True, capture_output=True, timeout=60).stdout


def git_json(root, sha, path):
    raw = git(root, "show", checked_sha(sha) + ":" + path)
    if len(raw) > 32 * 1024 * 1024:
        raise ValueError("Git blob exceeds size limit")
    return parse_catalog(raw) if path == "skills.json" else json.loads(raw)


def candidate_files(root, sha):
    files = {}
    listing = git(root, "ls-tree", "-r", "--name-only", "-z", checked_sha(sha)).decode("utf-8")
    for name in listing.split("\0"):
        if name in ("skills.json", "README.md", "evidence/revisions.json") or name.startswith(
                ("docs/categories/", "evidence/index/")):
            files[name] = git(root, "show", sha + ":" + name).decode("utf-8")
    if not {"skills.json", "README.md", "evidence/revisions.json"} <= files.keys():
        raise ValueError("Candidate is missing generated catalog files")
    return files


def reconstruct(root, request, metadata, contributor):
    request = canonical_request(request)
    if "candidate_sha" not in request:
        raise ValueError("Published candidate SHA required")
    if request.get("candidate_pr") is None:
        raise ValueError("Published candidate PR required")
    if "observed_on" not in request:
        raise ValueError("Observation date required")
    today = request["observed_on"]
    ancestor, current, _ = reconcile_git(
        root, request["base_sha"], request["original_head_sha"], today)
    original_catalog = git_json(root, request["original_head_sha"], "skills.json")
    original_ids = plan(git_json(root, ancestor, "skills.json"),
                        original_catalog,
                        base_sha=ancestor, head_sha=request["original_head_sha"],
                        observed_on=today)["skill_ids"]
    candidate_sha = request["candidate_sha"]
    parents = git(root, "rev-list", "--parents", "-n", "1", candidate_sha).decode("ascii").split()
    changed = git(root, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z",
                  candidate_diff_base(parents), candidate_sha)
    previous_files = candidate_files(root, candidate_sha)
    candidate_catalog = git_json(root, candidate_sha, "skills.json")
    require_original_pins(original_catalog, candidate_catalog, original_ids)
    candidate_revisions = git_json(root, candidate_sha, "evidence/revisions.json")
    main_revisions = git_json(root, request["base_sha"], "evidence/revisions.json")
    known = {record["skill_id"] for record in main_revisions["records"]}
    new_revisions = {"schema_version": candidate_revisions["schema_version"],
                     "records": [record for record in candidate_revisions["records"]
                                 if record["skill_id"] not in known]}
    live = {"base_sha": metadata["base_sha"], "original_head_sha": metadata["head_sha"],
            "contributor": contributor, "original_open": True, "candidate_sha": candidate_sha}
    if request.get("candidate_pr") is not None:
        candidate_meta = live_metadata(REPO, request["candidate_pr"])
        require_maintainer_candidate(request["original_pr"], REPO, candidate_meta)
        live["candidate_pr"] = request["candidate_pr"]
        live["candidate_open"] = True
        if candidate_meta["head_sha"] != candidate_sha:
            raise ValueError("Candidate revision changed")
    quota = SharedQuotaGuard()
    transport = BoundedRequests(
        lambda path: quota.request(github_json, path),
        request_budget=200, time_budget_seconds=120, retries=2)
    patched, skill_ids = revised_catalog(
        current, candidate_catalog, request, original_ids)
    reviews = inspect_revised_skills(
        patched, skill_ids, candidate_revisions["records"], transport)
    result = prepare_revision(
        request, live=live, base_catalog=current, candidate_catalog=candidate_catalog,
        previous_files=previous_files, metrics=git_json(root, request["base_sha"], "metrics.json"),
        main_revisions=main_revisions, candidate_revisions=new_revisions,
        evaluations=git_json(root, request["base_sha"], "evidence/evaluations.json"),
        requirements=git_json(root, request["base_sha"], "evidence/requirements.json"),
        changed_paths=changed, metadata=metadata, observed_on=today,
        original_skill_ids=original_ids, reviews=reviews)
    result["revisions"] = registry_only({
        "schema_version": new_revisions["schema_version"],
        "records": new_revisions["records"]})
    result["ancestor_sha"] = ancestor
    return result


def contributor_login(repository, number, request=gh_request):
    obj = request("/repos/" + repository + "/pulls/" + str(number))
    login = (obj.get("user") or {}).get("login")
    if obj.get("number") != number or obj.get("state") != "open" or not isinstance(login, str):
        raise ValueError("Original contribution is not open")
    return login


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("reproduce", "publish"))
    parser.add_argument("--checkout", type=Path, default=Path("."))
    args = parser.parse_args()
    if not owner_context(os.environ):
        parser.error("Explicit repository owner dispatch required")
    request = load_request(os.environ["REVISION_REQUEST"])
    approved = require_digest(os.environ["APPROVED_DIGEST"])
    if request["original_pr"] != int(os.environ["PR_NUMBER"]):
        parser.error("Revision request PR mismatch")
    metadata = live_metadata(REPO, request["original_pr"])
    if metadata["base_sha"] != os.environ["GITHUB_SHA"] or metadata["base_sha"] != request["base_sha"]:
        parser.error("Trusted main changed")
    if metadata["head_sha"] != request["original_head_sha"]:
        parser.error("Original contribution HEAD changed")
    root = args.checkout.resolve()
    if git(root, "rev-parse", "HEAD").decode("ascii").strip() != metadata["base_sha"]:
        parser.error("Unexpected checkout")
    git(root, "fetch", "--no-tags", "--no-recurse-submodules", "origin",
        f"refs/pull/{request['original_pr']}/head")
    if git(root, "rev-parse", "FETCH_HEAD").decode("ascii").strip() != request["original_head_sha"]:
        parser.error("Submitted head moved")
    if request.get("candidate_pr") is None or "candidate_sha" not in request:
        parser.error("Published candidate PR and SHA required")
    candidate_meta = live_metadata(REPO, request["candidate_pr"])
    require_maintainer_candidate(request["original_pr"], REPO, candidate_meta)
    if candidate_meta["head_sha"] != request["candidate_sha"]:
        parser.error("Candidate revision changed")
    git(root, "fetch", "--no-tags", "--no-recurse-submodules", "origin",
        f"refs/pull/{request['candidate_pr']}/head")
    if git(root, "rev-parse", "FETCH_HEAD").decode("ascii").strip() != request["candidate_sha"]:
        parser.error("Candidate revision changed")
    ancestry = subprocess.run(
        ["git", "--no-replace-objects", "merge-base", "--is-ancestor",
         request["original_head_sha"], request["candidate_sha"]],
        cwd=root, capture_output=True, timeout=60)
    if ancestry.returncode != 0:
        parser.error("Candidate is not descended from the original contribution")
    contributor = contributor_login(REPO, request["original_pr"])
    result = reconstruct(root, request, metadata, contributor)
    if result["decision_digest"] != approved:
        parser.error("Reviewed digest changed; inspect the new receipt")
    if bind_payload(result["approval_payload"], REPO, request["original_pr"],
                    metadata, "maintainer") != approved:
        parser.error("Live approval context changed")
    if args.mode == "reproduce":
        handoff = {"pr": request["original_pr"], "payload": result["approval_payload"],
                   "request": request, "revisions": result["revisions"],
                   "patch_sha256": patch_digest(request["patch"])}
        encoded = json.dumps(handoff, ensure_ascii=True, separators=(",", ":"))
        if len(encoded.encode("ascii")) > 64 * 1024:
            parser.error("Revision handoff exceeds budget")
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write("handoff=" + encoded + "\n")
            stream.write("decision=" + approved + "\n")
            stream.write("patch=" + patch_digest(request["patch"]) + "\n")
        print(json.dumps({"decision_digest": approved, "publication_authorized": False,
                          "merge_authorized": False, "candidate_sha256": digest(result["files"])},
                         sort_keys=True))
        return 0

    def identities(pr):
        live = live_metadata(REPO, pr)
        if live != metadata:
            raise ValueError("Publication context changed")
        return live["base_sha"], live["head_sha"]
    remote = "https://github.com/" + REPO + ".git"
    backend = GitBackend(root, identities, lambda _: remote, remote)
    branch = revision_branch(request["original_pr"], request["original_head_sha"],
                             request["base_sha"], patch_digest(request["patch"]))
    route = publication_plan(
        pr_number=request["original_pr"], base_sha=request["base_sha"],
        head_sha=request["original_head_sha"], current_base_sha=metadata["base_sha"],
        current_head_sha=metadata["head_sha"], fork_repository=metadata["fork_repository"],
        fork_branch=metadata["fork_branch"], fork_write_authorized=False, owner_approved=True,
        report=result["report"])
    if route["status"] != "maintainer_candidate":
        print(json.dumps(dict(route, merge_authorized=False), sort_keys=True))
        return 1
    route = dict(route, branch=branch)
    published = publish_candidate(route, result["files"], backend)
    if published["status"] == "candidate_published":
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write("candidate=" + checked_sha(published["commit"]) + "\n")
            stream.write("original_head=" + request["original_head_sha"] + "\n")
            stream.write("branch=" + branch + "\n")
            stream.write("report_hash=" + result["approval_payload"]["report_sha256"] + "\n")
    print(json.dumps(dict(published, merge_authorized=False), sort_keys=True))
    return 0 if published["status"] == "candidate_published" else 1


if __name__ == "__main__":
    raise SystemExit(main())
