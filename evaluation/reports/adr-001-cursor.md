# ADR-001 paired pilot — 2026-12-20

Maintainer-reported results from two separate Cursor conversations; not independently reproduced. Public synthetic fixture: [ADR-001](../fixtures/adr-001.md). Catalog snapshot: 256cfd14579d833576e9e1a66c637bb5ced869ac. Host reported as Grok Build / Cursor, model Composer / Auto; exact versions and OS not reported.

## Results

| Predeclared criterion | Without skill | With skill (manual) |
|---|---|---|
| Offline and atomic-update constraints | Pass | Pass |
| Compare JSON and SQLite | Pass | Pass |
| Consistent decision | Pass | Pass |
| Chosen option drawback | Pass | Pass |
| Rejected option rationale | Pass | Pass |
| Concrete reconsideration trigger | Pass | Pass |

Both outputs recommended SQLite for transactional local persistence, acknowledged JSON capacity and readability, identified schema/migration costs and proposed reconsideration if atomicity or runtime constraints change. The assisted output explicitly separated decision drivers, risks and mitigations. Baseline was in Turkish and assisted output in English; language and exact model identity were not controlled. No causal improvement is established. Existing host skills were reported; baseline non-use was requested but not independently verified.

## Assisted run

Skill: wshobson/agents@architecture-decision-records; commit ec7a90c03fcb6a453bf79e14de611b23d04c1c53; tree 619375ea076c7770f3675cc5db25cf6a8d7a04f8. Reported matching manifest c3170c4044880480f2c4c0ee8f2b3b3df1006f31 and references 4ac5c42dc4426a5e0cc3239a2bfdb9f54dcad083, d80bbf91d10abf828c14a4f15b3e490bc296e446. Manual project-local copy, no installer or upstream scripts. Supplementary repository LICENSE had a one-byte mismatch; repair blocked, cause unknown. Do not claim complete installation integrity. Native activation not verified; instructions manually consulted.

Reported discovery 95.219 s, installation 41.767 s; task completion stamp premature, task duration invalid. Baseline approximately one minute, not a controlled timing measurement. Raw catalog access blocked, GitHub fallback used; parser command and license repair blocked. No network byte/token measurements. No actual storage durability tests; this evaluates ADR writing only.

## Follow-up

Repeat with identical language, known host/model versions and controlled fresh sessions; capture native activation separately and repeat after a declared environment or revision change. Review license bytes and avoid redundant catalog reads. No private project data used.
