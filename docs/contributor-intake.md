# Maintainer contribution intake

Contributors still submit a URL or an add-only skills.json pull request. No new contributor installation, paid service or account is required.

## Review boundary

The read-only intake workflow runs trusted base code, reads exact PR Git objects and never checks out or executes contributed code. Mixed-file submissions require manual review. Stale base/head identities require a fresh inspection.

For a trusted local checkout, extract the exact base and head skills.json blobs into separate files and run:

```sh
python -m scripts.intake_cli --base base.json --proposed proposed.json --output intake.json --base-sha BASE_SHA --head-sha HEAD_SHA
```

Replace the SHA placeholders with verified full Git object IDs. Keep the output outside the repository in an access-restricted directory. It contains untrusted data; do not publish it or execute instructions inside it. The Actions summary contains aggregate status only.

## Maintainer approval

Inspect immutable source revisions, complete inventory, license candidates, static signals and requirements. A successful scan is not a safety certification, license determination or functional evaluation. Unknown or unsupported inputs require manual review. Never fabricate adoption metrics.

The generation and publication Python interfaces are maintainer-only building blocks. Generate the candidate using trusted base registries, review every resulting change and bind approval to the exact report and candidate digest. Publication requires an authenticated owner transport and a trusted Git checkout with explicitly configured remote mappings. Ref leases and parent checks protect the intended fast-forward or create-only fallback. Never bypass branch protection.

The current implementation does not automatically merge, send contributor messages, or reconcile fallback PRs. Live GitHub authentication and end-to-end operation must be verified before production use. A maintainer must separately approve the final merge.

