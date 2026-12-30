# KESHER printables pilot – #1755
Status: two draft resources, NOT public or approved. No changes to production routes, publishing controller, CI policy, package dependencies or analytics.

## Run locally
Use existing npm dependencies, Playwright Chromium, fontconfig, and licensed Noto Sans Hebrew Regular/Bold. Install browsers with the repo's usual Playwright setup. Run `node scripts/printables-pilot.mjs`. It writes two tagged PDF candidates, HTML sources and manifest to an OS temporary folder; it does not publish. The script rejects non-draft status. `npx vitest run tests/printables-pilot.test.mjs` tests source identity/links/RTL/status. For PDF acceptance separately check exact generator output with a PDF parser and render at print scale; verify unique link destinations (wrapped links can generate several annotations), one A4 page, selectable Hebrew, embedded font, page boundaries and reading order. Tagged output does not itself establish PDF/UA compliance.

## Inventory / initial baseline (2026-12-30)
Existing LAB #1615: ToolsHub.tsx, Lab.module.css, ToolRegistry.ts; five interactive tools. App.tsx loadable + routeLoaders, scripts/content-policy.cjs STATIC_ROUTES, existing sitemap/prerender/verify-dist and npm run check. CSP object-src none: use preview image and normal direct PDF link, not embedded viewer or weaker CSP. robots.txt already permits Googlebot/Bingbot/OAI-SearchBot and blocks some training crawlers; leave unchanged. Design uses actual LAB palette (#263c32, #345b48, #cbd9ce). Text wordmark is provisional; inspect official logo and font licensing before publication. No live GA4/GSC demand baseline retrieved.

## Draft research and review
Both existing KESHER article URLs and professional reference URLs were checked public 2026-12-30. Original questions and examples, not translated or rebranded copyrighted worksheets:
- Couple check-in: https://kesher.saharoni.com/blog/communication-breakdown and https://www.gottman.com/blog/how-to-have-a-state-of-the-union-meeting/ (conceptual inspiration; not an official Gottman exercise).
- Family screen agreement: https://kesher.saharoni.com/blog/parenting-back-to-school-screen-limits and https://www.healthychildren.org/English/family-life/Media/Pages/How-to-Make-a-Family-Media-Use-Plan.aspx (general guidance, not a reproduction).
Local equivalent HTML/CSS rendered via Python Playwright and system Chromium: both one A4 page, text extractable, Hebrew font embedded, exact two distinct target URLs per PDF, visual check completed; writing space increased and re-rendered. This is prototype evidence, not execution of the exact repository Node generator or PDF accessibility certification. Exact CI, professional review by Shira/authorized reviewer, official brand asset review, grayscale physical print and public QA remain pending.

## Next
Complete exact generator smoke test with installed fonts, then add typed registry/source separation and remaining four tools, reviewed publication artifacts, static route registration, HTML equivalents, library UX, sitemap/canonical, consent-aware measurement and public verification per #1755. No new external dissemination or modification of article/video/short publication. Do not expose drafts or claim professional approval.
