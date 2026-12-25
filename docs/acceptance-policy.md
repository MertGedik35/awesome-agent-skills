# Risk-based contributor acceptance

This policy reduces repeated manual bookkeeping. It does not weaken digest binding, trusted-base execution, least privilege, attribution, evidence history, or the separation of publication and merge.

## Why routine contributions still need owner action

Every successful intake currently ends as `human_review_required`. The decision digest binds the report, generated files, live pull request identities and destination. A later `main` commit invalidates outstanding publication approvals. Publication and merge remain separate owner decisions. Those controls stay mandatory.

The repeated work is therefore not evidence collection. It is the lack of a stable distinction between a routine catalog addition and a contribution that needs exceptional judgment, plus the fact that every `main` advance forces a fresh digest.

## Classes

Trusted intake now emits a public-safe `acceptance_class` with rule IDs only:

| Class | Meaning | Owner action |
|---|---|---|
| `routine` | Add-only catalog inspection completed, license candidates exist, and no exceptional or elevated operational signals were found | Review the receipt and approve the exact digest if the listing is acceptable |
| `elevated` | Inspection completed, but mutable instruction URLs or external side-effect signals were found | Read the disclosures and static findings before approving a digest |
| `exceptional` | Unknown license, incomplete static review, remote installer, credential transfer, paid operation, persistent configuration, or third-party processing | Human judgment is required; do not treat a green scan as acceptance |
| `blocked` | Inspection failed closed, including unreviewed binary or oversized supporting files | Investigate the public-safe `block_reasons`; do not publish |

Zero signals are not a safety certification. Runtime behavior remains unverified. Classification never sets `publication_authorized` or `merge_authorized`.

## What automation may do

- Inspect, regenerate, classify, refresh after base drift, retry provider pauses, and verify exact candidate CI
- Group public-safe receipts with `python -m scripts.intake_review_packet` so routine, elevated, exceptional and blocked items can be reviewed separately
- Keep original contributor pull requests, attribution and evidence history

## What automation may not do

- Publish or merge without the existing owner digest and merge gates
- Reuse a digest after `main`, source head, report or candidate files change
- Write to an unrelated contributor fork
- Execute upstream skill instructions
- Treat classification as a substitute for provenance or license review

## Proposed later change, not yet authorized

A later owner decision could allow one dispatch to publish several already reviewed **routine** digests, still failing closed on drift and still requiring a separate merge decision. That change is not implemented here because it would alter the current one-digest publication workflow.

## Sequential merges

Publish and verify candidates against one `main` SHA. Merge at most one catalog candidate, wait for `main` CI, then refresh remaining contributions. Do not reuse a digest from the previous base.
