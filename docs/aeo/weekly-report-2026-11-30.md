# Weekly AEO Report — 2026-11-30

**אתר:** [kesher.saharoni.com](https://kesher.saharoni.com/)  
**עסק:** קשר - מרכז לייעוץ זוגי והדרכת הורים | שירה סהרוני  
**מאגר קוד:** `yanivsa/kesher-website` (ענף `main` בביקורת: `79696ce0f`; פריסה חיה בייצור: `1dc39dd8d` מ-2026-11-29)  
**תאריך דוח שבועי:** 30 בנובמבר 2026  
**סטטוס כללי:** 25/25 כתובות מנוטרות פעילות (`HTTP 200`), 0 נסיגות זמינות/קנוניקל/RTL; התגלו פערי משנה טכניים (`FAQPage` שיורי ב-4 עמודי שירות ונחיתה, וכפתור WhatsApp צף מוסתר במובייל ב-2 עמודי שירות).  
**סטטוס Jules / Rollout:** **`HOLD ON BATCH 2 — FIX & MERGE BATCH 1 (#848) FIRST`**

---

## 1. מרשם ה-Cohorts המנוטרים (Cohorts Monitored)

בריצה השבועית נמדדו **4 Cohorts** הכוללים **25 כתובות URL מובחנות** שנפרסו בפועל ל-production (כולל קליטת **Cohort 3** חדש שנפרס ב-2026-11-29 במסגרת PR #1521/#1522):

| Cohort | תאריך פריסה | ותק | URLs מנוטרים | שינויי AEO/SEO שבוצעו | החלטה שבועית |
|---|---|---|---|---|---|
| **Cohort 0 (Pilot / Batch 0)** | 2026-09-15/16 | שבוע 11 (75–76 ימים) | 1. `/couples-counseling-ashdod` (EXP-02)<br/>2. `/services/gifted-parenting` (EXP-01)<br/>3. `/blog/gifted-adhd-executive-functions-struggle` (EXP-03)<br/>4. `/blog/newlywed-first-year-conflicts` (EXP-04)<br/>5. `/blog/returning-to-israel-after-relocation-relationship` (EXP-05) | סכמת ישות קנונית (`#shira`, `#business`), `directAnswer` BLUF, טבלת השוואת דפוסים, בלוק Evidence מאומת, מודל `updatedAt` אמיתי, רשת Hub & Spoke ב-`/services/gifted-parenting`. | **KEEP** (4 עמודים יציבים)<br/>**ADJUST** נקודתי ב-`/couples-counseling-ashdod` (להסיר `FAQPage` JSON-LD שיורי). |
| **Cohort 1 (Core Services Alignment)** | 2026-09-23 | שבוע 10 (68 ימים) | 6. `/services/couples` (EXP-06)<br/>7. `/services/mediation` (EXP-07)<br/>8. `/services/parenting` (EXP-08)<br/>9. `/services/premarital-first-year` (EXP-09) | חידוד הגדרות שירות answer-first, הפרדת גישור מייעוץ זוגי, תיחום גבולות הדרכת הורים (ללא טיפול ישיר בילד), נרמול H1 וסכמה לכוונת חיפוש. | **KEEP** / **ADJUST** סכמטי (הסרת `FAQPage` JSON-LD שיורי מ-3 עמודי שירות ובדיקת נראות WhatsApp במובייל ב-2 עמודים). |
| **Cohort 2 (Parenting P1 Cluster)** | 2026-10-18 | שבוע 6 (43 ימים) | 10. `/blog/prepare-for-first-grade` (EXP-10)<br/>11. `/blog/first-grade-readiness` (EXP-11)<br/>12. `/blog/potty-training-age-3-problems` (EXP-12)<br/>13. `/blog/nighttime-potty-training` (EXP-13)<br/>14. `/blog/potty-training-regression` (EXP-14) | 5 מאמרים עם `directAnswer` מסויג, 3 מקורות Evidence (משרד הבריאות, משרד החינוך, AAP), קישור ל-`/services/parenting`. ב-2026-11-29 נוספו קישורי ניווט אשכוליים ל-4 מהם (`#1521/#1522`). | **KEEP** (43 ימים יציבים; חשיפות GSC מאומתות; מעקב 60 יום ב-2026-12-18). |
| **Cohort 3 (Search & Topic-Navigation Pilot — #1521/#1522)** | 2026-11-29 | שבוע 0 (יום 1) | 15. `/blog/potty-training-toddlers` (EXP-15)<br/>16. `/blog/potty-training-age-4` (EXP-16)<br/>17. `/blog/first-grade-maturity` (EXP-17)<br/>18. `/blog/school-entry-readiness-emotional-regulation-skills` (EXP-18)<br/>19. `/blog/stop-keeping-score-relationship` (EXP-19)<br/>20. `/blog/pacifier-weaning` (EXP-20)<br/>21. `/blog/toddler-bed-transition` (EXP-21)<br/>22. `/blog/bedtime-battles-emotional-regulation` (EXP-22)<br/>23. `/blog/20-second-hug-relationship-stress` (EXP-23)<br/>24. `/blog/couples-communication-distance` (EXP-24)<br/>25. `/blog/exhausted-couple-communication` (EXP-25) | הוספת 35 קישורי ניווט אשכוליים דו-כיווניים ב-`src/data/articleSearchPresentation.json` על פני 15 מאמרים (11 חדשים בניטור + 4 מ-Cohort 2) ותוויות מיקום CTA, תוך שמירת מטא-דאטה מקורית לאחר תיקון #1522. | **INCONCLUSIVE** (נפרס ב-2026-11-29; תקין טכנית בייצור; חלון השוואה 28 יום החל מ-2026-12-27). |

> [!NOTE]
> ב-PR #1461 (2026-11-23) ו-PR #1271 (2026-11-02) עדיין פתוחים ב-GitHub. רישום Cohort 3 עודכן השבוע גם ב-`docs/aeo/experiments.csv` (`EXP-15` עד `EXP-25`) כדי שיימדד אוטומטית מהריצה הבאה ואילך.

---

## 2. בריאות טכנית (Technical Health)

נבדקו ישירות כל **25 הכתובות המנוטרות** בסביבת הייצור החיה (`https://kesher.saharoni.com`) ובבדיקת Playwright מובייל (`390x844`):

- **HTTP Status:** `200 OK` ב-**25/25** כתובות מנוטרות.
- **Canonical Tags:** 100% תגיות קנוניקל עצמיות מדויקות (`https://kesher.saharoni.com<path>`).
- **Robots / Indexability:** כל 25 העמודים ללא `noindex`. קובץ `robots.txt` (`200 OK`) מתיר `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User`, `Googlebot`, `Bingbot`, וחוסם בוטי אימון (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`).
- **Sitemap & Freshness:** `sitemap.xml` (`200 OK`, 276 כתובות) מציג `<lastmod>` אמיתיים (`2026-09-16` ל-Cohort 0 בלוג, `2026-10-18` ל-Cohort 2, ללא תאריכי רענון מזויפים; עמודי שירות ללא `<lastmod>` מלאכותי). קובצי `/llms.txt` (`4,310` bytes) ו-`/llms-full.txt` (`1,080,695` bytes) מחזירים `200 OK`.
- **Cohort 3 Live Verification:** כל 15 המאמרים ב-`articleSearchPresentation.json` (11 חדשים + 4 חופפים מ-Cohort 2) מציגים ב-HTML החי את כל הקישורים האשכוליים המוגדרים (`100%` התאמה, סה"כ 35 קישורים).
- **Mobile & RTL Rendering (390x844):** `dir="rtl"` תקין ו-`0px` גלישה אופקית (`scrollWidth === clientWidth`) בכל 25/25 הכתובות, עם רינדור מלא של `<h1>`.
- **ממצאי אי-עקביות טכנית שנחשפו בבדיקה:**
  1. **סכמת `FAQPage` שיורית (Policy Drift):** בניגוד לכלל המחייב ב-`docs/aeo/FINAL-REPORT.md` וב-`docs/aeo/jules-rollout-plan.md`, גרף ה-JSON-LD בייצור עדיין פולט `@type: "FAQPage"` ב-4 עמודים מנוטרים (`/couples-counseling-ashdod`, `/services/couples`, `/services/parenting`, `/services/premarital-first-year`) וכן ב-`/services/couples-aliyah-relocation`. רק `/services/gifted-parenting` ו-`/services/mediation` נקיים מ-`FAQPage` JSON-LD.
  2. **כפתור WhatsApp צף במובייל:** בעמודים `/services/parenting` ו-`/services/premarital-first-year` בתצוגת מובייל (`390px`), הכפתור הצף של WhatsApp מקבל `display: none` ובגוף הדף מוצגים 4 קישורי `/appointment` ו-`/contact` בלבד (בניגוד למאמרים ול-`/services/couples`, שמציגים קישור WhatsApp גלוי). אין שבירת CRO מלאה כי זימון הפגישה גלוי, אך כדאי ליישר התנהגות במובייל.
- **שערי אימות במאגר (`main` `79696ce0f`):**
  - `npm run generate`: עבר (`207` תקצירי מאמרים, `5` נתיבי תיאום הורי, sitemap, `llms-full.txt`, RSS).
  - `npm run lint`: עבר (`0` שגיאות).
  - `npm run test:content`: עבר (`207` מאמרים מאומתים, `12` מאמרים ישנים thin לא מאונדקסים, תוסף ChatGPT ושערי אוטומציה עברו).
  - `npm test`: עבר (`39` קובצי בדיקה, `280/280` בדיקות Vitest עברו).
  - `npm run typecheck`: עבר (`0` שגיאות).
  - `npm run build && npm run verify:dist`: עבר (`283` נתיבים סטטיים עם קנוניקל תואם ו-`404.html`).

---

## 3. ביצועי חיפוש ו-Google Search Console

> [!NOTE]
> בסביבת הרצה זו אין מחבר API חי ל-GSC או ל-GA4, ולכן לא ניתן למדוד דלתא שלאחר 24.11.2026. הנתונים להלן הם מדידת Baseline מאומתת שנשמרה ב-`docs/kesher-search-editorial-review-2026-11-28.md` עבור חלון 28 הימים **`2026-10-28` עד `2026-11-24`**.

- **סקירת בלוג GSC (`sc-domain:saharoni.com`, מסנן `/blog/`):** 90 שורות דף, **1,122 חשיפות, 16 קליקים, CTR מצטבר 1.43%** (לא סך כלל האתר).
- **נתוני Cohort 2 בחלון Baseline (`28.10–24.11.2026`):**
  - `/blog/first-grade-readiness`: 88 חשיפות דף (מתוכן 22 על `"מוכנות לכיתה א"`).
  - `/blog/nighttime-potty-training`: 67 חשיפות על `"גמילה מחיתולים בלילה"`, 34 חשיפות כלליות.
  - `/blog/potty-training-age-3-problems`: 35 חשיפות כלליות, 32 על `"רגרסיה בגמילה"`.
  - `/blog/potty-training-regression`: 50 חשיפות על `"רגרסיה בגמילה"`, 25 על `"רגרסיה בגמילה מחיתולים"`.
- **נתוני Cohort 3 (Baseline טרום-פריסה `28.10–24.11.2026`):**
  - `/blog/pacifier-weaning`: 107 חשיפות דף, 1 קליק (מתוכן 29 חשיפות לגיל 4 במיקום ממוצע `76.2`).
  - `/blog/potty-training-age-4`: 31 חשיפות כלליות, 7 על גמילת לילה.
  - `/blog/stop-keeping-score-relationship`: 20 חשיפות דף, 0 קליקים, מיקום ממוצע `14.9` (18 חשיפות מדויקות ל`"פנקסנות בזוגיות"`).
  - `/blog/first-grade-maturity` ו-`/blog/school-entry-readiness-emotional-regulation-skills`: חפיפת שאילתות מדודה מול `first-grade-readiness` (2 מול 3 ב`"אבחון בשלות לכיתה א"`; 5 מול 3 ב`"איך מכינים ילד רגשית וחברתית לכיתה א?"`).
- **סטטוס אינדוקס וקנוניקל:** כל 25 הכתובות מאונדקסות ותקינות; אין תיעוד על נסיגת אינדוקס.
- **חלון השוואה הבא ל-Cohort 3:** 28 ימים מלאים לאחר פריסת `2026-11-29` (מועד יעד: `2026-12-27`).

---

## 4. נראות במנועי AI ותשובות (AI / Answer Engines)

נבדקו 15 שאילתות חיפוש מבוססות `docs/aeo/monitoring-prompts.csv` באמצעות Google Search / Gemini Grounding. מנועי **ChatGPT Search, Perplexity ו-Copilot מסומנים `UNAVAILABLE`** בסביבה זו (לא נבדקו ישירות בריצה זו).

| Prompt ID | נושא / שאילתה | מנוע נבדק | ממצא תצפיתי (2026-11-30) | סיווג |
|---|---|---|---|---|
| **MP-31** | מי זו שירה סהרוני ומה הניסיון שלה? | Google / Gemini Grounding | זיהוי מדויק של הישות: יועצת זוגית, מנחת הורים ומגשרת מוסמכת (עו"ד), באשדוד ואונליין, התמחות במחוננים ומעברים; 0 הזיות תארים קליניים. המקורות המצוטטים בתשובה הם `biz100.co.il`, `blogspot.com`, `zmantov.co.il` (לא `kesher.saharoni.com` ישירות). | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **MP-32** | קליניקת קשר — איפה נמצאת ואיך קובעים תור? | Google / Gemini Grounding | פרטים מדויקים (רבא 14 אשדוד, טלפון `050-2763802`, אונליין) דרך `blogspot.com`, `biz100.co.il`, `zmantov.co.il`. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **Branded (`site:kesher.saharoni.com`)** | בדיקת נוכחות מותגית וישותית | Google / Gemini Grounding | עמוד `/now` מאונדקס ומופיע דרך `nownownow.com` (רישום חיצוני פעיל!); בנוסף מופיעים סרטוני YouTube של הערוץ המפנים לאתר. | **ENTITY / BRAND MENTION** |
| **MP-26** | יועצת זוגית מומלצת באשדוד — על מי לסמוך? | Google / Gemini Grounding | שולטים אינדקסים ופורטלים חיצוניים (`betipulnet`, `doctorita`, `alhasapa`, `easy`, `infomed`, `izoonim`, `midrag`). | **NO APPEARANCE** |
| **MP-11, MP-12** | מחוננים + ADHD (2E) והתפרצויות מתסכול | Google / Gemini Grounding | שולטים `gifted.org.il`, `health.gov.il`, `hebpsy.net`, `clalit.co.il`, `betipulnet.co.il`. | **NO APPEARANCE** |
| **MP-01, MP-06, MP-09, MP-22** | זוגיות במשבר, שנה ראשונה, גישור, חזרה מרילוקיישן | Google / Gemini Grounding | שולטים אתרי טיפול גדולים ופורטלים (`betipulnet`, `orirelocation`, `mako`, `tipulzugi`, `machon-biran`). | **NO APPEARANCE** |
| **MP-36, MP-37, MP-38, MP-40** | כיתה א' וגמילה מחיתולים (Cohort 2) | Google / Gemini Grounding | שולטים `education.gov.il`, `health.gov.il`, `kolzchut.org.il`, `clalit.co.il`, `meuhedet.co.il`, `sheba.co.il`. | **NO APPEARANCE** |
| **Cohort 3 Probes** | פנקסנות בזוגיות; גמילה ממוצץ | Google / Gemini Grounding | שולטים `health.gov.il`, `kipa.co.il`, `materna.co.il`, `maccabi-dent.com`, סרטון YouTube (`[9]`). | **NO APPEARANCE** |
| **ChatGPT / Perplexity / Copilot** | כל הפרומפטים | מנועים אחרים | לא זמינים לבדיקה ישירה בסביבת ריצה זו. | **UNAVAILABLE** |

---

## 5. CRO ושיעורי המרה

- **נתוני GA4 מדודים (`2026-10-28` עד `2026-11-24`, נכס `551923843`, מדוח 2026-11-28):**
  - 37 `pageviews`, 18 `session_start`, 25 `user_engagement`, 4 `scroll`, 1 `click`, 5 `first_visit`.
  - **0 שורות אירועי מפתח שמיים** (`whatsapp_click`, `phone_click`, `booking_start`, `booking_complete`, `generate_lead`, `lead_submit`). כפי שצוין ב-`docs/kesher-search-editorial-review-2026-11-28.md`, אין להסיק מכך שלא התבצעו פניות בפועל — נדרש אימות סינתטי של ניתוב GA4/GTM והסכמת עוגיות.
- **בדיקת UI/CTA חיה (2026-11-30):**
  - בכל 25 הכתובות, תיבות `directAnswer` וקישורי האשכול החדשים אינם דוחקים או מסתירים את כפתורי ההנעה לפעולה בראש הדף ובסופו.
  - תוויות מיקום CTA (`#1521/#1522`) פעילות בייצור.
  - מומלץ לבדוק ב-`/services/parenting` ו-`/services/premarital-first-year` מדוע כפתור ה-WhatsApp הצף מוסתר במובייל, ולוודא שבבדיקת GA4 סינתטית כל אירועי היעד נרשמים כראוי.

---

## 6. תובנות ולמידה מצטברת (Learnings)

### מה עבד (What Worked):
1. **דיוק זהות וישות ללא הזיות (`#shira`, `#business`):** גם בבדיקה החוזרת ב-30.11, מנועי התשובות מתארים את שירה סהרוני בדיוק בגבולות המקצועיים המאושרים (יועצת זוגית, מנחת הורים ומגשרת) בלי לייחס תארים קליניים אסורים.
2. **ארכיטקטורה מפרידת-שכבות (`#1521/#1522`):** הוספת `src/data/articleSearchPresentation.json` מאפשרת לשפר קישוריות אשכולית (35 קישורים על פני 15 מאמרים) בלי לגעת בגוף ה-`posts.json` המנוהל על ידי בקר הפרסום ובלי לשבור `controllerManaged` hashes.
3. **מודל בדיקות וקדם-מיזוג קשוח:** שערי ה-CI זיהו ומנעו כניסה של רגרסיית source-identity ב-PR `#1520` לפני פריסה.
4. **נוכחות Offsite התחלתית:** רישום `nownownow.com` וסרטוני YouTube כבר צפים בתוצאות מותגיות/אתר, ומספקים עוגן חיצוני ראשוני.

### מה לא עבד או דורש שינוי (What Did Not Work):
1. **ערבוב משימות באותו PR (`#1520` = `#848` + `#1150`):** שילוב 5 משימות Batch 1 יחד עם 3 עריכות `#1150` במאמרים מנוהלי-בקר הפיל את `CI/verify` (`test_pre_cutover_daily_authority.py`) ותקע את Batch 1 כולו. כלל העבודה מחייב הפרדת ענפים ו-PRs נקיים.
2. **אכיפה חלקית של ביטול `FAQPage` JSON-LD:** הסרת הסכמה בוצעה בפיילוט רק ב-`/services/gifted-parenting`, והיא עדיין נשארה ב-4 עמודי שירות ונחיתה מנוטרים.
3. **תלות ב-On-Page בלבד לשאילתות מסחריות ומידעיות תחרותיות:** ללא התקדמות משמעותית ב-Offsite (אינדקסים ישראליים ב-Issue #610, ביקורות, אזכורים וקישורים חיצוניים), אתר קשר עדיין אינו נבחר כמקור מצוטט בשאילתות גנריות.
4. **פער בעדכון רשימת המועמדים הקודמת:** 3 מתוך 5 המועמדים בדוח 23.11 לא היו עדכניים מול `posts.json` (שניים כבר כללו `directAnswer`, ואחד אינו קיים בקטלוג). יש לאמת תמיד מול `posts.json` ו-`postsRecent.json` לפני בניית spec.

### מה עדיין לא ודאי (What is Still Uncertain):
1. **השפעת קישורי האשכול של Cohort 3 (`#1521/#1522`):** נפרס רק ב-2026-11-29; תימדד אחרי 28 ימים מלאים (`2026-12-27`).
2. **קיטוע מדידת המרות ב-GA4:** האם 0 אירועי מפתח בחלון 28.10–24.11 נובע מתנועה נמוכה או מתקלת טריגר/הסכמה ב-GTM.
3. **נראות ב-ChatGPT Search ו-Perplexity:** לא נבדקו ישירות בריצה זו (`UNAVAILABLE`).

---

## 7. החלטות (Decisions)

| יעד / Cohort | החלטה | נימוק תמציתי |
|---|---|---|
| **Cohort 0 (Pilot, שבוע 11)** | **KEEP** (4 עמודים) / **ADJUST** נקודתי ב-`/couples-counseling-ashdod` | יציבות טכנית ו-CRO של 75+ ימים; נדרשת הסרת `FAQPage` JSON-LD שיורי מ-`/couples-counseling-ashdod`. |
| **Cohort 1 (Services, שבוע 10)** | **KEEP** / **ADJUST** סכמטי | בידול כוונות תקין ללא נסיגות; נדרשת הסרת `FAQPage` JSON-LD שיורי ב-`/services/couples`, `/services/parenting`, `/services/premarital-first-year` ובדיקת כפתור WhatsApp במובייל. |
| **Cohort 2 (Parenting P1, שבוע 6)** | **KEEP** | עבר 43 ימים ללא נסיגות, צובר חשיפות GSC ממשיות, והועשר בקישורי אשכול במסגרת `#1521/#1522`. |
| **Cohort 3 (`#1521/#1522`, יום 1)** | **INCONCLUSIVE** | נפרס אתמול (2026-11-29); אומת טכנית בייצור (35 קישורים), ממתין ל-28 ימי הבשלה. |
| **Batch 1 (PR #1520 / Issue #848)** | **HOLD** | PR #1520 נכשל ב-`CI/verify` בגלל ערבוב עם `#1150`. יש לפצל את Batch 1 (#848) ל-PR נקי של 5 ה-URLs המאושרים בלבד. |

---

## 8. ה-Batch הבא ומניעת Rollout מקביל (Next Batch & Rules)

בהתאם לכלל העבודה מול Jules (**Batch אחד בלבד בכל מחזור; אין לפתוח Batch 2 לפני ש-Batch 1 מבוצע, נבדק, מוזג ונפרס**):
- **לא נפתח השבוע Issue חדש ל-Batch 2.**
- **העדיפות הראשונה המיידית:** חילוץ **Batch 1 (`Issue #848`)** מתוך PR #1520 התקוע לענף נפרד (`aeo/jules-batch-1`) הכולל **אך ורק את 5 ה-URLs המאושרים של Batch 1** (שאין בהם `controllerManaged: true`), ללא `#1150`.

### רשימת המועמדים המאומתת ל-Batch 2 (בהמתנה למיזוג ופריסת Batch 1):
נבדקה והותאמה השבוע מול `src/data/posts.json`, `postsRecent.json` ו-`articleSearchPresentation.json` (כל 5 הכתובות ללא `directAnswer`, ללא `controllerManaged`, ולא עברו rollout קודם):

1. `/blog/repairing-relationship-after-resentment` — 980 מילים, עונה ישירות ל-`MP-10` (פירוק טינה ובניית אמון), קישור ל-`/services/couples`.
2. `/blog/relocation-career-loss-and-dependence` — 1,001 מילים, כוונת נישה חזקה (`MP-21` / דירוג 15 ב-top-20), קישור ל-`/services/couples-aliyah-relocation`.
3. `/blog/gifted-children-perfectionism-tears` — 526 מילים, דירוג 20 ב-top-20, משלים את אשכול המחוננים של `/services/gifted-parenting`.
4. `/blog/public-tantrums-emotional-regulation` — 978 מילים, תוכן מעשי לוויסות רגשי והתקפי זעם בציבור (`MP-16/17`), קישור ל-`/services/parenting`.
5. `/services/aliyah-families` — עמוד שירות ליבה למשפחות עולים ותושבים חוזרים; נקי מ-`FAQPage`, חסר בלוק `directAnswer` וקישור הדדי למאמרי האשכול.

*(בנוסף: מומלץ לכלול תיקון טכני נפרד/ייעודי להסרת `FAQPage` JSON-LD השיורי מעמודי השירות, ולאימות GA4/GTM).*

---

## 9. סטטוס Jules

- **Issue פעיל:** `#848` (`JULES READY — AEO Batch 1`) — פתוח ומעודכן.
- **PR קיים:** `#1520` (`Draft`, ענף `fix/848-1150-targeted-content-refresh`) — **נכשל ב-`CI/verify`** עקב ערבוב של `#848` עם עריכות `#1150` על מאמרים מנוהלי-בקר.
- **פעולה נדרשת ל-Jules / מבצע טכני:** פתיחת PR נקי על ענף `aeo/jules-batch-1` עבור **5 ה-URLs של Batch 1 בלבד** לפי המפרט ב-`docs/aeo/jules-batch-1-spec.md` (עדכון `updatedAt` לתאריך הביצוע בפועל, ללא `#1150`, ללא auto-merge, ולאחר מעבר כל 7 שערי הבדיקה).

---

## 10. תוכנית הניטור לשבוע הבא (Next Week's Monitoring)

בריצה השבועית הבאה יימדדו כל **4 ה-Cohorts (25 כתובות URL)** שכבר בייצור, ובנוסף כל כתובת מ-Batch 1 אם יפוצל, ימוזג וייפרס במהלך השבוע:

- **Cohort 0 (5 URLs):** מעקב יציבות ו-`ADJUST` לסכמת `FAQPage` ב-`/couples-counseling-ashdod`.
- **Cohort 1 (4 URLs):** מעקב יציבות ו-`ADJUST` לסכמת `FAQPage` + בדיקת WhatsApp מובייל.
- **Cohort 2 (5 URLs):** מעקב לקראת אבן דרך 60 יום (`2026-12-18`).
- **Cohort 3 (11 URLs חדשים + 4 חופפים):** מעקב שבועי לקראת חלון השוואה 28 יום (`2026-12-27`).
- **Cohort 4 / Batch 1 (5 URLs — מותנה בפריסה):** יתווספו לניטור מיד לאחר הפרדת `#848` מ-`#1150`, מיזוג ופריסה ל-production.

### תיקון ADJUST בענף הסקירה (טרם פריסה)
הוסרו צומתי FAQPage מחמשת העמודים המפורטים לעיל תוך שמירת שאלות ותשובות גלויות, Service ו-BreadcrumbList. בשני עמודי השירות הוגדרה נראות סרגל הפנייה הקיים במובייל כבר בכניסה, ללא כפתור צף כפול. נדרשות בדיקות רינדור, סקירה עצמאית ופריסה מורשית לפני אימות בייצור.
