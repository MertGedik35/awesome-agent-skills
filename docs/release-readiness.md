# Evidence foundation release readiness

Review date: 2026-12-19. This is a maintainer-side assessment, not independent approval.

Verified prior CI baseline: commit 56b8fa735b71109afe50ffb29fc013b4dce036c7, run 50515543818: 119 tests passed on both Python 3.10 and 3.12; committed routing map and bucket consistency verified. Subsequent commits require fresh verification.

| Issue | Implemented | Remaining acceptance gaps |
| --- | --- | --- |
| #10 | ADR, separate revision/evaluation schemas | Independent review, complete threat model and external format comparison |
| #11 | Pinned subtree resolution, drift classification, 400 observations covering 200 skills, all exact path-bound, append-only history checks, [path-bound incremental collection](revision-collection.md), request/time budgets, paused-batch reporting and reviewed resume, [bounded full-catalog drift monitor](revision-drift.md) and actual-object replay | Live scheduled integration, actual rate limits and automatic cross-run continuation; [two source changes](current-ref-audit.md) need broader review |
| #12 | Strict revision-bound observations and portable environment metadata | Structured publisher declarations and explicit stale semantics |
| #13 | Validator, contribution guide, issue template | Reviewed real submission, source authenticity and reviewer workflow |
| #14 | Fixture protocol, regression comparator and synthetic tests | Controlled native host trials or documented blocker; no functional pass claimed |
| #15 | Query CLI, discovery instructions, generated README, committed selective index with routing map and byte-for-byte CI checks, [offline performance baseline](discovery-performance.md) | Evidence filters, category views, actual host/legacy consumer verification |

Do not close issues solely because code exists. The current registry contains 400 pinned revision observations covering 200 distinct skills (200 path-bound observations; all previous records preserved) and two static manifest identity checks; those are not functional evaluations. No native activation or independent functional certification has been established.

Additional verified baseline: commit e7c207ad4f875214382240b57431d4c29e857662, [CI run 50522377124](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50522377124), success. Experimental requirements schema, path-bound validation, sparse index and consumer instructions are implemented. Three skills have 13 source requirement observations; these are partial maintainer observations, not host compatibility results. See [requirements benchmark](requirements-benchmark.md) for measured offline scale results.

Native dogfooding remains blocked in the current connector-only review environment: no verified native skill loader, project-local activation or independent fresh-context execution is available. Read-only catalog discovery and pinned source inspection were exercised, but installation, activation and functional outcomes remain unverified. Do not substitute a manual prompt for native activation or mark #14 complete.

Before merge: verify exact candidate CI, review source and dependency risks, run live pinned and drift checks in an authorized context, document unresolved scope, and obtain review. Keep follow-up work open. No automatic execution of contributed skill code or evidence artifacts.
