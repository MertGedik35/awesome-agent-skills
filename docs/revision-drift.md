# Monitor upstream revision drift

This is an optional maintainer operation. Catalog consumers still discover via the original URL and a single prompt, without Python, credentials or an installer.

The drift monitor compares observed moving refs against reviewed exact repository/path/commit/blob bindings in the pinned revision registry. Each distinct repository/ref is resolved once in a batch; if it resolves to the recorded immutable commit, the previously bound tree and blob are reused (no fresh tree availability check is implied). Changed commits are traversed by exact case-sensitive directory path, rejecting malformed/truncated objects, symlinks and inconsistent identity. Requests, including failures, are cached only within an invocation. Moving refs are never reused between invocations.

With the optional development dependencies installed, run the following commands from the repository root.

```bash
python -c "from pathlib import Path; Path('skill-drift').mkdir()"
python scripts/check_revision_drift.py --all --request-budget 800 --time-budget-seconds 1200 --report skill-drift/report.json --fail-on-change --output skill-drift/findings.json
```

`--skill ID` is still supported and repeatable. The output remains an array of per-skill findings; the optional separate report contains UTC batch times, counts, request/cache metrics, pause reason and deferred IDs. Report paths must be new files.

| Status | Meaning |
| --- | --- |
| unchanged | The moving ref resolves to the previously reviewed, exact bound commit. |
| commit_only | The ref moved; traversal found the same skill tree and manifest. |
| manifest_changed | The manifest differs (whether or not supporting files also changed). |
| directory_changed | The manifest is identical but the skill tree differs. |
| unavailable | The upstream request or object validation did not complete successfully; not proof of deletion. |
| baseline_unavailable | No exact reviewed binding for the current catalog pin/path; collect reviewed revisions first. |
| deferred | Work stopped because of request/time budget, rate limit or access/pause conditions. |

`complete` means every selected skill was observed; it can be true even when changes require review. An incomplete run exits nonzero. With `--fail-on-change`, a complete run also exits nonzero for manifest or directory changes. Commit-only changes do not by themselves fail the monitor. No change advances catalog pins automatically.

If the budget is reached, retain both outputs and select the deferred IDs in a subsequent batch:

```bash
python scripts/check_revision_drift.py --resume-from skill-drift/report.json --request-budget 800 --time-budget-seconds 1200 --report skill-drift/next-report.json --fail-on-change --output skill-drift/next-findings.json
```

A resume report selects IDs only; it does not supply trusted identity evidence or reuse old moving refs. Batches may observe different ref states at different times; do not present them as an atomic global snapshot. Retry unavailable entries explicitly with `--skill`; missing baselines require reviewed pinned collection. The time budget is soft, checked before new requests, and cannot interrupt an in-flight read.

The weekly read-only **Upstream availability and revision drift** workflow retains the independent current/pinned manifest availability check and publishes bounded full-catalog drift findings and diagnostics. The separate drift job runs independently even when the availability check reports findings. Incomplete audits and skill changes signal review via nonzero status; no write token, automatic pin update, issue creation, installation or upstream instruction execution is used. A scheduled main run on 2026-12-21 ([50812568480](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50812568480)) completed both jobs, retained `upstream-findings` and `upstream-revision-drift` artifacts, and exited nonzero because moving-ref skill changes required review. A later complete dispatch on 2026-12-25 ([51796257432](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/51796257432)) did the same for 242 catalog entries, with pinned commits still matching and no deferred or unavailable entries. Those observations do not establish live rate-limit or pause behavior. For catalogs too large to complete within a scheduled run, maintainers can resume the reported deferred IDs; automatic unattended continuation across scheduled runs is not yet implemented. The budget is not an entry/category limit.

See [current-ref audit](current-ref-audit.md) for the observed 200-skill replay and [performance measurements](discovery-performance.md) for mock growth scenarios.
