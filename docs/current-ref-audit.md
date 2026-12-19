# Current upstream ref audit (2026-12-19)

This dated maintainer-side GitHub connector observation compares the catalog's immutable pins to the moving refs observed on 2026-12-19. It is not a continuously refreshed status view. All 30 distinct source refs resolved; 160 catalog entries pointed to their existing verified commit. For the other 40 entries, we resolved the observed current commit and traversed the exact directories to their regular SKILL.md blobs. This required 62 additional immutable Git object reads and 94 in-run cache hits beyond the 30 ref lookups. All 200 paths were accounted for; none was unavailable.

| Result | Skills |
| --- | ---: |
| Same pinned commit | 160 |
| Different commit, identical skill directory and manifest | 38 |
| Different manifest | 1 |
| Same manifest, different skill directory | 1 |
| Unavailable at observed ref | 0 |

## Repositories with moving refs

| Repository | Observed commit | Skills | Commit only | Manifest changed | Directory changed |
| --- | --- | ---: | ---: | ---: | ---: |
| angular/skills | [`f78f1bb33185`](https://github.com/angular/skills/commit/f78f1bb33185bb5a76035ce1b45be626d90188fb) | 2 | 2 | 0 | 0 |
| github/awesome-copilot | [`ccf3a00b8ff9`](https://github.com/github/awesome-copilot/commit/ccf3a00b8ff9e1f885aa0b6d6599d04ec11d226b) | 13 | 13 | 0 | 0 |
| heygen-com/hyperframes | [`2fcf3e390737`](https://github.com/heygen-com/hyperframes/commit/2fcf3e3907373fdfa05b2e9e1737cb95e2bbd552) | 4 | 2 | 1 | 1 |
| mattpocock/skills | [`6634aff3416b`](https://github.com/mattpocock/skills/commit/6634aff3416b6cd9cc6ac825ab68349096ff35eb) | 14 | 14 | 0 | 0 |
| microsoft/azure-skills | [`c41c3addb1be`](https://github.com/microsoft/azure-skills/commit/c41c3addb1be8594bdc092ec192dfbafcfa67994) | 6 | 6 | 0 | 0 |
| vercel-labs/agent-browser | [`bc164e729377`](https://github.com/vercel-labs/agent-browser/commit/bc164e7293773c52daa7444d79984543099a5c2f) | 1 | 1 | 0 | 0 |

## Changes requiring review

| Skill | Current manifest blob | Current directory tree | Classification |
| --- | --- | --- | --- |
| `heygen-com/hyperframes@hyperframes` | `60c8629902c486cd63c87659a17ee75bcd9b969c` | `dd12e6a5e5802cb145952478454979b1d10a7b9a` | manifest changed |
| `heygen-com/hyperframes@hyperframes-cli` | `c832739ad20b714e498478097851e8130ebdf897` | `99caaf2e5515a5cb943f76158ca9e39cdcf5075a` | directory changed |

Catalog pins and previous observations were deliberately left unchanged. Compare the changed upstream content, dependencies, permissions and licensing before accepting either candidate revision; even unchanged Git objects do not prove safe or functional behavior. The current-ref results are a separate dated observation, not appended to the pinned revision registry. Automated full-catalog drift monitoring and native host activation remain release gates.
