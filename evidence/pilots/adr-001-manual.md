# ADR-001: PostgreSQL-backed job queue

Status: Proposed (synthetic exercise)

## Context

A single-service application processes at most 100 jobs per minute. Jobs must survive process restarts and support retries. The small team already operates PostgreSQL and has no dedicated operations team. Assume PostgreSQL is configured for durable commits; actual capacity is unmeasured.

## Decision drivers

Durability, recoverability, operational simplicity and manageable contention.

## Considered options

- PostgreSQL-backed queue: existing infrastructure and transactional enqueue with application data; polling, cleanup and contention require care.
- Separate message broker: dedicated queue semantics and independent scaling; introduces another service, monitoring and recovery procedures. Atomic coordination with application writes may require an outbox.

## Decision and rationale

Choose PostgreSQL initially to minimize operational overhead while meeting the stated requirements. Revisit if measured queue latency, database contention or operational needs justify a broker.

## Consequences

Positive: fewer services and transactional enqueue. Negative: queue traffic competes with application queries and the team owns retry and cleanup logic.

## Implementation notes

Persist jobs with status, attempt count, next eligible time and lease expiry. Claim jobs transactionally, use bounded retries with backoff, reclaim expired leases after restarts and isolate exhausted jobs. Make handlers idempotent because a crash after side effects but before acknowledgment can cause duplicate delivery. Test crash recovery and measure database contention before production adoption.

---

## Provenance and limitations

Generated in the current ChatGPT conversation on 2026-12-19 after manually consulting the pinned architecture-decision-records manifest and its decision-templates.md reference at upstream commit ec7a90c03fcb6a453bf79e14de611b23d04c1c53. Fixture: ../fixtures/adr-001.md. The author had already seen the rubric. No native activation, isolated baseline, independent reviewer, runtime benchmark or complete directory execution was performed. This is an illustrative manual application artifact, not a controlled functional evaluation or proof of improvement. No evaluation registry pass is asserted.
