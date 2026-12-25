"""Open/reuse a draft maintainer PR and dispatch catalog CI for an approved candidate.

Only trusted main executes this script. No merge, original PR closure, contributor message,
or fork writes are supported. Failed or ambiguous operations stop for review.
"""
from functools import partial
import json
import os
import subprocess
import re
import time

from .intake_changed_paths import generated_only_delta
from .intake_github import live_metadata, gh_request
from .intake_publication import maintainer_branch
from .intake_reconcile import reconcile
from .intake_refresh import stale
from .intake_policy import publication_context
from .intake_workflow_publish import REPO
from .revision_source import checked_sha
from .intake_review_report import START, END, format_report, replace_report, validate

PREFIX = "/repos/" + REPO
WORKFLOW = PREFIX + "/actions/workflows/catalog.yml"
JOBS = {"validate (3.10)", "validate (3.12)", "validate-windows"}


def api(path, *, fields=None, body=None, patch=False, creation_token=""):
    if not path.startswith(PREFIX + "/") or any(c in path for c in "\r\n?#\\"):
        raise ValueError("Invalid repository endpoint")
    if patch and (not re.fullmatch(re.escape(PREFIX) + r"/pulls/[1-9][0-9]*", path) or
                  not isinstance(body, dict) or (set(body) != {"body"} and body != {"state": "closed"})):
        raise ValueError("Unsupported PR update")
    cmd = ["gh", "api", "--hostname", "github.com", "--method",
           "PATCH" if patch else ("POST" if body is not None else "GET"), path]
    for key, value in (fields or {}).items():
        cmd += ["-f", f"{key}={value}"]
    if body is not None:
        cmd += ["--input", "-"]
    env = os.environ.copy()
    env.pop("INTAKE_PR_TOKEN", "")
    if creation_token and path == PREFIX + "/pulls" and not patch and isinstance(body, dict) and body.get("draft") is True:
        env["GH_TOKEN"] = creation_token
    response = subprocess.run(cmd, env=env, input=None if body is None else json.dumps(body).encode(),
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


def draft(number, base, head, candidate, branch, request=api, check=live, supersede=""):
    def plan(exclude=None):
        alternatives = [pr for pr in history(request)
                        if pr["head"]["ref"].startswith(f"maintainer/intake-{number}-")]
        original = request(PREFIX + "/pulls/" + str(number))
        return reconcile(original, [p for p in alternatives if p["number"] != exclude], repository=REPO, number=number,
                         approved_head=head, candidate_commit=candidate, approved_base=base)
    result = plan()
    check(number, base, head, candidate, branch)
    if result["status"] == "reuse_existing":
        return result["pr"]
    if supersede and result["status"] == "blocked_duplicate":
        if not re.fullmatch(r"[1-9][0-9]{0,9}", supersede) or int(supersede) == number:
            raise ValueError("Invalid replacement target")
        target = int(supersede)
        path = PREFIX + "/pulls/" + supersede
        old = request(path)
        if (old["number"] != target or old["state"] != "open"
                or not stale(old, number, head, base)
                or plan(target)["status"] != "manual_creation_required"):
            raise ValueError("Not a unique stale intake draft")
        check(number, base, head, candidate, branch)
        current = request(path)
        if (current["number"] != target or current["state"] != "open"
                or not stale(current, number, head, base)
                or current["body"] != old["body"]):
            raise ValueError("Stale draft changed")
        closed = request(path, body={"state": "closed"}, patch=True)
        if (closed["number"] != target or closed["state"] != "closed"
                or closed.get("merged_at", True) is not None):
            raise ValueError("Closure not confirmed")
        result = plan()
        check(number, base, head, candidate, branch)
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


def verify_jobs(run, request):
    data = request(PREFIX + f"/actions/runs/{run['id']}/jobs",
                   fields={"per_page": 100})
    jobs = data["jobs"]
    if (data["total_count"] != len(jobs) or len(jobs) != len(JOBS)
            or {j["name"] for j in jobs} != JOBS
            or any(j["conclusion"] != "success" for j in jobs)):
        raise ValueError("Incomplete required CI checks")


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
            verify_jobs(run, request)
            check()
            return run["id"]
        if i < 89:
            pause(10)
    raise ValueError("CI not verified within deadline; resume after completion")


def sync_report(pr, number, base, head, candidate, branch, summary, ci, run=None,
                request=api, check=live):
    if type(pr) is not int or pr < 1 or pr == number:
        raise ValueError("Unexpected review destination")
    path = PREFIX + "/pulls/" + str(pr)
    def exact(obj):
        if (obj.get("number") != pr or obj.get("state") != "open" or obj.get("draft") is not True
                or obj["head"]["ref"] != branch or obj["head"]["sha"] != candidate
                or obj["head"]["repo"]["full_name"].lower() != REPO
                or obj["base"]["ref"] != "main" or obj["base"]["repo"]["full_name"].lower() != REPO):
            raise ValueError("Review PR identity changed")
    check(number, base, head, candidate, branch)
    obj = request(path)
    exact(obj)
    old = obj["body"] or ""
    new = replace_report(old, format_report(summary, number, candidate, ci, run))
    if new == old or (ci == "pending" and START in old and END in old):
        return False
    check(number, base, head, candidate, branch)
    current = request(path)
    exact(current)
    if (current["body"] or "") != old:
        raise ValueError("PR body changed during update")
    result = request(path, body={"body": new}, patch=True)
    exact(result)
    if result["body"] != new:
        raise ValueError("Decision body update could not be confirmed")
    return True


def native_ci(pr, branch, candidate, check, request=api, pause=time.sleep):
    """Verify GitHub's own PR run independently of the dispatch run."""
    for attempt in range(60):
        data = request(WORKFLOW + "/runs", fields={
            "event": "pull_request", "head_sha": candidate, "per_page": 100})
        rows = data["workflow_runs"]
        if data["total_count"] != len(rows):
            raise ValueError("Incomplete PR CI history")
        matches = [row for row in rows if row["event"] == "pull_request"
                   and row["head_sha"] == candidate and row["head_branch"] == branch
                   and row["head_repository"]["full_name"].casefold() == REPO
                   and [p["number"] for p in row["pull_requests"]] == [pr]]
        if len(matches) > 1:
            raise ValueError("Ambiguous PR CI history")
        if matches and matches[0]["status"] == "completed":
            run = matches[0]
            obj = request(PREFIX + f"/pulls/{pr}")
            if (obj["number"] != pr or obj["state"] != "open" or not obj["draft"]
                    or obj["head"]["sha"] != candidate or obj["head"]["ref"] != branch
                    or obj["head"]["repo"]["full_name"].casefold() != REPO
                    or obj["base"]["ref"] != "main"
                    or obj["base"]["repo"]["full_name"].casefold() != REPO):
                raise ValueError("PR CI destination moved")
            if run["conclusion"] != "success":
                raise ValueError("PR CI: " + str(run["conclusion"]))
            verify_jobs(run, request)
            check()
            return run["id"]
        if attempt < 59:
            pause(10)
    raise ValueError("Native PR CI not verified")


def main():
    if publication_context(os.environ) is None:
        raise ValueError("Explicit owner dispatch or policy publication gate required")
    number = int(os.environ["PR_NUMBER"])
    base = checked_sha(os.environ["GITHUB_SHA"])
    head = checked_sha(os.environ["ORIGINAL_HEAD"])
    candidate = checked_sha(os.environ["CANDIDATE"])
    branch = maintainer_branch(number, head, base)
    summary = validate(json.loads(os.environ["DECISION_SUMMARY"]), base, head, os.environ["REPORT_HASH"])
    creation_token = os.environ.pop("INTAKE_PR_TOKEN", "")
    verify_tree(number, base, head, candidate, branch)
    pr = draft(number, base, head, candidate, branch,
               request=partial(api, creation_token=creation_token),
               supersede=os.environ.get("SUPERSEDE_PR", ""))
    automatic = bool(creation_token)
    del creation_token
    print(json.dumps({"status": "review_pr_available", "pr": pr, "candidate": candidate,
                      "merge_authorized": False}), flush=True)
    sync_report(pr, number, base, head, candidate, branch, summary, "pending")
    try:
        run = catalog_ci(branch, candidate, lambda: live(number, base, head, candidate, branch))
        if automatic:
            native = native_ci(pr, branch, candidate, lambda: live(number, base, head, candidate, branch))
            print(json.dumps({"native_pr_ci_verified": native}))
        else:
            print("INTAKE_PR_TOKEN absent. Native PR CI requires manual verification.")
    except Exception:
        sync_report(pr, number, base, head, candidate, branch, summary, "not_verified")
        raise
    sync_report(pr, number, base, head, candidate, branch, summary, "passed", run)
    print(json.dumps({"status": "candidate_ci_verified", "pr": pr, "run": run,
                      "candidate": candidate, "merge_authorized": False}), flush=True)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as stream:
            stream.write(f"pr={pr}\n")
            stream.write(f"candidate={candidate}\n")


if __name__ == "__main__":
    main()
