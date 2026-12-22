# PR #1691 — bounded social safety checkpoint

Status: **NOT MERGE-READY**. No live verification, dry-run workflow, public publishing, scheduling change, or Jules action was performed by this review.

Reviewed source checkpoint: `ea97bf3e1b87ed4fc17b1b87320e83b6e67923a0`.
Original PR head: `cdee85ed7c9b2759269b0f19b85257e478b4eac8`.
Observed main: `4ae65a1c31c9020c06bdf7227933093d2853148a`.

## Safety fixes

- Unknown-submission lookup/adoption now obeys platform and slot-kind filters, verified exact identity, platform readiness, and the authorized ledger destination before reading provider media.
- The same exact-account authorization fences publication. Only FB Page `1436293349576707` and IG `17841480920457824` / `kesher.saharoni` are in scope.
- Explicit negative introspection overrides successful capability probes, including invalid OAuth/authorization Graph responses. Generic unavailable optional introspection still permits independent read-only probes.
- Reports omit unrelated assigned IG accounts and rejected FB Page identities.
- Unknown submissions remain unresolved when unauthorized; no generation/repost is used as recovery.

## Evidence

Initial regressions reproduced seven failures for wrong-account/filtered reconciliation and negative returned introspection. Independent review then reproduced three failures for OAuth code 190 and unrelated FB report disclosure; these were fixed.

`python3 -B -m unittest tests.test_kesher_social_meta tests.test_kesher_social_plan -v`: **33 passed**, including per-platform negative scope subcases, exact positive reconciliation without POST, token redaction, CLI dry-run and existing idempotence tests. Real Pillow was used for the final implementation-side suite. Independent review also reran the social suite with real Pillow; see final handoff for exact reviewed source revision.

`python3 scripts/kesher_runtime/workflow_governance.py`: passed.
`git diff --check`: passed.

The actual Stability validate command contains 62 modules: 963 tests ran, with two local child-interpreter failures importing `requests` and one authority-definition error. This is **not a green full validation**. An earlier overly broad extraction also included unrelated private-preview jobs and has no certification value. No assertions or CI gates were weakened.

## Merge blocker: authority inventory is materially inaccurate

Canonical `sync_authority_policy.py --check` reports two stale leaves (publish-request workflow definition and social-meta call chain). **Do not fix these by hash-only recertification.**

The existing policy describes `.github/workflows/kesher-publish-request.yml` as draft-only social planning with no Meta credentials/network/posts/dispatches. In reality it includes social publication and existing conditional live article actions that can merge a PR and dispatch `deploy.yml`, `kesher-daily-video.yml`, and `kesher-short-v4.yml`. The record declares only GitHub credentials/resources, omits the actual Meta and other provider credentials, and lists no dispatch edges. Independent source review rejected whole-entry recertification on this basis.

Expanding a trusted authority record to cover those unrelated existing mutation paths cannot be disguised as this bounded social hash update. Keep the current `separate_infrastructure` classification and fail-closed checks. Do not fabricate external separation evidence, reclassify as diagnostic/worker, bypass protected-main controls, or enable another publisher.

Before merge, the existing gateway needs an independently reviewed accurate capability/resource/credential/dispatch inventory (or a separately reviewed retirement/isolation of those existing paths), canonical generation of pins, final exact-head independent recertification and green CI. This checkpoint intentionally does not make that broader authority decision.

After that gate only: use the existing `social_verify` entry point with separate stored FB and IG credentials, inspect its read-only report, and run the staged dry-run through the existing workflow without enabling auto-publishing or duplicating scheduled posts. No token value should appear in logs, comments or reports.
