# Evidence foundation release readiness

Review date: 2026-12-19. This is a maintainer-side assessment, not independent approval.

Verified prior CI baseline: commit 354bce524543a40aae9f2c78d2c1d17fcfa75f4c, run 50500386638: catalog checks succeeded. An independently reconstructed checkout of that commit matched all 97 file blobs and passed 96 local tests on Python 3.12.16. Subsequent commits require fresh verification.

| Issue | Implemented | Remaining acceptance gaps |
| --- | --- | --- |
| #10 | ADR, separate revision/evaluation schemas | Independent review, complete threat model and external format comparison |
| #11 | Pinned subtree resolution, drift classification, 200 pinned revision observations, append-only history checks, scheduled collection workflow | Live scheduled integration, incremental cross-run reuse, rate limits and resumable collection |
| #12 | Strict revision-bound observations and portable environment metadata | Structured publisher declarations and explicit stale semantics |
| #13 | Validator, contribution guide, issue template | Reviewed real submission, source authenticity and reviewer workflow |
| #14 | Fixture protocol, regression comparator and synthetic tests | Controlled native host trials or documented blocker; no functional pass claimed |
| #15 | Query CLI, discovery instructions, generated README, deterministic selective index and [offline performance baseline](discovery-performance.md) | Public index access, evidence filters, category views, actual host/legacy consumer verification |

Do not close issues solely because code exists. The current registry contains 200 pinned revision observations and two static manifest identity checks; those are not functional evaluations. No native activation or independent functional certification has been established.

Before merge: verify exact candidate CI, review source and dependency risks, run live pinned and drift checks in an authorized context, document unresolved scope, and obtain review. Keep follow-up work open. No automatic execution of contributed skill code or evidence artifacts.
