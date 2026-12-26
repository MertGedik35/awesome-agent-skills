# Contributing

Everyone is welcome. You do not need to write code, install tools, buy a subscription, or run an AI agent to help.

## Choose the easiest way to contribute

- **Suggest a skill:** open an [issue](https://github.com/MertGedik35/awesome-agent-skills/issues/new) with its original public skill URL and a sentence about what it does. That is enough to start.
- **Submit a PR:** add an entry to `skills.json` using `catalog.schema.json`. Provide the original source, practical description, category, known license and known requirements. Ask for help with any missing technical fields.
- **Optional evidence:** contribute adoption observations, pinned directory revisions, compatibility observations or reproducible evaluations if you have them. These are welcome, not prerequisites for suggesting a skill.

Disclose any relationship to the publisher. First-party and community skills are equally welcome. No minimum popularity threshold. Commercial services and specific runtimes are allowed; the catalog itself remains independent.

## What to tell us

If you know them, mention required accounts, paid or metered usage, API keys, MCP servers, runtime and network access, external data transfers, installation commands and important permissions. Distinguish required from optional integrations. Unknown information is not a failure; say what you could not establish. Do not use null to conceal a known requirement.

Example suggestion (illustrative, not a real listing):

> Skill URL: https://github.com/OWNER/REPO/blob/main/skills/example/SKILL.md
> Purpose: Generate accessible HTML reports.
> Requirements: Node.js; other requirements unknown.
> Relationship: I am the author.

Never share credentials, real customer records or private project details. Do not run untrusted code or spend money to prepare a contribution. Email verification does not establish permission to send marketing messages.

## Who does what

For a catalog PR, submit the proposed `skills.json` entry. Generated files and revision evidence are maintainer responsibilities; contributors may include generated files if they already ran the tools. Do not invent missing pins or license details: use an issue when a schema-required value is unknown. A PR may need maintainer preparation even if its initial checks fail. The trusted intake workflow inspects the exact submitted data, prepares revision evidence and generated outputs, and produces a decision report. Maintainers correct candidate metadata only through the bound revision process in `docs/contributor-intake.md`; generated files must be regenerated, and a changed candidate needs a new decision. A green check alone is not acceptance, and a `routine` label alone is not authorization. Routine contributions may proceed through separate publication and merge gates under `docs/acceptance-policy.md` after exact digest, provenance, licensing, CI and security checks pass. Elevated, exceptional and blocked contributions require explicit human review. Receipts may label a contribution `routine`, `elevated`, `exceptional` or `blocked`; that label is not acceptance. No contributor needs to run the intake workflow or pay for a service test.

## Optional technical workflow

Use the canonical lowercase `owner/repo@manifest-name` ID. Check duplicates and the original manifest and license. Add a source license reference for a new repository; root and skill-specific licenses may differ. Record the actual reviewed commit and manifest blob SHA, and the verification date. These identify different objects. For a repository-root `SKILL.md`, use `"skill_path": "."` and a manifest URL ending in `/blob/<ref>/SKILL.md` (without a dot or extra slash). The revision directory tree is then the entire repository tree, subject to the same bounded static inspection and fail-closed rules; root layout alone does not authorize acceptance. Do not advance a pin without reviewing changes.

If you have adoption data, preserve source, date, granularity and precision; repository stars are not skill installs. Unknown counts are not zero.

If you can run the maintenance utilities:

```bash
python -m pip install -r requirements-dev.txt
python scripts/catalog.py generate
python scripts/evidence_index.py
python scripts/catalog.py check
python scripts/evidence_index.py --check
python -m unittest discover -s tests
```

Otherwise open an issue or mark your PR as needing maintainer help. Do not manually edit generated README, category pages or evidence indexes. No functional evaluation is required; empty evidence means unverified, not failed.

## Maintainer responsibilities before merge

Maintainers complete or verify missing schema-required fields, provenance, licensing, known runtime and service requirements, material privacy/security concerns, and generated files and CI. Public evidence changes should pass the offline review in `scripts/review_public_evidence.py` and a human diff inspection. Where feasible, maintainers collect path-bound revision evidence and document remaining gaps. Functional testing is optional and must never be misrepresented. Publisher-reported and independently observed evidence must remain distinct. A green CI is not a security audit or runtime certification.

If an issue or PR lacks technical details, help complete it rather than rejecting it solely for missing optional evidence. Ask contributors only for information or upstream fixes that maintainers cannot safely establish themselves. Keep unresolved material safety, licensing or provenance concerns open until addressed.

Do not submit copied upstream skills or executable scripts, hidden affiliate links, invented metrics, forks presented as originals, unrelated prompts or bulk unreviewed entries. Report moved, archived, duplicated or concerning skills via an issue. New categories are welcome when a meaningful domain does not fit an existing one.
