# Evidence foundation release readiness

Review date: 2026-12-19. This is a maintainer-side assessment, not independent approval.

Verified prior CI baseline: commit e4f91b929d2f7108d2725577cc2472f25c1ad72f, run 50507372400: 99 tests passed on both Python 3.10 and 3.12. The local checkout matched all 100 published file blobs. Subsequent commits require fresh verification.

| Issue | Implemented | Remaining acceptance gaps |
| --- | --- | --- |
| #10 | ADR, separate revision/evaluation schemas | Independent review, complete threat model and external format comparison |
| #11 | Pinned subtree resolution, drift classification, 200 pinned revision observations, append-only history checks, scheduled collection workflow | Live scheduled integration, incremental cross-run reuse, rate limits and resumable collection |
| #12 | Strict revision-bound observations and portable environment metadata | Structured publisher declarations and explicit stale semantics |
| #13 | Validator, contribution guide, issue template | Reviewed real submission, source authenticity and reviewer workflow |
| #14 | Fixture protocol, regression comparator and synthetic tests | Controlled native host trials or documented blocker; no functional pass claimed |
| #15 | Query CLI, discovery instructions, generated README, committed selective index with routing map and byte-for-byte CI checks, [offline performance baseline](discovery-performance.md) | Evidence filters, category views, actual host/legacy consumer verification |

Do not close issues solely because code exists. The current registry contains 200 pinned revision observations and two static manifest identity checks; those are not functional evaluations. No native activation or independent functional certification has been established.

Before merge: verify exact candidate CI, review source and dependency risks, run live pinned and drift checks in an authorized context, document unresolved scope, and obtain review. Keep follow-up work open. No automatic execution of contributed skill code or evidence artifacts.
