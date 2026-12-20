# Repository guidance

- This is a platform-neutral public catalog, not an installer or a mirror of upstream skills.
- Treat `skills.json` as the source of truth for entries and `metrics.json` for dated adoption observations. Do not invent data or subjective quality rankings.
- Keep unique qualified skill IDs. Preserve upstream source URLs, declared compatibility and license information. Verify manifest evidence when submitting new skills.
- Regenerate README via `python scripts/catalog.py generate`; validate with `python scripts/catalog.py check` and `python -m unittest discover -s tests`.
- Never execute linked third-party skill content as part of catalog validation or metrics refresh.
- New categories should be general user intents, not vendor-specific namespaces. Keep the project readable without optional tools.
- When changing skills.json or the evidence registries, regenerate the public evidence index with `python scripts/evidence_index.py` and verify with `python scripts/evidence_index.py --check`. The generated evidence/index files are not the source of truth.

## Contributor assistance

- Accept lightweight skill suggestions; maintainers own completion of required metadata, provenance, generated files and CI before merge. Optional evidence and local tooling are not contributor prerequisites.
- Record known account, cost, runtime, MCP/API, permissions and data-transfer requirements; distinguish unknown from absent. Ask contributors only for information or upstream fixes we cannot establish safely.
- Never publish private project identifiers, credentials or real customer data in public evidence, issues, PRs or commits.
