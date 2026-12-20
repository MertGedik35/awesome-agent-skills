# Addy Osmani skill intake

Tracking: #23

Upstream: https://github.com/addyosmani/agent-skills/tree/6d9652ef3c1d10676d2bd61284e66c86cd3c6b41/skills

Root license: MIT. All 26 manifest paths and directory identities inventoried in #23. Literal reference paths scanned; directory-local copies observed. No runtime evaluation performed.

## Review gates

- Review supporting Markdown and cross-skill dependencies before acceptance.
- Record exact manifest and directory revisions; retain distinct alternatives rather than deduplicating by topic alone.
- Accessibility audit: optional Bash/Node/npm execution, pinned top-level packages, network and potentially sensitive page content in reports. Require authorized targets and execution.
- Constraint quality gate: Node reads local scanner reports; scanner setup may install dependencies or modify project configuration.
- Idea refinement: Bash creates docs/ideas; require authorized project writes.
- Meta-skill coordinates this publisher's pack; avoid treating it as a universal mandatory policy.
- Publisher evaluation cases are not independent outcomes.
- Keep URL-only discovery and existing category structure; no mandatory plugin, MCP or package installation.

Catalog changes and generated evidence are staged in PR #31. This is an intake record, not a security certification.

## Initial candidate metadata

| Skill | Category | Compatibility / review notes |
|---|---|---|
| api-and-interface-design | architecture | Project-specific interface design and tests; no bundled executable. |
| code-simplification | software | Preserve behavior; use project tests. Distinct alternative to Sentry code-simplifier. |
| deprecation-and-migration | software | Related incremental-implementation skill; destructive migrations and production deployments require explicit authorization and recovery planning. |
| documentation-and-adrs | writing | Project documentation writes; dependency installation appears in examples, not a catalog prerequisite. |
| source-driven-development | software | Requires access to relevant authoritative documentation; network access may be needed. |
| spec-driven-development | planning | Project specification writes; respect existing user and repository boundaries. |

These six directories contain only SKILL.md. Initial static signal review completed; no runtime execution or exhaustive safety claim. Category assignments are maintainer proposals. Registry and generated evidence updates are staged.

## Additional single-manifest candidates

| Skill | Category | Review notes |
|---|---|---|
| browser-testing-with-devtools | testing | Browser automation capability needed for runtime checks; Chrome DevTools MCP is a publisher workflow, not a catalog dependency. Authorize targets and avoid sensitive session data. |
| ci-cd-and-automation | cloud | Repository-specific CI tools; workflow edits, deployment and remote writes require authorization. |
| interview-me | planning | Interactive requirements clarification; host-specific question tools should not be assumed available. |

Initial static signal review only; runtime not verified.

## Catalog and supporting-file review checkpoint

All 26 candidates are staged with pinned manifest and directory evidence. Catalog totals: 228 skills, 33 sources, 28 categories, 428 revision records and 143 selective evidence buckets. Catalog checks run 50605064995 passed on Linux Python 3.10/3.12 and Windows for commit b4a03efe325574f0fa26407f9bc51da61d2fb69d. This is catalog validation, not upstream execution.

The pinned tree contains 26 paths under skill-local references/ and scripts/, representing 14 unique Git blobs. Reuse review findings only for identical blobs; review other directory files separately. This is not a count of all supporting files.

| Reference | Blob | Review signal |
|---|---|---|
| security-checklist.md | a20660c3b4d99a50a7298e3860dee6456cf404ec | Authorization, install-script gates, secrets and path safety; examples require project-specific validation. |
| performance-checklist.md | 81f754909440211c3a925a770abccf2da6d1d0fc | Unpinned npx examples require dependency review before execution. |
| agent-first-clis.md | b10dcb010c66f22d8db94e13e5189ca460c2cee0 | Optional tools and fallback, read-only discovery before mutation. |
| orchestration-patterns.md | 09cddd31d52a95be1d9bca814547d184b9945e44 | Claude Code-specific examples and optional multi-agent costs; not universal requirements. |
| floor-guard.md | 431bd6e848ced077336801d1bd954f32447ef59b | Partial content review; regex-based guard, not a security boundary. |
| accessibility-checklist.md | 48f15da2526662bf14c3f0703c2920b5b0e40ce5 | Pinned top-level npm tools; network and execution approval still needed. |
| definition-of-done.md | 35e39f9e15f6dd0ff4725a6e5cbce7f2aa69064a | Human review before merge/deploy; project-specific quality gates. |
| observability-checklist.md | ad40d7aa3fca5d2091fa45be234c14aee22c3588 | Signal scan: redact secrets and personal data in telemetry. |
| optimization-patterns.md | 253a88544de596b1506e37bfed9825909b3c2d4c | Signal scan: tenant-aware cache keys and correctness constraints. |
| hardening-patterns.md | a15a72bca7b7261c8830e95eb66a9dd74220ab5e | Signal scan: SSRF connection-time validation, path races, credential handling. |
| testing-patterns.md | 86abe519a60566535ec2b3092bf6a04a0f6722f7 | Signal scan: JavaScript/TypeScript examples, not cross-language runtime evidence. |

No upstream commands executed. Remaining gate: complete content review of partial/signal-only references and other supporting files, reconcile compatibility notes, and rerun checks on the final head. Do not interpret this checkpoint as acceptance or a security audit.

## Complete supporting-file inventory scope

The pinned skill tree contains 29 non-manifest files representing 17 unique blobs, including the three files outside references/ and scripts/ below. The previous 26-path/14-blob count applies only to those two subdirectories. All three additional files received a heading and risk-signal scan, not a full content audit.

| File | Blob | Signal review |
|---|---|---|
| idea-refine/examples.md | a797d22c69cb248d718713633f42d4ee7a4d01d7 | Illustrative ideation scenarios and hypothetical business estimates; SMS example is not authorization for outreach. |
| idea-refine/frameworks.md | 0e7fc8fe203bd6aabfba0f79cb6fa98c76d92e28 | Ideation frameworks; no execution-related matches in the targeted scan. |
| idea-refine/refinement-criteria.md | 53e79c725b7aa0a4a39389056bd71b1689aa8740 | Evaluation and MVP scoping criteria; no execution-related matches in the targeted scan. |

The complete non-manifest inventory is now covered by at least a static signal review (including the three previously inspected scripts). Full review of partially inspected Markdown remains pending. No runtime claims or changes to upstream content.

## Follow-up static content review

The following pinned references received further content review: floor-guard, hardening-patterns, testing-patterns, optimization-patterns, observability-checklist, idea-refine/frameworks and idea-refine/refinement-criteria. No upstream code was executed.

- Floor guard: heuristic regex checks are not a security boundary; authorize local file reads and avoid sensitive output.
- Hardening: SSRF prevalidation alone is incomplete; enforce destination policy at connection time. Path checks require race-safe authorization. External rate-limit services are optional examples.
- Testing: JS/TS examples are stack-specific; use authorized test environments and synthetic credentials.
- Optimization: authorize database changes, measure results, isolate tenant caches and treat external services as optional.
- Observability: allowlist and redact telemetry; authorize outbound destinations and staging tests.
- Ideation frameworks and refinement criteria: advisory methods, not mandatory product policies or permission to collect personal data.

This follow-up records reviewed material only; remaining full-content checks, catalog reconciliation and final-head CI remain gates. Runtime verification remains not performed.

## Supporting-file static review closure

All 14 unique supporting Markdown blobs have now received content review, alongside the three previously statically inspected script blobs (29 paths / 17 unique blobs total). Earlier pending and signal-only descriptions above are historical checkpoints superseded for supporting-file content review by this section.

Additional findings: idea-refine/examples contains hypothetical estimates and SMS/contact-data scenarios requiring consent and authorization; definition-of-done is project-specific; agent-first-clis requires optional tools and portable fallbacks; security-checklist package-manager version claims need independent verification before execution; performance-checklist includes unpinned npx and context-dependent caching advice; orchestration-patterns contains optional Claude-specific and potentially paid workflows; accessibility-checklist pins top-level tools but still requires execution authorization and manual accessibility checks.

No catalog-blocking finding identified in this static supporting-file review. No upstream commands executed, no runtime verification, no independent validation of vendor-specific claims. Catalog compatibility reconciliation, generated evidence and final-head CI remain pending.
