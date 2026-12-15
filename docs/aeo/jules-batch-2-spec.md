# JULES READY — AEO Batch 2 Specification

**Branch:** `aeo/jules-batch-2`  
**Base:** `main`  
**Max URLs:** 5  
**Auto-Merge:** FALSE (Human review required)  
**Parent Decision:** Batch 1 (`#848` / PR `#1520`) merged & deployed (`2026-12-04`) and verified live in production (`2026-12-07`) with 0 SEO/CRO regressions.

---

## 1. Overview & Constraints

Jules is tasked with executing a purely mechanical, bounded AEO retrofit across **exactly 5 prioritized URLs** (`4` blog posts with `controllerManaged: false` + `1` service page).

> [!IMPORTANT]
> **Strict Boundaries for Jules:**
> - **NO** edits to any article other than the 4 blog IDs listed below (especially **NO** edits to `controllerManaged: true` articles or unrelated issues).
> - **NO** invented professional recommendations, methods, statistics, percentages, research, or clinical claims in Shira's name.
> - **NO** fabricated client cases or testimonials.
> - **NO** changes to entity credentials (Shira Saharoni is a couples counselor, parenting guide, and mediator; **NOT** a psychologist, psychotherapist, social worker, or licensed therapist).
> - **NO** `FAQPage` JSON-LD additions.
> - **NO** new URLs or route/slug changes.
> - Set truthful `updatedAt` to the actual execution date (`YYYY-MM-DD`) **only** on the 4 modified articles.
> - **NO** auto-merge.

---

## 2. Target URLs and Exact Changes

### URL 1: `/blog/repairing-relationship-after-resentment`
- **File:** `src/data/posts.json` (ID: `repairing-relationship-after-resentment`, `controllerManaged: false`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "פירוק טינה בזוגיות מתחיל בהפסקת ההתחשבנות ('פנקסנות') והמענה המתגונן, ובמתן תוקף אמיתי לכאב של בן או בת הזוג בלי להתנצח. הקשבה נקייה ב'שיחת תוקף' קבועה, לצד צעדים קטנים של פגיעות ומחוות חיוביות, מאפשרת לבנות מחדש תחושת ביטחון וקרבה."
  ```
- **Internal Links to verify/add in `content`:**
  - Add contextual link to `/services/couples` with natural Hebrew anchor `"ייעוץ זוגי"` (keep existing link to `/couples-counseling-ashdod`).
  - Add contextual link to `/blog/stop-keeping-score-relationship` in or near the "פנקסנות" section.
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 2: `/blog/relocation-career-loss-and-dependence`
- **File:** `src/data/posts.json` (ID: `relocation-career-loss-and-dependence`, `controllerManaged: false`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "אובדן קריירה ותלות כלכלית ברילוקיישן עלולים לשנות את יחסי הכוחות ולעורר כעס שקט בזוגיות. כדי לבנות איזון מחדש, מומלץ להכיר באבל המקצועי בגלוי, להגדיר תקציב משותף עם מרחב עצמאות ללא צורך באישורים, ולבסס עוגני שגרה ומשמעות שאינם מצטמצמים למטלות הבית."
  ```
- **Internal Links to verify/add in `content`:**
  - Add contextual link to `/services/couples-aliyah-relocation` with anchor `"ייעוץ זוגי לעולים ולזוגות ברילוקיישן"`.
  - Add contextual link to `/services/aliyah-families` with anchor `"ליווי למשפחות עולים ותושבים חוזרים"` (or `/blog/returning-to-israel-after-relocation-relationship`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 3: `/blog/gifted-children-perfectionism-tears`
- **File:** `src/data/posts.json` (ID: `gifted-children-perfectionism-tears`, `controllerManaged: false`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "פרפקציוניזם אצל ילדים מחוננים הופך לחסם כשהפחד מטעות מוביל למחיקות חוזרות, הימנעות או התפרקות. כדי לעזור לילד להתחיל, מומלץ להפריד בין התחלה לשיפוט באמצעות 'טיוטה ראשונה מבולגנת', לקבוע מראש מה נחשב 'מספיק טוב' ולשבח מאמץ, תיקון והתמדה ולא רק תוצאה."
  ```
- **Internal Links to verify/add in `content`** (currently has 0 internal links):
  - Add contextual link to `/services/gifted-parenting` with anchor `"הנחיית הורים לילדים מחוננים"` (completes bidirectional Hub & Spoke with `/services/gifted-parenting`).
  - Add contextual link to `/blog/gifted-adhd-executive-functions-struggle` where discussing starting tasks / gap between idea and execution.
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 4: `/blog/public-tantrums-emotional-regulation`
- **File:** `src/data/posts.json` (ID: `public-tantrums-emotional-regulation`, `controllerManaged: false`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "התפרצות זעם במקום ציבורי נובעת מהצפה רגשית ולא ממניפולציה, ולכן כעס או כניעה אינם עוזרים. הצעדים המרכזיים הם ויסות עצמי של ההורה, תיקוף קצר של הרגש לצד שמירה עקבית על הגבול, יציאה שקטה למקום רגוע בעת הסלמה והכנת תיאום ציפיות מראש."
  ```
- **Internal Links to verify/add in `content`:**
  - Add contextual link to `/services/parenting` with anchor `"הדרכת הורים"` (keep existing link to `/parenting-guidance-ashdod`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 5: `/services/aliyah-families`
- **File:** `src/pages/Services/Aliyah/AliyahFamiliesPage.tsx`
- **Direct Answer callout block to add** inside `<header className={styles.hero}>` directly below `<p className={styles.lead}>...</p>` (before `<div className={styles.heroActions}>`), using existing `SpecialtyServicePage.module.css` classes:
  ```tsx
  <div className={styles.note} role="region" aria-label="תמצית מענה למשפחות עולים ותושבים חוזרים">
    <p>
      <strong>מענה ישיר:</strong> עלייה או חזרה לישראל מפגישות זוגות וילדים עם פערי הסתגלות, שינויי תפקידים ואתגרי שפה ומסגרות. ליווי המשלב ייעוץ זוגי והנחיית הורים מאפשר לבסס שגרה משפחתית, לחלק מחדש עומסים ולחזק תחושת שייכות בבית החדש.
    </p>
  </div>
  ```
- **Internal Links section to add** (above the bottom CTA section, using existing `styles.section`, `styles.sectionHeader`, `styles.articleLinks`, `styles.articleLink` classes from `SpecialtyServicePage.module.css`):
  - Link to `/blog/returning-to-israel-after-relocation-relationship` ("חזרה לישראל אחרי רילוקיישן").
  - Link to `/blog/relocation-career-loss-and-dependence` ("כשבן הזוג מאבד את הקריירה ברילוקיישן").
  - Link to `/blog/aliyah-partners-different-adjustment-pace` ("אחד כבר בבית והשני עדיין אורח").
- **Schema constraint:** Keep existing `Service` (`provider: #business`) and `BreadcrumbList` only; do **NOT** add `FAQPage` JSON-LD.

---

## 3. Required Automated Gates

Before opening the PR for human review (branch `aeo/jules-batch-2`, base `main`, **no auto-merge**), Jules must execute and pass 100% of the following:

1. `npm run generate` — regenerate `postSummaries.json`, `sitemap.xml`, `llms-full.txt`, `rss.xml`.
2. `npm run lint` — 0 errors.
3. `npm run test:content` — full content, link, and automation gates validation pass.
4. `npm test` — all Vitest tests pass (including `aeo-foundation.test.ts`).
5. `npm run typecheck` — `tsc` passes with 0 errors.
6. `npm run build && npm run verify:dist` — all prerendered routes valid, matching canonicals, no duplicate tags.
