# KESHER — ChatGPT Remote Publishing Runbook

מדריך להפעלת בקשות פרסום אוטונומיות של KESHER מתוך **ChatGPT (באמצעות GitHub Connector המובנה)**, בלי מחשב מקומי ובלי אישור אנושי באמצע.

**מסלול מחייב (19.12.2026): ChatGPT → GitHub Actions → NotebookLM → YouTube.**
- ChatGPT מבצע מחקר, כתיבה ותיקוני תוכן בעצמו. קלט יומי הוא TrendBrief מאומת; בקשה מותאמת מחייבת article_json מלא. אין מחולל טקסט חיצוני חלופי, ואין להפעיל מחולל ישן כאשר חסר קלט.
- GitHub Actions משתמש רק במנגנון הקנוני הקיים, תוך מניעת כפילות, אימות מקור ותמונה, CI על ה-head המדויק ושערי הרשאה קיימים. אין פרסום אוטומטי עוקף או הבטחת הצלחה לפני אימות.
- התמונה המועדפת היא צילום מקורי שנוצר במיוחד לנושא; בנק תמונות רק אם נחוץ ומתאים. נדרשת ראיית מקור, התאמה ויזואלית והרשאת פרסום.
- לאחר אימות מאמר ציבורי, NotebookLM מפיק Overview ו-Short מקוריים נפרדים, בעברית ובקריינות נשית שנבדקה בפועל. פרסום YouTube דרך GitHub Actions רק לאחר QA ורישוי.
- Jules הוצא משימוש לצמיתות: אין יצירת משימות, בדיקת או חידוש משימות ישנות, ביקורת, תיקוני קוד או טקסט, או הפעלה עקיפה. אין להעביר את מפתח הספק או להפעיל מחדש workflow מושבת. הפניות היסטוריות אינן הוראות ביצוע. מחולל המאמרים הישן הושבת ב-19.12.2026; תיקוני שאר התלויות חייבים לעבור CI וביקורת עצמאית לפני מיזוג. אין להסיק מהמסמך שתיקון הקוד כבר הוטמע בייצור.

---

## 1. נקודת הכניסה הקנונית (Canonical Entrypoint)

כל פעולות הפרסום, הבדיקה וההתאוששות מנוהלות באופן בלעדי דרך ממשק GitHub Actions:

- **Repository:** `yanivsa/kesher-website`
- **Workflow File:** `.github/workflows/kesher-publish-request.yml`
- **Workflow Name:** `Kesher Publish Request`
- **Workflow ID (Registration):** `426278061`
- **Target Branch:** `main`
- **Endpoint URL:** `https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches`

---

## 2. הרשאות וממשקי API

### הרשאות נדרשות
- **GitHub Personal Access Token (PAT) / Actions Token** עם הרשאות:
  - `actions: write` (להפעלת dispatches ומעקב אחרי ריצות)
  - `contents: write` (לעדכון קבצים ומצב המאגר)
  - `pull-requests: write`
- הריצות מתבצעות על גבי ענן GitHub Actions המחובר באופן מאובטח ל־Cloudflare Pages, YouTube API ו־NotebookLM באמצעות Secrets המוגדרים במאגר.
- **אין לחשוף סודות או מפתחות בשיחה או במסמכים.**

---

## 3. הפרמטרים המורשים (Workflow Inputs)

| שם פרמטר | סוג | חובה? | ערכי ברירת מחדל / אפשרויות | תיאור |
| :--- | :--- | :--- | :--- | :--- |
| `action` | Choice | **כן** | `daily`, `run_now`, `resume`, `audit`, `repair` | הפעולה המבוקשת לביצוע |
| `slot` | String | לא | ריק (ברירת מחדל: היום לפי שעון ישראל) | תאריך פרסום בפורמט `YYYY-MM-DD` |
| `topic_brief` | String | לא | ריק | הנחיה או נושא מותאם אישית למאמר (מוביל יצירה דינמית) |
| `idea_id` | String | לא | ריק | מזהה ייחודי למאמר (slug באנגלית, lowercase ומקפים) |
| `primary_keyword`| String | לא | ריק | ביטוי מפתח ראשי ייחודי בעברית (SEO) |
| `article_json` | String | לא | ריק | אופציונלי: מחרוזת JSON מלאה של מאמר מוכן לקליטה ישירה |
| `dry_run` | Boolean| לא | `false` | הרצת בדיקה ללא שינוי קבצים, ללא פריסה וללא יצירת וידאו |

---

## 4. דוגמאות קריאות API להפעלה (cURL / GitHub REST API)

### א. הכנת מועמד יומי מבוקר (`daily`)
בודק האם לשלישיית היום יש פרסום מאומת. אם חסר תוכן חדש, יוצר מועמד בענף וב־PR בלבד. אם קיים מאמר לא שלם, לא ייצור כפילות. אין כאן הרשאת פרסום אוטומטי:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{"ref":"main","inputs":{"action":"daily"}}'
```

### ב. יצירת מועמד תוכן חדש (`run_now`) עם בריף מותאם
מכין PR ואימות CI ראשוני. אינו מפרסם ישירות לאתר, אינו מפיק וידאו או שורט:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{
    "ref": "main",
    "inputs": {
      "action": "run_now",
      "topic_brief": "איך לעזור לילד שמתקשה להיפרד בבוקר בכניסה לגן בלי בכי ותסכול",
      "primary_keyword": "פרידה בבוקר בגן",
      "idea_id": "morning-separation-daycare-tears"
    }
  }'
```

### ג. הרצת בדיקה יבשה ללא השפעה (`dry_run: true`)
בודק את המאמר, הניקוד, כותרת, תמונת Hero ושלמות הנתונים בלי לבצע Push, בלי לפרוס ובלי ליצור סרטונים:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{
    "ref": "main",
    "inputs": {
      "action": "run_now",
      "topic_brief": "התמודדות עם שחיקה הורית וחלוקת עומס הוגנת בין בני הזוג",
      "dry_run": true
    }
  }'
```

### ד. בדיקת סטטוס ואימות חוזה ללא שינויים (`audit`)
מריץ את `kesher_cloud_supervisor.py` ומחזיר דוח מקיף על כל הנכסים של היום:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{"ref":"main","inputs":{"action":"audit"}}'
```

### ה. המשך מחזור שנעצר (`resume`)
מזהה נכסים חסרים (כגון שורט שלא הושלם או וידאו בהמתנה) ומפעיל את השלב המדויק להשלמת השלישייה:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{"ref":"main","inputs":{"action":"resume"}}'
```

### ו. תיקון ממוקד ומורשה (`repair`)
מפעיל את `scripts.kesher_controller_repair` לסנכרון מצב הבקר ושחרור חסימות:
```bash
curl -X POST \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/dispatches \
  -d '{"ref":"main","inputs":{"action":"repair"}}'
```

---

## 5. כיצד לזהות את מזהה הריצה (Run ID) ולעקוב אחרי ההתקדמות

מיד לאחר שליחת ה־POST, המתן 5-10 שניות וקרא את רשימת הריצות האחרונות (מפולטרות לפי `event=workflow_dispatch`):
```bash
curl -s \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/yanivsa/kesher-website/actions/workflows/kesher-publish-request.yml/runs?event=workflow_dispatch&per_page=1" \
  | jq '.workflow_runs[0] | {id: .id, status: .status, conclusion: .conclusion, html_url: .html_url, created_at: .created_at}'
```

מעקב אחרי מצב הריצה עד לסיום (`status: "completed"`):
```bash
curl -s \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/yanivsa/kesher-website/actions/runs/<RUN_ID>" \
  | jq '{status: .status, conclusion: .conclusion}'
```

---

## 6. תקני איכות מחייבים למאמר ולתמונה

1. **תמונת Hero צילומית בלבד (Editorial Photography Standard):**
   - יחס 16:9 מדויק (1200x675).
   - צילום מציאותי ועריכתי בלבד (ללא איורים, ללא ציורי Pillow גאומטריים, ללא טקסט על גבי התמונה).
   - גודל קובץ מעל 15KB.
   - גיבוב פיקסלים (SHA-256) ייחודי בכל מאמר למניעת התנגשות בבדיקת `validate-article-images.py`.
   - טקסט אלטרנטיבי (`imageAlt`) בעברית תיאורית מעל 20 תווים.

2. **איכות תוכן ופרסום:**
   - לפחות 500 מילים ו־5 פסקאות עם כותרות `<h3>`.
   - קולה החם, המקצועי והאמפתי של שירה סהרוני.
   - **0 אותיות לטיניות בתוכן הגלוי** (פרט לקישורים ומראי מקום אקדמיים).
   - ציטוטים מדעיים אמיתיים בלבד (PubMed) עם קישור תקין `https://pubmed.ncbi.nlm.nih.gov/...`.
   - קישורים פנימיים למאמרים קיימים בבלוג ולדפי השירותים (`/services/parenting` או `/services/couples`).
   - כותרת מושכת בפורמט שאלה / בעיית קורא (Search-First Clickable Title).

---

## 7. קריאת תוצאות האימות (QA Results & Links)

בסיום הריצה, הקובץ `kesher-publish-result.json` מועלה כ־Artifact בריצה. ניתן גם לקרוא את פלט הלוג ישירות.

מבנה התוצאה:
```json
{
  "action": "run_now",
  "slot": "2026-11-21",
  "slug": "morning-separation-daycare-tears",
  "title": "איך להתמודד עם פרידה בבוקר בגן? מדריך מעשי לחיזוק הקשר",
  "article_url": "https://kesher.saharoni.com/blog/morning-separation-daycare-tears",
  "source_sha256": "...",
  "contract_complete": true,
  "status": "success"
}
```

---

## 8. פעולות אסורות (Strict Safety Gates)

1. **איסור עקיפת בקר התוכן:** אין ליצור בקר מתחרה או לעקוף את מנגנון Schema 6.
2. **איסור כתיבה כפולה:** אין לפרסם מאמר עם slug או מזהה שכבר קיימים ב־`posts.json` או `postsRecent.json`.
3. **איסור דיווח הצלחה שווא:** `Contract Complete: YES` מוחזר אך ורק כאשר שלושת הנכסים אומתו במלואם ב־`kesher_cloud_supervisor.py`.
4. **איסור הפעלת Workflows שהושבתו במכוון:** אין להשתמש ב־`kesher-article-generation.yml` או במסלולי הספק החיצוני הישנים, גם לצורך תיקון, בדיקה או התאוששות. יש לחזור לקלט עריכתי מאומת ולמפרסם הקנוני בלבד.
5. **איסור אותיות לטיניות בתוכן הגלוי:** כל גוף המאמר חייב להיות בעברית שוטפת וטבעית.

### הפעלה יומית ב־01:00 שעון ישראל — דרך הבקר היחיד

ה־Workflow היחיד שמורשה לתזמן מחזורי פרסום של KESHER הוא `.github/workflows/kesher-content-controller.yml`, בהתאם לעקרון `Single Scheduler` ול־Schema-6. בלוח הזמנים שלו קיימת הפעלה יומית עם `cron: "0 1 * * *"` ו־`timezone: "Asia/Jerusalem"`. GitHub מחשב את התזמון המקומי גם בעת מעבר בין שעון קיץ לחורף; אין צורך ב־`0 22,23 * * *`, שהיה מפעיל את ה־Workflow פעמיים בכל יום.

בתחילת החלון היומי, הבקר הקיים משלים תחילה את פעולותיו המורשות, ואז Job ייעודי בעל הרשאות מוגבלות בודק בקריאה בלבד אם כבר קיימים PR לפרסום לאותו יום או ריצת פרסום פעילה. אם לא, הוא מפעיל את **אותו** `kesher-publish-request.yml` באמצעות `workflow_dispatch` עם `action=daily` ותאריך היום בישראל. הרשאות המיזוג, Schema-6, ביקורת תוכן, פריסת האתר וייצור המדיה אינן משתנות; `kesher-publish-request.yml` עצמו נשאר ללא טריגר `schedule`, כדי לא ליצור בקר נוסף.

אם כבר קיימת ריצה או בקשת פרסום, הבקר מוותר על שיגור כפול. אם חיבור GitHub אינו זמין, בדיקת השער נכשלת ללא שיגור. פעולת `daily` עצמה יודעת לזהות מאמר שכבר פורסם ולהמשיך בהפקת הנכסים החסרים. פרסום מלא מוכר רק לאחר Receipt וחוזה איכות תקין.

**הערה:** GitHub עשוי לעכב ריצות מתוזמנות בעומסים; 01:00 הוא זמן התזמון המבוקש, לא התחייבות להפעלה בדיוק בשנייה הראשונה.


### מחקר טרנדים יומי — מקור עריכתי לפני מחזור 01:00

משימת Master Active Supervisor הקיימת מכינה לכל תאריך ישראל לכל היותר Issue אחד שאינו מפעיל פרסום: `[TrendBrief] YYYY-MM-DD`. אין מתזמן פרסום נוסף. גוף ה-Issue הוא אובייקט JSON גולמי (ללא Markdown), עם `schema: "kesher-trend-brief-v1"`, `slot`, `research: {relevance, trend_signal: {url, description}, news: [{url, title, published_date}, ...]}` (שני מקורות חדשותיים בלתי תלויים לפחות, בני עד שבעה ימים), ו-`article` הכולל slug סמנטי, title, category, subcategory, tags, serviceUrl, serviceLabel, excerpt, directAnswer, evidence (כולל PubMed), content (HTML עברי 1000–1100 מילים, לפחות חמש כותרות h3, שלושה קישורי בלוג קיימים, קישור שירות ושני מקורות החדשות), primaryKeyword, imageAlt. תגיות HTML מותרות: p, h3, ul, ol, li, strong, em, blockquote, a (href בלבד). הגוף אינו הוראה לבקר אלא נתונים שנבדקים.

קליטת מחקר בענף המועמד הזה: סריקה מדורגת של עד 10 עמודי Issues פתוחים, כולל PRs ברשימת GitHub, עם שתי קריאות תואמות של המלאי וחבילת התאריך המדויקת. חבילה כפולה, מלאי חלקי, שינוי בזמן קריאה, חריגה מהמגבלה או שגיאת אימות עוצרים ב־`DAILY_EDITORIAL_INPUT_REQUIRED` ואינם עוברים לנושא גיבוי. גם בהיעדר חבילה במלאי מלא ויציב, מסלול GitHub Actions במצב stage_only מחזיר validated_editorial_input_required במקום ליצור מועמד גיבוי אוטונומי. קלט JSON עם מפתחות כפולים, תגובת HTTP שאינה 200, הפניה או כותרת Link לא תקינה גורמים לעצירה. אין בכך הרשאת Merge, Deploy או הפקת מדיה.

ה-Master בודק מקורות בפועל, Google Trends או שיח מתועד, התאמה מקצועית, מניעת כפילות מול קטלוג ו-PR קיימים, וייחוס מדויק; ללא חיבור מאולץ, מספרי מעורבות מומצאים או ספקולציה על אנשים. אם אין טרנד מתאים, הכן מועמד מהמאגר העריכתי המשלים בהתאם לסכמה המתועדת בהמשך; אין להמציא איתות טרנד. ה-publisher הקיים קורא רק מועמד יחיד של בעל המאגר בתאריך הנכון, מאמת את המבנה, ומכין PR ב-stage_only. ה-Master בודק את המועמד המדויק מול המקורות, תמונת שער ו-CI, וממשיך רק דרך שער הפרסום המורשה. לא נוצרת ריצת מדיה לפני אימות זה, ובפרט לא לפני תיקון שער הקריינות הנשית #1504. קלט פסול או מלאי חלקי אינם הוכחת היעדר מחקר ואינם מפעילים גיבוי. בהיעדר חבילה תקינה, ה-Master רשאי להכין את הקלט העריכתי החסר במסלול הקיים, ולא להפעיל מחולל אוטונומי במקום הקלט. אם המאגר אזל, יש לעצור עם DAILY_EDITORIAL_INPUT_REQUIRED ולא ליצור מאמר תבניתי ממוספר. דמיון גבוה בגוף הטקסט נחסם גם כאשר הכותרת וה-slug שונים; אין לטעון שהטרנד אומת או שהמאמר פורסם מכוח עצם קיום ה-Issue. יש לאמת E2E לפני דיווח שהשילוב פעיל בייצור.


### מאגר עריכתי משלים — 283 רעיונות

`docs/kesher-editorial-backlog.json` הוא מאגר גרסאות של 283 כותרות מועמדות (280 הקיימות ועוד שלושה זרעי גישור KB-281–283), לא 283 מאמרים מוכנים או 283 בקשות פרסום. לפני כל בחירה, מחקר הטרנדים היומי ב-Reddit (Top/week, Hot, Rising), Google Trends וחדשות נשאר ראשון. אם אין טרנד איכותי, בחר מזהה KB פנוי תוך גיוון תחומים ובדיקה מול הקטלוג, כוונת החיפוש, בקשות ו-PR פתוחים. ה-Master מכין מאמר מקורי מלא עם מחקרים אמיתיים, לא topic_brief תבניתי. במסלול הגיבוי משתמשים באותו Issue יחיד `[TrendBrief] YYYY-MM-DD` ובאותו schema; ב-research מוסיפים `selection_mode: "editorial_backlog"`, `backlog_id` קיים, `trend_check` עם `outcome: "no_relevant_verified_trend"` ו-`sources` (לפחות שני URL של בדיקות ממקורות שונים, כולל Reddit ו/או Google Trends), `news: []`, ללא `trend_signal` מדומה. קישור לשני מקורות אקדמיים שונים לפחות (אחד PubMed) בתוך המאמר. יתר שדות המאמר, כללי HTML, אורך, קישורים פנימיים, slug, stage_only ו-QA נשארים זהים. יש לבדוק גם מזהה `editorialBacklogId` שכבר פורסם; אין להציג גיבוי כטרנד. מזהה הוא עקיבות בלבד ולא אישור לפרסום. כותרות יכולות לעבור התאמת SEO בהתאם למחקר; שיתופי פעולה הם פוטנציאל בלבד. אין מתזמן נוסף, יצירה או העלאה ישירה, עקיפת CI או שינוי שערי הרשאה.


### התאמה מקצועית מחייבת — נושאים מסחריים הם הקשר בלבד

כל 240 הכותרות מסווגות לפי `core_category` (הדרכת הורים / ייעוץ זוגי) ולפי `core_focus` (כולל זווית כלכלת המשפחה או גישור משפחתי). לפני בחירה גם מטרנד חי וגם מהמאגר, יש להגדיר בעיה מקצועית שהאתר פותר, מנגנון מחקרי מתאים וכלים לקורא; לא די באזכור מקרי של בן זוג או ילדים. אין לפרסם סקירות גאדג׳טים, מסלולי השקעות, דיאטות, קוסמטיקה או יעדי טיול כשלעצמם. יש לתעד ב-`research.relevance` את החיבור המקצועי; בגיבוי גם `research.core_connection` (לפחות 25 תווים) וקטגוריית המאמר חייבת להיות זהה ל-`core_category` של מזהה הרעיון. השער המבני אינו תחליף לבדיקה עריכתית אנושית/מקצועית של גוף המאמר. תחום מסחרי הוא תג/זווית בלבד; יש לקשר לשירות קיים שמתאים לתוכן בפועל. אם אין חיבור אמיתי, דלג ובחר נושא אחר. שותפים פוטנציאליים אינם הסכמים. המחקר היומי נשאר ראשון.

### חוזה עריכה ו-SEO — 28.11.2026
לפני כל הכנת מאמר, גם daily וגם run_now, המפיק העריכתי קורא את [מדריך סגנון קשר](../.agents/skills/kesher-editorial/SKILL.md), [Hebrew Content Writer v1.3.0](../.agents/skills/hebrew-content-writer/SKILL.md) ו-[AEO-KESHER](../.agents/skills/aeo-kesher/SKILL.md). הסקיל המקומי נעול ל-commit ולגיבובים ב-UPSTREAM.json. אין לטעון שסקריפט Python קורא סקיל ומייצר טקסט בעזרת מודל; המפיק המחקרי הקיים כותב מאמר מלא, והשער הדטרמיניסטי בודק את המועמד לפני כל תופעת לוואי. בריף מותאם ללא article_json מלא נעצר; daily ללא מועמד איכותי נעצר (לא טקסט תבניתי ממוספר).
השער ב-scripts/kesher_editorial_quality.py בודק slug, זהות URL, H1/title, primaryKeyword, פסקת פתיחה ממש, directAnswer/excerpt וקרבה למאמרים קיימים. קטלוג הייחוס נטען באמצעות load-posts.cjs, כולל קטלוגים ייעודיים; אין להסתפק ב-posts.json. בדוק גם PR/requests פתוחים ו-similarity/intent בעריכה ידנית. אין שינוי slug קיים, אין שינוי source SHA היסטורי ללא תהליך מעבר מדיה מוסמך. דוח retrospective הוא רשימת חשדות לתיקון ולא הוראה למחיקה/הפניה.
המלצות Google אינן דורשות התאמה מילולית בכל רכיב; הכלל כאן הוא מדיניות עריכה מקומית לביטוי מפתח טבעי ולא הבטחת דירוג. שער השפה הקיים לגבי לועזית דורש תיקון נפרד ומאושר (#1517); אין לעקוף אותו.

**התאמת שערי אורך:** חבילות המחקר היומי מוגבלות ל-1,000–1,100 מילים כדי לעמוד גם בחוזה ה-PR המוגן הקיים (700–1,100). אין להרחיב או לעקוף את החוזה ללא שינוי מדיניות מאושר.


### תעדוף לפי נתוני Search Console של האתר — 28.11.2026
בצילום שהעביר הבעלים (28.10–24.11.2026, דפי המאמרים שהוחזרו בלבד) מופיעים 1,122 חשיפות ו-16 קליקים. חמישה דפי גמילה מחיתולים/ממוצץ יחד: 522 חשיפות; מוכנות לכיתה א׳: 88 חשיפות; חיבוק של 20 שניות: 48 חשיפות, 4 קליקים, מיקום 6.8. מדגם קטן; לא נתוני נפח חיפוש כללי ולא הוכחת ביקוש לכל רעיון. נוספו KB-241–KB-280: 15 גמילה, 10 מוכנות לכיתה א׳, 15 מחוות זוגיות ומחקרים. בעת בחירת מועמד מהמאגר לאחר חיפוש הטרנדים, יש לשקלל את האיתות הזה יחד עם נתוני GSC עדכניים ככל שזמינים, גיוון ויכולת לספק תוכן חדש. בדוק שאילתות ודפי נחיתה קיימים לפני כתיבה; כשהכוונה זהה, העדף הצעת שיפור למאמר הקיים במסגרת תהליך נפרד ומורשה, לא פרסום מאמר מתחרה. מחקרים על מחוות קצרות אינם הבטחת תוצאה או הוכחה למשך אופטימלי; אמת מקור והקפד על הסכמה במגע. בתוכן גמילה/הרטבה אין להחליף ייעוץ רפואי כשנדרש. אין שינוי תזמון, שערי QA או פרסומים קיימים.


### כותרות לפי כוונת חיפוש — 03.12.2026
לפני יצירת מועמד חדש (daily/run_now), השתמש בסעיף כותרות SEO במדריך [KESHER editorial](../.agents/skills/kesher-editorial/SKILL.md): שלוש חלופות (ביטוי + סקרנות מדויקת, תועלת, מספר אמיתי אם מתאים), בחירה לפי כוונת חיפוש והתוכן, לא תבנית כפויה. שמור את הבחירה ב-title הקנוני של המועמד לפני חישוב זהות המקור/המדיה. שערי איכות, כפילות ופרסום אינם משתנים. לעמודים קיימים: #396/#848/#1210, מדידה מאומתת, פיילוט קטן ומסלול source-aware; שש הכותרות שנדחו ב-#1521 מתועדות בדוח 28.11.2026. אין להחזיר meta-title override שנדחה או לעקוף publication manifest, לשנות URL, להחליף מדיה ללא אישור, או ליצור scheduler נוסף. בדוק HTML חי ונתונים סופיים לפני טענה על שיפור. מקור: https://developers.google.com/search/docs/appearance/title-link .


### תקן GEO/AEO לתיאורי YouTube (Overviews + Shorts) — 08.12.2026
לפי Issue #1597 ומדריך [AEO-KESHER](../.agents/skills/aeo-kesher/SKILL.md), כל סרטון יוטיוב חדש (Video Overview ב-16:9 ו-YouTube Short ב-9:16) וכל עדכון רטרואקטיבי מבוקר בערוץ `UCx5fEFvdVf28HLAR2dFW64Q` פועלים לפי תקן GEO/AEO מבוסס-תמליל בלבד:
- **מקור אמת קנוני:** `scripts/kesher_runtime/verification.py::publication_metadata()` תומך בשדות האופציונליים `videoGeoDescription` / `video_geo_description` (ל-`overview`) ו-`shortGeoDescription` / `short_geo_description` (ל-`short`) מתוך `article_json` / קטלוג המאמר, ומצמיד אוטומטית את בלוק הקישורים הקנוני (כולל שמירת CTA ייחודי ל-`תיאום הורי`: `/contact?service=parenting_coordination`). פריטים היסטוריים ללא שדות אלה נשמרים בתאימות מלאה לאחור.
- **מגבלת UTF-8 בייטים (YouTube Data API v3):** מגבלת יוטיוב הקשיחה היא **5,000 בייט ב-UTF-8** (בעברית ~1.75 בייט לתו). לכן גוף התיאור מוגבל הן ל-**3,500 תווים** והן ל-**3,800 בייט UTF-8**, כדי להשאיר ≥1,200 בייט לחותמות זמן, קישורים קנוניים וקרדיטים.
- **פרופיל `overview` (16:9):** גוף 1,000–3,500 תווים (יעד 1,200–2,400 תווים), פתיחה עניינית, לפחות 3 נקודות (`- `) על מושגים/דוגמאות/כלים מתוך התמליל, וחותמות זמן (`00:00 ...`) המופקות מתמליל `transcribe_hebrew` (`*-transcript-he-segments.json`).
- **פרופיל `short` (9:16):** גוף 300–2,500 תווים (יעד 500–1,400 תווים), פתיחה קצרה ו-3–5 נקודות תמציתיות מתוך תמליל ה-Short בלבד (ללא ניפוח מלאכותי וללא חובת חותמות זמן מתחת ל-60 שניות).
- **ולידציה חוסמת (`scripts/youtube_description_validator.py`) ופרומפטים (`scripts/youtube_geo_description.py`):** 0 אימוג'ים, 0 מקף ארוך (`—`), 0 סימני `<>`, ללא buzzwords שיווקיים, ללא המצאת מחקרים/תארים/סיפורים, וחובת קישור ל-`https://kesher.saharoni.com`.
- **עדכון רטרואקטיבי (Backfill) בטוח:** דרך `scripts/backfill_youtube_geo_descriptions.py` (`.github/workflows/kesher-youtube-geo-backfill.yml`) או `scripts/update_youtube_video.py` עם אימות `channelId == UCx5fEFvdVf28HLAR2dFW64Q`, גיבוי JSON לפני כתיבה, שימור `title`/`tags`/`categoryId` ושפה עברית (`iw`), ואימות GET Readback לאחר העדכון. הרחבה לכלל הערוץ רק לאחר מדידת 14–30 יום על פיילוט 5 הסרטונים (`scripts/data/youtube_geo_pilot_20261208.json`). אין בכך שינוי לשערי Schema-6, ל-`Single Scheduler` או להגנות המיזוג.


## פוקוס עריכתי מחייב — 15.12.2026
- אין לבחור נושאים חדשים (מחקר טרנדים, מאגר רעיונות, הצעה, מאמר, וידאו או שורט) שמרכזם גירושין, הורים גרושים/פרודים, תיאום הורי לאחר פרידה, משמורת, זמני שהות, הסדרי ראייה או ילדים בשני בתים. שני מזהי המאגר KB-281 ו-KB-282 הוצאו משימוש ואין למחזר אותם.
- העדף ייעוץ זוגי לזוגות, קרבה ותקשורת, הדרכת הורים, ילדים ומתבגרים, קשב וויסות, מחוננות וגישור משפחתי כללי שאינו ממוקד בגירושין. אין לפסול פרידה רגילה מהילד בגן או קשיי זוגיות כשלעצמם.
- אין למחוק או לשנות כתובות, מאמרים, סרטונים או דפי שירות קיימים בשל שינוי הפוקוס; אין ליזום הרחבה או נכסים חדשים על נושאים שהוצאו מהפוקוס ללא בקשת בעלים מפורשת. המשך השלמת נכסים קיימים תואמי פוקוס, ללא כפילות, מאמר לפני מדיה. אין שינוי בתזמון או בשערי הפרסום והאיכות.

## כלי בקרת מלאי עריכתי ו-IndexNow (#1756 — 01.01.2027)
- **דוח מוכנות 14 ימים והתרעת מלאי נמוך (קריאה בלבד, PR #1793):** הרצה מקומית ללא גישה לרשת וללא סמכות פרסום:
  `python3 scripts/kesher_rolling_inventory.py --editorial-readiness --inventory docs/kesher-editorial-review-inventory-2026-12-30.json`
  הפקודה מחשבת את חלון 14 הימים הקרובים לפי `Asia/Jerusalem`, מפרידה בין ימים מתוכננים (`consecutive_planned_days`) לבין ימים מאושרים קנונית (`consecutive_validated_days`), מחריגה רשומות `professional_review_hold`, מדווחת `reserve_candidates_pool` ו-`low_water_alert`, ושומרת `release_authorized: false` בכל שורה.
- **התאמת מלאי עריכתי לאחר פרסום מאומת (PR #1791):** עדכון רשומה ב-`docs/kesher-editorial-review-inventory-2026-12-30.json` ל-`published_verified_triad` מותר רק לאחר אימות 3 כתובות ציבוריות חיות ו-`contract_complete=true` (`kesher-publish-result.json`). רשומת טיוטה ב-`review_required` אינה אישור פרסום.
- **דיווח IndexNow בטוח לאחר פרסום מאמר (PR #1790):** `node scripts/submit-indexnow.cjs --recent-posts=3 --receipt-out=/tmp/indexnow-receipt.json` בוחר רק מאמרים שפורסמו (`date <= today` לפי `Asia/Jerusalem`), מחריג תאריכים עתידיים, ומפיק קבלת JSON מאומתת.
- **ממשל והצמדות סמכות:** קבצים מוצמדים ב-`scripts/kesher_runtime/authority_policy.json` (כגון `scripts/content-policy.cjs`, הממתין לסקירה עצמאית ב-Draft PR #1792) אינם מוסמכים מחדש אוטומטית; כל שינוי בהם מחייב סקירה עצמאית ועדכון הצמדות מורשה.
