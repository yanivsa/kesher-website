# In-place revision replacement — pilot rehearsal, 2026-12-30

Phase 2 builds on merged #1735, not another publisher. Run `python -m unittest tests.test_kesher_editorial_replacement_rehearsal tests.test_kesher_editorial_revision_review -v`. All 17 tests passed against verified Git blobs at 0ee35aabd99c6354da2fefec0ebc6ff8f9d08c70 in an isolated checkout.

Actual canonical loader and all input catalogs, FAQ dependency, backfill rules and media registry were fetched from that revision; the parent main SHA was 6c2f40e21d9609748621cc7d73769c9bcb26a17b. Each independent rehearsal preserved 216 historical rows and 258 publishable rows, all identities, original date and canonical URL, and all unrelated rows/media. Both restored the exact prior catalog and media-registry digest in memory. No website, provider or production state mutation.

| Pilot | Prior source SHA prefix | Candidate source SHA prefix | Prior overview | Prior short |
|---|---|---|---|---|
| exam-anxiety-children-coping-tools | 72bee29e555a | fd89e7920984 | T7eI5enaIOA | nXlAVpZhfXA |
| child-not-listening-without-yelling | c6b1122aa93b | 262364cb6943 | 0pTbLAvKS5E | cb2s0MqEV9U |

Exact expected registry digest for this snapshot: de845212ff4eb53347a03cee5411f1147554b0c78791425bd981c4f360a34d4f. Recheck against current main before any further review. The output is only a plan with `publication_authorized=false`, `contract_complete=false` and `provider_mutations=false`. It does not inspect live playback, validate hero bytes/claim accuracy, or approve a release. Do not reuse stale hashes or copy detached records into a publishable catalog. The first implementation supports historical posts.json only; other catalogs, effective-source backfill differences, unknown media bindings and ambiguous identities fail closed.

The existing protected release path is still scoped to new articles/backlog and does not admit this replacement. The next implementation must reuse that authority with explicit independently approved old/new exact source, same-slug replacement, one-row CAS and a durable prior binding, exact CI/build, hero and canonical verification, and a protected transition to independent new-source NotebookLM Overview and Short. No removal of old public videos, new scheduler, legacy writer, gate bypass or blind retry. Publish the article first only via that reviewed operation, while old media is not presented as new-source media. Full triad readback remains required before closing the task. Track at #1210 and follow #1463.
