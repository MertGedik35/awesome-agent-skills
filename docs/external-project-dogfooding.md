# External-project catalog discovery trial

Maintainer-reported trial, December 2026; not independently reproduced. Target project details are intentionally excluded.

A fresh agent conversation in a separate project received a single prompt containing the candidate catalog branch URL. The agent reported resolving the intended catalog snapshot `3874506a01105da8de93ecf5f2d542da484ed50e`, reading adoption and revision/evaluation signals, selecting relevant skills, inspecting pinned sources and staging six project-local skill directories (including the catalog's own discovery skill) without a mandatory installer CLI. The report states that 40 installed files matched recorded SHA-256 values, no existing files were overwritten and no upstream scripts were executed. Reported installation time: 13,247 ms.

Instructions were manually consulted; native invocation was not verified. Discovery latency, network bytes and token consumption were not separately measured. No independent functional or security certification is claimed. This trial supports the URL-based discovery and project-local installation workflow only.

Resource-aware execution remains important: prefer targeted checks, inspect available resources before expensive operations, and report incomplete work accurately. This does not impose a catalog size or skill count limit.
