"""Prepare an approval bundle locally; never publish implicitly."""
import argparse
from copy import deepcopy
import json
import subprocess
import os
from pathlib import Path
from .intake_finalize import prepare_candidate
from .intake_github import pr_metadata
from .intake_bound_approval import bound_approval
from .contributor_intake import plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--base-directory", type=Path, required=True)
    parser.add_argument("--route", choices=("fork", "maintainer"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    bundle = load(args.bundle)
    report = bundle["report"]
    metadata = pr_metadata(args.repository, args.pr)
    if any(report[key] != metadata[key] for key in ("base_sha", "head_sha")):
        parser.error("Stale inspection")
    root = args.base_directory.resolve()
    def git_load(sha, path):
        raw = subprocess.run(["git", "show", sha + ":" + path],
                             cwd=root, capture_output=True, check=True, timeout=30).stdout
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("Base registry exceeds size limit")
        return json.loads(raw)
    def base_load(path):
        return git_load(metadata["base_sha"], path)
    base_catalog = base_load("skills.json")
    submitted = git_load(metadata["head_sha"], "skills.json")
    delta = plan(base_catalog, submitted, base_sha=metadata["base_sha"],
                 head_sha=metadata["head_sha"], observed_on=report["observed_on"])
    if delta["skill_ids"] != report["skill_ids"]:
        parser.error("Inspection does not match submitted catalog")
    candidate_delta = plan(base_catalog, bundle["candidate"], base_sha=metadata["base_sha"],
                           head_sha=metadata["head_sha"], observed_on=report["observed_on"])
    if candidate_delta["skill_ids"] != delta["skill_ids"]:
        parser.error("Candidate does not match submitted skill identities")
    expected = deepcopy(submitted)
    observed = {record["skill_id"] for record in bundle["revisions"]["records"]}
    if observed != set(delta["skill_ids"]):
        parser.error("Incomplete revision evidence")
    for skill in expected["skills"]:
        if skill["id"] in observed:
            skill["source"]["verified_on"] = report["observed_on"]
    if expected != bundle["candidate"]:
        parser.error("Candidate contains changes beyond observed verification dates")
    # Schema validation is mandatory for maintainers, not catalog consumers.
    from jsonschema import validators
    schema = base_load("catalog.schema.json")
    validator = validators.validator_for(schema)
    validator.check_schema(schema)
    if not validator(schema).is_valid(bundle["candidate"]):
        parser.error("Candidate catalog schema validation failed")
    files, approval = prepare_candidate(report, bundle["candidate"],
        base_load("metrics.json"), base_load("evidence/revisions.json"),
        bundle["revisions"], base_load("evidence/evaluations.json"),
        base_load("evidence/requirements.json"))
    decision = bound_approval(report, files, args.repository, args.pr, metadata, args.route)
    with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as stream:
        json.dump({"report": report, "files": files, "approval_payload": approval,
                   "repository": args.repository, "pr": args.pr,
                   "route": args.route, "decision_digest": decision}, stream, ensure_ascii=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
