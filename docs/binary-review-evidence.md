# Binary review evidence

Trusted intake currently fails closed when a skill inventory contains a non-UTF-8 blob, a NUL-bearing blob, or a file above the 256 KiB per-blob review limit. Those outcomes remain `unreviewed_binary` or `unreviewed_budget`. This document describes additional review evidence only. It does not change acceptance class, publication or merge authority.

## What the evidence records

`scripts.intake_binary_evidence` inspects already-fetched, Git-identity-verified bytes. It records:

- SHA-256 and size
- content magic type (`png`, `jpeg`, `gif`, `webp`, `pe`, `elf`, `macho` or `unknown`)
- optional image header dimensions when a bounded parser succeeds
- declared filename extension as an untrusted hint, plus whether that hint matches the magic type
- inspection status: `header_parsed`, `magic_recognized`, `truncated_header`, `unknown_type`, `empty` or `over_budget`

The inspector never executes the blob, never trusts the file extension as the type, and never treats a recognized image header as a safety certification. `publication_authorized` stays false and `acceptance_effect` stays `none`.

Oversized inventory entries are not fetched. Intake records size and the applicable limit only.

## Current real-world cases

These observations are review evidence, not acceptance:

- Contribution `#106` pin `cdd3eca985614877cfb59f0d41da35d06836da11` still contains `skills/itwalks/examples/pup/pup.webp` blob `7feb01a7fddbbeb3824075eb1508ce9ec575c05b` (8,010 bytes). Bounded inspection can identify WebP magic and header fields. Intake remains blocked by `unreviewed_binary`.
- Contribution `#95` pin `1fcaf35c5401d758d25f25d970d9588fcc489ee6` contains `examples/after.png` blob `e6895b3f0e552718941c4f8f00ea6863cb7d758f` (93,591 bytes) and `examples/before.png` blob `b87ee51de0a9045fda7fde0a55bd340e7977de2b` (300,304 bytes). The second file exceeds the 256 KiB review limit. Binary evidence cannot complete that inventory while the budget rule remains in force.

## Policy boundary

Changing `unreviewed_binary` or `unreviewed_budget` from fail-closed blockers into a reviewed or exceptional path would be a new acceptance authority. That requires an explicit owner-approved policy amendment, migration notes, regression tests and revocation rules. Until then, recognized image evidence must not publish or merge a contribution.

## Maintainer command

```sh
python -m scripts.intake_binary_evidence PATH --declared-path examples/after.png
```

The command reads a local file and prints structural evidence. It does not fetch upstream content.
