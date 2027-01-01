import React from 'react';
import MetaTags from '../../components/SEO/MetaTags';
import styles from './LinksPage.module.css';
import { SITE_CONFIG } from '../../constants/siteConfig';


const resources = [
  {
    name: 'האגודה הישראלית לטיפול זוגי ומשפחתי',
    url: 'https://mishpaha.org.il/',
    note: 'מידע לציבור על טיפול זוגי ומשפחתי, בחירת מטפל ושירותים מקצועיים בתחום.',
  },
  {
    name: 'הרשות השופטת — יישוב סכסוך במשפחה',
    url: 'https://www.gov.il/he/service/asking_for_family_dispute_settlements',
    note: 'מידע ממשלתי רשמי על הליך יישוב סכסוך במשפחה ופגישות מהו״ת.',
  },
  {
    name: 'מכון אדלר',
    url: 'https://machon-adler.co.il/',
    note: 'מידע, הדרכות ותכנים בתחומי הורות, יחסים ומשפחה.',
  },
  {
    name: 'המועצה לשלום הילד',
    url: 'https://www.children.org.il/',
    note: 'מידע ופעילות בנושאי זכויות, רווחה והגנה על ילדים ובני נוער בישראל.',
  },
];

const LinksPage: React.FC = () => (
  <div className={styles.page}>
    <MetaTags
        canonical={`${SITE_CONFIG.url}/links`}
      title="קישורים ומקורות מקצועיים"
      description="קישורים לארגונים ולמקורות מידע שימושיים בתחומי זוגיות, משפחה, הורות, גישור וזכויות ילדים בישראל."
    />

    <header className={styles.header}>
      <div className="container">
        <span className={styles.eyebrow}>מקורות שימושיים</span>
        <h1>קישורים ומקורות מקצועיים</h1>
        <p>ריכזתי כאן מקורות חיצוניים שיכולים לעזור להעמיק, לבדוק מידע ולהכיר שירותים מקצועיים וציבוריים נוספים.</p>
      </div>
    </header>

    <main className={`container ${styles.content}`}>
      <section aria-labelledby="choose-resource-heading">
        <h2 id="choose-resource-heading">איזה מקור מתאים לשאלה שלכם?</h2>
        <div className={styles.grid}>
          <article className={styles.card}>
            <h3>גמילה, גבולות והתפתחות ילדים</h3>
            <p>למידע על סימני מוכנות לגמילה ומתי לפנות לבדיקה רפואית, קראו את <a href="https://me.health.gov.il/parenting/learn-more/growth-and-development/toilet-training/" target="_blank" rel="noopener noreferrer">הנחיות משרד הבריאות</a>. לשאלות על שגרה וגבולות בבית, אפשר להיעזר גם ב<a href="/parenting-guidance-early-childhood">עמוד הדרכת הורים לגיל הרך</a>.</p>
          </article>
          <article className={styles.card}>
            <h3>קשב וריכוז והדרכת הורים</h3>
            <p>ה-<a href="https://www.cdc.gov/adhd/treatment/behavior-therapy.html" target="_blank" rel="noopener noreferrer">CDC</a> מסביר על הדרכה התנהגותית כחלק מהטיפול ב-ADHD. מידע זה אינו מעיד על הסמכה קלינית של קשר. קראו גם על <a href="/parenting-adhd-ashdod">ליווי הורים לילדים עם קשיי קשב</a> ועל גבולות השירות.</p>
          </article>
          <article className={styles.card}>
            <h3>בחירת אשת מקצוע בתחום הזוגיות</h3>
            <p>בדקו הכשרה, סוג הליווי, התאמה למצב, מחיר ומשך מפגש. כשנדרש טיפול קליני, יש לברר הסמכה מתאימה. <a href="/services/couples">ייעוץ זוגי בקשר</a> הוא ליווי מעשי ולא טיפול קליני.</p>
          </article>
          <article className={styles.card}>
            <h3>מחלוקות בתוך המשפחה</h3>
            <p>לפני מפגש משותף חשוב לברר רצון חופשי, בטיחות והתאמה. קראו על <a href="/services/mediation">גישור משפחתי</a> ועל <a href="/blog/family-mediation-safety-screening-readiness">מצבים שבהם נדרש בירור בטיחות מוקדם</a>.</p>
          </article>
        </div>
        <p>מחפשים אתרים אישיים והשראה? אלה מופיעים בנפרד ב<a href="/friends">עמוד Friends</a>.</p>
      </section>
      <section aria-labelledby="resources-heading">
        <h2 id="resources-heading">ארגונים ומקורות מידע</h2>
        <div className={styles.grid}>
          {resources.map((resource) => (
            <article className={styles.card} key={resource.url}>
              <h3>
                <a href={resource.url} target="_blank" rel="noopener noreferrer">
                  {resource.name}
                </a>
              </h3>
              <p>{resource.note}</p>
            </article>
          ))}
        </div>
      </section>

      <aside className={styles.disclaimer}>
        <strong>הבהרה</strong>
        <p>
          הקישורים ניתנים כמשאבי מידע בלבד. הופעת גוף או אתר בעמוד אינה מעידה על שיתוף פעולה, חברות, הסמכה או המלצה אישית, והמידע באתרים החיצוניים הוא באחריות מפעיליהם.
        </p>
      </aside>

      <p className={styles.updated}>עודכן לאחרונה: 1 בינואר 2027</p>
    </main>
  </div>
);

export default LinksPage;
