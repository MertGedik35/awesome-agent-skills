"""Prepare an approval bundle locally; never publish implicitly."""
import argparse
import json
import subprocess
import os
from pathlib import Path
from .intake_finalize import prepare_candidate
from .intake_github import pr_metadata
from .intake_bound_approval import bound_approval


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
    def base_load(path):
        raw = subprocess.run(["git", "show", metadata["base_sha"] + ":" + path],
                             cwd=root, capture_output=True, check=True, timeout=30).stdout
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("Base registry exceeds size limit")
        return json.loads(raw)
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
