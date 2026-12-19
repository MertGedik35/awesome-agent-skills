# Compatibility metadata

The catalog's existing compatibility string preserves upstream declarations. It is not a verified support matrix. Do not infer supported hosts, models or versions from a missing declaration.

Observed compatibility is represented by revision-bound evaluation records. Installation, activation and functional observations are distinct. Manual application does not establish native host support.

Environment fields include host and version, model and version, OS and tools. Optional details include OS version, architecture, runtime and runtime version, and a non-sensitive permission profile. Use null or omit unknown optional details. Never include credentials or private configuration. Host and model identifiers are open strings, not a vendor allowlist.

A passing observation applies only to the recorded revision, environment, method and task. A failure is not proof of universal incompatibility. Missing observations mean unknown. Do not collapse conflicting observations into a quality score.

For exact revision evidence, use scripts/query_evidence.py. Compare runs with scripts/compare_evidence.py only when the recorded conditions support comparison. Additional environment fields may make previously comparable runs incomparable; missing details must not be interpreted as proof of equivalence.

Structured publisher declarations and automated host compatibility certification are not yet implemented. No particular provider or runtime is required.
