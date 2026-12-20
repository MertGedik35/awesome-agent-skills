"""Open/reuse a draft maintainer PR and dispatch catalog CI for an approved candidate.

Only trusted main executes this script. No merge, close, contributor message,
or fork writes are supported. Failed or ambiguous operations stop for review.
"""
import json
import os
import subprocess
import time

from .intake_changed_paths import generated_only_delta
from .intake_github import live_metadata, gh_request
from .intake_publication import maintainer_branch
from .intake_reconcile import reconcile
from .intake_workflow_publish import owner_context, REPO
from .revision_source import checked_sha

PREFIX = "/repos/" + REPO
WORKFLOW = PREFIX + "/actions/workflows/catalog.yml"
JOBS = {"validate (3.10)", "validate (3.12)", "validate-windows"}


def api(path, *, fields=None, body=None):
    if not path.startswith(PREFIX + "/") or any(c in path for c in "\r\n?#\\"):
        raise ValueError("Invalid repository endpoint")
    cmd = ["gh", "api", "--hostname", "github.com", "--method",
           "POST" if body is not None else "GET", path]
    for key, value in (fields or {}).items():
        cmd += ["-f", f"{key}={value}"]
    if body is not None:
        cmd += ["--input", "-"]
    response = subprocess.run(cmd, input=None if body is None else json.dumps(body).encode(),
                              capture_output=True, check=True, timeout=30)
    if len(response.stdout) > 4 * 1024 * 1024:
        raise ValueError("API response exceeds limit")
    return json.loads(response.stdout) if response.stdout.strip() else None


def history(request=api):
    # Bounded, page-by-page authoritative history; no eventually consistent search.
    for page in range(1, 101):
        rows = request(PREFIX + "/pulls", fields={"state": "all", "per_page": 100, "page": page, "sort": "created", "direction": "asc"})
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("Invalid PR history")
        yield from rows
        if len(rows) < 100:
            return
    raise ValueError("PR history limit exceeded; manual reconciliation required")


def git(*args):
    return subprocess.run(["git", "--no-replace-objects", *args], check=True,
                          capture_output=True, timeout=60).stdout


def verify_tree(number, base, head, candidate, branch):
    if git("rev-parse", "HEAD").decode().strip() != base:
        raise ValueError("Unexpected trusted checkout")
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin", "refs/heads/" + branch)
    if git("rev-parse", "FETCH_HEAD").decode().strip() != candidate:
        raise ValueError("Candidate ref moved")
    if git("rev-list", "--parents", "-n", "1", candidate).decode().split() != [candidate, base, head]:
        raise ValueError("Candidate ancestry mismatch")
    paths = git("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base, candidate)
    if not generated_only_delta(paths):
        raise ValueError("Unexpected candidate delta")
    raw = git("diff", "--no-ext-diff", "--no-renames", "--raw", "-z", base, candidate)
    records = raw.rstrip(b"\0").split(b"\0")
    if len(records) % 2 or len(records) != 2 * len(paths.rstrip(b"\0").split(b"\0")):
        raise ValueError("Unexpected diff records")
    for meta in records[::2]:
        old_mode, new_mode, _, _, action = meta.split()
        if new_mode != b"100644" or (old_mode, action) not in (
                (b":000000", b"A"), (b":100644", b"M")):
            raise ValueError("Unexpected file type or deletion")


def live(number, base, head, candidate, branch):
    meta = live_metadata(REPO, number)
    if (meta["base_sha"], meta["head_sha"]) != (base, head):
        raise ValueError("Original or main moved; new approval required")
    ref = gh_request(PREFIX + "/git/ref/heads/" + branch)
    if ref["ref"] != "refs/heads/" + branch or ref["object"]["sha"] != candidate or ref["object"]["type"] != "commit":
        raise ValueError("Candidate ref moved")


def draft(number, base, head, candidate, branch, request=api, check=live):
    def plan():
        alternatives = [pr for pr in history(request)
                        if pr["head"]["ref"].startswith(f"maintainer/intake-{number}-")]
        original = request(PREFIX + "/pulls/" + str(number))
        return reconcile(original, alternatives, repository=REPO, number=number,
                         approved_head=head, candidate_commit=candidate, approved_base=base)
    result = plan()
    check(number, base, head, candidate, branch)
    if result["status"] == "reuse_existing":
        return result["pr"]
    if result["status"] != "manual_creation_required":
        raise ValueError(result["status"])
    created = request(PREFIX + "/pulls", body={
        "title": f"Reviewed catalog candidate for contribution #{number}",
        "head": branch, "base": "main", "draft": True,
        "body": f"Maintainer-prepared candidate for original PR #{number}.\n\n"
                f"Original head: `{head}`\nApproved base: `{base}`\nCandidate: `{candidate}`\n\n"
                "Original PR remains open. Publication does not authorize merge. "
                "Catalog CI and explicit owner review are required.",
        "maintainer_can_modify": False})
    if not created or type(created.get("number")) is not int:
        raise ValueError("Draft creation could not be confirmed")
    check(number, base, head, candidate, branch)
    # Confirm the exact newly created PR and scan again before dispatch.
    result = plan()
    if result != {"status": "reuse_existing", "pr": created["number"], "merge_authorized": False}:
        raise ValueError("Draft reconciliation conflict")
    return created["number"]


def catalog_runs(branch, candidate, request=api):
    data = request(WORKFLOW + "/runs", fields={"branch": branch, "head_sha": candidate,
                                              "event": "workflow_dispatch", "per_page": 100})
    rows = data["workflow_runs"]
    if data["total_count"] != len(rows):
        raise ValueError("Ambiguous CI history")
    if any(row["head_sha"] != candidate or row["head_branch"] != branch
           or row["event"] != "workflow_dispatch" for row in rows):
        raise ValueError("Unexpected CI run identity")
    return sorted(rows, key=lambda row: row["id"])


def catalog_ci(branch, candidate, check, request=api, pause=time.sleep):
    rows = catalog_runs(branch, candidate, request)
    if not rows:
        check()
        request(WORKFLOW + "/dispatches", body={"ref": branch})
    for i in range(90):
        rows = catalog_runs(branch, candidate, request)
        if len(rows) > 1:
            raise ValueError("Multiple candidate CI runs; manual review required")
        if rows and rows[0]["status"] == "completed":
            run = rows[0]
            if run["conclusion"] != "success":
                raise ValueError("Candidate CI did not pass")
            data = request(PREFIX + f"/actions/runs/{run['id']}/jobs",
                           fields={"per_page": 100})
            jobs = data["jobs"]
            if (data["total_count"] != len(jobs) or len(jobs) != len(JOBS)
                    or {j["name"] for j in jobs} != JOBS
                    or any(j["conclusion"] != "success" for j in jobs)):
                raise ValueError("Incomplete required CI checks")
            check()
            return run["id"]
        if i < 89:
            pause(10)
    raise ValueError("CI not verified within deadline; resume after completion")


def main():
    if not owner_context(os.environ):
        raise ValueError("Explicit repository owner dispatch required")
    number = int(os.environ["PR_NUMBER"])
    base = checked_sha(os.environ["GITHUB_SHA"])
    head = checked_sha(os.environ["ORIGINAL_HEAD"])
    candidate = checked_sha(os.environ["CANDIDATE"])
    branch = maintainer_branch(number, head, base)
    verify_tree(number, base, head, candidate, branch)
    pr = draft(number, base, head, candidate, branch)
    print(json.dumps({"status": "review_pr_available", "pr": pr, "candidate": candidate,
                      "merge_authorized": False}), flush=True)
    run = catalog_ci(branch, candidate, lambda: live(number, base, head, candidate, branch))
    print(json.dumps({"status": "candidate_ci_verified", "pr": pr, "run": run,
                      "candidate": candidate, "merge_authorized": False}), flush=True)


if __name__ == "__main__":
    main()
