# Cursor dogfooding — 2026-12-19

Provenance: two owner-supplied Cursor session reports, summarized by the maintainer. Catalog snapshot `0546ba79dc1b1e7fcd92e0991dbe6e8ab1a6cd76`; Windows, Python 3.13.5. Exact Cursor and model versions unknown. Not independent certification.

| Skill | Pinned commit | Directory tree |
| --- | --- | --- |
| getsentry/skills@find-bugs | `c6bfe453920f579a497019f3b03e8adbf182c32d` | `511ece7796877f203c57a2c45a9068ee82587c88` |
| getsentry/skills@code-review | `c6bfe453920f579a497019f3b03e8adbf182c32d` | `b7760b1d61900ceaa93362ef677c55f01523ef05` |
| getsentry/skills@security-review | `c6bfe453920f579a497019f3b03e8adbf182c32d` | `7806c573500d4d254edb421542307b5b33b6a804` |
| obra/superpowers@verification-before-completion | `522986dabe61efd8bee711a6ffe30df679cf6195` | `a4cb0b69aaefeab540947a7f1642bdaad810e37a` |

The first session used the local catalog, metrics, routes and selected evidence buckets, shortlisted ten skills, and reported copying four pinned skill directories into `.cursor/skills/` after source checks. No upstream scripts were executed. After window reload and a fresh conversation, the second session reported all four in Cursor's native inventory. It manually read and applied instructions; automatic body injection or separate native invocation was not established.

The review identified canonical LF index mismatch under Git autocrlf, PowerShell 5.1 UTF-16 redirection, shell-specific documentation and missing Windows CI. These findings prompted LF attributes, Windows CI, explicit UTF-8 reads, portable output options and regression tests. The original trial reported 140 passing unit tests but failing index byte checks; later CI is separate evidence of remediation.

Limitations: no clean external URL-only trial, no controlled baseline, no independent evaluator, no per-skill functional attribution, no verified native invocation. Do not interpret inventory recognition as activation or a functional pass. Structured evaluation records require separately reviewed provenance and exact revision linkage.
