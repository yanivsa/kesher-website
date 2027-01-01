import React from 'react';
import { Link } from 'react-router-dom';
import { FiBriefcase, FiHome, FiMessageCircle, FiUsers } from 'react-icons/fi';
import MetaTags from '../../../components/SEO/MetaTags';
import SchemaOrg from '../../../components/SEO/SchemaOrg';
import TherapistBio from '../../../components/TherapistBio/TherapistBio';
import { SITE_CONFIG } from '../../../constants/siteConfig';
import { SERVICE_FACTS } from '../../../data/serviceFacts';
import styles from '../shared/SpecialtyServicePage.module.css';

const schemaData = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Service',
      '@id': `${SITE_CONFIG.url}/services/mediation#service`,
      name: 'גישור',
      alternateName: 'גישור תוך-משפחתי וגישור בין-דורי',
      serviceType: 'גישור משפחתי וזוגי',
      url: `${SITE_CONFIG.url}/services/mediation`,
      provider: {
        '@type': 'LocalBusiness',
        '@id': `${SITE_CONFIG.url}/#business`,
      },
      description: 'גישור משפחתי באשדוד, בשפלה ובאונליין לבני זוג, להורים ולילדיהם הבוגרים ולבני משפחה אחרים. שיחה מונחית סביב גבולות, אחריות והסכמות. פגישה בת 50 דקות, 500 ₪ כולל מע״מ.',
      image: `${SITE_CONFIG.url}/images/shira-saharoni-about.webp`,
      offers: {
        '@type': 'Offer',
        price: String(SERVICE_FACTS.standardPriceAmount),
        priceCurrency: SERVICE_FACTS.standardCurrency,
        url: `${SITE_CONFIG.url}/services/mediation`,
      },
      areaServed: [
        { '@type': 'City', name: 'אשדוד' },
        { '@type': 'City', name: 'גן יבנה' },
        { '@type': 'AdministrativeArea', name: 'אזור השפלה והדרום' },
        { '@type': 'Country', name: 'ישראל' },
      ],
    },
    {
      '@type': 'BreadcrumbList',
      '@id': `${SITE_CONFIG.url}/services/mediation#breadcrumb`,
      itemListElement: [
        {
          '@type': 'ListItem',
          position: 1,
          name: 'עמוד הבית',
          item: SITE_CONFIG.url,
        },
        {
          '@type': 'ListItem',
          position: 2,
          name: 'גישור',
          item: `${SITE_CONFIG.url}/services/mediation`,
        },
      ],
    },
  ],
};

const MediationPage: React.FC = () => {
  return (
    <div className={styles.page}>
      <MetaTags
        canonical={`${SITE_CONFIG.url}/services/mediation`}
        title="גישור משפחתי ובין-דורי באשדוד | שירה סהרוני"
        description="גישור בתוך המשפחה ובין הורים לילדים בוגרים באשדוד ובזום. שירה סהרוני, מגשרת מוסמכת. פגישה של 50 דקות, 500 ₪ כולל מע״מ. ללא ייעוץ משפטי."
        image="/images/shira-saharoni-about.webp"
      />
      <SchemaOrg data={schemaData} />

      <header className={styles.hero}>
        <div className={`container ${styles.heroGrid}`}>
          <div>
            <span className={styles.eyebrow}><FiMessageCircle aria-hidden="true" /> גישור בגובה העיניים</span>
            <h1>גישור משפחתי ובין-דורי באשדוד ובאונליין</h1>
            <p className={styles.lead}>
              גישור תוך-משפחתי מתאים לבני משפחה שרוצים לשמור על הקשר אך מתקשים להגיע להבנות, למשל הורים וילדים בוגרים, אחים או בני זוג. בשיחה מסודרת עם שירה סהרוני, מגשרת מוסמכת, אפשר לברר את הצרכים ולבחון הסכמות מרצון. המגשרת מסייעת למפות את הנושאים, לשמוע את הצרכים של כל צד ולבנות הסכמות מעשיות — בלי להכריע במקומם. אם אתם מתלבטים בין מסגרות, קראו גם <Link to="/faq/couples-mediation-vs-couples-counseling">מה ההבדל בין גישור זוגי לייעוץ זוגי?</Link>
            </p>
            <div className={styles.heroActions}>
              <Link to={SITE_CONFIG.links.appointment} className={styles.primaryButton}>קביעת פגישת ייעוץ</Link>
              <Link to="/about" className={styles.secondaryButton}>אודות שירה</Link>
            </div>
            <p style={{ marginTop: '0.75rem', fontSize: '0.92rem', opacity: 0.92 }}>
              {SERVICE_FACTS.standardSummaryLine} · מגשרת מוסמכת ועורכת דין בהכשרתה (ללא ייעוץ משפטי או ניסוח הסכמים).
            </p>
          </div>
          <aside className={styles.heroPanel} aria-label="עקרונות הגישור">
            <img src="/images/shira-saharoni-about.webp" alt="שירה סהרוני" width="477" height="1024" style={{ width: '100%', maxWidth: '180px', maxHeight: '280px', objectFit: 'cover', objectPosition: 'center 25%', borderRadius: '1rem', marginBlockEnd: '1rem' }} fetchPriority="high" />
            <h2>מה מקבלים בתהליך?</h2>
            <ul className={styles.checkList}>
              <li>מרחב מכבד ודיסקרטי לכל הצדדים</li>
              <li>מיפוי ברור של הנושאים והצרכים</li>
              <li>שיחה ממוקדת בלי להיתקע בהאשמות</li>
              <li>הסכמות מציאותיות שאפשר ליישם</li>
            </ul>
          </aside>
        </div>
      </header>

      <section className={styles.softSection}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>מתי מתאים גישור בין הורים לילדים בוגרים?</h2>
            <p>
              כשהוויכוחים על עצמאות, ביקורים, חלוקת אחריות בטיפול בהורה מבוגר או גבולות מול המשפחה המורחבת חוזרים שוב ושוב, גישור בין-דורי יכול להציע מסגרת לשיחה. אין צורך להסכים מראש על הפתרון, אבל חשוב שכל המשתתפים יוכלו לדבר בחופשיות ולבחור אם להשתתף.
            </p>
          </div>
          <div className={styles.cardGrid}>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiUsers aria-hidden="true" /></span>
              <h3>על אילו נושאים אפשר להגיע להסכמות?</h3>
              <p>בוחרים נושא אחד, למשל תיאום ביקורים או חלוקת משימות בין אחים, ומבררים מה חשוב לכל צד. מסכמים מי עושה מה, מתי ואיך בודקים שההסכמה עובדת. קראו גם על <Link to="/blog/family-mediation-clear-agreements">בניית הסכמות במשפחה</Link>.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiMessageCircle aria-hidden="true" /></span>
              <h3>מה תפקיד המגשרת?</h3>
              <p>אני מנחה את השיחה באופן ניטרלי, מסייעת להפריד בין עמדות לצרכים ושומרת על תהליך מסודר. ההחלטות נשארות בידי המשתתפים, וההשתתפות וההסכמות מתקבלות מרצון.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiHome aria-hidden="true" /></span>
              <h3>איך בוחרים מגשרת ומתי גישור אינו מתאים?</h3>
              <p>
                כדאי לברר הכשרה, ניטרליות, עלות וכללי השתתפות. גישור אינו מתאים לכל מצב: כשיש פחד, איומים או קושי לדבר בחופשיות, יש לברר בטיחות והתאמה לפני מפגש משותף. קראו על <Link to="/blog/family-mediation-safety-screening-readiness">בדיקת התאמה ובטיחות בגישור</Link>. איני מספקת ייעוץ או ייצוג משפטי ואיני מנסחת הסכמים משפטיים.
              </p>
            </article>
          </div>
        </div>
      </section>

      <section className={styles.section}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>אפשרויות גישור</h2>
            <p>התהליך מותאם לסוג הקשר, לנושאים שעל הפרק ולקצב שבו ניתן להתקדם. לצד גישור זוגי ומשפחתי אני מציעה גם גישור בין שכנים, במקום העבודה ובין שותפים עסקיים.</p>
          </div>
          <div className={styles.cardGrid}>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiMessageCircle aria-hidden="true" /></span>
              <h3>גישור בין בני זוג</h3>
              <p>שיח סביב החלטות משותפות, תקשורת, חלוקת אחריות, כסף, משפחות מוצא ונושאים שחוזרים שוב ושוב ללא פתרון.</p>
              <p>למידע נוסף אפשר לקרוא בעמוד <Link to="/couples-mediation-ashdod">גישור זוגי באשדוד</Link>.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiUsers aria-hidden="true" /></span>
              <h3>גישור בתוך המשפחה</h3>
              <p>יצירת שיחה מסודרת בין בני משפחה כשהיחסים חשובים, אך המתח מקשה להקשיב, לדבר ולהגיע להבנות.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiHome aria-hidden="true" /></span>
              <h3>גישור בין הורים</h3>
              <p>בניית שיתוף פעולה סביב גבולות, שגרה, מסגרות חינוכיות וקבלת החלטות הנוגעות לילדים.</p>
              <p>כאשר ההורים כבר נפרדו וקיימים הסדרים אך יש קונפליקט חוזר סביב היישום, אפשר לקרוא גם על <Link to="/services/parenting-coordination">תיאום הורי</Link> ועל <Link to="/blog/parenting-coordination-vs-mediation">ההבדל בינו לבין גישור</Link>.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiHome aria-hidden="true" /></span>
              <h3>גישור בין שכנים ובקהילה</h3>
              <p>התמודדות עם חיכוכים מתמשכים, שימוש במרחב משותף, רעש, ועד הבית ונושאים קהילתיים.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiBriefcase aria-hidden="true" /></span>
              <h3>גישור במקום העבודה</h3>
              <p>שיפור התקשורת והסדרת ציפיות, אחריות ותהליכי עבודה בין עובדים, מנהלים או צוותים.</p>
            </article>
            <article className={styles.card}>
              <span className={styles.cardIcon}><FiBriefcase aria-hidden="true" /></span>
              <h3>גישור בין שותפים</h3>
              <p>בירור אינטרסים ובניית הסכמות סביב חלוקת תפקידים, קבלת החלטות והמשך עבודה משותפת.</p>
            </article>
          </div>
        </div>
      </section>

      <section className={styles.softSection}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>איך נראה תהליך הגישור?</h2>
            <p>המטרה אינה לקבוע מי צודק, אלא להבין מה חשוב לכל צד ולבנות דרך ששני הצדדים יכולים לעמוד בה.</p>
          </div>
          <div className={styles.processGrid}>
            <article className={styles.processStep}>
              <h3>מגדירים את הנושאים</h3>
              <p>ממפים מה דורש החלטה, מה יוצר מתח ומה חשוב לכל אחד לשמור לאורך הדרך.</p>
            </article>
            <article className={styles.processStep}>
              <h3>מקשיבים ומבררים</h3>
              <p>כל צד מקבל מקום להציג את נקודת המבט שלו, בעוד השיחה נשארת מסודרת וממוקדת.</p>
            </article>
            <article className={styles.processStep}>
              <h3>בונים הסכמות</h3>
              <p>מפתחים אפשרויות, בוחנים מה ישים ומנסחים הסכמות ברורות שניתן ליישם בחיי היום־יום.</p>
            </article>
          </div>
          <p className={styles.note}>
            ההשתתפות בגישור וההסכמות מתקבלות מרצון. אני מנחה את השיחה באופן ניטרלי; ההחלטות נשארות בידי המשתתפים.
          </p>
        </div>
      </section>

      <TherapistBio />

      <section className={styles.cta}>
        <div className="container">
          <h2>איך מתחילים?</h2>
          <p>אפשר לשלוח לי הודעה קצרה ולברר אם גישור מתאים לכם. אם אתם כבר יודעים שתרצו לקבוע פגישה, אפשר לבחור מועד ביומן האתר. בגישור זוגי באשדוד (נגיש גם לזוגות ולמשפחות מגן יבנה, אשקלון והשפלה) או באונליין בזום מוצעת פגישה בת 50 דקות בעלות 500 ₪ כולל מע״מ, כפי שמפורט בדף הגישור הזוגי. אותם משך ומחיר חלים גם על גישור בין שכנים, במקום העבודה ובין שותפים עסקיים. את מבנה המפגשים וחלוקת התשלום בין המשתתפים מבררים מראש.</p>
          <a href={SITE_CONFIG.links.whatsapp} className={styles.primaryButton}>שליחת הודעה לבירור התאמה</a>
          <Link to={SITE_CONFIG.links.appointment} className={styles.primaryButton}>בחירת מועד לפגישה</Link>
        </div>
      </section>
    </div>
  );
};

export default MediationPage;
