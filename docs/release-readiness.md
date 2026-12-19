# Evidence foundation release readiness

Review date: 2026-12-19. This is a maintainer-side assessment, not independent approval.

Verified CI baseline: commit 22a2ce65097dbec560fb491dc0f91ff6beae2abb, run 50496517272: 80 tests passed on each of Python 3.10 and 3.12. Subsequent commits require fresh verification.

| Issue | Implemented | Remaining acceptance gaps |
| --- | --- | --- |
| #10 | ADR, separate revision/evaluation schemas | Independent review, complete threat model and external format comparison |
| #11 | Pinned subtree resolution, drift classification, two-skill live pilot | Broader coverage, history maintenance and scheduled integration |
| #12 | Strict revision-bound observations and portable environment metadata | Structured publisher declarations and explicit stale semantics |
| #13 | Validator, contribution guide, issue template | Reviewed real submission, source authenticity and reviewer workflow |
| #14 | Fixture protocol, regression comparator and synthetic tests | Controlled native host trials or documented blocker; no functional pass claimed |
| #15 | Query CLI, discovery instructions, generated README | Evidence filters, category views, legacy consumer verification |

Do not close issues solely because code exists. The evaluation registry remains empty; revision observations are not functional evaluations. No native activation or independent functional certification has been established.

Before merge: verify exact candidate CI, review source and dependency risks, run live pinned and drift checks in an authorized context, document unresolved scope, and obtain review. Keep follow-up work open. No automatic execution of contributed skill code or evidence artifacts.
