"""Prepare an approval bundle locally; never publish implicitly."""
import argparse
import json
from pathlib import Path
from .intake_finalize import prepare_candidate
from .intake_github import pr_metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--base-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    bundle = load(args.bundle)
    report = bundle["report"]
    metadata = pr_metadata(args.repository, args.pr)
    if any(report[key] != metadata[key] for key in ("base_sha", "head_sha")):
        parser.error("Stale inspection")
    # The base directory must be an independently verified trusted snapshot.
    root = args.base_directory
    files, approval = prepare_candidate(report, bundle["candidate"],
        load(root / "metrics.json"), load(root / "evidence/revisions.json"),
        bundle["revisions"], load(root / "evidence/evaluations.json"),
        load(root / "evidence/requirements.json"))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"report": report, "files": files, "approval_payload": approval,
                   "repository": args.repository, "pr": args.pr}, stream, ensure_ascii=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
