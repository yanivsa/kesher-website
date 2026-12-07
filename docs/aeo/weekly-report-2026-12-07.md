# Weekly AEO Report — 2026-12-07

**אתר:** [kesher.saharoni.com](https://kesher.saharoni.com/)  
**עסק:** קשר - מרכז לייעוץ זוגי והדרכת הורים | שירה סהרוני  
**מאגר קוד:** `yanivsa/kesher-website` (ענף `main`: `da8306661` / `ab096ba39`)  
**תאריך דוח שבועי:** 7 בדצמבר 2026  
**סטטוס כללי:** **33/33** כתובות מנוטרות זמינות בייצור (`HTTP 200`), 0 נסיגות קנוניקל/אינדוקס/RTL, ו-**0/33** סכמות `FAQPage` שיוריות (תוקן במלואו ב-PR `#1547`).  
**סטטוס Jules / Rollout:** **Batch 1 (`#848` / PR `#1520`) הושלם ונפרס (`2026-12-04`)**; נפתח **`JULES READY — AEO Batch 2`** (5 כתובות URL מאומתות).

---

## 1. Cohorts Monitored (רשימה דינמית של 6 Cohorts / 33 URLs)

מאז הריצה הקודמת (`2026-11-30`), מוזגו ונפרסו לייצור **PR `#1520`** (`AEO Batch 1`, 5 URLs) ו-**PR `#1549`** (`#1150 Parenting Refresh`, 3 URLs עם `directAnswer` ו-`evidence`), וכן **PR `#1547`** (הסרת `FAQPage` שיורי ותיקון סרגל פניות מובייל) ו-**PR `#1564`** (פיילוט כותרת SEO ב-2 מאמרי גמילה מ-Cohort 2). כל הכתובות שנפרסו נקלטו ב-`docs/aeo/experiments.csv` (`EXP-01` עד `EXP-33`):

| Cohort | תאריך פריסה | ותק | URLs מנוטרים | שינויי AEO/SEO שבוצעו | החלטה שבועית |
|---|---|---|---|---|---|
| **Cohort 0 (Pilot / Batch 0)** | 2026-09-15/16 | שבוע 12 (82–83 ימים) | 1. `/services/gifted-parenting` (`EXP-01`)<br/>2. `/couples-counseling-ashdod` (`EXP-02`)<br/>3. `/blog/gifted-adhd-executive-functions-struggle` (`EXP-03`)<br/>4. `/blog/newlywed-first-year-conflicts` (`EXP-04`)<br/>5. `/blog/returning-to-israel-after-relocation-relationship` (`EXP-05`) | סכמת ישות קנונית (`#shira`, `#business`), `directAnswer` BLUF, טבלת השוואת דפוסים, בלוק Evidence מאומת, `updatedAt` אמיתי, Hub & Spoke. הסרת `FAQPage` ב-`/couples-counseling-ashdod` הושלמה בייצור (`#1547`). | **KEEP** (יציב מעל 80 יום; 0 נסיגות; מוכן למעקב `STABLE` תוך שמירת היסטוריה). |
| **Cohort 1 (Core Services Alignment)** | 2026-09-23 | שבוע 11 (75 ימים) | 6. `/services/couples` (`EXP-06`)<br/>7. `/services/mediation` (`EXP-07`)<br/>8. `/services/parenting` (`EXP-08`)<br/>9. `/services/premarital-first-year` (`EXP-09`) | חידוד answer-first, הפרדת גישור מייעוץ זוגי, תיחום גבולות הדרכת הורים, נרמול H1. **תיקוני `ADJUST` הושלמו ונפרסו ב-`#1547`:** `FAQPage` הוסרה מכל 4 העמודים וכפתור/סרגל ה-WhatsApp במובייל נגיש כבר בטעינה. | **KEEP** (כל פערי `ADJUST` מהשבוע שעבר תוקנו ואומתו בייצור). |
| **Cohort 2 (Parenting P1 Cluster)** | 2026-10-18 | שבוע 7 (50 ימים) | 10. `/blog/prepare-for-first-grade` (`EXP-10`)<br/>11. `/blog/first-grade-readiness` (`EXP-11`)<br/>12. `/blog/potty-training-age-3-problems` (`EXP-12`)<br/>13. `/blog/nighttime-potty-training` (`EXP-13`)<br/>14. `/blog/potty-training-regression` (`EXP-14`) | 5 מאמרים עם `directAnswer` מסויג, 3 מקורות Evidence (משרד הבריאות, משרד החינוך, AAP). קישורי אשכול נוספו ל-4 מהם (`#1521/#1522`). ב-`2026-12-04` עודכנו כותרות פיילוט ב-`EXP-13` ו-`EXP-14` (`#1564`). | **KEEP** (יציב 50 יום; השוואת 60 יום ב-`2026-12-18`, עם ציון הטיית שינוי הכותרת מ-`12-04` ב-`EXP-13/14`). |
| **Cohort 3 (Search & Topic-Navigation Pilot — `#1521/#1522`)** | 2026-11-29 | שבוע 1 (8 ימים) | 15. `/blog/potty-training-toddlers` (`EXP-15`)<br/>16. `/blog/potty-training-age-4` (`EXP-16`)<br/>17. `/blog/first-grade-maturity` (`EXP-17`)<br/>18. `/blog/school-entry-readiness-emotional-regulation-skills` (`EXP-18`)<br/>19. `/blog/stop-keeping-score-relationship` (`EXP-19`)<br/>20. `/blog/pacifier-weaning` (`EXP-20`)<br/>21. `/blog/toddler-bed-transition` (`EXP-21`)<br/>22. `/blog/bedtime-battles-emotional-regulation` (`EXP-22`)<br/>23. `/blog/20-second-hug-relationship-stress` (`EXP-23`)<br/>24. `/blog/couples-communication-distance` (`EXP-24`)<br/>25. `/blog/exhausted-couple-communication` (`EXP-25`) | 35 קישורי ניווט אשכוליים דו-כיווניים ב-`articleSearchPresentation.json` ותוויות מיקום CTA תוך שמירת מטא-דאטה מקורית. | **INCONCLUSIVE** (יום 8; חלון השוואת 28 יום יושלם ב-`2026-12-27`). |
| **Cohort 4 (Jules Batch 1 — `#848` / PR `#1520`)** | 2026-12-04 | שבוע 0 (3 ימים) | 26. `/blog/breaking-silent-treatment-relationship` (`EXP-26`)<br/>27. `/blog/gifted-children-framework-preparation` (`EXP-27`)<br/>28. `/blog/smart-youth-focus-tasks-organization` (`EXP-28`)<br/>29. `/blog/defensiveness-in-relationships` (`EXP-29`)<br/>30. `/services/couples-aliyah-relocation` (`EXP-30`) | הוספת `directAnswer` נאמן למקור, `updatedAt: 2026-11-28` ב-4 המאמרים, קישורי אשכול לשירותים ומאמרים מקבילים, בלוק מענה ישיר וקישור לחזרה לארץ ב-`/services/couples-aliyah-relocation`. | **INCONCLUSIVE** (נפרס לפני 3 ימים; אומת טכנית בייצור; חלון 30 יום יושלם ב-`2027-01-03`). |
| **Cohort 5 (`#1150` Parenting Refresh — PR `#1549`)** | 2026-12-04 | שבוע 0 (3 ימים) | 31. `/blog/child-refuses-homework` (`EXP-31`)<br/>32. `/blog/child-meltdown-after-school` (`EXP-32`)<br/>33. `/blog/separation-anxiety-morning-dropoff` (`EXP-33`) | הוספת `directAnswer` ו-`evidence` (1 מקור ב-`EXP-31`, 3 מקורות ב-`EXP-32`, מקורות NHS/AAP ב-`EXP-33`), עדכון `updatedAt` ל-`2026-11-28`/`30` תוך שימור זהות מקור היסטורית. | **INCONCLUSIVE** (נפרס לפני 3 ימים; אומת טכנית בייצור; חלון 30 יום יושלם ב-`2027-01-03`). |

---

## 2. Technical Health (בדיקת ייצור חיה ב-2026-12-07 + שערי מאגר)

### בדיקה חיה מול `https://kesher.saharoni.com`:
- **HTTP Status:** `200 OK` ב-**33/33** כתובות מנוטרות.
- **Canonical & Indexability:** 100% קנוניקל עצמי יחיד (`1:1`), `0` דפים עם `noindex`.
- **Robots & AI Endpoints:** `robots.txt` (`200 OK`) מתיר `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User`, `Googlebot`, `Bingbot`, וחוסם בוטי אימון (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`). קובצי `/llms.txt` (`4,310` bytes) ו-`/llms-full.txt` (`1,161,809` bytes) מחזירים `200 OK`.
- **Sitemap & Freshness:** `sitemap.xml` (`200 OK`, `289` כתובות) כולל את **כל 33/33** הכתובות עם `<lastmod>` אמיתי (`2026-09-16` ל-Cohort 0, `2026-10-18` ל-Cohort 2, `2026-11-28`/`2026-11-30` ל-Cohorts 4–5, וללא `<lastmod>` מלאכותי בעמודי השירות).
- **Structured Data (`JSON-LD`):**
  - **תיקון מאומת:** סכמת `FAQPage` הוסרה בהצלחה מכל **33/33** הכתובות המנוטרות (`0/33` פולטות `FAQPage`), תוך שמירה על `#shira` ו-`#business` תקינים.
  - *לתשומת לב לניקיון עתידי (מחוץ ל-33 המנוטרים):* קיימת סכמת `FAQPage` בעמודי הנחיתה הלא-מנוטרים `CouplesCrisisPage`, `ParentingGuidanceAshdodPage` ו-`CouplesBeforeSeparationPage` (וכן ב-`/faq` ו-`FaqDetail`).
- **Mobile & RTL Live Check (Playwright Chrome `390x844` על 17 כתובות שירות, פיילוט ו-Cohorts 4–5):**
  - `dir="rtl"` תקין ו-`0px` גלישה אופקית (`scrollWidth === clientWidth`) ב-**17/17** הכתובות, עם `<h1>` גלוי.
  - **תיקון מובייל מאומת:** בעמודים `/services/parenting` ו-`/services/premarital-first-year` כפתור/סרגל ה-WhatsApp זמין כעת מיידית במובייל (`visibleWa: 1`, `visibleAppt: 5`).
  - ב-**כל 8 הכתובות החדשות** של Cohort 4 ו-Cohort 5 בלוק ה-`directAnswer` מרונדר וגלוי ב-DOM החי.
  - *הערת UX קלה:* ב-`/services/couples-aliyah-relocation` במובייל (`390x844`), 4 קישורי `/appointment` גלויים בטעינה אך סרגל ה-WhatsApp הצף (`MobileStickyBar`) מופיע רק לאחר גלילה (`visibleWa: 0` בנקודת Y=0, לעומת `visibleWa: 1` ב-`/services/parenting`).

### שערי אימות במאגר המקומי (`main` `ab096ba39`):
- `npm run generate`: **עבר** (`220` תקצירי מאמרים, `5` נתיבי תיאום הורי, `sitemap.xml`, `llms-full.txt`, `rss.xml`).
- `npm run lint`: **עבר** (`0` שגיאות, `25` אזהרות ignore מוכרות).
- `npm run test:content`: **עבר** (`220` מאמרים מאושרים, `12` מאמרים ישנים thin לא מאונדקסים, אימות תוסף ChatGPT ושערי אוטומציה עברו).
- `npm run typecheck`: **עבר** (`0` שגיאות TypeScript בלקוח ובפונקציות).
- `npm test` (Vitest) ו-`npm run build`: **נכשלו בסביבת Mac מקומית בלבד** עקב חוסר התאמת ארכיטקטורה של `node_modules/@rolldown/binding-darwin-x64` מול `arm64 darwin` (בעוד ה-CI בלינוקס ב-PR `#1520` ו-`#1549` עבר לפני מיזוגם ב-`2026-12-04`). מומלץ לאמת build/Vitest גם ב-CI על ה-PR של הדוח ושל Batch 2.

---

## 3. Google / SEO (Search Console)

> [!NOTE]
> בסביבה זו אין מחבר API חי ל-GSC או ל-GA4 (משתני `GA4_PROPERTY_ID`, `GSC_SITE_URL`, `GOOGLE_APPLICATION_CREDENTIALS` אינם זמינים). אין להסיק שינויים בדירוג או בקליקים מעבר לתאריך המדידה המאומת האחרון (`2026-11-24`).

- **Baseline מאומת אחרון (`2026-10-28` עד `2026-11-24`, `sc-domain:saharoni.com`, מסנן `/blog/`):**
  - 90 שורות דף, **1,122 חשיפות, 16 קליקים, CTR מצטבר 1.43%**.
  - Cohort 2 פעיל וצובר חשיפות ממשיות (`first-grade-readiness`: 88, `nighttime-potty-training`: 67+34, `potty-training-age-3-problems`: 35+32, `potty-training-regression`: 50+25).
  - Cohort 3 baseline טרום-פריסה: `pacifier-weaning` (107 חשיפות, 1 קליק), `potty-training-age-4` (31+7 חשיפות), `stop-keeping-score-relationship` (20 חשיפות, מיקום 14.9).
- **אבני דרך השוואתיות צפויות (כאשר יופעל מחבר GSC):**
  - Cohort 3 (נפרס `11-29`): השוואת 28 יום הוגנת ב-`2026-12-27`.
  - Cohort 4 & 5 + פיילוט כותרות `#1564` (נפרסו `12-04`): השוואת 30 יום הוגנת ב-`2027-01-03`.

---

## 4. AI Visibility (`docs/aeo/monitoring-prompts.csv`)

בוצעו **12 דגימות חיות** ב-`Google Search / Gemini Grounding` מתוך `monitoring-prompts.csv` (כולל דגימות חוזרות לפרומפטים ישותיים). מנועי **ChatGPT Search, Perplexity ו-Copilot** מסומנים `UNAVAILABLE` בסביבה זו.

| Prompt ID | נושא / שאילתה | מנוע נבדק | ממצא תצפיתי (2026-12-07) | סיווג |
|---|---|---|---|---|
| **MP-31** | מי זו שירה סהרוני ומה הניסיון שלה? | Google / Gemini Grounding | זיהוי מדויק (`יועצת זוגית, מנחת הורים ומגשרת`, אשדוד ואונליין, התמחות במחוננים ומעברי חיים), `0` הזיות תארים. מקורות מצוטטים: `zmantov.co.il`, `biz100.co.il`. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **MP-32 (דגימה 1 — ניסוח מדויק)** | קליניקת קשר ייעוץ זוגי והדרכת הורים - איפה נמצאת ואיך קובעים תור? | Google / Gemini Grounding | המנוע לא זיהה את `"קליניקת קשר"` ללא שם שירה והציג מתחרים דומים (`מכון קשרים`, `הקשר כמרפא`, `בטיפולנט`). | **NO APPEARANCE** (שונות גבוהה בשם מותג בלבד) |
| **MP-32 (דגימה 2 — עם שם מותג מלא)** | קשר ייעוץ זוגי והדרכת הורים שירה סהרוני אשדוד איפה נמצאת ואיך קובעים תור | Google / Gemini Grounding | זיהוי מדויק של `"קשר"`, כתובת `רבא 14, אשדוד`, טלפון/וואטסאפ `050-2763802`, שירות אונליין, דרך `biz100.co.il`, `blogspot.com`, `zmantov.co.il` (ובחיפוש ממותג נוסף גם `ashdod.muni.il`). | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **Branded (`site:kesher.saharoni.com`)** | נוכחות אתר ומותג | Google / Gemini Grounding | מציג סיכום מדויק של האתר והנושאים (כולל שיתוף פעולה בבית וגמילה מחיתולים), תוך ציטוט `linkcentre.com`, `nownownow.com`, ו-2 סרטוני `youtube.com` של הערוץ. | **ENTITY / BRAND MENTION** |
| **MP-26** | יועצת זוגית מומלצת באשדוד - על מי כדאי לסמוך? | Google / Gemini Grounding | שולטים `izoonim`, `alhasapa`, `t.co.il`, `betipulnet`, `midrag`, `easy`. | **NO APPEARANCE** |
| **MP-01, MP-06, MP-08** | משבר זוגי, שנה ראשונה, שתיקה מענישה (Cohorts 0/1/4) | Google / Gemini Grounding | שולטים `betipulnet`, `izoonim`, `tipulzugi`, `kipa`, `ogenpsych`, `naama.biz`, `shelleyserfaty`. | **NO APPEARANCE** |
| **MP-11, MP-12** | מחוננים + ADHD (2E) והתפרצויות מתסכול (Cohort 0) | Google / Gemini Grounding | שולטים `adhdonline`, `gifted.org.il`, `health.gov.il`, `maccabi4u`, `betipulnet`. | **NO APPEARANCE** |
| **MP-22** | משבר זוגי בחזרה לישראל אחרי רילוקיישן (Cohort 0) | Google / Gemini Grounding | שולטים `tipulonline`, `tipulpsychology`, `izoonim`, `imago`. | **NO APPEARANCE** |
| **MP-36, MP-38, MP-39** | כיתה א', גמילה בגיל 3, גמילת לילה (Cohort 2) | Google / Gemini Grounding | שולטים `health.gov.il`, `clalit.co.il`, `sheba.co.il`, `meuhedet.co.il`, `mako`, `efratkeidar`. | **NO APPEARANCE** |
| **MP-46 / Cohort 3+5 Probes** | פנקסנות בזוגיות (`EXP-19`), חרדת פרידה בבוקר (`EXP-33`) | Google / Gemini Grounding | שולטים `kipa.co.il`, `tipulpsychology`, `rega.co.il`, `merkaz-shefer`. | **NO APPEARANCE** |
| **ChatGPT / Perplexity / Copilot** | כלל הפרומפטים | מנועים אחרים | לא ניתנים לבדיקה ישירה בסביבת ריצה זו. | **UNAVAILABLE** |

---

## 5. CRO (המרות ושימור מסלולי פנייה)

- **נתוני GA4 אחרונים (`2026-10-28` עד `2026-11-24`, נכס `551923843`):** 37 `pageviews`, 18 `session_start`, 25 `user_engagement`, ו-0 אירועי מפתח מדווחים (`whatsapp_click`, `phone_click`, `booking_start`, `booking_complete`, `lead_submit`). אין נתוני GA4 חדשים מעבר לחלון זה בסביבה הנוכחית.
- **בדיקת UI/CRO חיה (`2026-12-07`):**
  - לא נמצאה שום נסיגת CRO עקב הוספת `directAnswer` או קישורי אשכול ב-Cohorts 0–5; כל כפתורי הזימון (`/appointment`) והקשר גלויים ונגישים.
  - תיקון `MobileStickyBar` ב-`/services/parenting` וב-`/services/premarital-first-year` (`PR #1547`) אומת כחי במובייל (`390x844`).
  - ב-`/services/couples-aliyah-relocation` כפתורי `/appointment` גלויים (`4`), והסרגל הצף של WhatsApp נחשף בגלילה; מומלץ ליישר בהמשך מול עמודי השירות האחרים.

---

## 6. Learnings (לקחים לשלב הבא)

### מה עבד (What Worked)
1. **הפרדת ענפים ו-Batch נקי (`PR #1520` vs `PR #1549`):** לאחר פיצול `#848` מ-`#1150`, שני ה-PRs עברו את כל שערי CI ופרסו בהצלחה 8 URLs חדשים ללא התנגשות בקר.
2. **סגירת פערי שבוע קודם (`PR #1547`):** הסרת `FAQPage` מעמודי השירות המנוטרים ותיקון סרגל המובייל הושלמו ואומתו בייצור תוך שבוע אחד.
3. **דיוק ישות (`#shira`) באינדקסים מרכזיים:** בנוכחות שם מלא (`שירה סהרוני` + `קשר`), הזיהוי העסקי, התמחות המחוננים והכתובת מדויקים לחלוטין (`biz100`, `zmantov`, `ashdod.muni.il`, `nownownow`, `youtube`).

### מה לא עבד או דורש שינוי (What Did Not Work)
1. **עמימות מותגית של השם "קשר" לבדו (`MP-32` דגימה 1):** חיפוש `"קליניקת קשר"` ללא שם שירה מחזיר `"לא נמצא"` עקב חפיפה עם `"מכון קשרים"` ו`"הקשר כמרפא"`. בכל כרטיסי ישות חיצוניים (`#610`) ובתיאורי שירות חשוב לצמיד בעקביות **"קשר – שירה סהרוני"** ולא להסתפק ב"קליניקת קשר" בלבד.
2. **תקרת On-Page בשאילתות גנריות:** תוכן `directAnswer` + `Evidence` משפר את מוכנות הדף לציטוט, אך ללא קישורים חיצוניים ואינדקסים (`#610`) אתרי ענק (בטיפולנט, קופות חולים, משרדי ממשלה) ממשיכים לשלוט ב-Google/Gemini Grounding.
3. **בדיקה מוקדמת של רשימת מועמדים מול `posts.json`:** מונעת כניסת slug לא קיים או מאמר שכבר שודרג (כפי שקרה בדוח נובמבר עם `toddler-tantrums` ו-`marriage-prep-financial`).

### מה עדיין לא ודאי (What is Still Uncertain)
1. **תוצאות GSC/GA4 של Cohort 3 (`11-29`) ושל Cohorts 4–5 (`12-04`):** מחכים להבשלה ולחיבור GSC/GA4 חי.
2. **אמינות מדידת אירועי המרה ב-GA4:** טרם בוצע אימות GTM סינתטי לתפיסת אירועי לחיצה והרשמה.
3. **ביצועים ב-ChatGPT Search ו-Perplexity:** לא נמדדו ישירות (`UNAVAILABLE`).

---

## 7. Decisions (החלטות לשבוע זה)

| Cohort / נושא | החלטה | נימוק |
|---|---|---|
| **Cohort 0 (שבוע 12)** | **KEEP** | 82+ ימים יציבים בייצור; 0 נסיגות; `FAQPage` הוסר סופית. |
| **Cohort 1 (שבוע 11)** | **KEEP** | תיקוני `ADJUST` מ-`11-30` (`FAQPage` + WhatsApp מובייל) נפרסו ואומתו בייצור. |
| **Cohort 2 (שבוע 7)** | **KEEP** | 50 ימים יציבים; `EXP-13/14` קיבלו פיילוט כותרת (`#1564`) שיימדד ב-`2027-01-03`. |
| **Cohort 3 (שבוע 1)** | **INCONCLUSIVE** | יום 8; ממתין לחלון 28 יום ב-`2026-12-27`. |
| **Cohort 4 — Batch 1 (יום 3)** | **INCONCLUSIVE** | נפרס ב-`2026-12-04`, תקין בייצור; ממתין ל-30 יום (`2027-01-03`). |
| **Cohort 5 — `#1150` (יום 3)** | **INCONCLUSIVE** | נפרס ב-`2026-12-04`, תקין בייצור; ממתין ל-30 יום (`2027-01-03`). |
| **התקדמות ל-Batch 2** | **GO (READY FOR JULES)** | Batch 1 נפרס ואומת ללא רגרסיה; 5 מועמדים מאומתים ומופרדים ממנגנון הבקר מוכנים לביצוע. |

---

## 8. Next Batch — בחירת 5 ה-URLs ל-Batch 2

נבחרו בדיוק **5 URLs** מאומתים (אף אחד מהם אינו `controllerManaged`, אף אחד מהם לא עבר rollout קודם, ואף אחד מהם אינו תלוי בקלט המומחה הפתוח של שירה מ-`#845`):

1. **`/blog/repairing-relationship-after-resentment`** — כוונת שירות ישירה (`MP-10`), 978 מילים עם תרגיל מעשי קיים ("שיחת התוקף"), חסר `directAnswer` וקישור עוגן ל-`/services/couples` ול-`/blog/stop-keeping-score-relationship`.
2. **`/blog/relocation-career-loss-and-dependence`** — נישת בידול גבוהה (`MP-21`, דירוג 15 ב-top-20), 1,000 מילים, חסר `directAnswer` וקישורים ל-`/services/couples-aliyah-relocation` ו-`/services/aliyah-families`.
3. **`/blog/gifted-children-perfectionism-tears`** — חיזוק מבצר המחוננים (דירוג 20 ב-top-20), 527 מילים עם כלי מעשי קיים ("טיוטה ראשונה מבולגנת"), כרגע עם **0 קישורים פנימיים** (`links: []`) אף ש-`/services/gifted-parenting` כבר מקשר אליו; חיוני להשלמת קישור דו-כיווני.
4. **`/blog/public-tantrums-emotional-regulation`** — הדרכת הורים וויסות רגשי (`MP-16/17`), 975 מילים, חסר `directAnswer` וקישור ל-`/services/parenting` (כרגע מקשר רק ל-`/parenting-guidance-ashdod`).
5. **`/services/aliyah-families`** — עמוד שירות ליבה למשפחות עולים ותושבים חוזרים (`AliyahFamiliesPage.tsx`), נקי מ-`FAQPage`, חסר תיבת `מענה ישיר` בראש הדף וקישורי עומק למאמרי האשכול (`returning-to-israel`, `relocation-career-loss`, `aliyah-partners-different-adjustment-pace`).

---

## 9. Jules Status

- **Batch 1 (`#848`):** **הושלם ונסגר** (PR `#1520` מוזג `2026-12-04`, נפרס ב-`deploy.yml #47278395323`).
- **Batch 2:** מאחר שאין חיבור ישיר להרצת Jules מסביבה זו, נפתח GitHub Issue **`JULES READY — AEO Batch 2`** עם המפרט המלא מתוך `docs/aeo/jules-batch-2-spec.md`, לביצוע מכני על ענף מבודד `aeo/jules-batch-2` וללא auto-merge.

---

## 10. Next Week's Monitoring

בריצה השבועית הבאה יימדדו **כל 6 ה-Cohorts (33 כתובות URL)** שכבר בייצור, ובנוסף **Batch 2 (5 כתובות)** אם ייפתח, ייבדק, ימוזג וייפרס במהלך השבוע:

- **Cohort 0 (5 URLs):** מעקב יציבות (`STABLE` candidate, שמירת היסטוריה).
- **Cohort 1 (4 URLs):** מעקב יציבות לאחר תיקון סכמה ומובייל.
- **Cohort 2 (5 URLs):** התקרבות לאבן דרך 60 יום (`2026-12-18`) ומעקב אחר השפעת פיילוט הכותרות ב-`EXP-13/14`.
- **Cohort 3 (11 URLs חדשים + 4 חופפים):** מעקב שבועי בדרך לחלון 28 יום (`2026-12-27`).
- **Cohort 4 — Batch 1 (5 URLs):** מדידת שבוע 1 לאחר פריסת `2026-12-04` (בדגש על `MP-02`, `MP-08`, `MP-41`–`MP-43` ויישור `MobileStickyBar` ב-`/services/couples-aliyah-relocation`).
- **Cohort 5 — `#1150` (3 URLs):** מדידת שבוע 1 לאחר פריסת `2026-12-04` (`MP-44`–`MP-46`).
- **פריטי מעקב טכניים במקביל:** אימות GTM/GA4 סינתטי למדידת אירועי המרה, קידום Offsite (`#610`) עם הצמדת השם **"קשר – שירה סהרוני"**, וניקוי `FAQPage` שיורי מ-3 דפי הנחיתה הלא-מנוטרים (`CouplesCrisisPage`, `ParentingGuidanceAshdodPage`, `CouplesBeforeSeparationPage`).
