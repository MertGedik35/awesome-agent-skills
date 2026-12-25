"""Trusted policy runner for planning, receipts, and the separate merge gate."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .intake_github import current_main, live_metadata
from .intake_policy import (
    REPO, REQUIRED_JOBS, authorize_merge, authorize_publication, load_policy,
    plan_originals, policy_active, policy_digest, policy_merge_context,
    publication_context, receipt)
from .intake_publication import maintainer_branch
from .intake_refresh import stale
from .intake_review_candidate import (
    JOBS, PREFIX, api, catalog_runs, live, native_ci, verify_jobs, verify_tree)
from .revision_source import checked_sha


def gh_json(args):
    result = subprocess.run(["gh", *args], capture_output=True, check=True, timeout=60)
    if len(result.stdout) > 4 * 1024 * 1024:
        raise ValueError("GitHub response exceeds limit")
    return json.loads(result.stdout) if result.stdout.strip() else None


def merged_originals(rows):
    found = set()
    for pr in rows:
        ref = ((pr.get("head") or {}).get("ref") or "")
        match = re.match(r"maintainer/intake-([1-9][0-9]{0,9})-", ref)
        if match and pr.get("merged_at"):
            found.add(int(match[1]))
    return found


def list_open_and_recent():
    rows = []
    for state in ("open", "closed"):
        for page in range(1, 6):
            batch = api(PREFIX + "/pulls", fields={
                "state": state, "base": "main", "per_page": 100, "page": page})
            if not isinstance(batch, list) or len(batch) > 100:
                raise ValueError("Invalid PR listing")
            rows.extend(batch)
            if len(batch) < 100:
                break
        else:
            raise ValueError("PR listing exceeded bound")
    return rows


def write_output(**values):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as stream:
        for key, value in values.items():
            stream.write(f"{key}={value}\n")


def write_receipt(payload, name):
    target = Path(os.environ["RUNNER_TEMP"]) / name
    target.write_text(json.dumps(payload, sort_keys=True) + "\n", encoding="utf-8")
    return target


def load_runner_json(name):
    return json.loads((Path(os.environ["RUNNER_TEMP"]) / name).read_text(encoding="utf-8"))


def cmd_plan():
    policy = load_policy()
    digest = policy_digest()
    if os.environ.get("GITHUB_SHA") and current_main(REPO) != os.environ["GITHUB_SHA"]:
        raise ValueError("Superseded main")
    rows = list_open_and_recent()
    open_rows = [pr for pr in rows if pr.get("state") == "open"]
    chosen = plan_originals(open_rows, policy, merged_originals=merged_originals(rows))
    write_output(matrix=json.dumps({"include": chosen}, separators=(",", ":")),
                 count=str(len(chosen)), policy_sha256=digest,
                 policy_active=str(policy_active(policy, gate="publication")).lower())
    print(json.dumps({"planned": chosen, "policy_sha256": digest,
                      "publication_authorized": False, "merge_authorized": False},
                     sort_keys=True))
    return 0


def cmd_authorize_publication():
    if publication_context(os.environ) != "policy":
        raise ValueError("Policy publication gate required")
    policy = load_policy()
    digest = policy_digest()
    number = int(os.environ["PR_NUMBER"])
    metadata = live_metadata(REPO, number)
    if metadata["base_sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError("Trusted main changed")
    inspection, bundle = load_runner_json("intake.json"), load_runner_json("approval.json")
    if inspection["report"] != bundle["report"]:
        raise ValueError("Inspection identity mismatch")
    approved = bundle["decision_digest"]
    result = authorize_publication(
        policy=policy, policy_sha256=digest, report=bundle["report"], files=bundle["files"],
        repository=REPO, number=number, metadata=metadata, approved_digest=approved)
    write_receipt(result, "intake-policy-receipt.json")
    write_output(authorized=str(result["authorized"]).lower(),
                 digest=approved if result["authorized"] else "",
                 acceptance_class=result["acceptance_class"],
                 policy_sha256=digest,
                 publication_receipt=json.dumps(result, separators=(",", ":"), sort_keys=True))
    print(json.dumps(result, sort_keys=True))
    return 0


def cmd_record_blocked():
    if publication_context(os.environ) != "policy":
        raise ValueError("Policy publication gate required")
    policy = load_policy()
    digest = policy_digest()
    number = int(os.environ["PR_NUMBER"])
    metadata = live_metadata(REPO, number)
    decision = {}
    path = Path(os.environ["RUNNER_TEMP"]) / "intake-decision.json"
    if path.is_file():
        decision = json.loads(path.read_text(encoding="utf-8"))
    klass = decision.get("acceptance_class") if decision.get("acceptance_class") in (
        "blocked", "exceptional", "elevated", "routine") else "blocked"
    result = receipt(
        gate="publication", authorized=False, reasons=["inspection_blocked"],
        policy=policy, policy_sha256=digest, pr=number,
        base=metadata["base_sha"], head=metadata["head_sha"],
        acceptance_class=klass if klass == "blocked" else "blocked")
    write_receipt(result, "intake-policy-receipt.json")
    write_output(authorized="false", digest="", acceptance_class="blocked",
                 policy_sha256=digest)
    print(json.dumps(result, sort_keys=True))
    return 0


def _job_rows(run_id):
    return api(PREFIX + f"/actions/runs/{run_id}/jobs", fields={"per_page": 100})["jobs"]


def cmd_authorize_merge():
    if not policy_merge_context(os.environ):
        raise ValueError("Policy merge gate required")
    if set(JOBS) != set(REQUIRED_JOBS):
        raise ValueError("CI job identity drift")
    policy = load_policy()
    digest = policy_digest()
    number = int(os.environ["PR_NUMBER"])
    candidate = checked_sha(os.environ["CANDIDATE"])
    candidate_pr = int(os.environ["CANDIDATE_PR"])
    metadata = live_metadata(REPO, number)
    if metadata["base_sha"] != os.environ["GITHUB_SHA"]:
        raise ValueError("Trusted main changed")
    inspection = load_runner_json("intake.json")
    publication = json.loads(os.environ["PUBLICATION_RECEIPT"])
    branch = maintainer_branch(number, metadata["head_sha"], metadata["base_sha"])
    live(number, metadata["base_sha"], metadata["head_sha"], candidate, branch)
    runs = catalog_runs(branch, candidate)
    ci_jobs = []
    if len(runs) == 1 and runs[0].get("conclusion") == "success":
        verify_jobs(runs[0], api)
        ci_jobs = _job_rows(runs[0]["id"])
    native_jobs = []
    try:
        native_ci(candidate_pr, branch, candidate,
                  lambda: live(number, metadata["base_sha"], metadata["head_sha"],
                               candidate, branch))
        data = api(PREFIX + "/actions/workflows/catalog.yml/runs", fields={
            "event": "pull_request", "head_sha": candidate, "per_page": 100})
        matches = [row for row in data["workflow_runs"]
                   if row.get("head_sha") == candidate and row.get("head_branch") == branch]
        if len(matches) == 1:
            native_jobs = _job_rows(matches[0]["id"])
    except Exception:
        native_jobs = []
    result = authorize_merge(
        policy=policy, policy_sha256=digest, publication=publication,
        report=inspection["report"], metadata=metadata, number=number,
        candidate=candidate, candidate_pr=candidate_pr, ci_jobs=ci_jobs,
        native_jobs=native_jobs)
    write_receipt(result, "intake-policy-merge-receipt.json")
    write_output(authorized=str(result["authorized"]).lower(),
                 candidate_pr=str(candidate_pr), candidate=candidate,
                 policy_sha256=digest)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["authorized"] else 1


def cmd_merge():
    if not policy_merge_context(os.environ):
        raise ValueError("Policy merge gate required")
    policy = load_policy()
    digest = policy_digest()
    if not policy_active(policy, gate="merge"):
        raise ValueError("Policy merge disabled")
    receipt_payload = json.loads(Path(os.environ["RUNNER_TEMP"],
                                      "intake-policy-merge-receipt.json").read_text(encoding="utf-8"))
    if (receipt_payload.get("gate") != "merge" or receipt_payload.get("authorized") is not True
            or receipt_payload.get("merge_authorized") is not True
            or receipt_payload.get("policy_sha256") != digest
            or receipt_payload.get("publication_authorized") is not False):
        raise ValueError("Merge receipt is not authorizing")
    number = int(receipt_payload["pr"])
    candidate_pr = int(receipt_payload["candidate_pr"])
    candidate = checked_sha(receipt_payload["candidate"])
    metadata = live_metadata(REPO, number)
    if (metadata["base_sha"], metadata["head_sha"]) != (
            receipt_payload["base_sha"], receipt_payload["head_sha"]):
        raise ValueError("Original or main moved; new approval required")
    if current_main(REPO) != os.environ["GITHUB_SHA"]:
        raise ValueError("Trusted main changed")
    branch = maintainer_branch(number, metadata["head_sha"], metadata["base_sha"])
    live(number, metadata["base_sha"], metadata["head_sha"], candidate, branch)
    verify_tree(number, metadata["base_sha"], metadata["head_sha"], candidate, branch)
    pr = gh_json(["api", "--hostname", "github.com", "--method", "GET",
                  f"/repos/{REPO}/pulls/{candidate_pr}"])
    if pr.get("merged_at"):
        print(json.dumps({"status": "already_merged", "pr": candidate_pr,
                          "merge_authorized": True}, sort_keys=True))
        return 0
    if (pr.get("number") != candidate_pr or pr.get("state") != "open"
            or pr["head"]["sha"] != candidate or pr["head"]["ref"] != branch
            or pr["base"]["ref"] != "main"):
        raise ValueError("Candidate PR identity changed")
    if (current_main(REPO) != metadata["base_sha"] or load_policy() != policy
            or policy_digest() != digest or not policy_active(load_policy(), gate="merge")):
        raise ValueError("Policy or main changed before merge")
    if pr.get("draft") is True:
        subprocess.run(["gh", "pr", "ready", str(candidate_pr), "--repo", REPO],
                       check=True, timeout=30)
    subprocess.run(["gh", "pr", "merge", str(candidate_pr), "--repo", REPO,
                    "--merge", "--match-head-commit", candidate],
                   check=True, timeout=60)
    merged = gh_json(["api", "--hostname", "github.com", "--method", "GET",
                      f"/repos/{REPO}/pulls/{candidate_pr}"])
    if not merged.get("merged_at") or merged["head"]["sha"] != candidate:
        raise ValueError("Merge was not confirmed")
    print(json.dumps({"status": "merged", "pr": candidate_pr, "candidate": candidate,
                      "original_pr": number, "merge_authorized": True,
                      "original_closed_by_automation": False}, sort_keys=True))
    return 0


def stale_supersede():
    """Return a unique stale draft number for the current original, else empty."""
    number = int(os.environ["PR_NUMBER"])
    metadata = live_metadata(REPO, number)
    found = []
    for page in range(1, 6):
        batch = api(PREFIX + "/pulls", fields={
            "state": "open", "base": "main", "per_page": 100, "page": page})
        if not isinstance(batch, list):
            raise ValueError("Invalid PR listing")
        for pr in batch:
            if stale(pr, number, metadata["head_sha"], metadata["base_sha"]):
                found.append(pr["number"])
        if len(batch) < 100:
            break
    if len(found) > 1:
        raise ValueError("Ambiguous stale drafts")
    value = str(found[0]) if found else ""
    if value and not re.fullmatch(r"[1-9][0-9]{0,9}", value):
        raise ValueError("Invalid stale draft")
    write_output(supersede_pr=value)
    print(json.dumps({"supersede_pr": value or None, "merge_authorized": False}))
    return 0


HANDOFF_FIELDS = {"pr", "head", "digest", "registry", "decision", "receipt", "supersede_pr"}


def handoff_dir():
    path = Path(os.environ["RUNNER_TEMP"]) / "policy-handoffs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def cmd_save_handoff():
    if publication_context(os.environ) != "policy":
        raise ValueError("Policy publication gate required")
    number = int(os.environ["PR_NUMBER"])
    receipt = load_runner_json("intake-policy-receipt.json")
    if receipt.get("authorized") is not True or receipt.get("pr") != number:
        raise ValueError("Publication receipt is not authorizing")
    payload = {
        "pr": number,
        "head": checked_sha(os.environ["EXPECTED_HEAD"]),
        "digest": os.environ["APPROVED_DIGEST"],
        "registry": os.environ["APPROVED_REGISTRY"],
        "decision": os.environ["DECISION_SUMMARY"],
        "receipt": receipt,
        "supersede_pr": os.environ.get("SUPERSEDE_PR", ""),
    }
    if set(payload) != HANDOFF_FIELDS:
        raise ValueError("Unexpected handoff fields")
    target = handoff_dir() / f"p{number}.json"
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    if len(encoded.encode("utf-8")) > 96 * 1024:
        raise ValueError("Policy handoff exceeds budget")
    target.write_text(encoded + "\n", encoding="utf-8")
    print(json.dumps({"saved": number, "merge_authorized": False}))
    return 0


def _load_handoffs():
    root = Path(os.environ["RUNNER_TEMP"]) / "policy-handoffs"
    if not root.is_dir():
        return []
    rows = []
    for path in sorted(root.glob("p*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if set(payload) != HANDOFF_FIELDS or type(payload["pr"]) is not int:
            raise ValueError("Invalid policy handoff")
        rows.append(payload)
    return rows


def cmd_publish_batch():
    if publication_context(os.environ) != "policy":
        raise ValueError("Policy publication gate required")
    policy = load_policy()
    digest = policy_digest()
    if not policy_active(policy, gate="publication"):
        raise ValueError("Policy publication disabled")
    published = []
    for payload in _load_handoffs():
        receipt = payload.get("receipt") or {}
        if (receipt.get("authorized") is not True or receipt.get("policy_sha256") != digest
                or receipt.get("pr") != payload["pr"] or payload["pr"] in policy["revoked_prs"]
                or payload["digest"] in policy["revoked_digests"]):
            raise ValueError("Publication handoff is no longer authorized")
        env = os.environ.copy()
        env.pop("GITHUB_OUTPUT", None)
        env["PR_NUMBER"] = str(payload["pr"])
        env["APPROVED_DIGEST"] = payload["digest"]
        env["APPROVED_REGISTRY"] = payload["registry"]
        result = subprocess.run(
            [sys.executable, "-m", "scripts.intake_workflow_publish", "publish"],
            env=env, check=False, capture_output=True, timeout=180)
        sys.stdout.write(result.stdout.decode("utf-8", "replace"))
        sys.stderr.write(result.stderr.decode("utf-8", "replace"))
        if result.returncode != 0:
            raise ValueError("Candidate publication failed closed")
        body = json.loads(result.stdout.decode("utf-8").strip().splitlines()[-1])
        if body.get("status") != "candidate_published" or body.get("merge_authorized") is not False:
            raise ValueError("Publication did not remain merge-unauthorized")
        published.append({
            "pr": payload["pr"],
            "head": payload["head"],
            "candidate": checked_sha(body["commit"]),
            "report_hash": payload["decision"] and json.loads(payload["decision"])["report_sha256"],
            "decision": payload["decision"],
            "receipt": payload["receipt"],
            "supersede_pr": payload["supersede_pr"],
        })
    target = Path(os.environ["RUNNER_TEMP"]) / "policy-published.json"
    target.write_text(json.dumps(published, sort_keys=True) + "\n", encoding="utf-8")
    write_output(count=str(len(published)))
    print(json.dumps({"published": [row["pr"] for row in published],
                      "merge_authorized": False}, sort_keys=True))
    return 0


def cmd_review_batch():
    if publication_context(os.environ) != "policy":
        raise ValueError("Policy publication gate required")
    if not policy_active(load_policy(), gate="publication"):
        raise ValueError("Policy publication disabled")
    published = json.loads((Path(os.environ["RUNNER_TEMP"]) / "policy-published.json")
                           .read_text(encoding="utf-8"))
    reviewed = []
    for row in published:
        env = os.environ.copy()
        env.pop("GITHUB_OUTPUT", None)
        env["PR_NUMBER"] = str(row["pr"])
        env["ORIGINAL_HEAD"] = row["head"]
        env["CANDIDATE"] = row["candidate"]
        env["DECISION_SUMMARY"] = row["decision"]
        env["REPORT_HASH"] = row["report_hash"]
        env["SUPERSEDE_PR"] = row.get("supersede_pr") or ""
        result = subprocess.run(
            [sys.executable, "-m", "scripts.intake_review_candidate"],
            env=env, check=False, capture_output=True, timeout=2400)
        sys.stdout.write(result.stdout.decode("utf-8", "replace"))
        sys.stderr.write(result.stderr.decode("utf-8", "replace"))
        if result.returncode != 0:
            raise ValueError("Candidate review failed closed")
        lines = [json.loads(line) for line in result.stdout.decode("utf-8").splitlines()
                 if line.startswith("{")]
        final = [item for item in lines if item.get("status") == "candidate_ci_verified"]
        if not final or final[-1].get("merge_authorized") is not False:
            raise ValueError("Review did not verify CI without merge authorization")
        reviewed.append({
            "pr": row["pr"],
            "head": row["head"],
            "candidate": row["candidate"],
            "candidate_pr": final[-1]["pr"],
            "receipt": row["receipt"],
        })
    target = Path(os.environ["RUNNER_TEMP"]) / "policy-reviewed.json"
    target.write_text(json.dumps(reviewed, sort_keys=True) + "\n", encoding="utf-8")
    write_output(count=str(len(reviewed)))
    print(json.dumps({"reviewed": [row["pr"] for row in reviewed],
                      "merge_authorized": False}, sort_keys=True))
    return 0


def cmd_select_merge():
    if not policy_merge_context(os.environ):
        raise ValueError("Policy merge gate required")
    reviewed = json.loads((Path(os.environ["RUNNER_TEMP"]) / "policy-reviewed.json")
                          .read_text(encoding="utf-8"))
    if not reviewed:
        write_output(selected="false")
        return 0
    chosen = sorted(reviewed, key=lambda row: row["pr"])[0]
    write_output(selected="true", pr_number=str(chosen["pr"]),
                 expected_head=chosen["head"], candidate=chosen["candidate"],
                 candidate_pr=str(chosen["candidate_pr"]),
                 publication_receipt=json.dumps(chosen["receipt"], separators=(",", ":"),
                                                sort_keys=True))
    print(json.dumps({"selected": chosen["pr"], "merge_authorized": False}, sort_keys=True))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=(
        "plan", "authorize-publication", "authorize-merge", "merge", "supersede",
        "save-handoff", "publish-batch", "review-batch", "select-merge",
        "record-blocked"))
    args = parser.parse_args()
    modes = {
        "plan": cmd_plan,
        "authorize-publication": cmd_authorize_publication,
        "authorize-merge": cmd_authorize_merge,
        "merge": cmd_merge,
        "supersede": stale_supersede,
        "save-handoff": cmd_save_handoff,
        "publish-batch": cmd_publish_batch,
        "review-batch": cmd_review_batch,
        "select-merge": cmd_select_merge,
        "record-blocked": cmd_record_blocked,
    }
    return modes[args.mode]()


if __name__ == "__main__":
    raise SystemExit(main())
