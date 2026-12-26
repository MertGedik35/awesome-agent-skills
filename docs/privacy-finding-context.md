# Privacy finding context

Recognized privacy signals in skill inventory or catalog metadata remain fail-closed. A privacy block is not eligible for the owner digest exception. This document describes additional review context only. It does not suppress findings, add path exemptions, or authorize publication or merge.

## What the context records

`scripts.intake_privacy_context` reuses the existing privacy scanner and, for `credential-url` findings, adds public-safe host-class labels:

- `finding-retained`
- `userinfo-present`
- `loopback-host`
- `reserved-documentation-host`
- `non-reserved-host`
- `userinfo-loopback-literal`
- `unparsed-credential-url` or `unparsed-host`

The report never includes the matched URL, userinfo, password or file path. A `*.test.mjs` or `tests/` path is not treated as trusted. The same credential-shaped URL remains a privacy finding in a skill manifest and in a test fixture.

Loopback or reserved documentation hosts can indicate a synthetic negative test. They can also hide a reused real secret in fixture text. Context labels are investigation aids, not a determination that the finding is a false positive.

## Current real-world case

Contribution `#113` remains a draft. Pin `3d859ac421ee480e67b221dde5582ca0cf659fba` and later source `00dfa4a57529c31b68f4822221813be49f9d9927` still contain `scripts/check.test.mjs` blob `1d416e7dc0c53e86db140897cb542f256f82affc`. Line 13 matches `credential-url`. The fixture uses a quoted URL trick: userinfo contains a loopback literal and the parsed host is the reserved documentation name `example.invalid`. Line 17 is an operational `unapproved-transmission` signal, not a privacy-rule ID. Intake remains blocked by `privacy_review_required`.

## Policy boundary

Automatically clearing privacy findings, exempting test paths, or allowing an owner digest to override a privacy block would weaken the current fail-closed rule in `docs/acceptance-policy.md` and `docs/supply-chain-threat-model.md`. Any such change requires explicit owner approval, threat-model revision, regression tests and a migration plan. Until then, context evidence must not publish or merge `#113`.

## Maintainer command

```sh
python -m scripts.intake_privacy_context PATH
```

The command reads a local UTF-8 file and prints redacted context. It does not fetch upstream content.
