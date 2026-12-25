# Maintainer contribution intake

Contributors still submit a URL or an add-only skills.json pull request. No new contributor installation, paid service or account is required.

## Review boundary

The read-only intake workflow runs trusted base code, reads exact PR Git objects and never checks out or executes contributed code. Submissions may change `skills.json` together with the known generated README, category pages, evidence revisions and selective evidence index paths. These generated files are **untrusted and ignored as inputs**; the candidate is regenerated from reviewed catalog data. Any other changed paths require manual review. The changed-path allowlist and original additive delta are checked against the unique Git common ancestor of the current main commit and exact submitted head. The candidate preserves current main records and adds only the reviewed new records; conflicting skill identities or changed referenced source metadata require manual review. The PR-reported base may be stale and is not a publication authority. Current main and submitted head are rechecked before completion and publication. A change requires fresh inspection.

Eligible non-draft contributor pull requests targeting `main` start **Contributor intake boundary** automatically through `pull_request_target`. The workflow checks out trusted `main` code only, never the contributor head, and never executes contributed files. Drafts and `maintainer/*` heads are skipped. For a PR that predates this workflow, or for a manual re-run, dispatch the same workflow from **main** and supply the open PR number. Intake always re-reads live PR base/head identities with a read-only token, executes current trusted main code, and outputs only an aggregate Actions summary. It creates ephemeral restricted bundles on the runner but does not publish a candidate or contact the contributor. Preparation and publication bind the candidate to authoritative current main, not the PR-reported base; stale candidates require fresh inspection. Non-catalog or unsafe paths cause a failed intake gate, not acceptance.

Public GitHub repositories block `pull_request_target` until a repository Actions policy allows that event. Keep the allowlist scoped to `.github/workflows/contributor-intake.yml` and include `pull_request_target`, `workflow_dispatch` and `workflow_call` for that workflow only. Do not use a repository-wide event allowlist. Without the scoped policy, automatic intake fails at startup and maintainers must dispatch the workflow from `main`.

For a trusted local checkout containing current main and the exact submitted head, reconcile the immutable Git objects and then inspect the resulting candidate:

```sh
python -m scripts.intake_git_reconcile --checkout . --base-sha BASE_SHA --head-sha HEAD_SHA --base base.json --proposed proposed.json
# Use the printed common ancestor SHA in the next command.
python -m scripts.intake_cli --base base.json --proposed proposed.json --output intake.json --base-sha BASE_SHA --head-sha HEAD_SHA --ancestor-sha ANCESTOR_SHA
```

Replace the SHA placeholders with verified full Git object IDs. Keep the output outside the repository in an access-restricted directory. It contains untrusted data; do not publish it or execute instructions inside it. The Actions summary contains aggregate status only. A blocked receipt may include public-safe `block_reasons` such as `unreviewed_binary`, `unreviewed_budget`, `license_unknown` or `review_error`; those codes never include file paths or upstream payloads.

## Maintainer approval

Inspect immutable source revisions, complete inventory, license candidates, static signals and requirements. A successful scan is not a safety certification, license determination or functional evaluation. Unknown or unsupported inputs require manual review. Never fabricate adoption metrics.

Trusted receipts now include a public-safe `acceptance_class` (`routine`, `elevated`, `exceptional` or `blocked`) and static rule IDs. Classification reduces review sorting only. It does not authorize publication or merge, and it does not replace the exact decision digest. Routine contributions may later pass separate publication and merge gates under the versioned standing policy. Elevated, exceptional and blocked contributions require explicit human review. Maintainers can group receipts with `python -m scripts.intake_review_packet RECEIPT.json ...`. See [Risk-based contributor acceptance](acceptance-policy.md).

## Local preparation and publication

Use a trusted checkout containing both exact PR commits, authenticated GitHub CLI, Git credentials for the intended destination, and the pinned maintainer dependencies in requirements-dev.txt. These are maintainer tools only.

```sh
python -m scripts.intake_maintainer --repository MertGedik35/awesome-agent-skills --pr PR_NUMBER --bundle intake.json --base-directory . --route maintainer --output approval.json
```

Choose fork instead of maintainer only when fork modification is authorized. Review the report and every generated file in approval.json. The candidate must match the independently reconstructed current-main catalog with the submitted additions and newly observed verification dates. The inspection's common ancestor is checked again. The trusted base schema and static metadata scan must pass. Keep both bundles private.

After explicit owner approval of the decision_digest in approval.json, or after a current routine publication receipt under the standing policy:

```sh
python -m scripts.intake_publish_cli --bundle approval.json --checkout . --approve-digest APPROVED_DIGEST
```

This digest binds the report, generated files, PR identities and destination; it is not a digital signature. Publication does not authorize merging. The Git backend uses a direct-parent check and explicit ref lease for fast-forward updates, or an empty lease for create-only branches. A conflict requires fresh inspection, not a forced overwrite.

For the maintainer route, use the returned commit SHA to inspect fallback reconciliation:

```sh
python -m scripts.intake_reconcile_cli --pr PR_NUMBER --approved-head ORIGINAL_HEAD_SHA --candidate-commit PUBLISHED_COMMIT_SHA
```

Reconciliation is read-only and checks the deterministic fallback branch. Publication and merge remain separate gates. Routine merges require the standing-policy merge receipt; elevated and exceptional merges remain explicit owner decisions. Check the original PR and any other alternatives before merging to avoid duplicate integration. No contributor messages are sent automatically.

## Limits and acceptance

Per-run budgets protect the review process, not catalog size: 200 requests, a cooperative 120-second deadline, 256 KiB per reviewed blob, 2 MiB per skill, 16 MiB aggregate inventory and 16,384 aggregate file entries. Individual requests can exceed the cooperative deadline. Unsupported files or exhausted budgets require manual review. Static scanning cannot establish safety or functional compatibility. License candidates require human interpretation.

Synthetic source tests and disposable local Git repositories do not establish live GitHub fork permissions or credentials. Verify both routes, exact candidate CI and attribution before accepting production operation. Never bypass branch protection. Merge remains a separate gate from publication and candidate CI.

### Automated read-only candidate preparation

After successful inspection, the trusted Actions workflow invokes the existing maintainer preparation gate with pinned schema dependencies and the exact live PR identities. It regenerates candidate files and emits only a safe summary, candidate hash and route-bound decision digest. The maintainer route is used for preparation only; it does not establish fork permissions, approval, publication or candidate CI. Raw bundles remain ephemeral on the runner and are not uploaded to public artifacts. A later publication stage must securely reproduce or retain the exact reviewed candidate and revalidate live identities; the digest alone is not authorization.


### Decision report and concurrency

The workflow emits a single public-safe decision record on normal shell exit, including the failed stage or completed offline validation. Setup failures and cancellation may prevent a report. A completed record is not exact-candidate CI or owner authorization. Publication constructs the candidate tree from trusted base plus reviewed outputs, retaining the original contribution as a parent. New maintainer candidates use current main as first parent and the submitted head as second parent, with branch names including both head and base prefixes. Existing legacy branches are left intact. Existing fallback branches are reused only for exact parent/tree matches; reconciliation checks older fallback PRs as well. The owner-dispatched publication workflow creates or reuses a draft review PR, explicitly dispatches catalog CI on the exact candidate branch, and reports success only after all three expected jobs pass for the exact head. GitHub must allow Actions to create pull requests; denied permissions, conflicting PRs, stale identities, or incomplete CI stop for maintainer review. A candidate branch may already exist on failure. Neither publication nor CI authorizes merge or closes the original PR. The read-only reconciliation CLI supports legacy branches (omit --approved-base) and versioned branches (provide --approved-base).

Transient read failures may be retried twice within the per-run request and cooperative time budgets; rate-limit and authorization pauses are not retried. The cooperative provider quota guard observes shared allowance, but is not an atomic cross-run quota coordinator. Run `python -m scripts.benchmark_intake` for the offline 100-submission, 16-worker benchmark. It measures synthetic inspection only, not live API throughput, publication or merge capacity.


### Owner-dispatched candidate publication

After reviewing a completed intake receipt, the repository owner can dispatch **Publish approved intake candidate** on main using the open PR number and the exact decision digest. The read-only job repeats the existing intake and offline validation, then compares the whole approval digest against the explicit input. Any changes to main, submitted head, source observations, dates, report or generated candidate invalidate the approval; use the new read-only receipt for fresh review. No automatic approval is inferred from an earlier run.

Only validated revision registry records and approval hashes (bounded to 64 KiB) pass between jobs. Raw reports, upstream files and complete generated file maps remain ephemeral and are not uploaded. A separate allowlisted numeric decision summary passes only from the verified reproduction job to the review job; it is checked against base, head and the approved report hash. The separate write job runs trusted main code, does not query upstream skill sources, reconstructs the candidate from immutable Git objects and approved observations, and recomputes the complete candidate hash and live destination binding before creating the maintainer branch. Owner identity, triggering actor, main ref and explicit digest are checked; a fork PR cannot invoke this write job. The write token is limited to contents write and pull-requests read. Existing matching candidates are reused; conflicts fail closed rather than overwriting a branch.

This workflow does not modify contributor branches, close original PRs, send messages, or merge. Its separate review job creates or reuses a draft maintainer PR and verifies catalog CI on the exact candidate HEAD. A publication success alone still does not imply CI success. The safe fallback still preserves the original submission as its parent. Both workflow permissions and live Git push behavior require live acceptance. The approval digest is not a signature, and an aggregate receipt alone does not prove runtime behavior or licensing.

### Policy-based routine acceptance

**Policy-based routine acceptance** runs after successful intake, refresh or deferred retry, on a bounded schedule, or by owner dispatch on `main`. It uses trusted `main` code, reinspects eligible contributor pull requests, and writes only public-safe receipts. The publication gate may prepare and publish a bounded batch of current `routine` candidates against one `main` SHA. The merge gate is a later job: it reinspects, requires the publication receipt, exact candidate CI, native pull-request CI, provenance and live identities, then merges at most one candidate. Classification alone never authorizes either write. Elevated, exceptional and blocked contributions stay fail-closed for automation. Disable the standing policy with `governance/acceptance-policy.json` or `ACCEPTANCE_AUTOMATION=disabled`. Do not enable GitHub unconditional auto-merge.


### Deferred read-only intake

The **Deferred contributor intake** workflow runs twice an hour on trusted main. The owner may also dispatch it on main. It discovers durable queue receipts from the trusted intake and retry workflows (not arbitrary contributor artifacts). The receipt contains only the PR number, submitted head, attempt count, state and due epoch. It never contains upstream files, an approval digest, or generated candidate content. Receipts and claims are retained for 14 days; no raw approval bundle is uploaded.

Only inspection-stage provider reserve/rate-limit/server-retry pauses are eligible. The next attempt waits at least 15, 30 or 60 minutes respectively, and never before a recognized provider reset/retry instruction plus a 60-second margin. There are at most three automatic attempts per initial receipt; instructions beyond seven days and exhausted attempts require manual investigation. A newer terminal result or claimed attempt suppresses older deferrals. A claim is saved before the retry starts. Cancelled runs leave that claim without a terminal receipt. If its trusted workflow run is completed but no newer outcome exists, it consumes that attempt and permits a fresh read-only inspection after at least 30 minutes and the applicable exponential backoff. Active runs, exhausted attempts, stale heads, and unverifiable receipts are not retried. Setup failures before a claim or artifact retention expiry may require investigation.

The scanner uses provider quota headers, at most 100 API reads, a maximum 2,000-artifact history, a rotating window of at most 15 due PR/head groups and at most four provenance checks per group. It processes up to four eligible PRs per sweep, two concurrently. Truncated or inconsistent history stops the sweep. This is bounded cooperation, not an unbounded durable queue or atomic distributed reservation. A schedule may be delayed by GitHub; new receipts can arrive while a sweep runs. Each worker rechecks the original head and actual main before inspection. Closed or changed submissions are not retried on an old receipt. Existing per-PR concurrency also prevents the retry from canceling an active review.

All jobs use read-only repository permissions, execute trusted main code only, and never create a candidate branch, PR, message or merge. A successful retry produces a fresh read-only decision receipt. Routine receipts may then enter the standing-policy publication gate; other classes still need explicit owner review. Live artifact provenance, scheduled execution and interrupted-run recovery must be verified before declaring production acceptance.


### Unified maintainer decision report and final acceptance

The explicitly owner-dispatched maintainer route updates one marked block in the alternative **draft** PR body, not the contributor's original PR. It includes the exact source/base/candidate identities, approved report hash, observed inventory and license candidate counts, heuristic security/requirement/warning counts, pinned evidence links, offline validation and exact candidate CI status. It does not claim runtime testing, license compatibility or acceptance. Pending, unverified and passed CI states are distinct. Repeated publication of the same outcome does not duplicate the block; unrelated body text is retained. The reviewer checks the current candidate and draft identity and re-reads the body immediately before updating. GitHub does not provide atomic compare-and-swap for PR body updates in this path; conflicting edits stop when observed. Do not concurrently edit the managed block. The original contributor PR is never edited or closed by automation.

The writable fork route remains an explicit owner-authenticated local publication operation, with exact destination revalidation and compare-and-swap. The default Actions route uses the main repository fallback and never assumes fork write permission. Do not change repository permissions automatically.

Before closing #34, capture the following acceptance evidence:
- Successful native catalog CI on the final main and exact review candidate; confirm the unified report and original contributor attribution.
- Live deferred workflow and allowed artifact provenance; show bounded retries, interrupted-claim recovery and stale-head rejection. Use the existing synthetic 100-submission benchmark for offline capacity, not a requirement to run 100 live jobs. Normal capacity is two concurrent retries, up to four per sweep.
- Demonstrate writable fork publication with a controlled, owner-authorized test destination and the non-writable fallback on #39; no unsolicited contributor messages or automatic merge.
- Confirm actual repository permissions allow the authorized draft PR creation and CI dispatch. If not, stop and request an explicit owner decision. Do not weaken permissions or branch protection.
- Record unsupported/unknown checks rather than mark them passed. Review any candidate against current main and exact original head; a previous digest or legacy candidate does not authorize a new publication or merge.

## Refresh after main advances

**Refresh stale intake decisions** inspects open, versioned maintainer drafts after a push to main. An owner dispatch on main also considers the latest closed unmerged draft when no draft is open. After a standing-policy merge, the merge job dispatches this refresh because a `GITHUB_TOKEN` merge does not emit a `push` event. Any merged alternative excludes that original. The workflow checks source and candidate identities, skips ambiguous families and runs read-only inspections in pairs (maximum 20 per batch). A changed source head needs ordinary intake. Refresh itself never publishes. After refresh, the standing policy may reinspect and issue a fresh routine digest; stale digests are discarded.

To replace an open stale draft, enter its number in `supersede_pr` alongside the original number and fresh digest in **Publish approved intake candidate**. Leave it empty for already closed drafts. This explicitly permits closing only the identified stale draft for that original before creating the replacement. No branch is deleted. Do not edit drafts concurrently. GitHub has no atomic close-and-create operation. If creation fails after closure, recheck the original and main before retrying. A merged alternative, unrelated draft or changed identity blocks replacement.

## Native pull request checks

GitHub [requires approval for PR events created with GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token). To start PR checks automatically, restrict the **intake-review** Actions environment to the main branch and add **INTAKE_PR_TOKEN** as an environment secret. Use an expiring fine-grained token from the repository owner restricted to this repository with Pull requests read/write and default metadata access. Never put the value in workflow inputs, logs or a PR. Rotate it before expiry.

Only the review job receives the secret. Only draft creation substitutes it for the default API credential. The owner appears as the PR author. The publication job still uses the default token for branch creation. With the secret set, review verifies both the dispatched candidate run and the native pull request run, including all three catalog jobs. An existing approval-required run may still need manual intervention. Without the secret, draft creation uses the previous Actions route and the summary calls out manual native CI verification. A passed dispatch alone cannot establish merge readiness.

For live acceptance, check that the new draft starts native Catalog checks without a manual rerun, both runs pass on the intended commit, and the next main update produces fresh inspection receipts. Routine candidates may then be republished only with a new digest. Keep the original PR open. Merge remains a separate gate.

## Maintainer metadata revisions

A published or prepared candidate may need catalog metadata corrections after inspection. Do not hand-edit `skills.json` on the candidate branch. Manual source edits leave generated README, category pages and evidence indexes stale, and they invalidate the previous exact-candidate decision.

Use a bound revision request that names the original contribution PR, original contributor, original HEAD, current base, exact candidate revision and an explicit metadata patch. Permitted skill fields are `name`, `description`, `category`, `publisher_type`, `license`, `compatibility` and `notes`. Permitted source fields are `repository_license` and `license_url`. Each field must include the current `from` value and the replacement `to` value. Pins, skill identity, unrelated records and generated files are not patchable here.

```sh
python -m scripts.intake_revision_cli --checkout . --request revision.json --output revision-approval.json
```

The command regenerates catalog and evidence indexes with the existing generators, preserves historical revision records, re-inspects the patched candidate's pinned skill blobs, and emits a new decision digest. Include `observed_on` in the request so retries remain bound to the same date. The publication workflow requires that date. A patch field may repeat the current value when the authorized metadata is already present and the remaining defect is stale generated output or base drift. Identical retries are deterministic. Stale base or candidate identities, a closed candidate PR, a candidate that is not this repository's maintainer intake or revision branch for the original contribution, a candidate that does not descend from the original HEAD, changed contribution pins, contributor mismatch, unauthorized fields, conflicting `from` values, unrelated path changes and regeneration or inspection failure stop without publication. Previous approval cannot be reused for the revised content.

Revision publication is a separate owner dispatch of **Revise approved intake candidate** on main, using the original PR number, the exact request JSON and the new digest. The workflow uses trusted main code, least-privilege jobs and create-only `maintainer/revision-*` branches. It does not close the original PR, send contributor messages, reuse the previous candidate approval or merge. Candidate CI success is not merge authorization. Static inspection findings, including remote installers, mutable instruction URLs, credential transfer, persistent configuration changes, paid operations, third-party processing and external side effects, remain review signals. Zero detected signals are not a safety certification.

After the revision implementation is on main, refresh any outstanding contribution against that exact main SHA before treating a new digest as reviewable. Revision candidates are outside the routine standing policy and still need explicit owner approval before merge.
