# Skill supply-chain threat model

Scope: discovery, catalog ingestion, optional installation, activation, and public evaluation evidence. The catalog is not a sandbox or a certification service.

| Threat | Trust boundary | Required maintainer review |
| --- | --- | --- |
| Prompt injection or authority escalation | Upstream content to agent | Treat content as data; reject instructions to override user or host policy. |
| Secret or private data exfiltration | Project to external service | Identify destinations, data classes and credentials; require explicit authorization. |
| Unsafe commands, hooks or mutable packages | Manifest to execution environment | Inspect scripts and dependency references without execution; require separate execution approval. |
| Symlink or path traversal | Download to project filesystem | Resolve paths within approved root; reject escaping paths and unreviewed links. |
| Upstream drift or impersonation | Moving reference to pinned revision | Verify origin, commit, manifest and directory tree; review changes before repinning. |
| Evidence disclosure | Private test environment to public repository | Prefer synthetic fixtures; inspect all published fields and attachments; withhold uncertain material. |
| Unauthorized external writes or charges | Agent to service account | Identify side effects and costs; obtain scoped authorization before acting. |

## Review outcomes

Record observed facts separately from publisher claims. Use unknown when evidence is missing. Material unresolved licensing, provenance or safety concerns block acceptance; absence of optional functional evidence alone does not. Static checks identify review candidates, not proof of safety. Do not execute upstream code during catalog ingestion.

## Public evidence boundary

Use fictional project names, synthetic inputs and public upstream identifiers. Do not publish private repository names, internal commits, customer records, local paths, secrets, raw logs or environment dumps. Automated pattern checks cannot identify every private identifier; maintainers must inspect the final diff and withhold uncertain content.

## Automated public evidence review

Maintainers can run `python scripts/review_public_evidence.py evidence` as an offline gate. The scanner reads only regular UTF-8 files under an approved root, rejects symlinks and escaping paths, and fails closed on oversized, unreadable, non-UTF-8, malformed JSON, empty or incomplete directory scans. It inspects raw text, JSON-escaped text and decoded JSON strings. Findings contain rule IDs and structural locations only.

`--format json` emits a stable report for later contribution automation: `schema_version`, `ok`, documented limits, and per-input opaque `index`, `status`, `reason` and redacted `findings`. Reports must not include matched secrets, untrusted filenames, JSON object keys, personal paths or absolute filesystem locations. Default text output remains suitable for CI logs.

Current limits are 1 MiB per file, 8 MiB total bytes, 512 files across all supplied inputs, 256 findings, JSON depth 64 and 100000 JSON nodes. These bounds protect reviewers from resource exhaustion; they are not a catalog-size cap.

Static signals are incomplete. They do not prove that evidence is public, that a skill is safe, or that a contribution is accepted. Human review remains required. Contributors are not required to run this tool.

## Product constraints

Review is a maintainer responsibility. Contributors may submit a URL and purpose without running tools, creating accounts or paying. Discovery remains provider-neutral and URL-only; optional maintenance tooling must not become a user prerequisite. No catalog-size cap is introduced.


## Intake privacy and authority guard

The trusted intake now scans new skill/source metadata before upstream requests, selected metadata again at candidate generation, and revised metadata before regeneration. Catalog CI scans all committed skill/source records individually and both the evidence and evaluation directories. No global catalog-size limit is introduced by the new metadata check. Recognized credential, personal path, token-bearing URL, and internal-host URL indicators are privacy blocks; reports expose only stable rule or reason IDs. Unexpected, malformed or oversized metadata fails closed. A matching upstream privacy signal blocks even when an older report claims review eligibility; explicit owner digest publication cannot override a privacy block. Correct the upstream revision or submitted metadata and obtain new evidence rather than suppressing the result. NUL-bearing UTF-8 is considered unreviewed binary. Directory aliases through links are rejected by the evidence scanner.

The operational scan identifies apparent authority overrides, privileged shell commands, mutable dependency references, unapproved data-transmission instructions and executable file mode, in addition to existing operational rules. These signals are exceptional, not findings of malicious intent. Syntax examples, safety instructions, and benign executable scripts can trigger review. Review dependency and supporting-file diffs at each pinned revision; no automatic permission to execute, transmit data, install or change pins follows.

Limitations: heuristic text matching cannot determine arbitrary private project identifiers, every credential format, encoding, split strings, runtime data flows or whether instructions are malicious. A maintainer who recognizes private identifiers must withhold the evidence even when automated scans pass; do not place private identifiers or allowlists in public commits. Use sanitized synthetic evidence and an independent reviewer where possible. The static scanner is not a safe sandbox and no universal security certification is asserted.
