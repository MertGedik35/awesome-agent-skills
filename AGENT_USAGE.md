# Agent integration

No hosting platform, model, framework, programming language, MCP server or installer is required to read this catalog. Follow the documentation of your actual agent host for installation and activation.

## Discover before starting work

Give your agent the repository URL and ask it to inspect the project and identify relevant skills before implementation. It can read [skills.json](skills.json) and [metrics.json](metrics.json) directly, or use the provided [discover-agent-skills](skills/discover-agent-skills/SKILL.md) skill.

Machine-readable entry points for the default branch (examples only). If the user supplies a branch, tag or commit URL, resolve that reference and read all catalog and evidence files at that same immutable commit instead of following the default-branch examples:

- https://raw.githubusercontent.com/MertGedik35/awesome-agent-skills/main/skills.json
- https://raw.githubusercontent.com/MertGedik35/awesome-agent-skills/main/metrics.json

The manifest has a stable qualified ID, a category and an upstream directory. A repository can contain many unrelated skills; do not install the entire collection just because one skill is relevant.

For optional evidence comparison after shortlisting, resolve the catalog to one immutable commit, read [evidence/index/routes.json](evidence/index/routes.json) at that commit, and fetch only the bucket files named for your qualified IDs. See the [URL lookup guide](docs/evidence-index.md). This requires only public JSON access; no installer, hashing code, CLI or account is required by the catalog. If a consistent snapshot is unavailable, report evidence as unavailable rather than mixing versions.

For a successful selective lookup, do not also fetch the full evidence registries or unrelated documentation. Read metrics only when adoption comparison is relevant. Reuse the resolved snapshot and already retrieved files throughout the task; fall back to another available public GitHub access method if raw access is blocked. These are retrieval optimizations, not limits on the shortlist or catalog.

## Check host capabilities before installation

Keep publisher-declared compatibility, observed source requirements and host-specific evaluation outcomes separate. Missing compatibility data means unknown. Inspect the pinned manifest and relevant supporting files for tools, subagents, other skills, invocation restrictions, runtime and permissions. Distinguish conditional requirements from unconditional ones, and compare them with the actual host capabilities rather than assuming support from the host name.

When a selected evidence bucket contains `requirements`, use those observations as a preflight aid only after matching the selected commit and directory tree. Missing records mean unknown, and recorded observations may be incomplete. Verify the original source before installation; a satisfied preflight is not a functional evaluation. Read `evidence/requirements.json` at the same catalog commit only if selective lookup is unavailable.

If a required capability is unavailable, explain the blocked step and offer an alternative candidate or limited manual consultation. Manual consultation is not native activation or functional verification. Do not install additional dependencies or execute upstream scripts automatically. These checks work with ordinary URL-based discovery and introduce no required installer or client.

## Install only after selection

1. Read the exact upstream file and the publisher's installation guidance. Confirm that the skill fits the agent host, project, approved tools, runtime and user requirements.
2. Inspect references, scripts, dependencies, external endpoints, license and requested permissions. The manifest blob SHA in our index records what was observed, not an immutable package or a security guarantee.
3. Resolve the upstream Git ref to a full commit and use that commit where the native host supports pinning. Acquire the complete intended skill directory (not simply one copied markdown file), maintaining its relative files and license.
4. Prefer the host's documented project-local installation mechanism. If the host supports the [skills CLI](https://github.com/vercel-labs/skills), it is an optional alternative. Example syntax, not a required tool:

```bash
npx skills add https://github.com/OWNER/REPO/tree/COMMIT/PATH --skill SKILL_NAME
```

Replace the placeholders with verified values and select the intended project-local agent in the installer. Review the installer itself and pin a trusted CLI release rather than executing an arbitrary downloaded version. The example is illustrative, not a tested installation command. Do not execute the placeholder command or globally install by default. A native loader/API or reviewed manual copy from the exact checkout can be used instead. If the source layout requires a vendor plugin, follow the original publisher's instructions and check its additional permissions before installation.

5. Do not overwrite user files, edit global configuration, install unrelated dependencies, enable hooks, run third-party scripts or send data externally without the necessary user authorization.
6. Record the qualified ID, resolved commit, installed path and reviewed permissions in the project's chosen tracking mechanism. Prefer a lockfile if supported.
7. For Cursor, the Windows maintainer trial observed project-local recognition at `.cursor/skills/<name>/SKILL.md` after reloading the window and starting a fresh conversation. Recognition and manual reading are distinct from verified native invocation. Follow current host documentation; other hosts need not use this layout.
8. Refresh the skill inventory or restart the agent if its documented workflow requires it. Invoke the skill only when relevant and verify outputs through normal project checks.

When no installer is available or an installation cannot be authorized, present the exact upstream links and use the index only for discovery. Do not pretend a skill is active.

## Optional offline query utility

Clone the catalog, then run `python scripts/catalog.py search --help` with Python 3.10+. It reads local JSON and does not install anything or execute upstream skills. JSON output carries the entry and its separate adoption observations. You may implement your own reader with any language.

## Compare a shortlist and inspect the recorded revision

```bash
python scripts/catalog.py search --query "go concurrency" --category languages --json
python scripts/catalog.py compare mattpocock/skills@code-review getsentry/skills@code-review
python scripts/catalog.py compare --include-requirements tszones/heroui-editor@heroui-editor wshobson/agents@godot-gdscript-patterns
```

The comparison returns structured evidence and flags duplicate IDs, same-name installation collisions, overlapping categories, and archived sources. These are review prompts, not a claim that different names cannot conflict. Check the host's existing skill inventory, instruction priority, capability overlap, permissions and dependencies before enabling anything. A category can contain complementary skills. The optional `--include-requirements` flag reads only selected evidence buckets and exposes exact-pin static observations, including conditions. It leaves host compatibility unknown; missing or historical/unmatched records do not establish that requirements are absent. Existing compare output is unchanged without the flag.

Each entry now records a verified upstream commit SHA in addition to its manifest blob SHA. Compare links to the observed revision for reference; verify the entire selected directory, including symlinks and nested files, before copying or enabling it. A pinned manifest alone cannot attest to the remaining files. Re-check the current source when new versions are needed.

A skill can be copied into a temporary project-local staging directory for inspection, preserving its files and license without executing it. Never treat staging as activation. Host-specific locations and installation syntax depend on the actual agent; where a project-local supported directory does not exist, simply retain the verified source links.

See [validation scope](VALIDATION.md) for what has and has not actually been tested.

### Host documentation (examples, not required dependencies)

| Agent host | Example project-local location | Reference |
| --- | --- | --- |
| Codex | `.agents/skills/` | [Skill authoring](https://developers.openai.com/codex/skills) |
| Claude Code | `.claude/skills/` | [Skills](https://code.claude.com/docs/en/skills) |
| GitHub Copilot in VS Code | `.github/skills/` | [Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) |

Check the actual host version, supported directory and precedence rules before copying anything. Other hosts may choose different locations or require plugin packaging. No host is required for using the catalog.

## Resource-aware execution

Use the smallest meaningful checks for the task first. Before potentially expensive operations, inspect available disk space, expected runtime and relevant resource constraints. Respect user-defined budgets and seek approval before unexpectedly expensive or expanded work. Stop safely on resource exhaustion and report incomplete results without claiming success. These are execution safeguards, not limits on catalog size, categories or skill count.
