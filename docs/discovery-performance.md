# Discovery performance baseline

Measured 2026-12-19 in an isolated Linux x86_64 development container with Python 3.12.16. This is an offline synthetic benchmark of the evidence layer, not an agent/model quality evaluation, live network benchmark or scalability guarantee.

## Reproduce

From a checkout, optionally run the standard-library benchmark:

```bash
python scripts/benchmark_discovery.py --sizes 1000 10000 --shortlist 5 --repeats 3
```

No model, credentials, external requests, tool installation or paid service is used. No synthetic records are written to the verified registries. Each fixture skill has one distinct directory, one revision and one synthetic evaluation of unknown outcome; 50 skills share a synthetic repository and commit. Five fixed, evenly spaced IDs form the shortlist. The benchmark verifies that selective and complete lookups return exactly the same records.

Wall times are medians of three local executions. Peak Python allocations are measured in a separate invocation with tracemalloc, not process RSS; fixture construction is excluded. All payload figures are compact, uncompressed UTF-8 JSON bytes, not HTTP wire bytes. The full lookup scans both registries once; selective lookup decodes each required hash bucket once.

## Measured results

| Evidence operation | 1,000 skills | 10,000 skills |
| --- | ---: | ---: |
| Full lookup payload (2 files) | 836,078 B | 8,360,078 B |
| Selective lookup payload (5 files) | 17,347 B | 197,947 B |
| Full local decode + lookup | 3.980 ms | 40.963 ms |
| Selective local decode + lookup | 0.119 ms | 0.978 ms |
| Full lookup peak Python allocations | 2,271,638 B | 22,687,958 B |
| Selective lookup peak Python allocations | 53,258 B | 632,889 B |
| Build and serialize all buckets | 18.211 ms | 202.578 ms |
| Build and serialize peak Python allocations | 1,386,590 B | 13,010,956 B |
| Total nonempty buckets | 250 | 256 |
| Largest bucket payload | 8,165 B | 50,606 B |

For this workload, selective retrieval reduced evidence payload by 97.9% and 97.6%, respectively. The five-file lookup costs three more requests than reading both full files; caching and request latency can change the preferred route. At 10,000 entries the generated buckets totaled 9,039,728 bytes, more than the two compact registries because of indexing overhead. The optimization is for selective reads, not repository storage.

| Synthetic revision collection | 1,000 skills | 10,000 skills |
| --- | ---: | ---: |
| Uncached request count | 3,000 | 30,000 |
| Cached request count | 1,040 | 10,400 |
| Uncached mock response bytes | 5,478,000 B | 54,780,000 B |
| Cached mock response bytes | 265,380 B | 2,653,800 B |
| Cached local collection and mock serialization | 9.703 ms | 121.664 ms |
| Cached collection peak Python allocations | 439,433 B | 4,322,177 B |

Git object caching avoids repeated requests for shared commits and root trees within a run. The remaining per-directory requests are significant; these results do not establish that a live 10,000-entry collection fits API quotas. The subsequent [incremental collector](revision-collection.md) adds exact path-bound reuse, request/time budgets and reviewed resumable batches. A live 10,000-entry collection and actual API quotas remain unverified.

## No-hash routing map (follow-up measurement)

The published static index now includes one optional routing map for agents without hashing tools. The same synthetic fixture was rerun on Linux x86_64 with Python 3.12.16 and three timing iterations. This measures local map decoding plus lookup in the selected buckets.

| Route-map retrieval | 1,000 skills | 10,000 skills |
| --- | ---: | ---: |
| Routing map payload | 64,341 B | 469,803 B |
| Combined map + 5 buckets | 81,688 B | 667,750 B |
| File requests | 6 | 6 |
| Median local decode + lookup | 0.253 ms | 2.349 ms |
| Peak Python allocations | 282,393 B | 2,140,941 B |

At 10k skills, the no-hash path still avoids about 92.0% of full evidence payload, but the route map introduces one request and 469,803 bytes. Hash-capable hosts can skip the map. For the 200-entry catalog at this historical measurement, the route map was 20,353 bytes; the complete generated index was 97,129 bytes across 134 files (133 buckets and one map).

## Incremental collection (follow-up measurement)

A repeated offline synthetic run used path-bound reviewed fixtures for 90% of skills (the first 90%, grouped by repository), then for all skills. These are mock request/response counts, not actual adoption or source observations.

| Mock collection | 1,000 skills | 10,000 skills |
| --- | ---: | ---: |
| Cold cached requests | 1,040 | 10,400 |
| 90% reused requests | 104 | 1,040 |
| 90% reused mock response bytes | 26,538 B | 265,380 B |
| All exact bindings reused requests | 0 | 0 |
| Cold cached local collection median | 12.223 ms | 143.448 ms |
| Cold cached collection peak Python allocations | 609,561 B | 6,148,305 B |

Only new records are emitted, with the original observation dates preserved. This benchmark does not time schema validation, actual network transfer, scheduled workflow execution, or current-ref drift checks. Results vary with the distribution of pending skills across repositories and subtrees. The [retrieved-object pilot](revision-collection.md#observed-verification-pilot-2026-12-19) separately verifies three real pinned entries; the subsequent [full pinned-source backfill](revision-collection.md#full-pinned-source-backfill-2026-12-19) covers all 200 catalog skills.

## Limits and next steps

- The baseline measures only the post-shortlist evidence reads, not initial catalog discovery, metrics lookup, upstream network latency or agent/model processing. Token footprint was **not measured**; bytes are not tokens.
- The deterministic index and no-hash routing map are now committed together with source data on the draft branch and checked byte-for-byte in CI. A public URL lookup is possible at a pinned catalog commit; main release and actual supported-agent-host end-to-end verification remain pending.
- The current 256 buckets are a partitioning choice, not a cap on skills, categories or sources. Bucket size can grow; change the partition scheme only after measuring distribution and preserving a versioned lookup contract.
- Keep the original single URL/prompt workflow and v1 catalog compatible. Python remains an optional maintenance and reproduction tool, not a consumer requirement.
- Measure actual host retrieval, requests, elapsed time and token usage where exposed, and run a supported agent host end-to-end before release. Results vary with repository structure, history depth, shortlist size, network and host.

## Moving-ref drift monitor (follow-up measurement)

The same 50-skills-per-repository synthetic fixture was used on Linux x86_64, Python 3.12.16, three repeats. In the changed-ref case, 10% of repository refs moved to new commits with identical skill trees (no actual source observations or HTTP calls). Local time includes constructing the mock response map, auditing, and serializing mock request responses for counting.

| Mock drift audit | 1,000 skills | 10,000 skills |
| --- | ---: | ---: |
| All refs unchanged: requests | 20 | 200 |
| All refs unchanged: response bytes | 1,020 | 10,200 |
| 10% repository refs changed: requests | 124 | 1,240 |
| 10% repository refs changed: response bytes | 27,558 | 275,580 |
| 10% repository refs changed: local median | 13.051 ms | 151.211 ms |
| 10% repository refs changed: peak Python allocations | 1,034,775 B | 10,978,349 B |

At 10k, 1,240 mock reads exceed the scheduled 800-request budget; the operator can resume the deferred IDs, while automatic cross-run continuation remains pending. This is not a measure of live latency, API quotas, or model token costs. The [actual-object replay](current-ref-audit.md#full-catalog-monitoring-implementation-and-retrieved-object-replay) audited all 200 current catalog entries with 92 connector reads and 298 in-run cache hits.

## Live connector retrieval (2026-12-26)

The [Codex host dogfooding report](codex-host-dogfooding.md#3-live-selective-discovery-via-the-connected-host) records an actual snapshot-consistent connector lookup at the 243-entry catalog: 330,860 decoded file bytes including catalog, metrics, route map and one selected evidence bucket. Evidence-only payload was 27,348 bytes versus 204,583 bytes for the three complete registries at that snapshot (about 86.6% smaller). Individual connector durations and provenance/unknown handling are recorded there. This is not the offline synthetic 1k/10k workload, a fresh URL-only agent trial or a measurement of model tokens. Native CLI model initialization was blocked by the host filesystem; real agent latency and tokens are still unverified.
