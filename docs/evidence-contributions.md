# Contributing skill evaluation evidence

Experimental interface; not a certification or ranking system. See #13 and #14.

## Before testing

Select an exact skill ID from skills.json. Inspect the upstream manifest and supporting files at the reviewed commit. Use an isolated environment without production credentials or sensitive data. Do not execute unreviewed instructions or scripts.

## Record the revision

From the repository root:

```sh
python scripts/collect_revisions.py --skill owner/repo@skill --output revisions.json
```

Replace the example ID with an actual catalog ID. A failed collection exits nonzero; do not submit its output. The collector observes the catalog's pinned revision, not the latest upstream release. New observations record the exact source repository and directory path; reviewed immutable path bindings can be reused without changing their observation date. See [incremental collection](revision-collection.md) for bounded and resumable maintenance runs.

## Record an observation

For functional tests, follow [the pilot protocol](functional-evaluation-pilot.md). Define criteria before running and distinguish manual consultation from native activation.

Create evaluations.json with schema_version 1.0.0 and a records array. Follow schemas/evaluation.schema.json. Copy skill_id, commit and directory_tree from the revision observation. Choose static, installation, activation or functional according to what was actually tested. Set application_mode to manual, native, not_applicable or unknown. A passing activation observation requires native mode and supporting evidence; the validator checks structure, not truth. Record host, host version, model, model version, OS and tools; use null for unknown nullable fields. Describe the method, outcome (pass, fail or unknown), UTC observation date, reporter, affiliation, HTTPS evidence URL and limitations.

Evidence should contain reproducible steps and expected versus observed behavior. Redact credentials, private prompts, personal paths and personal information, including JSON-escaped forms of those values. Disclose publisher or maintainer affiliation. A free or commercial evaluation tool is optional; no particular vendor is required. Maintainers may run `python scripts/review_public_evidence.py` on submitted files; that optional check is not a contributor prerequisite and is not certification.

## Validate and submit

```sh
python -m pip install -r requirements-dev.txt
python scripts/validate_evidence.py --revisions revisions.json --evaluations evaluations.json
```

Open an issue or comment on #14 with the two JSON documents and supporting evidence. Do not replace the catalog or publish fabricated observations. Maintainers will review provenance, scope and reproducibility separately from schema validation. Passing the validator does not establish that a claim is true. Failed and inconclusive observations are welcome.

Reviewed records live in `evidence/revisions.json` and `evidence/evaluations.json`. Maintainers append accepted observations through reviewed pull requests; do not overwrite historical records. The initial registry contains revision observations, not functional results. Automatic external execution and regression certification are not provided.

After applying reviewed registry or catalog changes, regenerate the derived public index with `python scripts/evidence_index.py` and verify it with `python scripts/evidence_index.py --check`. Commit the generated files with the corresponding source change in the same PR. Do not edit the routing map or buckets by hand. See [the URL lookup guide](evidence-index.md).
