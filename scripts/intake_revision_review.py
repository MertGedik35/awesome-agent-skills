"""Create or reuse a revision draft and verify exact candidate CI. Never merge."""
import json
import os
from functools import partial

from .intake_publication import revision_branch
from .intake_review_candidate import (
    PREFIX, REPO, api, catalog_ci, live, native_ci, verify_tree, history)
from .intake_workflow_publish import owner_context
from .revision_source import checked_sha


def draft(number, base, head, candidate, branch, request=api, check=live):
    original = request(PREFIX + "/pulls/" + str(number))
    if original.get("number") != number or original.get("state") != "open":
        raise ValueError("Original contribution is not open")
    if original["head"]["sha"] != head:
        raise ValueError("Original contribution HEAD changed")
    matches = []
    for pr in history(request):
        if (pr["head"]["ref"] == branch
                and (pr.get("head") or {}).get("repo")
                and pr["head"]["repo"]["full_name"].lower() == REPO
                and pr.get("base", {}).get("ref") == "main"):
            matches.append(pr)
    check(number, base, head, candidate, branch)
    open_matches = [pr for pr in matches if pr["state"] == "open"]
    if len(open_matches) > 1:
        raise ValueError("Duplicate revision drafts")
    if open_matches:
        pr = open_matches[0]
        if pr["head"]["sha"] != candidate or not pr.get("draft"):
            raise ValueError("Existing revision draft mismatch")
        return pr["number"]
    created = request(PREFIX + "/pulls", body={
        "title": f"Revised catalog candidate for contribution #{number}",
        "head": branch, "base": "main", "draft": True,
        "body": f"Maintainer-revised candidate for original PR #{number}.\n\n"
                f"Original head: `{head}`\nApproved base: `{base}`\nCandidate: `{candidate}`\n\n"
                "Original PR remains open. Previous candidate approval is not reusable. "
                "Publication does not authorize merge. Catalog CI and explicit owner review are required.",
        "maintainer_can_modify": False})
    if not created or type(created.get("number")) is not int:
        raise ValueError("Draft creation could not be confirmed")
    check(number, base, head, candidate, branch)
    return created["number"]


def main():
    if not owner_context(os.environ):
        raise ValueError("Explicit repository owner dispatch required")
    number = int(os.environ["PR_NUMBER"])
    base = checked_sha(os.environ["GITHUB_SHA"])
    head = checked_sha(os.environ["ORIGINAL_HEAD"])
    candidate = checked_sha(os.environ["CANDIDATE"])
    branch = os.environ["CANDIDATE_BRANCH"]
    expected = revision_branch(number, head, base, os.environ["PATCH_SHA256"])
    if branch != expected:
        raise ValueError("Unexpected revision branch")
    creation_token = os.environ.pop("INTAKE_PR_TOKEN", "")
    verify_tree(number, base, head, candidate, branch)
    pr = draft(number, base, head, candidate, branch,
               request=partial(api, creation_token=creation_token))
    automatic = bool(creation_token)
    del creation_token
    print(json.dumps({"status": "review_pr_available", "pr": pr, "candidate": candidate,
                      "merge_authorized": False}), flush=True)
    try:
        run = catalog_ci(branch, candidate, lambda: live(number, base, head, candidate, branch))
        if automatic:
            native = native_ci(pr, branch, candidate, lambda: live(number, base, head, candidate, branch))
            print(json.dumps({"native_pr_ci_verified": native}))
        else:
            print("INTAKE_PR_TOKEN absent. Native PR CI requires manual verification.")
    except Exception:
        print(json.dumps({"status": "candidate_ci_not_verified", "merge_authorized": False}))
        raise
    print(json.dumps({"status": "candidate_ci_verified", "pr": pr, "run": run,
                      "candidate": candidate, "merge_authorized": False}), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
