# KESHER external authority and measurement review — 2027-01-01

Companion to [the existing AEO/GEO tracker #1669](https://github.com/yanivsa/kesher-website/issues/1669). Research only: no account modification, registration, external contact, spend, merge or deployment. This file contains public-source findings, not private analytics or client data.

## Public-source opportunity matrix

| Priority | Channel / official source | Public terms | Decision |
|---|---|---|---|
| 1 | [Easy](https://easy.co.il/add/) · [Ashdod category](https://easy.co.il/list/Marriage-and-Family-Counseling?region=26889578) | Basic profile is free. Recent category search excerpts show קשר שירה סהרוני, in one excerpt twice; an older opened category snapshot did not show it. | Verify exact existing profile URLs and ownership before any action; possible duplicate, not confirmed. Do not create another profile. |
| 2 | [Google Business Profile eligibility](https://support.google.com/business/answer/13763036) · [add/claim](https://support.google.com/business/answer/2911778) | Free profile, in-person customer contact required. | Check actual location, eligibility and existing profile in the authorized owner account. No fictitious locations. |
| 3 | [B144](https://www.b144.co.il/selfRegister/) · [terms](https://www.b144.co.il/selfRegister/TermsOfService/) | Free basic listing, verification required. Optional paid services. | Existing record and exact category not verified. Check before proposing changes. |
| 4 | [Bing Places](https://www.bing.com/forbusiness/help/bingPlacesApi?setlang=en-gb) | Free; real customer-facing location or genuine service area where staff travel to customers. | Verify existing listing and country/category availability. |
| 5 | [Israeli Mediators Organization](https://www.israelmediators.org/registration/) | Documents, eligibility review, board approval; published annual membership fee NIS 400; members may receive an index profile. | Verify actual credentials/current membership and obtain explicit approval before any application or payment. |
| 6 | [Parent Facilitators Association](https://agudahorim.org.il/הצטרפות-לאגודה/) | Recognized relevant academic degree, qualifying guidance certificate, original documents, ethics and supervision. Dues required; amount not verified. | Eligibility unknown; no membership or accreditation claim. |
| 7 | [Midrag eligibility](https://biz.midrag.co.il/Content/Article/14468) · [pricing model](https://biz.midrag.co.il/content/Article/14450) | Standard screening asks for prior customers; at least 20 contacts in the public eligibility description. Standard commission on completed deals; sector-specific fee not verified. | HOLD for confidentiality review. No sharing invoices or client names/contact details. No review incentives. |
| 8 | [Topper](https://www.t.co.il/) | Appears in the original search baseline. Current exact registration terms and price not verified. | Do not assume free; no contact. |
| 9 | [Couple and Family Therapy Association](https://mishpaha.org.il/elementor-26366/) | Clinical education, training, supervision and membership requirements. Exact dues not verified. | Do not claim clinical accreditation or membership without documentation. |
| 10 | [KESHER lectures](https://kesher.saharoni.com/lectures) | Existing public lectures are a candidate for independent organizer attribution. | Organizer-side links still need verification; no fabricated affiliations. |

The presence of a directory listing does not establish a professional recommendation or credential. Verify identity against the public website and original qualifications, use only real service areas and exact verified profile links, and obtain consent before any use of client feedback. Preserve the distinction between nonclinical guidance/counseling and regulated treatment.

## Measurement and release gates

1. Reuse the existing cohort tracker and experiment history, rather than creating another scheduler.
2. Before owner review: retain the original five-run search baseline and previous static crawl; record the source/preview commit and compare changed routes. Use the regression tests and existing build, verify:dist and CI. Do not infer marketing improvement from a passing technical check.
3. After explicitly approved deployment: record the deployed SHA/date and verify changed live URLs, canonical, indexability, price, structured data, navigation and CTA. No bulk indexing submissions.
4. At 28 and 90 days, compare equal-length final-data windows in Search Console scoped to the KESHER subdomain. Report clicks, impressions, CTR, weighted position, index status and query-to-page visibility separately. Partial query rows do not equal site totals.
5. Report Google's AI features separately; if data is inaccessible, mark it unavailable rather than substituting ordinary web search.
6. No new ChatGPT Search runs until the owner grants a separate quota. After recrawl and approval, repeat the exact five original prompts in independent Temporary/Unpersonalized chats with the same model and protocol, no brand prompt or follow-ups. Measure retrieval, brand mention, direct link and citation separately. One sample per intent is not causal evidence.
7. Use existing consent-aware analytics events (e.g. booking_start and whatsapp_click) in aggregate, without customer data. A click is not a confirmed lead. Local synthetic tests must not book appointments or send messages.

Public-page edits, actual external profile eligibility/ownership verification, post-release metrics, and full accessibility review remain separate work.

## Local validation record

Base: `370fd3e7c2499d2c636fd062721437afbd3140cd`. Isolated review branch; no public-page source, publishing workflow, tracking configuration, or private configuration changes.

| Check | Observed result |
|---|---|
| TypeScript | Passed. |
| Generated content / content policy | Passed after regenerating the stale post summaries locally and installing the existing pinned Python test requirements in an isolated venv. 260 public posts; 12 legacy thin posts excluded. Generated changes are not part of this PR. |
| Vitest | 290/290 passed using Node 22.24.0 (CI major). Node 26 initially failed three existing localStorage tests; no test weakening or application workaround. |
| Build and verify:dist | Passed; 346 prerendered routes and 404.html verified. The local environment has no production GTM configuration. |
| New Playwright regression suite | 46/46 passed, desktop and mobile projects, including 34 no-JS route checks and 12 trial-click UX checks. Third-party requests blocked in these new tests. |
| Lint | Exit 0, 25 ignored-file warnings, 0 errors. |

These results establish a baseline on the current source plus review tests, not an after-state of the proposed content changes. The existing local Codex implementation branch is not accessible under the approved workspace roots; no parallel edits to the same production pages are included.

## Independent publication — verified 2027-01-01
The original YNR Center journal, issue 85, pp. 23–25, includes Shira Saharoni's article “ויקרא את שמם אדם” on late singleness. The printed author identification and contact details correspond to the existing professional identity. [Original journal PDF, starting page](https://www.ynrcollege.org/Downloads/KS/85/Issue85.pdf#page=23). Added a contextual bibliographic link in About and the existing late-singleness service page. This is evidence of published writing only, not peer review, clinical accreditation, professional membership, a verified recommendation or a certificate. No new external profile created. Existing Easy profile remains the verified directory match; other directory ownership, eligibility, credentials and anonymous testimonials require owner evidence, and no verification claim is made. Removed generic unverified training/practicum wording from Home and an unsupported specialization label from Home schema.
