# Weekly AEO Report — 2026-12-21

**אתר:** [kesher.saharoni.com](https://kesher.saharoni.com/)  
**עסק:** קשר - מרכז לייעוץ זוגי והדרכת הורים | שירה סהרוני  
**מאגר קוד:** `yanivsa/kesher-website` (`main`: `3badcc21a`, פריסת ייצור חיה מאומתת: `2026-12-20T22:01:18Z`)  
**תאריך דוח שבועי:** 21 בדצמבר 2026  
**PRs פתוחים שנבדקו לפני ביצוע:**
- **PR `#1670`** (`chore/aeo-weekly-review-20261220`, OPEN): דוח מ-`2026-12-20` שטרם מוזג ל-`main` (ולכן קליטת Cohort 6 ו-Cohort 7 ל-`experiments.csv` ולמעקב השבועי נכללת כעת בדוח זה על בסיס `main` העדכני).
- **PR `#1674`** (`aeo/batch-3` עבור Issue `#1668`, OPEN): מימוש מפרט Batch 3; עבר CI (`verify`, `validate`, `render-proof`), **אך בסקירה נמצא פער נקודתי אחד לפני מיזוג**: ב-`/blog/boundaries-without-punishments` חסר הקישור ההקשרי ל-`/services/parenting` (אף שנדרש במפרט ודווח בתיאור ה-PR).
- **PR `#1666`** (`fix/retire-jules-runtime-20261219`, OPEN): מעגן את הנחיית הבעלים מ-`2026-12-19` להפסיק שימוש ב-Jules במישרין או בעקיפין.

---

## 1. Cohorts Monitored (8 Cohorts / 44 URLs מנוטרים)

כל הכתובות שעברו שדרוג AEO/SEO ונפרסו ל-production מופיעות כעת במרשם הדינמי ב-`docs/aeo/experiments.csv` (`EXP-01`–`EXP-44`), בתוספת מיפוי 30 המאמרים שקישורי גוף לשירותים נוספו להם ב-`7c318b465` (`2026-12-16`) וסכמת `BizMakeBiz sameAs` / `VideoObject` (`6f577adc0`):

| Cohort | תאריך פריסה | ותק | URLs מנוטרים | שינויי AEO/SEO שבוצעו | החלטה שבועית |
|---|---|---|---|---|---|
| **Cohort 0 (Pilot / Batch 0)** | 2026-09-15/16 | שבוע 14 (96–97 ימים) | 1. `/services/gifted-parenting` (`EXP-01`)<br/>2. `/couples-counseling-ashdod` (`EXP-02`)<br/>3. `/blog/gifted-adhd-executive-functions-struggle` (`EXP-03`)<br/>4. `/blog/newlywed-first-year-conflicts` (`EXP-04`)<br/>5. `/blog/returning-to-israel-after-relocation-relationship` (`EXP-05`) | סכמת ישות (`#shira`, `#business`), `directAnswer` BLUF, טבלת השוואה, Evidence מאומת, `updatedAt`, Hub & Spoke, הסרת `FAQPage`. | **KEEP (`STABLE`)** — >90 יום יציבים, `0` נסיגות; ממשיך למעקב היסטורי. |
| **Cohort 1 (Core Services Alignment)** | 2026-09-23 | שבוע 13 (89 ימים) | 6. `/services/couples` (`EXP-06`)<br/>7. `/services/mediation` (`EXP-07`)<br/>8. `/services/parenting` (`EXP-08`)<br/>9. `/services/premarital-first-year` (`EXP-09`) | חידוד answer-first, הפרדת גישור, תיחום הדרכת הורים, הסרת `FAQPage` ותיקון מובייל (`#1547`), שיפורי ניווט ו-CTAs (`#1628`, `#1643`). | **KEEP (`STABLE`)** — `/services/parenting` עלה ל-`14i` במיקום `8.5` (מ-`0i`), `/services/couples` הכפיל חשיפות (`8i -> 15i`). |
| **Cohort 2 (Parenting P1 Cluster)** | 2026-10-18 | שבוע 9 (64 ימים) | 10. `/blog/prepare-for-first-grade` (`EXP-10`)<br/>11. `/blog/first-grade-readiness` (`EXP-11`)<br/>12. `/blog/potty-training-age-3-problems` (`EXP-12`)<br/>13. `/blog/nighttime-potty-training` (`EXP-13`)<br/>14. `/blog/potty-training-regression` (`EXP-14`) | `directAnswer` מסויג + 3 מקורות Evidence; קישורי אשכול ל-4 מהם (`#1521`); פיילוט כותרת ב-`EXP-13/14` (`#1564`, `12-04`). | **KEEP** (עלייה `+9.6%` בחשיפות 28d: `302i -> 331i`; `EXP-10` עדיין על `0i` — לבחינת `ADJUST` קישורים; פיילוט `#1564` ממתין ל-`2027-01-03`). |
| **Cohort 3 (Search & Topic-Nav `#1521/#1522`)** | 2026-11-29 | שבוע 3 (22 ימים) | 15–25. 11 URLs חדשים (`EXP-15`..`EXP-25`) + 4 חופפים מ-Cohort 2 | 35 קישורי ניווט אשכוליים דו-כיווניים ב-`articleSearchPresentation.json` ותוויות מיקום CTA. | **INCONCLUSIVE** — יום 22; חלון השוואת 28 יום הוגן יושלם ב-`2026-12-27`. |
| **Cohort 4 (Batch 1 `#848` / PR `#1520`)** | 2026-12-04 | שבוע 2 (17 ימים) | 26. `/blog/breaking-silent-treatment-relationship` (`EXP-26`)<br/>27. `/blog/gifted-children-framework-preparation` (`EXP-27`)<br/>28. `/blog/smart-youth-focus-tasks-organization` (`EXP-28`)<br/>29. `/blog/defensiveness-in-relationships` (`EXP-29`)<br/>30. `/services/couples-aliyah-relocation` (`EXP-30`) | `directAnswer`, `updatedAt: 2026-11-28`, קישורי אשכול; תיקון כפתור WhatsApp במובייל ב-`EXP-30` (`#1643`). | **INCONCLUSIVE** — יום 17; חלון 30 יום יושלם ב-`2027-01-03`. |
| **Cohort 5 (`#1150` Refresh / PR `#1549`)** | 2026-12-04 | שבוע 2 (17 ימים) | 31. `/blog/child-refuses-homework` (`EXP-31`)<br/>32. `/blog/child-meltdown-after-school` (`EXP-32`)<br/>33. `/blog/separation-anxiety-morning-dropoff` (`EXP-33`) | `directAnswer` + מקורות Evidence (`NHS`/`AAP`) ועדכון `updatedAt` ל-`2026-11-28`/`30`. | **INCONCLUSIVE** — יום 17 (`EXP-32` עלה ל-`6i` במיקום `13.5`); חלון 30 יום יושלם ב-`2027-01-03`. |
| **Cohort 6 (Batch 2 `#1589` / PR `#1596`)** | 2026-12-07 | שבוע 2 (14 ימים) | 34. `/blog/repairing-relationship-after-resentment` (`EXP-34`)<br/>35. `/blog/relocation-career-loss-and-dependence` (`EXP-35`)<br/>36. `/blog/gifted-children-perfectionism-tears` (`EXP-36`)<br/>37. `/blog/public-tantrums-emotional-regulation` (`EXP-37`)<br/>38. `/services/aliyah-families` (`EXP-38`) | `directAnswer` + `updatedAt: 2026-12-07` ב-4 מאמרים, קישורי אשכול ושירותים, בלוק `מענה ישיר` + 3 קישורי עומק ב-`EXP-38`. | **INCONCLUSIVE** — יום 14; חלון 30 יום יושלם ב-`2027-01-06`. |
| **Cohort 7 (Service Hub, Local & GSC FAQs)** | 2026-12-14..16 | שבוע 1 (5–7 ימים) | 39. `/services` (`EXP-39`, `#1628`)<br/>40. `/services/parenting-coordination` (`EXP-40`, `b2b786412`)<br/>41. `/parenting-guidance-ashdod` (`EXP-41`, `#1628/#1633`)<br/>42–44. 3 דפי FAQ מיושרים מ-GSC (`#1646`: `can-trust-be-rebuilt-after-infidelity`, `couples-mediation-vs-couples-counseling`, `parent-guidance-adhd-child`) | רכזת `/services`, קישורי גוף לשירותים ב-30 מאמרים (`7c318b465`), כותרות/דוגמאות FAQ לפי GSC (`#1646`), סכמת `VideoObject`/`BizMakeBiz` (`6f577adc0`). | **ADJUST (טכני לא-חוסם)** ב-`EXP-40/41` להסרת `FAQPage` JSON-LD ובדיקת הלימה של `EXP-40` למיקוד `#1636`; למדדי השוואה: **INCONCLUSIVE** (יעד `2027-01-13`). |

---

## 2. Technical Health (בדיקת ייצור חיה ב-2026-12-21 + שערי מאגר)

### בדיקה חיה מול `https://kesher.saharoni.com`:
- **HTTP Status & Indexability:** `200 OK` ואפס `noindex` בכל **44+ הכתובות** שנבדקו (כל Cohorts 0–7, עמודי הבית/אודות/זימון ומועמדי Batch 3).
- **Canonical:** קנוניקל עצמי יחיד בכל דפי הבלוג, השירותים וה-FAQ. בדף הבית `/` תגית הקנוניקל מופיעה כ-`https://kesher.saharoni.com` (תקין ומאושר ב-`verify:dist`).
- **Robots & AI Endpoints:**
  - `/robots.txt` (`200 OK`, `890` bytes): מתיר `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User`, `Googlebot`, `Bingbot`; חוסם `GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`.
  - `/llms.txt` (`200 OK`, `5,201` bytes) ו-`/llms-full.txt` (`200 OK`, `1,317,261` bytes).
- **Sitemap (`GSC` + ייצור חי):** `/sitemap.xml` (`200 OK`, `60,709` bytes, `321` כתובות `<loc>`). ב-GSC נרשמה הורדה תקינה ב-`2026-12-20T15:39:57.705Z` עם **`0` שגיאות ו-`0` אזהרות** (`317` הוגשו בסריקה זו).
- **Structured Data (`JSON-LD`):**
  - **Cohorts 0–6:** **`0/38`** כתובות מנוטרות פולטות `FAQPage` JSON-LD (עמידה מלאה במדיניות). `#shira` ו-`#business` תקינים בכל המאמרים ובדפי השירות/אודות.
  - **ממצאים לתיקון (מחוץ ל-Cohorts 0–6):**
    1. סכמת `FAQPage` קיימת בדפים שאינם `/faq`: `/services/parenting-coordination` (`EXP-40`), `/parenting-guidance-ashdod` (`EXP-41`), `/services/couples/crisis`, ו-`/services/couples/before-separation`.
    2. `/services` (`ServicesHub.tsx`) מחזיר כעת `hasShira: false` ו-`hasBusiness: false` (חסר JSON-LD קנוני המצביע ל-`#business`).
- **Playwright Mobile & RTL Check (`390x844` על 30 כתובות חיות בייצור):**
  - **`dir="rtl"`** תקין ו-**`0px` גלישה אופקית** (`scrollWidth === clientWidth`) ב-**30/30** כתובות.
  - **CTAs גלויים במובייל:** בכל 30 הכתובות כפתורי WhatsApp (`visibleWa: 1–7`) וזימון פגישה (`visibleAppt: 2–6`) גלויים ולחיצים.
  - **הערה חשובה על רינדור `directAnswer` ב-`BlogPost.tsx`:** הרכיב מציג כותרת `תקציר מעשי` לכל מאמר תוך נפילה ל-`excerpt` כאשר `directAnswer` אינו מוגדר; לכן בבדיקת המאגר אומת כי 5 מאמרי Batch 3 טרם כוללים `directAnswer` ייעודי ב-`main`, ואילו כל מאמרי Cohorts 0, 2, 4, 5, 6 מציגים את ה-`directAnswer` המאושר.

### שערי אימות במאגר המקומי (`main` `3badcc21a`):
- `npm run generate`: **עבר** (`242` תקצירי מאמרים, `6` נתיבי תיאום הורי, `sitemap.xml`, `llms-full.txt`, `rss.xml`).
- `npm run lint`: **עבר** (`0` שגיאות).
- `npm run test:content`: **עבר**.
- `npm test` (Vitest): **עבר** (`42/42` קובצי בדיקה, `290/290` בדיקות עברו).
- `npm run typecheck`: **עבר** (`0` שגיאות בלקוח ובפונקציות).
- `npm run build && npm run verify:dist`: **עבר** (`328` נתיבים סטטיים עם קנוניקל תואם ו-`404.html`).

---

## 3. Google / SEO (Search Console — `sc-domain:saharoni.com`)

> [!NOTE]
> נתוני GSC הסופיים זמינים עד **`2026-12-18`**. כדי לא להשוות תקופות באורך שונה, כל ההשוואות להלן מחושבות על חלונות שווי-אורך:
> - **28 יום:** `2026-11-21..2026-12-18` מול `2026-10-24..2026-11-20`
> - **14 יום:** `2026-12-05..2026-12-18` מול `2026-11-21..2026-12-04`

- **סיכום אתר (`https://kesher.saharoni.com/`):**
  - **28 יום:** `1,624` חשיפות (`132` עמודים) לעומת `1,538` (`135` עמודים) — **`+5.6%`** בחשיפות; `13` קליקים לעומת `20`.
  - **14 יום:** `771` חשיפות (`107` עמודים) לעומת `853` (`101` עמודים), `3` קליקים לעומת `10` (ירידה חריפה ב-`12-15..12-18`: `5–45i/יום` לעומת `46–111i/יום` שבוע קודם).
- **מגמות לפי Cohorts:**
  - **Cohort 0 (שבוע 14):** `4i/0c` ב-28d (`newlywed-first-year-conflicts` עלה ל-`3i` במיקום `1.3` ב-14d האחרונים).
  - **Cohort 1 (שבוע 13):** `52i` לעומת `75i` ב-28d (ירידה ב-`premarital-first-year` `57i -> 19i` עם שיפור מיקום `52.7 -> 41.5`), אך ב-14d האחרונים עלה ל-`27i` מול `25i` בזכות פריצת `/services/parenting` (`0i -> 14i`, מיקום `8.5`) ו-`/services/couples` (`8i -> 15i`, מיקום `18.8` ב-28d).
  - **Cohort 2 (שבוע 9 — מעבר 60 יום):** `331i` לעומת `302i` ב-28d (**`+9.6%`**): `first-grade-readiness` (`66i -> 84i`, מיקום `61.5 -> 43.2`), `nighttime-potty-training` (`119i -> 127i`, מיקום `34.6`), `potty-training-age-3-problems` (`51i -> 65i`), `potty-training-regression` (`66i -> 55i`, מיקום `31.6 -> 22.5`). ב-14d ירדו חשיפות הגמילה עונתית (`210i -> 121i`), בעוד `EXP-10` (`prepare-for-first-grade`) נותר על `0i`.
  - **Cohort 3 (יום 22):** `240i/2c` מול `220i/5c` ב-28d (`stop-keeping-score-relationship` עלה `20i -> 32i/1c`; `pacifier-weaning` עלה `83i -> 111i`, מיקום `53.9 -> 46.9`; `first-grade-maturity` עלה `5i -> 19i`). עדיין ממתין לאבן דרך `2026-12-27`.
  - **Cohorts 4–6 (ימים 14–17):** Cohort 5 עלה ל-`7i` ב-28d (`child-meltdown-after-school` עלה `0i -> 6i` במיקום `13.5`); Cohort 6 יציב עם `15i` מול `14i` (`gifted-children-perfectionism-tears` שיפר מיקום מ-`56.4` ל-`43.9` ב-28d ו-`26.0` ב-14d).
  - **Cohort 7 (ימים 5–7):** אשכול שלושת דפי ה-FAQ מ-`#1646` מרכז ביקוש עצום ב-28d (`can-trust-be-rebuilt-after-infidelity`: `118i`, `couples-mediation-vs-couples-counseling`: `55i/3c` במיקום `46.3` לעומת `65.6`, `parent-guidance-adhd-child`: `31i`), ו-`/parenting-guidance-ashdod` עלה `1i -> 5i`.

---

## 4. AI Visibility (`docs/aeo/monitoring-prompts.csv`)

בוצעו **10 דגימות חיות** ב-`Google / Gemini Grounding` (`search_web` מבוסס `vertexaisearch.cloud.google.com`) מתוך `monitoring-prompts.csv`, כולל דגימות חוזרות לפרומפטים ישותיים ודגימות לנושאי Cohorts 0–7 ו-Batch 3. מנועי **ChatGPT Search, Perplexity ו-Copilot** מסומנים `UNAVAILABLE` לבדיקה ישירה בסביבה זו (אך תועדה תעבורת `chatgpt.com` חיה ב-GA4).

| Prompt ID | נושא / שאילתה | מנוע נבדק | ממצא תצפיתי (2026-12-21) | סיווג |
|---|---|---|---|---|
| **MP-31** | מי זו שירה סהרוני ומה הניסיון שלה? | Google / Gemini Grounding | זיהוי מדויק (`עורכת דין, מגשרת מוסמכת, יועצת זוגית ומנחת הורים`, קליניקת `"קשר"` באשדוד ואונליין, מחוננים וחרדות מבחנים), `0` הזיות תארים. מקורות: `biz100.co.il`, `zmantov.co.il`, `blogspot.com`, `youtube.com`, `ynrcollege.org`. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **MP-32 (שתי דגימות)** | דגימה 1: `"קליניקת קשר..."` (ללא שם שירה)<br/>דגימה 2: `"קשר" "שירה סהרוני" אשדוד...` | Google / Gemini Grounding | **דגימה 1:** חפיפה עם `"מכון קשרים"` (ד"ר רונית שרון) ו`"דרך הקשר"` — קשר לא זוהתה.<br/>**דגימה 2:** זיהוי מדויק של שירה סהרוני, כתובת `רבא 14, אשדוד`, טלפון `050-2763802`, אונליין ומחוננים (`biz100`, `zmantov`). | דגימה 1: **NO APPEARANCE**<br/>דגימה 2: **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **Branded (`site:kesher.saharoni.com`)** | `site:kesher.saharoni.com שירה סהרוני קשר` | Google / Gemini Grounding | תיאור מדויק של האתר ושל תחומי השירות, אך הציטוטים שהוצגו היו `biz100.co.il`, `blogspot.com`, `youtube.com`. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **MP-26** | יועצת זוגית מומלצת באשדוד - על מי כדאי לסמוך? | Google / Gemini Grounding | שולטים `doctorita`, `alhasapa`, `t.co.il`, `michaldiamant`. | **NO APPEARANCE** |
| **MP-08, MP-09, MP-11, MP-12, MP-41, MP-43, MP-46, MP-49** | שתיקה מענישה, גישור מול ייעוץ, 2E, התפרצות מחונן, כיתת מחוננים, רילוקיישן, חרדת פרידה, שיקום אמון מבגידה | Google / Gemini Grounding | שולטים `betipulnet`, `machon-biran`, `machon-noam`, `gifted.org.il`, `welocation`, `rega`, `tipulpsychology`, `ogenpsych`. קשר טרם נכנסה לציטוט בשאילתות גנריות. | **NO APPEARANCE** |
| **ChatGPT Search (GA4)** | מדידת הפניות בפועל ב-GA4 (`551923843`) | GA4 Attribution | **`chatgpt.com / ai-assistant` הוא ערוץ התנועה המוביל באתר (28 מתוך 69 סשנים ב-09-01..12-20, 49 צפיות, 15 מעורבים)**, כולל כניסות אחרונות ל-`/blog/ai-homework-independent-learning`, `/blog/guidance-75a5ccf5-188`, `/tools`. | **AI REFERRAL TRAFFIC CONFIRMED** (דגימה יזומה: `UNAVAILABLE`) |
| **Perplexity / Copilot** | כלל הפרומפטים | מנועים אחרים | לא זמינים לבדיקה יזומה מסביבה זו. | **UNAVAILABLE** |

---

## 5. CRO (GA4 Property `551923843` + בדיקת מובייל חיה)

- **מצטבר (`2026-09-01` עד `2026-12-20`):** `69` סשנים, `131` צפיות דף, `39` סשנים מעורבים:
  - `chatgpt.com / ai-assistant`: `28` סשנים (`15` מעורבים, `49` צפיות, `701` שניות) + `chatgpt.com / (none)`: `1` סשן.
  - `(direct) / (none)`: `22` סשנים (`10` מעורבים, `46` צפיות).
  - `google / organic`: `16` סשנים (`11` מעורבים, `30` צפיות).
  - `l.instagram.com` + `m.facebook.com`: `2` סשנים.
  - **Key Events מצטברים:** `booking_start`: `1`, `whatsapp_click`: `1`.
- **28 יום אחרונים (`2026-11-22` עד `2026-12-20`):** `9` סשנים מתועדים, `0` אירועי המרה מדווחים (`page_view`: `14`, `user_engagement`: `13`, `session_start`: `9`). תחת Consent Mode (`denied` כברירת מחדל עד אישור ב-`ConsentBanner`), ייתכן תת-דיווח.
- **UI/CRO חי במובייל (`390x844`):** `0` נסיגות ב-**30/30** עמודים; כל כפתורי WhatsApp וזימון הפגישה גלויים.

---

## 6. Learnings (לקחים מצטברים)

### What worked
1. **תנועת ChatGPT Search אמיתית (`28+1` סשנים ב-GA4):** גישה מותרת ל-`OAI-SearchBot` / `ChatGPT-User` + `directAnswer` ומבנה מאמרים ממוקד מביאים תנועה איכותית (53.6% מעורבות).
2. **התאמת כותרות/תיאורים לביקוש GSC מוכח (`Cohort 1` ו-`Cohort 7`):** `/services/parenting` עלה למיקום `8.5` (`14i`), `/services/couples` הכפיל חשיפות (`8i -> 15i`), ו-`/faq/couples-mediation-vs-couples-counseling` הניב `3` קליקים ושיפור מיקום (`65.6 -> 46.3`).
3. **ייצוב ישותית של `#shira` עם שם מלא ווידאו YouTube:** בשאילתות שם שירה + קשר, Google/Gemini מציג תיאור מקצועי מדויק לחלוטין עם `0` הזיות תארים קליניים.

### What did not work
1. **הדלפת `FAQPage` JSON-LD מחוץ ל-Cohorts 0–6:** בדפי `ParentingCoordinationPage` (`b2b786412`), `ParentingGuidanceAshdodPage`, `CouplesCrisisPage` ו-`CouplesBeforeSeparationPage` עדיין מופיעה סכמת `FAQPage` בניגוד לכלל הפרויקט.
2. **עמימות השם "קליניקת קשר" ללא שם שירה + היעדר אינדקסים מקומיים (`#610`):** Google/Gemini מצטט אינדקסים (`biz100`, `zmantov`, `doctorita`, `alhasapa`) ומתחרים (`מכון קשרים`) בשאילתות אשדוד ושאילתות גנריות. On-Page לבדו אינו שובר תקרה זו בלי Google Business Profile ופרופילים חיצוניים עם `"קשר – שירה סהרוני"`.
3. **בקרת ביצוע מדויקת מול מפרט Batch (`PR #1674`):** ב-`PR #1674` נשמט הקישור ההקשרי ל-`/services/parenting` מתוך `/blog/boundaries-without-punishments` אף שהמפרט ותיאור ה-PR כללו אותו. יש לאמת diff מול מפרט לפני מיזוג.

### What is still uncertain
1. **השפעת Cohort 3 (`11-29`, חלון 28d ב-`2026-12-27`) ושינויי `7c318b465` (`12-16`):** טרם הגיעו לסוף חלון המדידה.
2. **השפעת Cohorts 4–6 (`12-04`, `12-07`) ופיילוט הכותרות `#1564`:** חלונות 30 יום מסתיימים ב-`2027-01-03` ו-`2027-01-06`.
3. **ירידת החשיפות היומית ב-`12-15..12-18` (`5–45i/יום`) וה-CTR הנמוך (`0.80%`):** מצריכה מעקב בשבוע הבא כדי להבחין בין תנודתיות עונתית להתאמת אינדוקס.

---

## 7. Decisions

| Cohort / נושא | החלטה | נימוק |
|---|---|---|
| **Cohort 0 (שבוע 14)** | **KEEP (`STABLE`)** | >90 יום יציבים, `0` נסיגות. |
| **Cohort 1 (שבוע 13)** | **KEEP (`STABLE`)** | 89 ימים יציבים, עליית חשיפות ומיקום בשירותי הליבה. |
| **Cohort 2 (שבוע 9)** | **KEEP** (+ `ADJUST` נקודתי ב-`EXP-10`) | `+9.6%` חשיפות ב-28d; `EXP-10` עדיין על `0i`. |
| **Cohort 3 (שבוע 3)** | **INCONCLUSIVE** | יום 22; אבן דרך 28d ב-`2026-12-27`. |
| **Cohorts 4–6 (ימים 14–17)** | **INCONCLUSIVE** | תקינים טכנית ו-CRO; ממתינים לחלונות 30 יום (`2027-01-03` / `2027-01-06`). |
| **Cohort 7 (`EXP-39`–`EXP-44`)** | **ADJUST (טכני לא-חוסם)** + **INCONCLUSIVE** | להסיר `FAQPage` JSON-LD מ-`EXP-40/41` (ומדפי הנחיתה הישנים) ולהשלים JSON-LD ב-`/services`; השוואת 30d ב-`2027-01-13`. |
| **Batch 3 (`PR #1674`) / Batch 4** | **HOLD ON BATCH 4** | Batch 3 פתוח ב-PR `#1674` וטרם מוזג/נפרס (וגם דורש הוספת קישור `/services/parenting` ב-`boundaries-without-punishments`). אין לפתוח Batch 4 במקביל. |

---

## 8. Next Batch (סטטוס Batch 3 & תור Batch 4)

בהתאם לכלל **"Batch אחד בלבד בכל מחזור"**, **לא נפתח Batch 4** ולא נפתח Issue כפול:
- **Batch 3 הפעיל (Issue `#1668` / PR `#1674`, 5 URLs):**
  1. `/blog/healing-after-infidelity` (זינוק ל-`17i` במיקום `25.9` באשכול בגידה של 131+ חשיפות).
  2. `/blog/adhd-morning-routine` (`9i` במיקום `26.2`, תומך בשאילתות הדרכת הורים ADHD).
  3. `/blog/first-grade-preparation-morning-routine` (`3i` ב-28d, מחזק את אשכול כיתה א').
  4. `/blog/boundaries-without-punishments` (`7,700` תווים, מיקום `5.5` — **חסר כרגע ב-PR `#1674` הקישור ל-`/services/parenting`**).
  5. `/blog/invisible-mental-load-couples` (`#17` ב-`top-20-opportunities.md`, השלמה ל-`stop-keeping-score`).
- לאחר תיקון הקישור החסר ב-`PR #1674`, מעבר CI, מיזוג אדם ופריסה — Batch 3 ייכנס אוטומטית לניטור כ-**Cohort 8** (`EXP-45`–`EXP-49`) עם הפרומפטים `MP-49`–`MP-53` שכבר נוספו ל-`docs/aeo/monitoring-prompts.csv`.

---

## 9. Jules / Execution Status

- **Jules הושבת (`PR #1666`):** אין הפעלת Jules במישרין או בעקיפין.
- **Batch 3 (`Issue #1668`):** בוצע ב-**PR `#1674`** (`aeo/batch-3`, OPEN, CI ירוק) — הושארה הערת סקירה להוספת `/services/parenting` ב-`boundaries-without-punishments` לפני אישור ומיזוג ידני.
- **PR `#1670`:** דוח מ-`2026-12-20` שנשאר פתוח; דוח זה (`2026-12-21`) והענף הנלווה מעדכנים אותו על בסיס `main` העדכני (`3badcc21a`).

---

## 10. Next Week's Monitoring (`2026-12-28`)

בריצה השבועית הבאה יימדדו:
1. **Cohorts 0–7 (`EXP-01`–`EXP-44`, 44 URLs)** + השפעת קישורי הגוף ב-30 המאמרים (`7c318b465`).
2. **השלמת אבן דרך 28 יום של Cohort 3 (`2026-12-27`):** החלטת `KEEP`/`ADJUST` ראשונה ל-`articleSearchPresentation.json`.
3. **Batch 3 (`EXP-45`–`EXP-49`, `MP-49`–`MP-53`):** קליטה לניטור מיד לאחר ש-`PR #1674` יתוקן, ימוזג וייפרס לייצור.
4. **פריט תיקון מומלץ נפרד:** ניקיון `FAQPage` JSON-LD מ-4 הדפים שמחוץ ל-`/faq` והוספת JSON-LD `#business` ל-`/services`.
