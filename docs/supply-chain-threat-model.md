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

## Product constraints

Review is a maintainer responsibility. Contributors may submit a URL and purpose without running tools, creating accounts or paying. Discovery remains provider-neutral and URL-only; optional maintenance tooling must not become a user prerequisite. No catalog-size cap is introduced.
