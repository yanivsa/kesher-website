# Final implementation candidate — 2027-01-01

Stack: #1786 (baseline/tests) → #1787 (implementation); tracking #1669. Review only. No merge, public deployment, external account changes, or new AI search runs authorized.

## Requirements, delivered changes, and acceptance evidence

| Area | Implementation / evidence | Remaining limitation |
|---|---|---|
| P0 discovery and crawlability | Native article archive and contextual links; 339/339 sitemap URLs reachable in prerendered HTML, previously 259/339 in live crawl; 60 → 0 without incoming links | Google recrawl/indexing not demonstrated |
| P0 service intent and conversion | Local couples/parenting, ADHD, early childhood, family mediation, home, online couples and online parenting; FAQs and contextual booking links; first-session information | No live conversion uplift claimed |
| P1 authority and content | About and professional resources, official clinical-information references, clear nonclinical scope, four AI-click article next-step links; no changed article source text | Credentials independently unverified; no new membership or recommendation claims |
| P2 entity and pricing | Shared professional identity and session facts; 14 rendered priced offers all 500 ILS; 50-minute standard session, VAT included, variable services retain separate terms; distinct editorial-team entity | Owner should verify declared qualifications |
| P2 video discovery | Read-only YouTube metadata verification: 66 published article-linked long videos, all public, embeddable, channel and article backlink matched; 66 corresponding VideoObject records rendered; two lectures with verified duration/date; no invented metadata for unverified videos | Snapshot as of 2027-01-01; future/replaced videos require renewed verification; no video indexing promise |
| P2 AI-readable resources | llms.txt and regenerated llms-full.txt; 31 and 323 unique internal Markdown routes respectively, none missing; robots unchanged | No claim that these files guarantee AI retrieval |
| P2 external authority | Existing public [Easy profile](https://easy.co.il/page/10170558) matches name, phone and website, marked managed; no reviews or description observed; business sameAs only. Existing social links retained, YouTube verified. Removed unverified BizMakeBiz association from structured identity | Other accounts, eligibility, credentials and ownership not independently confirmed; no registration, paid membership, or external contact |
| P3 technical QA | 293 unit tests passed; broad browser suite 251 passed / 3 skipped; final focused browser suite 50/50 passed; lint zero errors (25 existing ignored-file warnings); typecheck, content validation, build, verify:dist (346 prerender routes plus 404) passed | Fresh GitHub CI required on this revision; no full accessibility certification or production timing claim |

Machine-readable final evidence: [geo-final-validation-20270101.json](geo-final-validation-20270101.json). Earlier before/after evidence: [geo-intent-candidate-evidence-20270101.json](geo-intent-candidate-evidence-20270101.json). Final local audit: 339 unique URLs, all reachable, no missing inbound links or detected canonical, H1, RTL, noindex, title or JSON parsing errors in checked scope. Existing large-chunk build warnings persist. Compared with previous candidate, BlogPost bundle gzip 27.36 → 36.56 kB (+9.20 kB), main index gzip 150.27 → 150.36 kB. Bundle sizes are not Core Web Vitals or measured production latency.

## Integration and release gates

- origin/main remains 370fd3e7c2499d2c636fd062721437afbd3140cd at review. Both PRs are stacked, draft/review-only. Do not squash or merge until owner review.
- Reviewed 14 other open PR file sets. #1543 overlaps generated llms-full.txt: regenerate after integration. #1068 overlaps landing-page-component.test.tsx in a different test hunk: reconcile if integrated. No other PR edited.
- Original local Codex worktree is outside approved filesystem roots. Its branch points to the base; uncommitted contents cannot be inspected. No overwrite, no access workaround. Reconcile before integration.
- Original first-stage-findings.md and exact 39-URL coverage export unavailable; use existing verified GSC inspections without inventing the missing set. Google-selected canonical for /links vs /friends still requires live recrawl confirmation after approved deployment.
- Existing #1669 cohorts and 28/90-day measurement plan retained. Actual indexing, rankings, AI mentions, citations, conversions and production performance remain separate post-release measurements. No additional ChatGPT Search until separately approved.
- Local unrelated generated postSummaries refresh excluded from source commit; CI regenerates it. No publication queue, media controller, OAuth, private configuration, analytics settings or spending changes.

## Weighted delivery register

Weights are fixed from previous status register. Scores reflect completed verified work, not elapsed time or expected marketing gain.

| Phase | Weight | Completion | Earned |
|---|---:|---:|---:|
| Discovery | 10 | 98% | 9.8 |
| Planning | 5 | 100% | 5 |
| Test infrastructure | 10 | 100% | 10 |
| P0 | 20 | 99% | 19.8 |
| P1 | 15 | 98% | 14.7 |
| P2 | 15 | 95% | 14.25 |
| P3 QA | 10 | 95% | 9.5 |
| Integration coordination | 5 | 60% | 3 |
| Authorized deployment | 5 | 0% | 0 |
| Post-release measurement | 5 | 0% | 0 |
| Total | 100 | 86.05% | 86.05 |

Pre-deployment scope: 86.05/90 = 95.61%. This is review readiness, not a release authorization.

## Review supplement — complete indexing census, authority and performance
This supplement supersedes earlier "not yet measured" statements. All 339 URLs were classified using saved or new read-only URL Inspection results (305 indexed, 34 not confirmed indexed). See [index action register](geo-index-remediation-20270101.md). This is not the historical 39-URL list. The complete raw census is retained locally, not published as private search performance data.

The [controlled 20-navigation benchmark](geo-video-performance-20270101.json) compares pre-VideoObject cd830f0ed and 557f4c696 in the same local Chromium settings. Median load/LCP with video: 429/152 ms → 426/140 ms; without video: 366/124 ms → 373/124 ms. JS transfer increases from 189989 to 199357 bytes. No material degradation observed in this small synthetic sample; retain verified metadata. This does not measure production CWV, and later content-only edits are not the benchmarked SHA.

Independent YNR publication verified and linked from About and late-singleness service (see [authority matrix](geo-authority-review-20270101.md)); not proof of credentials, membership or reviews. Existing Easy match remains. No new registrations or contacts. Added static tool instructions, contextual service/FAQ/article links and natural financial cluster links, tailored next steps for generic/relationship articles, and local Ashdod mediation intent, pricing, voluntary agreement, safety and legal-scope copy. No article-source or publisher/media pipeline edits.

### Traceability for intent requirements
| Requirement | Route / evidence | Conversion / verification |
|---|---|---|
| Local couples, costs, Gan Yavne accessibility | /couples-counseling-ashdod; local intent, pricing, no invented office | Appointment and contact CTA; prerender regression |
| Local parenting, authority, toilet training | /parenting-guidance-ashdod, /parenting-guidance-early-childhood | Booking, contextual article clusters |
| ADHD | /parenting-adhd-ashdod, /faq/parent-guidance-adhd-child | Explicit nonclinical scope, official guidance, relevant service CTA |
| Online couples and parenting | /services/couples, /services/parenting, /faq/do-you-work-online | Remote-service clarification and booking path |
| Intra-family mediation | /services/mediation, /couples-mediation-ashdod | Voluntary practical agreements, legal disclaimer, existing booking CTA |
| Professional identity | /about, /services/late-singleness, home | Public publication and Easy, no unverified credential or recommendation claim |
| Article discovery | /blog, /tools, related links and article next steps | Static links, native navigation, scope and limits |
| Structured data and pricing | Service and article prerender output, 66 verified article videos and 2 lectures | Consistent 500 ILS / 50 minutes, no invented metadata |
| Canonical duplicate | /links and /friends | Distinct content and self canonical; Google recrawl still required |
| Technical acceptance | Tests in #1786 and #1787, static audit, synthetic timing | Local and CI evidence, no live outcome claim |
| Measurement | #1669 cohorts, previous five searches and GSC evidence | 28/90-day measurement only after approved release; no additional AI search |
| Integration | #1786 then #1787; review overlap and generated catalog | No merging or publication; original Codex worktree still inaccessible |

Main advanced independently to 73e918c7472fcdd5f5da045d47b950861696235f (#1789, new article); preserve its article, image, sitemap and RSS, regenerate llms-full against integrated inputs. Reviewed other 14 open PR file sets again: #1543 generated llms-full, #1068 unrelated hunk in landing-page-component.test.tsx. No other direct overlap. No other PR modified. First-stage-findings.md absent from available Files and Drive and outside approved filesystem roots; final Dot brief re-read in full. No attempt to circumvent access.

### Final local acceptance
Code commit bf748adee: typecheck, content validation, 293/293 unit tests, lint (0 errors; 25 pre-existing ignored-file warnings), production build, verify:dist (346 routes and 404), 173 browser tests passed / 1 skipped. Static audit: 339/339 unique sitemap URLs reachable; no missing inbound links or detected canonical/H1/RTL/metadata/JSON-LD errors; 66 verified article VideoObjects + 2 lectures; 14 offers at 500 ILS. Existing large-chunk build warnings remain. The previous commit 557f4c696 had all three CI checks green. Fresh CI is required on the current PR head; do not treat predecessor success as final success.

Integration rehearsal: a new detached local worktree at origin/main 73e918c74, with the complete stack's non-generated patch applied without merging or rewriting either branch. Regenerated the catalog from the combined source. Typecheck, production build and verify:dist passed for 347 routes plus 404; 340/340 sitemap URLs reachable with zero detected audit errors, no missing inbound links; 66 article video records and 14 offers retained. The independently published children-independent-study-habits article remains in sitemap, RSS and llms-full. See geo-latest-main-integration-20270101.json. This is a local rehearsal, not an integrated remote branch; at authorized integration regenerate llms-full from both inputs rather than replacing the new article catalog. No deployment.

### Complete 15-intent measurement map (no new searches)
All rows are target cohorts, not measured ranking claims. Use previous query baseline and existing GSC filters, record impressions/clicks/CTR/position, and monitor actual referral and completed booking only where attributable.

| Non-brand target | Existing destination / evidence and CTA |
|---|---|
| יועצת זוגית מומלצת באשדוד | /couples-counseling-ashdod + /about; contextual verified publication / directory, appointment |
| כמה עולה ייעוץ זוגי באשדוד | /couples-counseling-ashdod; price and duration, appointment |
| איפה קובעים ייעוץ זוגי באשדוד | /couples-counseling-ashdod → /appointment |
| ייעוץ זוגי בזום מומלץ | /services/couples + /faq/do-you-work-online |
| מדריכת הורים מומלצת באשדוד וגן יבנה | /parenting-guidance-ashdod; existing location and booking |
| כמה עולה הדרכת הורים באשדוד | /parenting-guidance-ashdod; 500 ILS/50 minutes |
| מדריכת הורים לילד ADHD באשדוד | /parenting-adhd-ashdod + /faq/parent-guidance-adhd-child |
| הדרכת הורים בזום לילדים עם קשיי קשב | /services/parenting + ADHD page |
| איך מציבים גבולות לילדים בלי צעקות | parenting service + existing boundary/routine articles |
| רגרסיה בגמילה מחיתולים מה עושים | /parenting-guidance-early-childhood + existing toilet-training cluster; no duplicate page |
| איך בונים אמון מחדש בזוגיות | /blog/returning-to-routine-after-infidelity + /services/couples |
| מה ההבדל בין ייעוץ זוגי לגישור משפחתי | mediation service and existing comparison FAQ |
| גישור בין הורים לילדים בוגרים באשדוד | /services/mediation |
| איך בוחרים מגשרת משפחתית בשפלה | /services/mediation; scope, voluntary process, professional background, contact |
| קביעת פגישה ראשונה עם יועצת זוגית | /faq/how-to-book-first-session + /appointment |

Separate brand cohorts: שירה סהרוני יועצת זוגית המלצות; שירה סהרוני הדרכת הורים מחיר; קשר שירה סהרוני. Not used to score non-brand visibility. Repeat the exact original five prompts only after separate authorization, in three independent unpersonalized rounds at distinct dates, measuring retrieval, mention, citation and link separately. Compare GSC Web and AI features and actual consented booking/referral evidence at 28/90 days; no client PII. Verify production SHA and recrawl after authorized release. Historical 39 rows and first-stage file still inaccessible; credential and anonymous-review provenance remain owner-dependent. The original Codex worktree remains uninspected, and final remote integration awaits reconciliation. The fixed weighted percentages above are engineering estimates, not SEO outcomes.
