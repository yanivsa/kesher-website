# Weekly AEO Report — 2026-12-20

**אתר:** [kesher.saharoni.com](https://kesher.saharoni.com/)  
**עסק:** קשר - מרכז לייעוץ זוגי והדרכת הורים | שירה סהרוני  
**מאגר קוד:** `yanivsa/kesher-website` (ענף `main`: `917ffa7ae`; פריסת ייצור מאומתת אחרונה: `3a0abb41f`, `2026-12-19`)  
**תאריך דוח שבועי:** 20 בדצמבר 2026  
**סטטוס כללי:** **42/42** כתובות שנבדקו בייצור מחזירות `HTTP 200`, `0` נסיגות אינדוקס/קנוניקל/RTL/מובייל, ו-**38/38** כתובות מנוטרות ב-Cohorts 0–6 נקיות מסכמת `FAQPage`. התגלתה חריגת מדיניות מקומית מחוץ ל-Cohorts 0–6: נוספה סכמת `FAQPage` ל-`/services/parenting-coordination` (`commit b2b786412`, `2026-12-14`) לצד 3 דפי הנחיתה הישנים (`CouplesCrisisPage`, `ParentingGuidanceAshdodPage`, `CouplesBeforeSeparationPage`).  
**סטטוס Batch 2 & Batch 3:** **Batch 2 (`#1589` / PR `#1596`) מוזג ונפרס בייצור (`2026-12-07`)** ונוסף למעקב השבועי כ-**Cohort 6 (`EXP-34`–`EXP-38`)**; יחד עם השדרוגים הרוחביים (`#1628` / `b2b786412`) נפתחו **`EXP-39`–`EXP-41`** (Cohort 7). הוכן מפרט מבוקר ל-**Batch 3** (5 כתובות URL חדשות). **הערת מדיניות (`PR #1666`, `2026-12-19`):** בהתאם להוראת הבעלים שלא להפעיל את Jules במישרין או בעקיפין, Batch 3 מנוסח כמפרט מכני סגור לענף `aeo/batch-3` ללא הפעלת אוטומציית Jules וללא auto-merge.

---

## 1. Cohorts Monitored (רשימה דינמית: 8 Cohorts / 41 URLs מנוטרים)

מאז הריצה הקודמת (`2026-12-07`), מוזג ונפרס **Batch 2** (`PR #1596`, `2026-12-07`, 5 URLs — שטרם נרשם ב-`experiments.csv` ונקלט כעת כ-`EXP-34`..`EXP-38`), וכן נפרסו שינויי **#1627/#1628** (`2026-12-14..16`, כולל `/services` ו-`/services/parenting-coordination` ושיפורי קישוריות פנים-גוף).

| Cohort | תאריך פריסה | ותק | URLs מנוטרים | שינויי AEO/SEO שבוצעו | החלטה שבועית |
|---|---|---|---|---|---|
| **Cohort 0 (Pilot / Batch 0)** | 2026-09-15/16 | שבוע 14 (95–96 ימים) | 1. `/services/gifted-parenting` (`EXP-01`)<br/>2. `/couples-counseling-ashdod` (`EXP-02`)<br/>3. `/blog/gifted-adhd-executive-functions-struggle` (`EXP-03`)<br/>4. `/blog/newlywed-first-year-conflicts` (`EXP-04`)<br/>5. `/blog/returning-to-israel-after-relocation-relationship` (`EXP-05`) | סכמת ישות (`#shira`, `#business`), BLUF/`directAnswer`, טבלה, Evidence, `updatedAt`, Hub & Spoke, הסרת `FAQPage`. | **KEEP -> STABLE** (יציב >90 יום; 0 נסיגות; ממשיך למעקב היסטורי). |
| **Cohort 1 (Core Services Alignment)** | 2026-09-23 | שבוע 13 (88 ימים) | 6. `/services/couples` (`EXP-06`)<br/>7. `/services/mediation` (`EXP-07`)<br/>8. `/services/parenting` (`EXP-08`)<br/>9. `/services/premarital-first-year` (`EXP-09`) | חידוד answer-first, הפרדת גישור, תיחום גבולות הדרכת הורים, הסרת `FAQPage` ותיקון מובייל (`#1547`), שיפורי ניווט ו-CTAs (`#1628`, `#1643`). | **KEEP -> STABLE** (`/services/parenting` עלה מ-`0i` ל-`14i` במיקום `8.5` ב-14d האחרונים; `/services/couples` עלה מ-`8i` ל-`15i`). |
| **Cohort 2 (Parenting P1 Cluster)** | 2026-10-18 | שבוע 9 (63 ימים) | 10. `/blog/prepare-for-first-grade` (`EXP-10`)<br/>11. `/blog/first-grade-readiness` (`EXP-11`)<br/>12. `/blog/potty-training-age-3-problems` (`EXP-12`)<br/>13. `/blog/nighttime-potty-training` (`EXP-13`)<br/>14. `/blog/potty-training-regression` (`EXP-14`) | `directAnswer` מסויג + 3 מקורות Evidence; קישורי אשכול ל-4 מהם (`#1521`); פיילוט כותרת ב-`EXP-13/14` (`#1564`, `12-04`). | **KEEP** (עבר אבן דרך 60 יום ב-`12-18`; חשיפות Cohort עלו `+9.6%` מ-`302i` ל-`331i`. הערת **ADJUST** נקודתית: `EXP-10` עדיין על `0i`). |
| **Cohort 3 (Search & Topic-Nav `#1521/#1522`)** | 2026-11-29 | שבוע 3 (21 ימים) | 15–25. 11 URLs חדשים (`EXP-15`..`EXP-25`) + 4 חופפים מ-Cohort 2 | 35 קישורי ניווט אשכוליים דו-כיווניים ב-`articleSearchPresentation.json` ותוויות מיקום CTA. | **INCONCLUSIVE** (יום 21; חלון השוואת 28 יום הוגן יושלם ב-`2026-12-27`). |
| **Cohort 4 (Batch 1 `#848` / PR `#1520`)** | 2026-12-04 | שבוע 2 (16 ימים) | 26. `/blog/breaking-silent-treatment-relationship` (`EXP-26`)<br/>27. `/blog/gifted-children-framework-preparation` (`EXP-27`)<br/>28. `/blog/smart-youth-focus-tasks-organization` (`EXP-28`)<br/>29. `/blog/defensiveness-in-relationships` (`EXP-29`)<br/>30. `/services/couples-aliyah-relocation` (`EXP-30`) | `directAnswer`, `updatedAt: 2026-11-28`, קישורי אשכול. פער סרגל WhatsApp מובייל ב-`EXP-30` תוקן ב-`#1643`. | **INCONCLUSIVE** (יום 16; חלון 30 יום ב-`2027-01-03`; `EXP-29` כבר הביא סשן `chatgpt.com / ai-assistant` ב-GA4). |
| **Cohort 5 (`#1150` Refresh / PR `#1549`)** | 2026-12-04 | שבוע 2 (16 ימים) | 31. `/blog/child-refuses-homework` (`EXP-31`)<br/>32. `/blog/child-meltdown-after-school` (`EXP-32`)<br/>33. `/blog/separation-anxiety-morning-dropoff` (`EXP-33`) | `directAnswer` + מקורות Evidence (`NHS`/`AAP`) ועדכון `updatedAt` ל-`2026-11-28`/`30`. | **INCONCLUSIVE** (יום 16; חלון 30 יום ב-`2027-01-03`; `EXP-32` עלה מ-`0i` ל-`6i` במיקום `13.5`). |
| **Cohort 6 (Batch 2 `#1589` / PR `#1596`)** | 2026-12-07 | שבוע 2 (13 ימים) | 34. `/blog/repairing-relationship-after-resentment` (`EXP-34`)<br/>35. `/blog/relocation-career-loss-and-dependence` (`EXP-35`)<br/>36. `/blog/gifted-children-perfectionism-tears` (`EXP-36`)<br/>37. `/blog/public-tantrums-emotional-regulation` (`EXP-37`)<br/>38. `/services/aliyah-families` (`EXP-38`) | `directAnswer` ממוקד ב-4 מאמרים + `updatedAt: 2026-12-07`, קישורי עוגן לשירותים ואשכולות, תיבת `מענה ישיר` + 3 קישורי עומק ב-`/services/aliyah-families`. | **INCONCLUSIVE** (יום 13; נקלט כעת ב-`experiments.csv`; חלון 30 יום יושלם ב-`2027-01-06`). |
| **Cohort 7 (Service Hub & Local `#1627/#1628`)** | 2026-12-14/15 | שבוע 0 (5–6 ימים) | 39. `/services` (`EXP-39`)<br/>40. `/services/parenting-coordination` (`EXP-40`)<br/>41. `/parenting-guidance-ashdod` (`EXP-41`) | הקמת רכזת `/services`, שאלות השוואתיות ב-`parenting-coordination`, הרחבת אזור שירות וקישורים. | **ADJUST (טכני בלבד)** ב-`EXP-40/41` להסרת סכמת `FAQPage` JSON-LD שנמצאת בדפים אלו (ולטווח מדידה: `INCONCLUSIVE`, יעד `2027-01-13`). |

---

## 2. Technical Health (בדיקת ייצור חיה ב-2026-12-20 + שערי מאגר)

### בדיקה חיה מול `https://kesher.saharoni.com` (42 כתובות):
- **HTTP Status:** `200 OK` ב-**42/42** הכתובות (כל 38 כתובות Cohorts 0–6 + `/services`, `/services/parenting-coordination`, `/parenting-guidance-ashdod`, `/about`).
- **Canonical & Indexability:** 100% קנוניקל עצמי מדויק, `0` תגיות `noindex`.
- **Robots & AI Endpoints:** `robots.txt` (`200 OK`, `890` bytes) מתיר `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-SearchBot`, `Claude-User`, `Googlebot`, `Bingbot`, וחוסם בוטי אימון (`GPTBot`, `ClaudeBot`, `Google-Extended`, `CCBot`). `/llms.txt` (`5,201` bytes) ו-`/llms-full.txt` (`1,296,901` bytes) תקינים (`200 OK`).
- **Sitemap (`GSC` + חי):** `https://kesher.saharoni.com/sitemap.xml` (`200 OK`, `317` כתובות) כולל את **כל 42/42** הכתובות. ב-Google Search Console נרשמה הורדה אחרונה תקינה ב-`2026-12-20T15:39:57Z` עם **`0` שגיאות ו-`0` אזהרות**.
- **Structured Data (`JSON-LD`):**
  - **Cohorts 0–6:** **`0/38`** כתובות פולטות `FAQPage` JSON-LD (100% עמידה במדיניות); `#shira` ו-`#business` תקינים בכל דפי הבלוג והשירותים הרלוונטיים.
  - **חריגת מדיניות מקומית (מחוץ ל-Cohorts 0–6):** הוספת `FAQPage` ב-`/services/parenting-coordination` (`commit b2b786412`, `2026-12-14`) וכן קיומה השיורי ב-`/parenting-guidance-ashdod`, `CouplesCrisisPage`, `CouplesBeforeSeparationPage`. יש להסירה ב-PR ניקיון נפרד (תוך שמירת התוכן הגלוי).
- **Playwright Mobile & RTL Live Check (`390x844` על 15 עמודי שירות, נחיתה ובלוג):**
  - `dir="rtl"` תקין, `<h1>` גלוי, ו-`0px` גלישה אופקית ב-**15/15** כתובות.
  - **שיפור CRO מאומת:** ב-`/services/couples-aliyah-relocation` כפתור WhatsApp זמין כעת מיידית (`wa=1`, `appt=5`, תוקן ב-`#1643`). בכל 15 העמודים כפתורי WhatsApp (`/wa.me`) וקביעת פגישה (`/appointment` / `/contact`) גלויים.
  - **Batch 2 Live Verification:** כל 5 כתובות Cohort 6 (`EXP-34`–`EXP-38`) מציגות ב-HTML החי את בלוק ה-`directAnswer` (`תקציר מעשי` במאמרים ו-`מענה ישיר` ב-`/services/aliyah-families`).

### שערי אימות במאגר המקומי (`main` `917ffa7ae` + עדכוני הדוח):
- `npm run generate`: **עבר** (`239` תקצירי מאמרים, `6` נתיבי תיאום הורי, `sitemap.xml`, `llms-full.txt`, `rss.xml`).
- `npm run lint`: **עבר** (`0` שגיאות, `27` אזהרות ignore מוכרות).
- `npm run test:content`: **עבר** (`239` מאמרים, `12` thin legacy לא מאונדקסים, בדיקות תוסף ChatGPT ושערי אוטומציה).
- `npm run typecheck`: **עבר** (`0` שגיאות TypeScript בלקוח ובפונקציות).
- `npm test` (Vitest): **עבר** (`42/42` קובצי בדיקה, `290/290` בדיקות עברו).
- `npm run build && npm run verify:dist`: **עבר** (בניית Vite + prerender ל-`325` נתיבים סטטיים ו-`404.html` עם קנוניקל עצמי מאומת).

---

## 3. Google / SEO (Search Console — מדידה חיה `sc-domain:saharoni.com`)

> [!NOTE]
> בוצעה מדידה חיה מול API של Google Search Console (נתונים סופיים עד `2026-12-18`, מסוננים ל-`https://kesher.saharoni.com/`). ההשוואות להלן מבוצעות על **חלונות שווי-אורך בלבד**: חלון 28 יום נוכחי (`2026-11-21..2026-12-18`) מול קודם (`2026-10-24..2026-11-20`), וחלון 14 יום נוכחי (`2026-12-05..2026-12-18`, לאחר Batch 1/Cohort 5/Batch 2) מול קודם (`2026-11-21..2026-12-04`).

### סיכום אתר (`https://kesher.saharoni.com/`):
- **28 יום (`11-21..12-18`) מול קודם (`10-24..11-20`):**
  - חשיפות: **`1,624` לעומת `1,538` (`+5.6%`)** | עמודים פעילים: `132` לעומת `135`
  - קליקים: `13` לעומת `20` | CTR מצרפי: `0.80%` לעומת `1.30%` | מיקום ממוצע משוקלל: `38.2` לעומת `37.5`
- **14 יום (`12-05..12-18`) מול קודם (`11-21..12-04`):**
  - חשיפות: `771` לעומת `853` (`-9.6%`, עם האטה מובהקת ב-`12-16..18`) | קליקים: `3` לעומת `10` | מיקום ממוצע: `40.5` לעומת `36.2`.

### ממצאים משמעותיים לפי Cohorts ומוקדי צמיחה:
- **Cohort 1 (Services):** `/services/parenting` פרץ ב-14d האחרונים מ-`0i` ל-**`14i` במיקום ממוצע `8.5`**; `/services/couples` הכפיל חשיפות ב-28d (`8i -> 15i`, מיקום `24.5 -> 18.8`).
- **Cohort 2 (Parenting P1 — אבן דרך 60 יום):** צמח ב-28d מ-`302i` ל-**`331i` (`+9.6%`)**: `nighttime-potty-training` (`119i -> 127i`, pos `34.6`), `first-grade-readiness` (`66i -> 84i`, שיפור מיקום `61.5 -> 43.2`), `potty-training-age-3-problems` (`51i -> 65i`), `potty-training-regression` (`66i -> 55i`, שיפור מיקום `31.6 -> 22.5`).
  - *פיילוט כותרת `#1564` (`EXP-13/14`, `12-04`):* ב-14d פוסט-פריסה המיקום השתפר (`35.8 -> 31.9` ו-`24.8 -> 19.2`), אך החשיפות ירדו עונתית ועדיין `0` קליקים — `INCONCLUSIVE` עד `2027-01-03`.
- **Cohort 3 (יום 21):** `stop-keeping-score-relationship` עלה `20i/0c -> 32i/1c`; `pacifier-weaning` עלה `83i -> 111i` (pos `53.9 -> 46.9`); `first-grade-maturity` עלה `5i -> 19i`.
- **Cohorts 4–6 (ימים 13–16):** `child-meltdown-after-school` (`EXP-32`) עלה מ-`0i` ל-`6i` (pos `13.5`); `gifted-children-perfectionism-tears` (`EXP-36`) שיפר מיקום ב-14d מ-`53.9` ל-`26.0`.
- **אשכולות גבוהי-פוטנציאל שטרם עברו AEO:**
  - **שאילתות בגידה ושיקום אמון (131+ חשיפות ב-28d):** `הפרת אמון בגידה` (`37i`), `איך בונים אמון אחרי בגידה` (`35i`), `ייעוץ זוגי לאחר בגידה` (`22i`), `איך להחזיר אמון אחרי בגידה` (`19i`), `איך לשקם זוגיות אחרי בגידה` (`18i`). המאמר `/blog/healing-after-infidelity` עלה פי 6 (`2i -> 12i`, pos `34.4`).
  - **הדרכת הורים ADHD (34+ חשיפות ב-28d):** `הדרכת הורים adhd` (`17i`), `הדרכת הורים קשב וריכוז` (`17i`); `/blog/adhd-morning-routine` עם `10i` (pos `26.4`).

---

## 4. AI Visibility (`docs/aeo/monitoring-prompts.csv`)

בוצעו **13 דגימות חיות** ב-`Google Search / Gemini Grounding` מתוך `monitoring-prompts.csv` (כולל דגימות חוזרות לפרומפטים ישותיים ודגימות ראשונות ל-Batch 2 ו-Batch 3). מנועי **ChatGPT Search, Perplexity ו-Copilot** מסומנים `UNAVAILABLE` לבדיקה ישירה בסביבה זו (אך נמדדה תעבורת הפניה חיה מ-ChatGPT ב-GA4!).

| Prompt ID | נושא / שאילתה | מנוע נבדק | ממצא תצפיתי (2026-12-20) | סיווג |
|---|---|---|---|---|
| **MP-31** | מי זו שירה סהרוני ומה הניסיון שלה? | Google / Gemini Grounding | זיהוי מדויק (`יועצת זוגית, מנחת הורים, עורכת דין ומגשרת`, אשדוד ואונליין, מחוננים/מעברים/חרדת מבחנים), `0` הזיות קליניות. צוטטו `zmantov.co.il`, `ynrcollege.org.il`, `biz100.co.il`, ו-**2 סרטוני `youtube.com`** של הערוץ. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **MP-32 (ללא שם שירה)** | קליניקת קשר ייעוץ זוגי והדרכת הורים - איפה נמצאת ואיך קובעים תור? | Google / Gemini Grounding | התנגשות חוזרת עם `"מכון קשרים"` ו`"מרפאת קשר"` — ללא זיהוי העסק של שירה. | **NO APPEARANCE** |
| **MP-32 (עם שם מותג מלא)** | קשר ייעוץ זוגי והדרכת הורים שירה סהרוני אשדוד איפה נמצאת ואיך קובעים תור | Google / Gemini Grounding | זיהוי מדויק (`רבא 14, אשדוד`, `050-2763802`, אונליין) דרך `biz100.co.il` ו-`zmantov.co.il`. | **ENTITY / BRAND MENTION** + **ORGANIC MENTION WITHOUT CITATION** |
| **Branded (`site:kesher.saharoni.com`)** | נוכחות מותגית וישותית | Google / Gemini Grounding | סיכום מדויק של האתר, טיפול בקונפליקטים, ADHD/הימנעות מדרישות וכיתה א', תוך ציטוט `nownownow.com` ו-**6 סרטוני `youtube.com`** מהערוץ. | **ENTITY / BRAND MENTION** |
| **MP-26** | יועצת זוגית מומלצת באשדוד - על מי כדאי לסמוך? | Google / Gemini Grounding | שולטים `doctorita`, `alhasapa`, `betipulnet`, `midrag`, `t.co.il`, `easy`, `ashdod.muni.il`. | **NO APPEARANCE** |
| **MP-01, MP-06, MP-08, MP-10** | משבר זוגי, שנה ראשונה, שתיקה מענישה, שיקום אמון | Google / Gemini Grounding | שולטים פורטלים ואתרי טיפול (`betipulnet`, `yaelkoren`, `izoonim`, `irit-gorno`, `naama.biz`, `tipulpsychology`). | **NO APPEARANCE** |
| **MP-11, MP-22** | מחוננים + ADHD (2E), חזרה מרילוקיישן | Google / Gemini Grounding | שולטים `gifted.org.il`, `education.gov.il`, `ynet`, `tipulonline`, `tipulpsychology`. | **NO APPEARANCE** |
| **MP-38, MP-43, MP-45, MP-46, MP-47, MP-48** | גמילה בגיל 3, עלייה/רילוקיישן, התפרצות אחרי גן, חרדת פרידה, פרפקציוניזם מחוננים, טנטרום בסופר | Google / Gemini Grounding | שולטים `health.gov.il`, `sheba`, `meuhedet`, `maccabi4u`, `welocation`, `betipulnet`, `13tv`. | **NO APPEARANCE** |
| **ChatGPT Search (GA4 Referral Evidence)** | מדידת הפניות בפועל ב-GA4 (`551923843`) | GA4 Traffic Attribution | **`chatgpt.com / ai-assistant` הוא ערוץ התנועה הגדול ביותר ב-GA4 (28 מתוך 68 סשנים מתחילת ספטמבר, ~41%)**, כולל כניסות ל-`/blog/defensiveness-in-relationships` (Cohort 4), `/blog/ai-homework-independent-learning`, `/tools`. | **AI REFERRAL TRAFFIC CONFIRMED** (אך בדיקה יזומה של פרומפט בודד: `UNAVAILABLE`) |
| **Perplexity / Copilot** | כלל הפרומפטים | מנועים אחרים | לא זמינים בסביבה זו. | **UNAVAILABLE** |

---

## 5. CRO (GA4 Property `551923843` + בדיקה חיה)

- **נתוני GA4 מדודים (`2026-09-01` עד `2026-12-20`, כפוף להסכמת Cookies ב-`ConsentBanner`):**
  - סך מצטבר: **68 סשנים**, 17 משתמשים פעילים, 131 צפיות דף, 38 סשנים מעורבים (`55.9%` engagement rate), 1,934 שניות מעורבות.
  - פילוח ערוצים: **`AI Assistant (chatgpt.com)` — 28 סשנים (15 מעורבים, 49 צפיות)** + `chatgpt.com / (none)` 1 סשן; **`Direct` — 22 סשנים**; **`Organic Search (google)` — 16 סשנים (11 מעורבים, 30 צפיות)**; **`Organic Social` — 2 סשנים**.
  - **28 יום אחרונים (`2026-11-21` עד `2026-12-20`):** 11 סשנים (6 מעורבים, 16 צפיות), מתוכם 5 מ-`AI Assistant` (כולל `/blog/defensiveness-in-relationships` מ-Cohort 4 ו-`/tools`), 5 מ-`Organic Search` (כולל `/blog/20-second-hug-relationship-stress` מ-Cohort 3), ו-1 מ-`Organic Social`.
  - **אירועי המרה (`Key Events`):** מתחילת ספטמבר נמדדו `booking_start` (`1`) ו-`whatsapp_click` (`1`), אך בחלון `11-21..12-20` נרשמו **`0` אירועי המרה** (הערה מתודולוגית: תחת Consent Mode ברירת המחדל `denied`, סשנים ללא אישור Cookies אינם נרשמים בפירוט; עדיין מומלץ אימות GTM סינתטי).
- **בדיקת UI/CRO חיה (`2026-12-20`):** `0` נסיגות CRO בעמודי Cohorts 0–6; תיקון סרגל WhatsApp ב-`/services/couples-aliyah-relocation` אומת בייצור.

---

## 6. Learnings (לקחים לשלב הבא)

### מה עבד (What Worked)
1. **תנועת ChatGPT Search אמתית ומדודה (`28` סשנים ב-GA4, ערוץ #1 באתר):** הפתיחה ב-`robots.txt` ל-`OAI-SearchBot` / `ChatGPT-User` בשילוב `directAnswer` ומבנה מאמרים ממוקד מביאה הפניות ממשיות (כולל לעמוד מ-Cohort 4 בתוך שבועיים מפריסתו).
2. **עליית חשיפות בעמודי שירות מיושרים (`Cohort 1`) ובאשכולות עומק (`Cohort 2`):** `/services/parenting` פרץ למיקום `8.5` (14i ב-14d) ו-Cohort 2 צמח ב-`+9.6%` (`302i -> 331i`) עם שיפורי מיקום עקביים (`first-grade-readiness` 61.5 -> 43.2, `potty-training-regression` 31.6 -> 22.5).
3. **תוכן YouTube GEO תומך ישותית:** ב-`MP-31` ובשאילתת המותג, Google/Gemini Grounding כבר שולף 2–6 סרטונים מהערוץ של שירה ומייצר תיאור ישות נקי לחלוטין מהזיות קליניות.
4. **תיקון מובייל (`#1643`):** סרגל ה-WhatsApp ב-`/services/couples-aliyah-relocation` זמין כעת מיידית במובייל.

### מה לא עבד או דורש תיקון (What Did Not Work)
1. **זליגת מדיניות `FAQPage` בעמודים שמחוץ ל-Cohorts 0–6:** בעדכון `b2b786412` (`2026-12-14`) נוספה שוב סכמת `FAQPage` ל-`/services/parenting-coordination`, לצד 3 דפי הנחיתה הישנים. יש לאכוף איסור `FAQPage` JSON-LD גם על דפי שירות ונחיתה קיימים.
2. **פער אינדקסים מקומיים ב-Google/Gemini (`MP-26`, `MP-32`):** בשאילתות מקומיות באשדוד ובשם "קליניקת קשר" לבדו, Google/Gemini מצטט רק אינדקסים (`easy`, `midrag`, `alhasapa`, `biz100`, `zmantov`) ומכונים מתחרים (`מכון קשרים`, `מרפאת קשר`). ללא פרופילים מאושרים ב-`Google Business Profile`, `easy.co.il` ו-`midrag` (מעקב חיצוני של הבעלים לפי `docs/seo/offsite-directory-profiles.md`), On-Page לבדו אינו שובר את תקרת הציטוט בגוגל.
3. **התלות ב-Jules הוסרה (`PR #1666`, `2026-12-19`):** יש לעדכן את תבנית הרצת הבצ'ים כך שהמפרט המכאני יבוצע ישירות בענף מבודד ללא שימוש ב-Jules.

### מה עדיין לא ודאי (What is Still Uncertain)
1. **אפקט Cohort 3 (`11-29`) וקישורי 30 המאמרים (`12-16`):** חלון 28 יום של Cohort 3 מסתיים ב-`2026-12-27`.
2. **אפקט Cohorts 4–6 (`12-04`, `12-07`) ופיילוט הכותרות `#1564`:** חלונות 30 יום מסתיימים ב-`2027-01-03` וב-`2027-01-06`.
3. **קצב הקלקות נמוך ב-GSC (`CTR 0.80%`, `13` קליקים ב-28d):** רוב החשיפות הן במיקום `20–50`; נדרש מעקב האם שיפור המיקום במאמרים עם `directAnswer` מתרגם לקליקים.
4. **תת-דיווח ב-GA4 תחת Consent Mode (`denied` כברירת מחדל):** ייתכן ש-`0` אירועי המרה ב-28d האחרונים משקפים גם דחיית עוגיות ולא רק היעדר פניות בפועל.

---

## 7. Decisions (החלטות לשבוע זה)

| Cohort / נושא | החלטה | נימוק |
|---|---|---|
| **Cohort 0 (שבוע 14)** | **KEEP (`STABLE`)** | >90 יום יציבים, 0 נסיגות טכניות או CRO; עובר למעקב `STABLE` תוך שמירת היסטוריה. |
| **Cohort 1 (שבוע 13)** | **KEEP (`STABLE`)** | 88 יום יציבים, 0 נסיגות; `/services/parenting` ו-`/services/couples` מציגים עליית חשיפות ומיקום. |
| **Cohort 2 (שבוע 9)** | **KEEP** (+ הערת **ADJUST** ל-`EXP-10`) | צמיחה של `+9.6%` בחשיפות ב-60 יום; `EXP-10` (`prepare-for-first-grade`) נותר על `0i` וייבדק סביב קישוריות מול `first-grade-readiness`. |
| **Cohort 3 (שבוע 3)** | **INCONCLUSIVE** | יום 21; ממתין להשלמת חלון 28 יום ב-`2026-12-27`. |
| **Cohort 4 & Cohort 5 (שבוע 2)** | **INCONCLUSIVE** | יום 16; תקינים טכנית + אות ראשוני ב-GA4 (`AI Assistant`) וב-GSC (`child-meltdown`); ממתינים ל-`2027-01-03`. |
| **Cohort 6 — Batch 2 (שבוע 2)** | **INCONCLUSIVE** | יום 13; נקלט כעת במדידה (`EXP-34`..`EXP-38`); אומת מלא בייצור; ממתין ל-`2027-01-06`. |
| **`FAQPage` JSON-LD ב-Cohort 7 / דפי נחיתה** | **ADJUST (ניקיון לא-חוסם)** | להסיר `FAQPage` JSON-LD מ-`/services/parenting-coordination` ומ-3 דפי הנחיתה הישנים ב-PR ייעודי, תוך שמירת ה-FAQ הגלוי. |
| **התקדמות ל-Batch 3** | **GO (5 URLs חדשים)** | 0 נסיגות ב-Cohorts 0–6; נבחרו 5 כתובות בלתי-מנוהלות-בקר עם ביקוש GSC מוכח וכוונת שירות ישירה. |

---

## 8. Next Batch — בחירת 5 ה-URLs ל-Batch 3 (`docs/aeo/jules-batch-3-spec.md`)

כל 5 הכתובות נבדקו מול `src/data/posts.json` (כולן ללא `directAnswer`, ללא `controllerManaged`, אינן חופפות ל-Cohorts 0–6 ואינן חסומות בקלט מומחה `#845`):

1. **`/blog/healing-after-infidelity`** — כוונת שירות ומשבר מהגבוהות באתר: אשכול שאילתות הבגידה צבר **131+ חשיפות ב-28 יום** (`הפרת אמון בגידה`, `איך בונים אמון אחרי בגידה`, `ייעוץ זוגי לאחר בגידה` ועוד), והמאמר זינק פי 6 (`2i -> 12i`, מיקום `34.4`). חסר `directAnswer` וקישור ל-`/couples-counseling-after-infidelity` ו-`/services/couples`.
2. **`/blog/adhd-morning-routine`** — דרישת שירות מוכחת בהדרכת הורים ל-ADHD (`34+` חשיפות חודשיות לביטויי הדרכת הורים ADHD, ולמאמר עצמו `10i` במיקום `26.4`). חסר `directAnswer` וקישורים ל-`/parenting-adhd-ashdod` ו-`/services/parenting`.
3. **`/blog/first-grade-preparation-morning-routine`** — מחזק את מבצר הכניסה לכיתה א' המוביל של Cohort 2 (`first-grade-readiness` ב-`84i`), עם חשיפות וקליק היסטורי ב-GSC (`3i` נוכחי, `1i/1c` קודם). חסר `directAnswer` וקישור ל-`/services/parenting` ול-`/blog/first-grade-readiness`.
4. **`/blog/boundaries-without-punishments`** — מדריך העומק הארוך ביותר להצבת גבולות (`7,700` תווים), מדורג כבר ב**מיקום ממוצע `5.5`** (`2i`), ותואם ישירות את `MP-17`/`MP-52`. חסר `directAnswer` וקישור ל-`/services/parenting`.
5. **`/blog/invisible-mental-load-couples`** — מופיע במקום #17 ב-`top-20-opportunities.md` (`4,626` תווים) בנושא בעל כוונה זוגית גבוהה (`עומס מנטלי בזוגיות`), משלים את `stop-keeping-score-relationship` (שכבר השיג `32i/1c`) בלי לשבש את חלון המדידה של Cohort 3.

---

## 9. Execution / Jules Status (בהתאם למדיניות `PR #1666`)

- **Batch 2 (`#1589`):** **הושלם ונסגר** (`PR #1596` מוזג ופורס ב-`2026-12-07`), ונוסף כעת רשמית למעקב המדידה (`EXP-34`–`EXP-38`).
- **Batch 3:** בהתאם להוראת הבעלים מ-`2026-12-19` (`PR #1666`: איסור שימוש ב-Jules במישרין או בעקיפין), המפרט המלא נשמר ב-`docs/aeo/jules-batch-3-spec.md` ונפתח GitHub Issue ייעודי לביצוע מבוקר בענף `aeo/batch-3` (ביצוע ידני/מאושר ללא אוטומציית Jules וללא auto-merge).

---

## 10. Next Week's Monitoring (2026-12-27)

בריצה השבועית הבאה יימדדו **כל 8 ה-Cohorts (41 כתובות מנוטרות)**:
- **Cohort 0 (5 URLs) & Cohort 1 (4 URLs):** מעקב יציבות במעמד `STABLE` (ללא ירידות דירוג/אינדוקס).
- **Cohort 2 (5 URLs):** מעקב פוסט-60 יום, בדיקת `EXP-10`, והתקדמות לחלון 30 יום של פיילוט הכותרות `EXP-13/14` (`2027-01-03`).
- **Cohort 3 (11 URLs + 4 חופפים):** **אבן דרך 28 יום מלאה ב-`2026-12-27`** — הערכת החלטת `KEEP`/`ADJUST` ראשונה לארכיטקטורת `articleSearchPresentation.json`.
- **Cohort 4 (5 URLs) & Cohort 5 (3 URLs):** שבוע 3 (לקראת חלון 30 יום ב-`2027-01-03`), כולל מעקב הפניות `AI Assistant`.
- **Cohort 6 — Batch 2 (5 URLs):** שבוע 3 (לקראת חלון 30 יום ב-`2027-01-06`).
- **Cohort 7 (`EXP-39`–`EXP-41`):** מעקב אינדוקס ראשוני ל-`/services` ואימות הסרת `FAQPage` JSON-LD מ-`/services/parenting-coordination` ומדפי הנחיתה.
- **Batch 3 (5 URLs חדשים):** קליטה למדידה מיד לאחר מיזוג ופריסת `aeo/batch-3` (והוספת `MP-49`–`MP-53`).
