# Compatibility metadata

The catalog's existing compatibility string preserves upstream declarations. It is not a verified support matrix. Do not infer supported hosts, models or versions from a missing declaration.

Observed compatibility is represented by revision-bound evaluation records. Installation, activation and functional observations are distinct. Manual application does not establish native host support.

Environment fields include host and version, model and version, OS and tools. Optional details include OS version, architecture, runtime and runtime version, and a non-sensitive permission profile. Use null or omit unknown optional details. Never include credentials or private configuration. Host and model identifiers are open strings, not a vendor allowlist.

A passing observation applies only to the recorded revision, environment, method and task. A failure is not proof of universal incompatibility. Missing observations mean unknown. Do not collapse conflicting observations into a quality score.

For exact revision evidence, use scripts/query_evidence.py. Compare runs with scripts/compare_evidence.py only when the recorded conditions support comparison. Additional environment fields may make previously comparable runs incomparable; missing details must not be interpreted as proof of equivalence.

Structured publisher declarations and automated host compatibility certification are not yet implemented. No particular provider or runtime is required.

## Source-observed requirements: experimental data contract

Keep source inspection separate from both publisher declarations and execution outcomes. The implemented optional requirements record identifies the qualified skill ID, pinned upstream commit and directory tree, observation date, reporter and affiliation. Each observation identifies a capability or dependency using an extensible string identifier, whether it is required or conditional, the condition when applicable, and the exact source-relative path and blob identity supporting the observation. Unknown requirements must not be represented as an empty verified set. Source observations must not be carried forward to a changed revision without review.

A consumer can compare observed requirements with its actual available capabilities and report satisfied, blocked or unknown for each requirement. This is a preflight result, not a functional evaluation. Conditional requirements only apply when their conditions are met; unknown conditions remain unknown. No provider allowlist, installer, dependency resolver or automatic execution is required. The experimental schema, registry, validator and selective index are implemented separately from the existing catalog compatibility string and evaluation registry.

The maintainer dogfooding trial in [PR #16](https://github.com/MertGedik35/awesome-agent-skills/pull/16#issuecomment-7871726967) provides concrete examples: parallel subagents for code review, bundled reference files and conditional skill dependencies for TDD, and invocation restrictions and local output capabilities for architecture review. These observations are not native activation evidence.

### Selective requirements lookup (experimental)

The index renderer supports an optional `requirements` array on individual skill entries. Missing arrays mean no recorded observations, not absence of requirements or confirmed compatibility. Consumers must match the observation commit and directory tree to the selected revision and evaluate conditional requirements against their actual host. Source paths are relative to the pinned skill directory. The registry remains authoritative. Use `evidence/index/routes.json` to locate the selected skill bucket; read `evidence/requirements.json` directly as a fallback. No client installation or hashing is required for that fallback.
