# ADR-0001: Separate revision and evaluation evidence from discovery

Status: Proposed (2026-12-19)

## Context
Issues #10–#15 address community feedback about compatibility after upstream, host and model changes. Catalog v1 identifies a reviewed commit and manifest blob, not the complete skill subtree. Adoption observations do not establish functional correctness.

## Options
- Extend catalog v1 in place: simple lookup but breaks strict consumers and mixes mutable observations with discovery.
- Separate versioned evidence records: preserves v1 and supports independent contributions; requires joins and referential checks.
- Hosted database/service: flexible querying but introduces operational costs and dependencies.

## Decision
Use separate versioned JSON records, joined by canonical skill ID and immutable revision. Preserve skills.json and metrics.json v1. Track Git commit, manifest blob and skill directory tree; optional publisher version is a string or null. New observations optionally record the exact repository and case-sensitive source directory path. Only explicitly reviewed, path-bound observations matching skill ID, repository, path, commit and manifest may be reused for pinned collection across runs. Unbound historical records remain valid but require actual re-collection before reuse. A commit change alone is not a skill content change. Never silently advance a reviewed revision. Historical observations are append-only; corrections supersede rather than erase.

Evaluation records bind exact revision, test method, environment (host/model versions, OS, tools), date, outcome and evidence provenance. Publisher declarations, static checks, installation, activation and functional tests remain distinct. Unknown is not failure. Historical evidence does not imply compatibility with a changed environment. Conflicting reports remain visible. No universal quality score.

## Security and consequences
Validate submissions as data; do not run contributed code with secrets or privileged CI. Redact credentials and personal data. Require review of supporting files, permissions and licenses before execution. Separate self-reported from independently reproduced evidence. No mandatory paid API or runtime. Joins and history growth add complexity; use deterministic generated views and strict validation.

## Implementation gates
#11: subtree identity and drift fixtures; #12: schemas and cross-record checks; #13: safe contribution flow; #14: isolated pilot and actual evidence; #15: discovery integration. Existing #2, #4, #5 remain relevant. Do not claim native activation or functional success without evidence.

## References and dogfooding
- https://agentskills.io/specification — directory structure and optional metadata/compatibility.
- Catalog-selected `wshobson/agents@architecture-decision-records`: reviewed manifest at commit `ec7a90c03fcb6a453bf79e14de611b23d04c1c53`, matching catalog blob `c3170c4044880480f2c4c0ee8f2b3b3df1006f31`; read its decision template reference at the same commit. Applied context/options/decision/consequences structure manually. Native installation/activation and complete subtree review not verified; no upstream scripts executed. This is a maintainer workflow observation, not an independent benchmark.
