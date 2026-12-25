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

## Follow-up source delta review

The two Hyperframes directory trees were retrieved recursively at both exact revisions. All eight old/new changed text blobs were retrieved, and their Git blob SHA-1 values were recomputed locally before comparing. No files were added, removed or changed to executable modes within these two skill directories.

| Skill | Changed files | Review findings |
| --- | --- | --- |
| hyperframes | `SKILL.md`, `references/format.md`, `references/review.md` | Manifest points to retiming guidance; format adds retiming rules; review distinguishes small edits from full films and moves audio measurement after rendering. |
| hyperframes-cli | `references/preview-render.md` | Updates the description of access to files outside a project for CLI and Studio rendering; the authority to include external files remains explicitly consent-bound in the document. The described behavior of the actual application has not been tested. |

Root LICENSE and bun.lock object identities were unchanged; root package.json changed in the script test list. The upstream compare endpoint reported 66 intervening commits and returned its 300-file limit; that response is not a complete repository-wide review. The changed skill files were compared independently of the truncated repository-wide file list. Dependencies, the application's actual filesystem access enforcement, all external references and licensing of bundled assets are not fully reviewed. Keep both catalog pins unchanged pending that broader review; the text-delta inspection is not certification.

## Full-catalog monitoring implementation and retrieved-object replay

A fresh read of 30 moving refs and 62 Git objects (92 actual GitHub connector requests) was projected and replayed through the new bounded batch CLI. The report returned 160 unchanged, 38 commit-only, one manifest change and one directory change; zero unavailable, missing baseline or deferred entries. It accounted for 298 in-run cache hits. Its exit status was 1 with `--fail-on-change`: all observations completed, but the two changes require review. Neither catalog pins nor the evidence registry were modified. This is a maintainer-side actual-object replay, not a live scheduled GitHub Actions run.

## Later hosted observations

These later GitHub Actions observations are separate dated records. They do not replace the 2026-12-19 audit, and they do not advance catalog pins.

On 2026-12-21, scheduled run [50812568480](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/50812568480) checked 235 catalog entries. The verify job reported 7 moving-ref `manifest-changed` findings and no pinned-commit findings. The drift job completed with 170 unchanged, 58 commit-only and 7 manifest-changed entries; 0 directory-changed, unavailable, baseline-unavailable or deferred entries.

On 2026-12-25, dispatch run [51796257432](https://github.com/MertGedik35/awesome-agent-skills/actions/runs/51796257432) checked 242 catalog entries. The verify job reported 25 moving-ref `manifest-changed` findings and no pinned-commit findings. The drift job completed with 76 unchanged, 138 commit-only, 25 manifest-changed and 3 directory-changed entries; 0 unavailable, baseline-unavailable or deferred entries. Manifest or directory changes then required review for:

`acedatacloud/skills@ace-music`, `addyosmani/agent-skills@api-and-interface-design`, `addyosmani/agent-skills@deprecation-and-migration`, `addyosmani/agent-skills@performance-optimization`, `addyosmani/agent-skills@security-and-hardening`, `addyosmani/agent-skills@spec-driven-development`, `addyosmani/agent-skills@test-driven-development`, `al-global-org/martllm@uberllm`, `angular/skills@angular-developer`, `anthropics/skills@claude-api`, `healthvietnam/healthvietnam.com@medical-qa-research`, `heygen-com/hyperframes@figma`, `heygen-com/hyperframes@hyperframes`, `heygen-com/hyperframes@hyperframes-cli`, `heygen-com/hyperframes@slideshow`, `mattpocock/skills@domain-modeling`, `orkas-ai/orkas-videostudio@video-studio`, `remotion-dev/skills@remotion-best-practices`, `tszones/heroui-editor@heroui-editor`, `tubeagentkit/youtube-transcript-skills@youtube-transcript`, `vercel-labs/agent-browser@agent-browser`, `vercel-labs/skills@find-skills`, `wshobson/agents@airflow-dag-patterns`, `wshobson/agents@dbt-transformation-patterns`, `wshobson/agents@nodejs-backend-patterns`, `wshobson/agents@rust-async-patterns`, `wshobson/agents@screen-reader-testing`, `wshobson/agents@spark-optimization`.

Keep those pins unchanged until the changed skill content, supporting files, dependencies, permissions and licensing are reviewed. The nonzero workflow status is the designed review signal, not an automatic revision update.
