# Regression evidence contract (proposal)

Compare two reviewed functional observations only when their task fixture, rubric, application mode, and relevant environment are known. The existing free-text method is insufficient to establish equivalence automatically.

## Comparison axes

- Revision change: same task, rubric and environment; different skill directory tree.
- Environment change: same skill directory tree, task and rubric; explicitly identify changed host, model or tools.
- Repeat: same revision and environment; report variability, not a regression caused by a change.
- Multiple changes or missing identifiers: incomparable for attribution.

## Outcomes

For comparable observations, pass to fail is a regression signal; fail to pass is an improvement signal; equal outcomes are unchanged observations. Any unknown outcome is inconclusive. These are signals, not causal conclusions or universal quality scores.

## Proposed structured metadata

Each observation should optionally identify an immutable task fixture and rubric (HTTPS URI plus SHA-256 digest), a unique run ID and application mode. Comparison records should reference exact observation IDs and declare the changed axis. Do not overwrite old observations or infer missing metadata from prose.

Before implementing automatic comparisons, add tests for unknown environment, changed rubric, different skill ID, missing application mode, duplicate run identity and multiple changed axes. Preserve compatibility with existing revision records. No regression records are currently asserted.
