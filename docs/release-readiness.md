# Evidence foundation release readiness

Review date: 2026-12-19. This is a maintainer-side assessment, not independent approval.

Verified prior CI baseline: commit 56b8fa735b71109afe50ffb29fc013b4dce036c7, run 50515543818: 119 tests passed on both Python 3.10 and 3.12; committed routing map and bucket consistency verified. Subsequent commits require fresh verification.

| Issue | Implemented | Remaining acceptance gaps |
| --- | --- | --- |
| #10 | ADR, separate revision/evaluation schemas | Independent review, complete threat model and external format comparison |
| #11 | Pinned subtree resolution, drift classification, 400 observations covering 200 skills, all exact path-bound, append-only history checks, [path-bound incremental collection](revision-collection.md), request/time budgets, paused-batch reporting and reviewed resume, [bounded full-catalog drift monitor](revision-drift.md) and actual-object replay | Actual rate limits and automatic cross-run continuation; currently changed skill sources in the [later hosted observations](current-ref-audit.md#later-hosted-observations) need broader review. Live scheduled execution is recorded below. |
| #12 | Strict revision-bound observations and portable environment metadata | Structured publisher declarations and explicit stale semantics |
| #13 | Validator, contribution guide, issue template | Reviewed real submission, source authenticity and reviewer workflow |
| #14 | Fixture protocol, regression comparator and synthetic tests | Controlled native host trials or documented blocker; no functional pass claimed |
| #15 | Query CLI, discovery instructions, generated README, committed selective index with routing map and byte-for-byte CI checks, [offline performance baseline](discovery-performance.md) | Evidence filters, category views, actual host/legacy consumer verification |

Do not close issues solely because code exists. The current registry contains 400 pinned revision observations covering 200 distinct skills (200 path-bound observations; all previous records preserved) and six evaluation observations: two static manifest identity checks and four owner-reported project-local Cursor installation passes. Neither category establishes functional success. No native activation or independent functional certification has been established.

Additional verified baseline: commit e7c207ad4f875214382240b57431d4c29e857662, [CI run 50522377124](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50522377124), success. Experimental requirements schema, path-bound validation, sparse index and consumer instructions are implemented. Three skills have 13 source requirement observations; these are partial maintainer observations, not host compatibility results. See [requirements benchmark](requirements-benchmark.md) for measured offline scale results.

Connector-only discovery was supplemented by two owner-reported Cursor/Windows dogfooding sessions at catalog commit 0546ba79dc1b1e7fcd92e0991dbe6e8ab1a6cd76. Four pinned third-party skill directories were staged project-locally and all four appeared in the native inventory after reload. Their instructions were manually consulted; separate native invocation and independent functional outcomes remain unverified. The trial used a local catalog checkout, not an external URL-only clean project. The installation observations are revision-bound and explicitly maintainer-affiliated. Do not mark #14 complete. See [Cursor dogfooding report](cursor-dogfooding.md).

Before merge: verify exact candidate CI, review source and dependency risks, run live pinned and drift checks in an authorized context, document unresolved scope, and obtain review. Keep follow-up work open. No automatic execution of contributed skill code or evidence artifacts.

Latest verified CI baseline: commit c52fdb8d26d542e06eaaf5d80fd3391cf28659ed, [run 50526786158](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50526786158), success. The four installation observations are now in the canonical evaluation registry and selective index; exact regeneration passed. Windows checkout and explicit UTF-8 documentation reads are covered, as are offline CLI output, overwrite protection and stdout compatibility tests.

## Candidate release review

Verified CI: [run 50542203583](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50542203583) at `0868cc6c510afce15cf8627099c92e17dbad749b`, success. An [anonymized external-project trial](external-project-dogfooding.md) supports single-prompt URL discovery and project-local installation without a mandatory installer. Native invocation and independent functional outcomes remain unverified. Resource-aware execution guidance and consistent snapshot selection are documented.

Maintainer source review sampled revision path/object validation, API origin and redirect controls, bounded reads, evidence identity links and selective index integrity. This is not an independent or exhaustive security audit. No new release-blocking finding was identified in those sampled components. Live scheduled execution, upstream change review, broader host coverage and independent evaluation remain open. Keep the associated issues open; owner approval is required before merge.

Later hosted evidence, recorded 2026-12-26: scheduled revision collection [50795866489](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50795866489) reused 235 pinned bindings; scheduled upstream drift [50812568480](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50812568480) and later complete dispatch [51796257432](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/51796257432) retained review artifacts and left pins unchanged. Actual rate limits, automatic cross-run continuation, and broader review of currently changed skill sources remain open for #11. Keep #11 open.
