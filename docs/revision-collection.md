# Incremental pinned revision collection

Revision collection observes immutable upstream Git objects only. It never installs or executes skills, and it does not update the catalog or registry in place. Reading the discovery catalog still requires no maintenance tools.

## Reuse only exact reviewed source coordinates

New revision observations store an optional `source` object containing the observed repository and case-sensitive directory path. A reviewed record can be reused only if all of the following match the catalog: qualified skill ID, repository (case insensitive), directory path (case sensitive), immutable commit, and manifest blob. Directory tree conflicts fail closed. Historic unbound observations remain valid and immutable, but cannot provide a reusable path binding. A first collection for such an entry must actually resolve its source again; never infer a binding by editing old evidence.

Reuse emits **no new observation** and does not advance `observed_on`. It means an exact pinned revision has previously been recorded, not that the upstream is currently accessible, safe, functional, or unchanged at its moving ref. Current-ref/source drift checks remain separate.

## Reviewed bounded batches

With optional maintainer dependencies installed, collect into a new scratch directory. Use the same commands in PowerShell, Bash or other supported shells.

```bash
python -m pip install -r requirements-dev.txt
python -c "from pathlib import Path; Path('skill-revision-batch').mkdir()"
python scripts/collect_revisions.py --all --reuse-reviewed evidence/revisions.json --request-budget 800 --time-budget-seconds 1200 --allow-partial --report skill-revision-batch/report.json --output skill-revision-batch/observations.json
```

Inspect the exit status and report before proceeding. Status 0 means all selected skills were either reused or newly collected. Status 1 means incomplete collection or input/output failure; with `--allow-partial`, a paused run can still output valid successful observations. If the command failed before creating valid JSON, do not merge it. The report contains counts for selected, reused, attempted, collected, failed, deferred, actual requests and cache hits, failure IDs, deferred IDs, pause reason and available numeric retry/reset headers. Reports must use new filenames to avoid overwriting inputs.

Within a run, repeated immutable Git object requests are cached; repeated failed requests to the same object are not retried. On the configured request budget or soft time budget being exhausted, HTTP 429, likely rate-limiting 403, inaccessible/authentication 403/401, or 503 with Retry-After, collection stops making requests and records remaining unobserved IDs as deferred. The time budget is checked before each new network request, so an individual in-flight request may extend it. No automatic retry loop or sleep is performed. A 403 without rate-limit indicators is ambiguous and handled conservatively, not declared a confirmed quota event. Only numeric retry/reset metadata is included in the report.

After reviewing the actual observations and origin of the artifact, merge into a candidate:

```bash
python scripts/merge_revisions.py --incoming skill-revision-batch/observations.json --output skill-revision-batch/candidate.json
python scripts/validate_evidence.py --revisions skill-revision-batch/candidate.json --evaluations evidence/evaluations.json
```

For a subsequent batch, use that reviewed candidate as the `--reuse-reviewed` input (or repeat the flag for multiple independently validated reviewed inputs). Use a different report/output path and merge its new records with `--existing skill-revision-batch/candidate.json`. The schema and cross-record checks reject conflicts, but do not independently authenticate a submitted checkpoint: do not reuse arbitrary PR or third-party files. A too-small budget may make no progress; increase it deliberately after reviewing rate limits. A full run may span multiple batches; there is no cap on catalog size.

The scheduled read-only workflow uses an 800-request and 1,200-second soft time budget per run, publishes the candidate and diagnostics even on partial completion, and never pushes to main. A maintainer reviews and imports progress via PR before the next scheduled run can reuse it. It does not automatically retrieve or trust a previous workflow artifact. Explicit full verification remains possible by omitting `--reuse-reviewed`. Regenerate the public evidence index after accepting a candidate.

## Observed verification pilot (2026-12-19)

A maintainer-side GitHub connector read the pinned commit and each directory Git tree for these three catalog entries. The retrieved objects were projected to the fields needed by the Python resolver (all entries' paths, modes, types and SHAs retained) and replayed locally through the collector. This validates the collection path and incremental behavior against actual retrieved Git objects; it does not measure live REST rate limits or verify hosted workflow execution.

| Skill ID | Directory tree |
| --- | --- |
| obra/superpowers@test-driven-development | `847144cf0824095922c0d4875648b9fa74877e1a` |
| orkas-ai/orkas-videostudio@video-studio | `445fbf0ab74fc0924c8a6caa6d26fc029bd60664` |
| wshobson/agents@architecture-decision-records | `619375ea076c7770f3675cc5db25cf6a8d7a04f8` |

- Initial collection: 15 GitHub object reads, 3 exact manifest/subtree matches, 3 appended path-bound records. All existing observations were preserved.
- Repeated local invocation with the newly observed records: 3 reused, 0 requests and 0 new records. The injected request callback rejected any attempt to fetch; no upstream instructions were executed.
## Full pinned-source backfill (2026-12-19)

A follow-up maintainer-side GitHub connector run resolved the remaining 197 skills across 29 repository/commit groups. It checked each pinned commit, traversed case-sensitive Git tree paths, and verified the regular SKILL.md blob against the catalog. The actual retrieved object projections were replayed through the Python collector.

| Observation | Result |
| --- | ---: |
| Newly collected path bindings | 197 |
| Actual GitHub object reads | 335 |
| In-run cache hits | 568 |
| Failed or deferred skills | 0 |
| Prior observations preserved | 203 |
| Total observations after append-only merge | 400 |
| Distinct catalog skills with exact path-bound observations | 200 |
| Warm replay reused skills | 200 |
| Warm replay requests / new records | 0 / 0 |

The warm replay rejected any attempted network call. The 400 records are historical observations, not 400 different skills. This establishes pinned source identity for the current catalog, not safety, functional testing, official publisher endorsement, or current availability at moving refs. No third-party skill was executed. A scheduled main run on 2026-12-21 ([50795866489](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50795866489)) reused all 235 then-current pinned bindings with 0 new GitHub object reads, so live execution is observed while actual rate-limit behavior remains unverified.

See the [performance baseline](discovery-performance.md) for synthetic 1k/10k results.

A separate [current-ref audit](current-ref-audit.md) observed 198 unchanged skill directories/manifests and two changed skill sources; pins were not advanced.

The [bounded moving-ref monitor](revision-drift.md) shares request-budget and pause handling with the pinned collector but deliberately does not reuse moving refs across runs.
