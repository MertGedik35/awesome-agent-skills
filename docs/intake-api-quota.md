# Contributor intake API quota protection

Independent read-only intake and owner-approved reproduction workflows use a shared provider quota guard for upstream GitHub reads, in addition to their existing per-run request and time budgets. It uses the core rate-limit headers on each real response; cached lookups consume no additional API calls. There is no separate quota polling request or paid service.

The guard pauses when the reported remaining allowance reaches the reserve (10% of the reported limit, capped at 100 requests), or when core quota headers are missing or invalid. Rate-limit errors and server retry instructions continue to stop immediately. A paused review is blocked, cannot produce an approval receipt, and exposes only a recognized pause reason and numeric retry/reset information when available.

This is cooperative admission protection, not an atomic distributed token bucket: multiple Actions runners may have requests in flight simultaneously, and other workflows can use the same quota. It protects upstream inspection traffic; CLI metadata calls, publication API calls and unrelated workflows are outside this guard. Existing local request/time budgets remain the hard per-run limits. Successful review digests do not contain volatile quota readings.

Provider pauses now qualify for the bounded deferred intake queue described in [Contributor intake](contributor-intake.md#deferred-read-only-intake). Unknown quota, exhausted local budgets and non-provider failures still require investigation. Live scheduler and bounded concurrency acceptance remain outstanding; the offline 100-submission benchmark is not a live concurrency requirement. No publish, merge, or contributor message occurs due to a quota pause.
