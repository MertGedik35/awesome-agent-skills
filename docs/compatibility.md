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

### Optional offline shortlist comparison

```bash
python scripts/catalog.py compare --include-requirements mattpocock/skills@code-review getsentry/skills@code-review
```

The opt-in `requirements_evidence` map reads only the selected IDs' evidence buckets, checks the deterministic route and bucket digest against the local routing map, and matches the repository, path, pinned commit, manifest blob and directory tree. A digest check establishes consistency of that snapshot, not authenticity or safety of untrusted input. Reproduce from a reviewed checkout; CI validates the source registries and index. The map reports `recorded`, `unavailable` or `historical-or-unmatched`. Only matching observations are returned as current; multiple matching observations remain separate, and a conflicting directory identity fails closed. Required and conditional capabilities remain observations, not host assertions. The result always leaves `host_compatibility` unknown and `runtime_verified` false; the tool does not compute a quality score, grant authorization, resolve dependencies or execute anything. Collision/overlap warnings stay distinct from compatibility. Without the flag, compare retains its existing output.

Source-relative file paths must be canonical: no absolute paths, empty or dot segments, traversal, backslashes, drive/stream separators, percent-encoded aliases or control characters. CI additionally checks that previously committed requirement observations remain intact, using the same historical evidence check as revisions and evaluations.

## Incremental pinned manifest review — 2026-12-26

Based on catalog commit `671df76e64c2b26e15a676c1071db3db051dd000`. Chosen for high observed use, recent contributor acceptance and representative domains rather than an arbitrary coverage quota. Each of 12 existing pins was retrieved through GitHub's immutable file endpoint, Git-hashed locally against `verified_blob_sha`, and checked against its existing path-bound directory tree's regular `SKILL.md` entry. The appended observations are attached to those exact trees and source blobs. This batch reads manifest text only: supporting files, live service behavior/pricing, runtime, installation, native activation and functional outcomes have not been newly verified. No upstream code was executed, credentials used, billable request issued or pin advanced.

| Skill | New capability observations | Examples of observed scope |
| --- | ---: | --- |
| `heygen-com/hyperframes@hyperframes` | 8 | CLI launcher, account-linked telemetry and sign-in read, render tools |
| `heygen-com/hyperframes@hyperframes-cli` | 7 | Node.js version, FFmpeg, pinned unattended release, opt-out telemetry and cloud plan |
| `microsoft/azure-skills@azure-diagnostics` | 7 | Live-access-only Azure credentials/permission, CLI, MCP and optional AKS add-on; evidence-only is distinct |
| `vercel-labs/agent-browser@agent-browser` | 6 | CLI, shell, Chromium, optional npm/global install and authentication state |
| `vercel-labs/agent-skills@web-design-guidelines` | 4 | Bundled reference and local UI reads; network and command tools only for a deliberate update |
| `vercel-labs/skills@find-skills` | 4 | Leaderboard/source checks, conditional npx and global install |
| `wshobson/agents@godot-gdscript-patterns` | 2 | Godot 4 and GDScript for implementation, not an unconditional install requirement |
| `taskade/skills@taskade-launch-app` | 7 | Workspace tools, conditional connection/sign-in, copy/build approval and AI credits |
| `taskade/skills@taskade-api` | 11 | Live specs, authenticated HTTPS, write approval, conditional OAuth, credits and webhook plan |
| `al-global-org/martllm@uberllm` | 10 | API key, prepaid credit, third-party processing, account link, optional installer/configuration and mutable instructions |
| `tszones/heroui-editor@heroui-editor` | 10 | App dependency versions, package manager, source checkout Bun, mutable docs/CLI and conditional writes |
| `bereach-ai/linkedin-prospecting-skills@linkedin-outreach-method` | 7 | BeReach tools/data, LinkedIn connection and explicit send approval, conditional companion skill/memory writes |

Coverage at this snapshot: 17 distinct current-pin skills out of 243 (7.0%), up from 5 (2.1%); 83 new explicit capability observations, 112 total. The other 226 skills lack structured current-pin requirements; this does not imply no requirements. After later catalog admissions the same 17 current-pin records remain, and the catalog now has 246 skills, so structured current-pin coverage is 17/246. Those later admissions were not part of this static review batch. Even the 17 reviewed records may be incomplete. Usage, versions, cost and permissions describe what the pinned source states or clearly requires in a specified branch of its workflow, not independent live service guarantees. Existing catalog strings, metrics, pins and evaluation outcomes remain unchanged. Continue #5/#12 incrementally with supporting-file evidence, real host compatibility experiments and review of conflicting observations; avoid promoting static signals to verified host support.
