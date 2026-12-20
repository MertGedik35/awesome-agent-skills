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

Catalog changes and generated evidence remain pending. This is an intake record, not a security certification.

## Initial candidate metadata

| Skill | Category | Compatibility / review notes |
|---|---|---|
| api-and-interface-design | architecture | Project-specific interface design and tests; no bundled executable. |
| code-simplification | software | Preserve behavior; use project tests. Distinct alternative to Sentry code-simplifier. |
| deprecation-and-migration | software | Related incremental-implementation skill; destructive migrations and production deployments require explicit authorization and recovery planning. |
| documentation-and-adrs | writing | Project documentation writes; dependency installation appears in examples, not a catalog prerequisite. |
| source-driven-development | software | Requires access to relevant authoritative documentation; network access may be needed. |
| spec-driven-development | planning | Project specification writes; respect existing user and repository boundaries. |

These six directories contain only SKILL.md. Initial static signal review completed; no runtime execution or exhaustive safety claim. Category assignments are maintainer proposals. Registry and generated evidence updates remain pending.

## Additional single-manifest candidates

| Skill | Category | Review notes |
|---|---|---|
| browser-testing-with-devtools | testing | Browser automation capability needed for runtime checks; Chrome DevTools MCP is a publisher workflow, not a catalog dependency. Authorize targets and avoid sensitive session data. |
| ci-cd-and-automation | cloud | Repository-specific CI tools; workflow edits, deployment and remote writes require authorization. |
| interview-me | planning | Interactive requirements clarification; host-specific question tools should not be assumed available. |

Initial static signal review only; runtime not verified.
