# Read-only candidate discovery

Related to #23. Optional maintainer tooling; it does not replace URL-only catalog discovery or contributor intake. No account, API key, installer or paid service is required for end users.

## Authorized sources and scope

Use public GitHub repository coordinates obtained from reviewable public search results, contributor suggestion issues, or an explicitly selected public publisher. Never seed private/internal repositories, arbitrary URLs, or scraped personal data. Public repository identity is revalidated before reading its tree. The CLI uses the existing GitHub HTTPS transport (no redirects), read quota guard, and bounded request cache.

```sh
python -m scripts.discover_candidates --repo buddy/buddy-plugin --repo dmae97/adaptorch-skills --max-per-repository 2 --max-candidates 10
python -m scripts.benchmark_candidate_discovery
```

The first command inspects the default branch at a resolved SHA. It does not update existing skill pins. It enumerates exact SKILL.md paths from a complete bounded recursive Git tree, skips existing case-sensitive repository/path identities before any manifest reads, and verifies a new nested manifest's path-bound commit, subtree and Git blob bytes via the existing immutable revision helpers. A root manifest is flagged until the separate repository-root intake support is available. Unrecognized headers, malformed/truncated trees, links, binary data, private indicators, unknown licenses and failed inspection are not accepted. Candidate license file blobs from ancestor directories are byte-verified; their scope, terms and compatibility require human interpretation. Operational signals are partial and do not establish safety. No upstream files are executed.

Repository stars are dated queue-order hints only, never skill usage or quality metrics; zero-star projects are eligible. A per-repository review budget prevents a single large repo monopolizing a run. No global catalog size limit is introduced. Duplicate paths are rejected, existing qualified IDs and in-batch same-ID collisions block, and identical manifest blobs are overlap signals rather than automatic quality decisions. A bounded manifest scan cannot prove that a candidate is unique or safe. The simple header recognizer intentionally defers unsupported YAML.

Output is an unapproved report, not a catalog patch; all records require human review regardless of stars or static signals. No publisher attribution is inferred. Review source/license contents, full inventory and supporting files, requirements, provenance and existing contributor PRs using the existing intake workflow before making any catalog change. Preserve contributor attribution. Never publish or merge directly from discovery output. The tool neither contacts contributors nor writes to their forks.

`complete` means the bounded enumeration/inspection work was not deferred or interrupted; individual candidates can still be blocked. Work budgets are per-run; narrow the seeds or increase the per-repository budget to cover additional paths. No persistent cursor or automatic scheduled discovery is implemented. Failed repository reads, pauses and deferred work are explicit, not successful coverage. The existing catalog is the incremental skip set; discovery never writes an acceptance checkpoint.

## Public pilot — 2026-12-26

[Report](discovery-pilots/2026-12-26.json) against catalog main `937b69e382e9bc4e72f8a487dbd5018e6b6d5474` (245 skills / 45 sources). Seeds from public GitHub repository search `topic:agent-skills is:public` (DietrichGebert/ponytail, Leonxlnx/taste-skill) and contributor suggestions [#36](https://github.com/MertGedik35/awesome-agent-skills/issues/36), [#52](https://github.com/MertGedik35/awesome-agent-skills/issues/52), [#55](https://github.com/MertGedik35/awesome-agent-skills/issues/55). Discovery code was run against live GitHub connector responses retained temporarily; when raw blob endpoint access was unavailable, exact-commit file bytes were fetched through the connector and verified by the same Git hash check. This validates the read-only algorithm against actual public data, not a hosted CLI or schedule run. Repository stars are reported API observations, not independently audited.

Nine candidates had verified manifest/subtree/ancestor license file identities; 31 additional paths were deferred by the two-per-repository budget. The report contains no copied upstream manuscript or runtime outcomes. In particular the two AdaptOrch paths are not the originally suggested adaptorch-verify; #52's source license is reported as restricted and requires separate review. Buddy requires account/CLI/payment/data-transfer review; build-rattle needs separate toolchain and attribution review. Ponytail's two paths may be host variants; further deduplication/overlap inspection is required. No source is accepted, published or added to metrics.

Synthetic selection benchmark (Python, median of five local runs): 1,000 paths / 900 existing skipped / 100 new selected; 10,000 paths / 9,000 skipped / 1,000 new selected. Local medians 4.300 ms and 51.311 ms respectively; zero network requests. Measures incremental path selection only, not end-to-end live API latency, installation, or skill quality. Reproduce with the benchmark command above.
