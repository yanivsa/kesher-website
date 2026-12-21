# AEO Batch 3 Specification (Bounded Mechanical Retrofit)

**Branch:** `aeo/batch-3`  
**Base:** `main`  
**Max URLs:** 5 (`controllerManaged: false` / `undefined` only)  
**Auto-Merge:** FALSE (Human review required)  
**Execution Policy Note (PR #1666 — 2026-12-19):** Per Owner instruction (`do not use Jules, directly or indirectly`), do **NOT** dispatch this batch through retired Jules automation workflows. Execute this bounded mechanical spec cleanly on an isolated branch (`aeo/batch-3`) via approved editorial/developer execution or manual review, passing 100% of CI gates before human merge.  
**Parent Decision:** Cohort 0–2 remain stable with 0 regressions (`KEEP`); Cohort 6 (Batch 2, `2026-12-07`) verified live in production (`HTTP 200`, `0` `FAQPage`, `0px` mobile overflow, visible `directAnswer`). Cohort 3 (`2026-11-29`) is still inside its 28-day window (`2026-12-27`) and intentionally excluded from Batch 3 edits.  
**Current Execution Status (2026-12-21):** Issue `#1668` opened; PR `#1674` (`aeo/batch-3`) opened and passed CI (`verify`, `validate`, `render-proof`), **pending one link fix before human merge**: `boundaries-without-punishments` is missing the contextual link to `/services/parenting` specified below.

---

## 1. Selection Rationale (GSC + Commercial/Topical Priority)

All 5 URLs are verified in `src/data/posts.json`, are **not** in Cohorts 0–6, are **not** `controllerManaged`, and do **not** require uncollected expert input from `docs/aeo/expert-input-needed.md`:

1. **`/blog/healing-after-infidelity`** — Infidelity queries generated **131+ GSC impressions** in `2026-11-21..12-18` (`הפרת אמון בגידה` 37i, `איך בונים אמון אחרי בגידה` 35i, `ייעוץ זוגי לאחר בגידה` 22i, etc.), and this page grew 8.5x (`2i -> 17i`, avg pos `25.9`). Missing `directAnswer` and internal links to `/couples-counseling-after-infidelity` & `/services/couples`.
2. **`/blog/adhd-morning-routine`** — Active GSC traction (`9i`, avg pos `26.2` cur; `15i` prev) aligned with ADHD parenting queries (`הדרכת הורים adhd` 17i, `הדרכת הורים קשב וריכוז` 12i). Missing `directAnswer` and internal links to `/parenting-adhd-ashdod` & `/services/parenting`.
3. **`/blog/first-grade-preparation-morning-routine`** — Reinforces the top-performing Parenting P1 cluster (Cohort 2 `first-grade-readiness` = `84i`); has active GSC impressions/click (`3i` cur, `1i/1c` prev). Missing `directAnswer` and links to `/services/parenting` & `/blog/first-grade-readiness`.
4. **`/blog/boundaries-without-punishments`** — Deepest evergreen parenting authority guide (`7,700` chars), ranking at **avg pos `5.5`** (`2i` cur), directly supporting `MP-17` / `MP-52` parenting service intent. Missing `directAnswer` and direct link to `/services/parenting`.
5. **`/blog/invisible-mental-load-couples`** — Ranked #17 in `docs/aeo/top-20-opportunities.md` (`4,626` chars), strong couples communication intent (`עומס מנטלי בזוגיות`). Missing `directAnswer` and links to `/services/couples` & `/blog/stop-keeping-score-relationship`.

---

## 2. Strict Boundaries

- **NO** edits to any article other than the 5 blog IDs below.
- **NO** invented professional recommendations, statistics, percentages, research studies, or client cases.
- **NO** changes to Shira Saharoni's credentials (`יועצת זוגית, מנחת הורים ומגשרת`, `עורכת דין בהכשרתה`; **NEVER** `פסיכולוגית` / `פסיכותרפיסטית` / `עובדת סוציאלית` / `מטפלת מוסמכת`).
- **NO** `FAQPage` JSON-LD additions.
- Set `"updatedAt"` to the actual execution date (`YYYY-MM-DD`) **only** on these 5 modified articles.
- **NO** auto-merge.

---

## 3. Target URLs and Exact Mechanical Changes

### URL 1: `/blog/healing-after-infidelity`
- **File:** `src/data/posts.json` (ID: `healing-after-infidelity`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "שיקום אמון אחרי גילוי בגידה אינו עובר דרך הדחקה או סליחה מהירה, אלא דרך עצירת החלטות חפוזות בימי ההלם הראשונים, שקיפות מוסכמת מצד הפוגע ללא מגננות, ומעבר הדרגתי מחיטוט ובקרה מתמדת לבירור בטוח ולבניית חוזה זוגי חדש."
  ```
- **Internal Links to add/verify in `content`** (keep existing `/couples-counseling-ashdod`):
  - Add contextual link to `/couples-counseling-after-infidelity` (anchor: `"ייעוץ זוגי אחרי בגידה"`).
  - Add contextual link to `/services/couples` (anchor: `"ייעוץ זוגי"`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 2: `/blog/adhd-morning-routine`
- **File:** `src/data/posts.json` (ID: `adhd-morning-routine`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "התארגנות בוקר אצל ילד עם הפרעת קשב (ADHD) דורשת תפקודים ניהוליים שמתפתחים לאט יותר, ולכן צעקות ותזכורות חוזרות אינן יעילות. הדרך המעשית היא להשתמש בטבלת בוקר חזותית, להכין בגדים ותיק כבר בערב, ליצור 'אזור שיגור' קבוע ליד הדלת ולנהל יקיצה הדרגתית ורגועה."
  ```
- **Internal Links to add/verify in `content`** (keep existing `/parenting-guidance-ashdod`):
  - Add contextual link to `/parenting-adhd-ashdod` (anchor: `"הדרכת הורים לילדים עם הפרעת קשב"`).
  - Add contextual link to `/services/parenting` (anchor: `"הדרכת הורים"`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 3: `/blog/first-grade-preparation-morning-routine`
- **File:** `src/data/posts.json` (ID: `first-grade-preparation-morning-routine`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "התארגנות עצמאית לקראת כיתה א' נשענת על תרגול תפקודים ניהוליים ולא רק על קניית ציוד. כדי להפחית מאבקי בוקר, כדאי לפרק משימות לצעדים קצרים (הוראה אחת בכל פעם), ליצור רשימה חזותית, לצמצם הסחות מסכים ולהכין בגדים ותיק בערב שלפני."
  ```
- **Internal Links to add/verify in `content`** (keep existing `/parenting-guidance-ashdod`):
  - Add contextual link to `/blog/first-grade-readiness` (anchor: `"מוכנות לכיתה א'"`).
  - Add contextual link to `/services/parenting` (anchor: `"הדרכת הורים"`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 4: `/blog/boundaries-without-punishments`
- **File:** `src/data/posts.json` (ID: `boundaries-without-punishments`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "הצבת גבולות ללא עונשים ואיומים מחליפה מאבקי כוח בשיתוף פעולה באמצעות תוצאות הגיוניות הקשורות ישירות למעשה. הכלים המרכזיים הם תיאום ציפיות מוקדם בזמן רגוע, הצעת 'בחירה בתוך מסגרת' בין שתי אפשרויות מקובלות, ושמירה עקבית ורגועה על הגבול ברגע האמת."
  ```
- **Internal Links to add/verify in `content`** (keep existing `/blog/breaking-the-yelling-cycle` and `/parenting-guidance-ashdod`):
  - Add contextual link to `/services/parenting` (anchor: `"הדרכת הורים"`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

### URL 5: `/blog/invisible-mental-load-couples`
- **File:** `src/data/posts.json` (ID: `invisible-mental-load-couples`)
- **Direct Answer to add** (derived strictly from existing article text):
  ```json
  "directAnswer": "העומס המנטלי בזוגיות הוא ניהול, תכנון וזכירת המשימות השוטפות, להבדיל מביצוע פיזי שלהן בלבד. כדי להפחית שחיקה וכעס מצטבר, מומלץ לעבור מחלוקת משימות נקודתיות לחלוקת תחומי אחריות מלאים מקצה לקצה ולמפות יחד את בעלות הניהול על כל תחום בבית."
  ```
- **Internal Links to add/verify in `content`** (keep existing `/couples-counseling-ashdod`):
  - Add contextual link to `/services/couples` (anchor: `"ייעוץ זוגי"`).
  - Add contextual link to `/blog/stop-keeping-score-relationship` (anchor: `"פנקסנות בזוגיות"`).
- **Date update:** `"updatedAt": "<YYYY-MM-DD execution date>"`

---

## 4. Required Automated QA Gates

Before merging PR (branch `aeo/batch-3`, base `main`, **no auto-merge**):
1. `npm run generate`
2. `npm run lint`
3. `npm run test:content`
4. `npm test`
5. `npm run typecheck`
6. `npm run build && npm run verify:dist`
7. Live/built verification: Hebrew RTL (`dir="rtl"`), `0px` mobile overflow, intact CTAs, no `FAQPage` JSON-LD, no invented claims or scope drift.
