# Validation scope

Release audit (2026-12-18):

- Re-read all 134 existing upstream manifests and compared each name and Git blob SHA against the catalog.
- Selected 64 additional skills after inspecting original manifests, publisher repositories, Git trees and available adoption signals. No third-party skill files are distributed here.
- Matched all 198 manifest paths and blob SHAs to a full upstream commit across 28 public source repositories. Verified repository metadata and root license file locations; individual license declarations do not necessarily establish rights to all bundled files.
- Cross-checked repository-level stars, forks and push times using the GitHub REST API. Cross-checked available installation counts from individual skills.sh listings or named rows on repository pages; absent metrics are unavailable.
- Local regression tests cover catalog/schema validity, generated docs, duplicates, unsafe paths, metric scope and rounded values, upstream drift/unavailability, non-overwriting staging, and representative discovery across Go, Rust, Java, Spring Boot, Python/FastAPI, Angular, Vue, Windows desktop, Expo, Kubernetes, MongoDB, DuckDB, Godot, marketing and academic research.

## Installation and execution

The local regression tests stage only this repository's own discovery skill in a temporary directory, then verify byte identity and non-overwrite behavior; they do not exercise an external agent runtime. A separate [Codex host trial (2026-12-26)](docs/codex-host-dogfooding.md) observed real project-local native recognition on Codex CLI 0.172.0-alpha.2 after an exact-byte copy of the first-party discovery manifest. The explicit invocation and fresh URL-only CLI attempts stopped before model execution due to the read-only host environment. Earlier [Cursor observations](docs/cursor-dogfooding.md) are owner-reported. Native activation, third-party installation in this Codex trial and functional use remain unverified; recognition is not activation. The documented integration flow requires the user/agent to review provenance, licensing, all supporting files, permissions and host requirements. Source verification is not a security audit or a functional test.

## Research sources

- [Agent Skills specification](https://agentskills.io/specification)
- [skills.sh public registry and API reference](https://skills.sh/docs/api)
- [Official skills directory](https://officialskills.sh/)
- [Awesome list contribution conventions](https://github.com/sindresorhus/awesome)
- Original GitHub upstream repositories and their manifest paths are recorded in `skills.json`; observation sources and precision are in `metrics.json`.

The catalog is selective rather than exhaustive. It can grow through independent source verification and contributor submissions without platform lock-in.
