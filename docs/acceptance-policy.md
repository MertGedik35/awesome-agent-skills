# Risk-based contributor acceptance

This policy reduces repeated manual bookkeeping. It does not weaken digest binding, trusted-base execution, least privilege, attribution, evidence history, or the separation of publication and merge.

Classification never sets `publication_authorized` or `merge_authorized`. Routine classification alone is never sufficient for acceptance.

## Versioned standing policy

The machine-readable record is [`governance/acceptance-policy.json`](../governance/acceptance-policy.json). Policy identity, enablement, revocation, emergency disable, gate flags and CI job names are versioned there. Authorization receipts bind `policy_id` and the SHA-256 of that file.

Emergency disable:

- set `enabled` to `false`, `revoked` to `true`, or `emergency_disable` to `true` in the policy record on `main`
- or set the repository variable `ACCEPTANCE_AUTOMATION` to `disabled`

Revoke a contribution or digest by adding it to `revoked_prs` or `revoked_digests`. A later `main` commit, source head change, report change or candidate-file change invalidates outstanding digests. Fresh routine decisions may be authorized by this standing policy after reinspection. Stale digests are never reused.

## Classes

Trusted intake emits a public-safe `acceptance_class` with rule IDs only:

| Class | Meaning | Policy action |
|---|---|---|
| `routine` | Add-only catalog inspection completed, license candidates exist, and no exceptional or elevated operational signals were found | Eligible for the publication gate and, separately, the merge gate after every mandatory check passes |
| `elevated` | Inspection completed, but mutable instruction URLs or external side-effect signals were found | Explicit human review; automation does not publish or merge |
| `exceptional` | Unknown license, incomplete static review, remote installer, credential transfer, paid operation, persistent configuration, third-party processing, apparent authority override, privileged shell, mutable dependency, unapproved transmission, or executable file | Explicit human review; do not treat a green scan as acceptance |
| `blocked` | Inspection failed closed, including recognized privacy signals in source text or new/revised metadata | Investigate; do not publish |

A privacy block is not eligible for the owner digest exception; investigate or correct the source/metadata before obtaining a fresh inspection. Operational signals (including educational examples and executable files) may overclassify benign content; a separate human judgment remains required. Zero signals are not a safety certification. Runtime behavior remains unverified. License candidates still require interpretation; a routine class means no exceptional or elevated static rule fired and a license candidate was found, not that licensing or runtime behavior was certified.

## Separate gates

1. **Read-only intake** inspects eligible pull requests with trusted `main` code. It never checks out or executes contributor code, never publishes, and never merges. Automatic intake uses `pull_request_target` and therefore requires the scoped GitHub Actions event policy described in [Maintainer contribution intake](contributor-intake.md).
2. **Publication gate** reinspects, recomputes classification from the trusted report, binds a fresh decision digest, and may publish a maintainer candidate only for a current `routine` receipt.
3. **Merge gate** is independent. It requires the publication receipt, exact candidate CI, native pull-request CI, provenance, generated-file regeneration, evidence-history preservation, live identities and an active merge flag. At most one catalog candidate is merged per run.

Owner `workflow_dispatch` publication remains available for elevated and exceptional contributions after explicit digest review. That path still does not merge.

## What automation may do

- Inspect, regenerate, classify, refresh after base drift, retry provider pauses, and verify exact candidate CI
- Open read-only intake automatically for eligible non-draft contributor pull requests targeting `main`
- Prepare and publish routine candidates in a bounded batch against one `main` SHA
- Merge one routine candidate only after the separate merge gate succeeds
- Keep original contributor pull requests, attribution and evidence history
- Emit machine-readable authorization receipts and audit artifacts

## What automation may not do

- Treat classification as publication or merge authorization
- Enable unconditional GitHub auto-merge
- Reuse a digest after `main`, source head, report or candidate files change
- Publish or merge elevated, exceptional or blocked contributions
- Write to an unrelated contributor fork
- Execute upstream skill instructions
- Contact contributors

## Sequential merges

Publish and verify candidates against one `main` SHA. Merge at most one catalog candidate, wait for `main` CI, then refresh remaining contributions. Do not reuse a digest from the previous base. A merge performed with `GITHUB_TOKEN` does not emit a `push` event, so the merge job dispatches **Catalog checks** and **Refresh stale intake decisions** on `main` after a confirmed merge.

## Human review

Elevated and exceptional contributions stay on the owner digest path. Blocked contributions remain fail-closed. Maintainers can group receipts with `python -m scripts.intake_review_packet`. See [Maintainer contribution intake](contributor-intake.md).
