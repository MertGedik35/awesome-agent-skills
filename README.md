# Awesome Agent Skills [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

[![Catalog checks](https://github.com/MertGedik35/awesome-agent-skills/actions/workflows/catalog.yml/badge.svg?branch=main&event=push)](https://github.com/MertGedik35/awesome-agent-skills/actions/workflows/catalog.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/MertGedik35/awesome-agent-skills)](https://github.com/MertGedik35/awesome-agent-skills/stargazers)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

**The open discovery index for Agent Skills.**

243 individual skills · 43 upstream repositories · 28 categories

An independent, human- and agent-readable catalog for the open [Agent Skills standard](https://agentskills.io/). No required framework, model, agent host, installer or cloud service. Every listing points to the original publisher; third-party skills are not copied here.

## Quick start

- **For people:** Browse by category, compare measured adoption, and follow the skill's upstream documentation to install it.
- **For agents:** Read [skills.json](skills.json) and [metrics.json](metrics.json), or use the [discovery skill](skills/discover-agent-skills/SKILL.md).
- **For contributors:** Suggest a public, useful skill via a PR or issue. See [CONTRIBUTING.md](CONTRIBUTING.md).

### One prompt. No required installation.

```text
Before beginning implementation, inspect my project and identify the capabilities actually required.
Use https://github.com/MertGedik35/awesome-agent-skills to find relevant Agent Skills.
Compare the original sources, compatibility and dated adoption data. Distinguish
repository stars from skill-level installs. Inspect the exact upstream skill and
supporting scripts, then install only approved skills into this project's supported
skill directory. Do not overwrite existing skills or execute untrusted scripts.
Record the source and resolved commit, and use the installed skills when relevant.
```

This works as a text instruction even when an agent does not support installing a discovery skill. Installation and activation depend on your host. See [Agent integration](AGENT_USAGE.md).

## Why this index?

- **Open and independent:** No required model, framework, installer or cloud service for discovery.
- **Evidence-aware selection:** Compare dated adoption observations, pinned source revisions and available requirements evidence.
- **Built for humans and agents:** Browse categories or read structured JSON directly from GitHub.
- **Selective access:** Fetch relevant evidence without loading the entire evidence registry.
- **Transparent limitations:** Missing evidence is unknown; listings are not security certifications.

Explore [source revisions](evidence/revisions.json), [requirements](evidence/requirements.json) and the [selective evidence index](evidence/index/routes.json). Requirements coverage is partial.

## Browse by category

| Category | Category |
| --- | --- |
| [Agent skills &amp; tooling](docs/categories/agents.md) | [AI &amp; machine learning](docs/categories/ai.md) |
| [Backend development](docs/categories/backend.md) | [Browser &amp; automation](docs/categories/automation.md) |
| [Business &amp; finance](docs/categories/business.md) | [Cloud &amp; DevOps](docs/categories/cloud.md) |
| [Data &amp; analytics](docs/categories/data.md) | [Databases](docs/categories/databases.md) |
| [Design &amp; user experience](docs/categories/design.md) | [Desktop development](docs/categories/desktop.md) |
| [Developer tools](docs/categories/devtools.md) | [Documents &amp; presentations](docs/categories/documents.md) |
| [Education &amp; mathematics](docs/categories/education.md) | [Frontend development](docs/categories/frontend.md) |
| [Game development](docs/categories/games.md) | [Marketing &amp; growth](docs/categories/marketing.md) |
| [Media &amp; creative work](docs/categories/media.md) | [Mobile development](docs/categories/mobile.md) |
| [Planning &amp; product development](docs/categories/planning.md) | [Productivity &amp; communication](docs/categories/productivity.md) |
| [Programming languages](docs/categories/languages.md) | [Research &amp; knowledge](docs/categories/research.md) |
| [Science &amp; engineering](docs/categories/engineering.md) | [Security &amp; privacy](docs/categories/security.md) |
| [Software architecture](docs/categories/architecture.md) | [Software development](docs/categories/software.md) |
| [Testing &amp; quality](docs/categories/testing.md) | [Writing &amp; documentation](docs/categories/writing.md) |

## Discover by adoption

These are observations, not editorial quality scores. Install figures come from skills.sh and are not counts of unique people or all installations. Stars and forks belong to the **source repository**, not to each individual skill. Rounded display counts stay labeled as such; dates and provenance are in [metrics.json](metrics.json).

<details>
<summary>Most installed skills in this catalog (top 20)</summary>

### Most installed skills in this catalog

| Skill | Source repository | Category | Reported installs | Observed |
| --- | --- | --- | ---: | --- |
| [find-skills](https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md) | [vercel-labs/skills](https://github.com/vercel-labs/skills) | Agent skills & tooling | [4.9M](https://skills.sh/vercel-labs/skills) | 2026-12-18 |
| [design-mobile-apps](https://github.com/designed-by-ai/skills/blob/main/skills/design-mobile-apps/SKILL.md) | [designed-by-ai/skills](https://github.com/designed-by-ai/skills) | Design & user experience | [2.1M](https://skills.sh/designed-by-ai/skills/design-mobile-apps) | 2026-12-18 |
| [agent-browser](https://github.com/vercel-labs/agent-browser/blob/main/skills/agent-browser/SKILL.md) | [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser) | Browser & automation | [2.1M](https://skills.sh/vercel-labs/agent-browser) | 2026-12-18 |
| [hyperframes](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/SKILL.md) | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Media & creative work | [2.0M](https://skills.sh/heygen-com/hyperframes) | 2026-12-18 |
| [hyperframes-cli](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes-cli/SKILL.md) | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Media & creative work | [2.0M](https://skills.sh/heygen-com/hyperframes) | 2026-12-18 |
| [grill-me](https://github.com/mattpocock/skills/blob/main/skills/productivity/grill-me/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Planning & product development | [1.7M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [grill-with-docs](https://github.com/mattpocock/skills/blob/main/skills/engineering/grill-with-docs/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Planning & product development | [1.5M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [improve-codebase-architecture](https://github.com/mattpocock/skills/blob/main/skills/engineering/improve-codebase-architecture/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Software development | [1.4M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [tdd](https://github.com/mattpocock/skills/blob/main/skills/engineering/tdd/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Testing & quality | [1.4M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [frontend-design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md) | [anthropics/skills](https://github.com/anthropics/skills) | Design & user experience | [1.3M](https://skills.sh/anthropics/skills) | 2026-12-18 |
| [handoff](https://github.com/mattpocock/skills/blob/main/skills/productivity/handoff/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Productivity & communication | [1.3M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [prototype](https://github.com/mattpocock/skills/blob/main/skills/engineering/prototype/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Design & user experience | [1.2M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [codebase-design](https://github.com/mattpocock/skills/blob/main/skills/engineering/codebase-design/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Software development | [1.1M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [diagnosing-bugs](https://github.com/mattpocock/skills/blob/main/skills/engineering/diagnosing-bugs/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Testing & quality | [1.1M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [domain-modeling](https://github.com/mattpocock/skills/blob/main/skills/engineering/domain-modeling/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Software development | [1.1M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [teach](https://github.com/mattpocock/skills/blob/main/skills/productivity/teach/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Education & mathematics | [1.1M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [remotion-best-practices](https://github.com/remotion-dev/skills/blob/main/skills/remotion-best-practices/SKILL.md) | [remotion-dev/skills](https://github.com/remotion-dev/skills) | Media & creative work | [1.1M](https://skills.sh/remotion-dev/skills) | 2026-12-18 |
| [code-review](https://github.com/mattpocock/skills/blob/main/skills/engineering/code-review/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) | Software development | [1.0M](https://skills.sh/mattpocock/skills) | 2026-12-18 |
| [vercel-react-best-practices](https://github.com/vercel-labs/agent-skills/blob/main/skills/react-best-practices/SKILL.md) | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Software development | [1.0M](https://skills.sh/vercel-labs/agent-skills/vercel-react-best-practices) | 2026-12-18 |
| [web-design-guidelines](https://github.com/vercel-labs/agent-skills/blob/main/skills/web-design-guidelines/SKILL.md) | [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | Design & user experience | [997.5K](https://skills.sh/vercel-labs/agent-skills) | 2026-12-18 |

</details>

<details>
<summary>Most starred source repositories (top 20)</summary>

### Most starred source repositories

| Repository | Stars | Forks | Listed skills | Observed |
| --- | ---: | ---: | ---: | --- |
| [mattpocock/skills](https://github.com/mattpocock/skills) | [357,453](https://api.github.com/repos/mattpocock/skills) | [30,261](https://api.github.com/repos/mattpocock/skills) | 14 | 2026-12-25 |
| [obra/superpowers](https://github.com/obra/superpowers) | [343,693](https://api.github.com/repos/obra/superpowers) | [30,431](https://api.github.com/repos/obra/superpowers) | 9 | 2026-12-25 |
| [anthropics/skills](https://github.com/anthropics/skills) | [212,216](https://api.github.com/repos/anthropics/skills) | [24,743](https://api.github.com/repos/anthropics/skills) | 17 | 2026-12-25 |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | [126,750](https://api.github.com/repos/addyosmani/agent-skills) | [13,182](https://api.github.com/repos/addyosmani/agent-skills) | 26 | 2026-12-25 |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | [113,808](https://api.github.com/repos/heygen-com/hyperframes) | [10,777](https://api.github.com/repos/heygen-com/hyperframes) | 4 | 2026-12-25 |
| [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | [68,452](https://api.github.com/repos/coreyhaines31/marketingskills) | [10,259](https://api.github.com/repos/coreyhaines31/marketingskills) | 15 | 2026-12-25 |
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | [61,724](https://api.github.com/repos/K-Dense-AI/scientific-agent-skills) | [5,375](https://api.github.com/repos/K-Dense-AI/scientific-agent-skills) | 22 | 2026-12-25 |
| [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser) | [56,833](https://api.github.com/repos/vercel-labs/agent-browser) | [3,921](https://api.github.com/repos/vercel-labs/agent-browser) | 1 | 2026-12-25 |
| [vercel-labs/skills](https://github.com/vercel-labs/skills) | [45,070](https://api.github.com/repos/vercel-labs/skills) | [4,098](https://api.github.com/repos/vercel-labs/skills) | 1 | 2026-12-25 |
| [wshobson/agents](https://github.com/wshobson/agents) | [44,116](https://api.github.com/repos/wshobson/agents) | [4,663](https://api.github.com/repos/wshobson/agents) | 23 | 2026-12-25 |
| [github/awesome-copilot](https://github.com/github/awesome-copilot) | [42,434](https://api.github.com/repos/github/awesome-copilot) | [5,640](https://api.github.com/repos/github/awesome-copilot) | 13 | 2026-12-25 |
| [vercel-labs/agent-skills](https://github.com/vercel-labs/agent-skills) | [36,369](https://api.github.com/repos/vercel-labs/agent-skills) | [3,200](https://api.github.com/repos/vercel-labs/agent-skills) | 6 | 2026-12-25 |
| [googleworkspace/cli](https://github.com/googleworkspace/cli) | [32,932](https://api.github.com/repos/googleworkspace/cli) | [2,065](https://api.github.com/repos/googleworkspace/cli) | 7 | 2026-12-25 |
| [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) | [31,735](https://api.github.com/repos/GoogleChrome/modern-web-guidance) | [1,423](https://api.github.com/repos/GoogleChrome/modern-web-guidance) | 1 | 2026-12-25 |
| [openai/skills](https://github.com/openai/skills) | [30,792](https://api.github.com/repos/openai/skills) | [2,216](https://api.github.com/repos/openai/skills) | 5 | 2026-12-25 |
| [huggingface/skills](https://github.com/huggingface/skills) | [11,564](https://api.github.com/repos/huggingface/skills) | [838](https://api.github.com/repos/huggingface/skills) | 9 | 2026-12-25 |
| [remotion-dev/skills](https://github.com/remotion-dev/skills) | [10,244](https://api.github.com/repos/remotion-dev/skills) | [1,173](https://api.github.com/repos/remotion-dev/skills) | 1 | 2026-12-25 |
| [trailofbits/skills](https://github.com/trailofbits/skills) | [9,156](https://api.github.com/repos/trailofbits/skills) | [813](https://api.github.com/repos/trailofbits/skills) | 8 | 2026-12-25 |
| [expo/skills](https://github.com/expo/skills) | [4,462](https://api.github.com/repos/expo/skills) | [305](https://api.github.com/repos/expo/skills) | 4 | 2026-12-25 |
| [cloudflare/skills](https://github.com/cloudflare/skills) | [3,784](https://api.github.com/repos/cloudflare/skills) | [402](https://api.github.com/repos/cloudflare/skills) | 2 | 2026-12-25 |

</details>

For current ecosystem-wide discovery beyond this selected catalog, see the [skills.sh live leaderboard](https://skills.sh/), including its trending view. To compare recent repository growth in this catalog, run the optional metrics refresh twice on different dates; no historical growth is invented.

## Skill catalog

First-party = published by the organization behind the relevant tool or collection. Community = independently maintained. A listed skill does not imply an audit, endorsement, or verified cross-host compatibility. Review the upstream license and runtime requirements.

Browse the complete category pages above. Each lists the original source, publisher type and dated install observation. For first-party skills, recent updates and trend sorting, use the local search below.

## Machine-readable index

The catalog is a versioned JSON document. [skills.json](skills.json) contains identities, categories, upstream paths, manifest verification evidence and declared compatibility; [metrics.json](metrics.json) stores separate, attributed observations. [catalog.schema.json](catalog.schema.json) and [metrics.schema.json](metrics.schema.json) describe the data.

Optional local search (Python 3.10+, no third-party packages):

```bash
python scripts/catalog.py search --category testing --sort installs
python scripts/catalog.py search --query data --publisher first-party --json
python scripts/catalog.py search --sort stars --limit 15
python scripts/catalog.py search --sort updated --limit 15
python scripts/catalog.py search --publisher first-party --sort installs
python scripts/catalog.py search --sort trending --limit 15
python scripts/catalog.py search --query rust --json
```

## Revision and evaluation evidence (experimental)

After shortlisting, use the [selective evidence index](evidence/index/routes.json) to fetch only the relevant evidence files from the same immutable catalog commit. No installation or hashing tool is required; see the [URL lookup guide](docs/evidence-index.md). The complete [revision registry](evidence/revisions.json) and [evaluation registry](evidence/evaluations.json) remain available. Missing evidence is unknown, not a negative rating; no universal quality score or independent certification is implied.

Optional local evidence tools (install `requirements-dev.txt` first):

```bash
python scripts/query_evidence.py --skill obra/superpowers@test-driven-development
python scripts/check_revision_drift.py --skill obra/superpowers@test-driven-development
```

See the [evidence contribution guide](docs/evidence-contributions.md) and [regression comparison contract](docs/regression-evidence.md).

## Standards and resources

- [Agent Skills specification](https://agentskills.io/specification) — open skill format.
- [skills.sh](https://skills.sh/) — independent discovery and installation ecosystem.
- [Agent integration and installation](AGENT_USAGE.md) — practical agent-agnostic workflow.
- [Metric methodology](METRICS.md) — definitions, freshness and limitations.
- [Security policy](SECURITY.md) — report concerning upstream entries.

## Contributing

New categories and skill sources are welcome. We aim for breadth without bulk-generated duplicates or unsupported claims. Read [CONTRIBUTING.md](CONTRIBUTING.md).

The original catalog content and helper code are [MIT licensed](LICENSE). Linked skills remain the property of their respective authors and governed by their upstream licenses.
