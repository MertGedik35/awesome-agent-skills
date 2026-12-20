# Requirements index benchmark

Baseline: [CI run 50521741186](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50521741186), Python 3.12, 2026-12-19, commit 7c1db65c40b15703545f5dd2a752be5d041cd972.

Five candidate IDs; synthetic records derived from real registry examples; production SHA-256 partitioning and renderer. Bytes are compact JSON payload sizes.

| Skills | Coverage | Full bytes | Cold bytes | Warm bytes | Cold reads | Render ms | Lookup ms | Render peak bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 10% | 397323 | 69831 | 13523 | 6 | 113.38 | 0.393 | 1220392 |
| 1000 | 100% | 950823 | 78047 | 21739 | 6 | 209.45 | 0.411 | 1810272 |
| 10000 | 10% | 3983823 | 482918 | 84225 | 6 | 1019.69 | 2.458 | 10062478 |
| 10000 | 100% | 9527823 | 582299 | 183606 | 6 | 2218.12 | 2.870 | 16612214 |

Reproduce with `python scripts/benchmark_requirements_index.py` from a development checkout. This is optional maintainer tooling, not a consumer dependency. Timing is a single offline CI sample, with tracemalloc enabled during rendering. Peak memory is traced Python allocation during rendering, not total process RSS. Lookup includes local JSON decoding, not network or model latency. Cold reads count files, not actual HTTP requests. No token or live network performance claims. The synthetic dataset is not a claim of 10,000 verified skills or complete requirements coverage.

Retain the current partitioning until real measurements justify changes. The growing route document is a candidate for future optimization; no catalog size cap is imposed.
