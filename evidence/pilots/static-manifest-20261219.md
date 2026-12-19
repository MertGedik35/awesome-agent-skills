# Pinned manifest identity checks — 2026-12-19

Method: retrieve SKILL.md through GitHub repository contents at the catalog's exact verified commit and compare returned blob SHA with catalog verified_blob_sha. No external skill code executed.

| Skill | Commit | Expected and returned blob | Result |
| --- | --- | --- | --- |
| obra/superpowers@test-driven-development | 522986dabe61efd8bee711a6ffe30df679cf6195 | 46838cc9e893c06259e3bdad0fc2425b36242f15 | match |
| wshobson/agents@architecture-decision-records | ec7a90c03fcb6a453bf79e14de611b23d04c1c53 | c3170c4044880480f2c4c0ee8f2b3b3df1006f31 | match |
| mattpocock/skills@code-review | See catalog pinned commit | fff8fcd6ef95b61c3d7deaa2b6d65b5be1a71ef5 | match |

The first two have previously collected subtree identities in the revision registry. The third is not yet eligible for a revision-bound evaluation record.

Reporter: repository development assistant acting on behalf of maintainer. This is a maintainer-side static observation, not independent reproduction. GitHub returned the blob identifiers; bytes were not independently hashed. No native activation, functional behavior, full subtree inspection or model compatibility was tested. Host/model version and OS were not established.
