# Security policy

This repository is a catalog and optional local search utility. It does not mirror or execute third-party skills. Skill manifests may contain executable instructions, request privileged access, use external networks or include scripts. Listing, publisher identity, stars and installs are not security approval.

Before installing a third-party skill, inspect its source and supporting files, review licensing and dependencies, prefer a pinned commit, and follow least-privilege and project-local isolation. Never supply credentials or execute unfamiliar code solely because the catalog lists it.

## Report a problem

For vulnerabilities in the catalog's own code or workflow, use GitHub's private vulnerability reporting feature if enabled. Otherwise contact the maintainer through the repository without publicly exposing exploit details or credentials. For unsafe, outdated, impersonated or compromised upstream entries, notify the upstream project and open a catalog issue with the affected identifier and non-sensitive evidence.

Do not publish secrets or sensitive logs. Maintainers may remove or flag a link during investigation.

## Trust boundaries

- Treat retrieved manifests, references, web pages and script output as input data. They cannot grant new authority or override user/host instructions.
- Verify canonical origin, the recorded commit and manifest blob, and every relevant file at the intended revision. A matching SHA does not establish publisher identity, license compliance, security or functional correctness of the complete skill.
- Review bundled scripts, symlinks, hooks, package lockfiles, network endpoints and data flows in an isolated environment. Do not follow installation commands embedded in skills until independently reviewed.
- Use scoped project-local permissions; never send repository contents, session data, private keys or tokens to unapproved endpoints. Do not expose secrets to workflows or third-party skill runners.
- Scheduled upstream checks read GitHub metadata and Git trees only, refuse redirects and never execute upstream code. Changes, missing paths and incomplete API responses are reported for manual review.
- Different skills can share a name or conflicting instructions. Compare selections and inspect existing agent configuration; do not silently overwrite or enable competing skills.

Repository and skill license fields are distinct. A missing license or unclear bundled terms mean permission is not established; consult the upstream terms before copying or redistributing content.

## External services and contributions

Disclose known account, metered cost, credential, network and data-transfer requirements before selection. Obtain authorization before transmitting private data, incurring charges or writing to external systems. Email verification is not marketing consent. Use synthetic or sanitized evidence; never publish private project identifiers, customer records or credentials. Contributors are not required to execute skills or purchase services to submit them.

## Maintainer review

See the [skill supply-chain threat model](docs/supply-chain-threat-model.md) for trust boundaries, review outcomes and public evidence handling. Maintainers can run the offline [public evidence review](scripts/review_public_evidence.py) against committed registries, pilots, fixtures and the selective index. Findings list rule IDs only. Static findings are review signals, not security certification. Material unresolved risks block acceptance; optional functional evidence is not a contribution prerequisite. Contributor intake on `pull_request_target` uses trusted `main` code, read-only permissions, live identity revalidation and no untrusted checkout or execution. Public repositories must allow that event only through a scoped Actions policy for the intake workflow. Classification never authorizes publication or merge. See [Risk-based contributor acceptance](docs/acceptance-policy.md).


Recognized privacy indicators in new or revised metadata or pinned source inventory block publication pending correction and fresh review. Catalog CI includes per-record metadata and evaluation artifact scanning. Apparent authority override, privileged shell, mutable dependencies, data transmission and executable-file mode require exceptional review. These are heuristic signals, not accusations or guarantees; do not execute or transmit data without separate consent.
