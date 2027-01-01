import React from 'react';
import { Link } from 'react-router-dom';
import { FiBookOpen, FiCompass, FiHeart, FiMessageCircle, FiUsers } from 'react-icons/fi';
import MetaTags from '../../components/SEO/MetaTags';
import SchemaOrg from '../../components/SEO/SchemaOrg';
import SignatureMark from '../../components/Signature/SignatureMark';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { PROFESSIONAL_IDENTITY } from '../../constants/professionalIdentity';
import { SERVICE_FACTS } from '../../data/serviceFacts';
import styles from './AboutPage.module.css';

const schemaData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "ProfilePage",
      "@id": `${SITE_CONFIG.url}/about`,
      "url": `${SITE_CONFIG.url}/about`,
      "name": "אודות שירה סהרוני | יועצת זוגית, מנחת הורים ומגשרת",
      "description": "הכירו את שירה סהרוני — עורכת דין בהכשרתה, מגשרת מוסמכת, יועצת זוגית ומנחת הורים באשדוד ובאונליין.",
      "dateModified": "2027-01-01",
      "mainEntity": {
        "@type": "Person",
        "@id": `${SITE_CONFIG.url}/#shira`,
        "name": SITE_CONFIG.author,
        "alternateName": "Shira Saharoni",
        "jobTitle": ["יועצת זוגית", "מנחת הורים", "מגשרת מוסמכת"],
        "description": "שירה סהרוני היא יועצת זוגית, מנחת הורים ומגשרת מוסמכת, עורכת דין בהכשרתה, המלווה זוגות ומשפחות באשדוד ובאונליין.",
        "url": `${SITE_CONFIG.url}/about`,
        "sameAs": PROFESSIONAL_IDENTITY.sameAs,
        "image": `${SITE_CONFIG.url}/images/shira-saharoni.webp`,
        "knowsAbout": [
          "ייעוץ זוגי",
          "גישור",
          "הדרכת הורים",
          "הנחיית הורים",
          "תיאום הורי",
          "ילדים מחוננים",
          "ADHD",
          "מעברים חינוכיים",
          "משפחות עולים ותושבים חוזרים",
          "זוגיות בעלייה וברילוקיישן",
          "הכנה לנישואים והשנה הראשונה",
          "חינוך פיננסי והתנהלות כלכלת המשפחה"
        ],
        "worksFor": {
          "@type": "LocalBusiness",
          "@id": `${SITE_CONFIG.url}/#business`,
          "name": PROFESSIONAL_IDENTITY.businessName
        }
      }
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}/about#breadcrumb`,
      "itemListElement": [
        {
          "@type": "ListItem",
          "position": 1,
          "name": "עמוד הבית",
          "item": SITE_CONFIG.url
        },
        {
          "@type": "ListItem",
          "position": 2,
          "name": "אודות",
          "item": `${SITE_CONFIG.url}/about`
        }
      ]
    }
  ]
};

const AboutPage: React.FC = () => {

  return (
    <div className={styles.page}>
      <SchemaOrg data={schemaData} />
      <MetaTags
        canonical={`${SITE_CONFIG.url}/about`}
        title="אודות שירה סהרוני | יועצת זוגית, מנחת הורים ומגשרת"
        description="הכירו את שירה סהרוני — עורכת דין בהכשרתה, מגשרת מוסמכת, יועצת זוגית ומנחת הורים באשדוד ובאונליין."
        image="/images/shira-saharoni.webp"
      />
      <header className={styles.header}>
        <div className="container">
          <span>נעים מאוד</span>
          <h1>שירה סהרוני — יועצת זוגית, מנחת הורים ומגשרת מוסמכת</h1>
          <p>ליווי מעשי לזוגות ולהורים. {SERVICE_FACTS.standardSummaryLine}.</p>
        </div>
      </header>

      <section className={styles.story}>
        <div className={`container ${styles.storyGrid}`}>
          <div className={styles.imageWrapper}>
            <img
              src="/images/shira/shira-professional.webp"
              alt="שירה סהרוני, יועצת זוגית, מנחת הורים ומגשרת מוסמכת"
              width="520"
              height="779"
              fetchPriority="high"
            />
            <div className={styles.imageBadge}>מקשיבים • מבינים • מתקדמים</div>
          </div>
          <div className={styles.storyContent}>
            <span className={styles.eyebrow}>הדרך המקצועית שלי</span>
            <h2>מעולם המשפט לעולמות ההנחיה, הייעוץ והחינוך</h2>
            <p className={styles.lead}>
              אני עורכת דין בהכשרתי ומגשרת מוסמכת, שבחרה להפנות את היכולת לנתח מצבים מורכבים, להקשיב לכל הצדדים ולבנות הסכמות — לעבודה עם זוגות, הורים ומשפחות. במסגרת הגישור איני מנסחת הסכמים משפטיים ואיני מעניקה ייעוץ או ייצוג משפטיים.
            </p>
            <p>
              לאורך הדרך גיליתי שהכלים האלה משמעותיים במיוחד ברגעים היומיומיים שבהם קשה לדבר, להבין או להתקדם. כיום אני מלווה תהליכים מעשיים ורגישים מתוך ראייה של המשפחה כמערכת אחת: הקשר הזוגי, ההורות, הילדים והמסגרות שסביבם.
            </p>
            <p>
              בעבודה שלי אני משלבת הקשבה, בהירות וכלים שאפשר ליישם בבית. לצד ייעוץ זוגי, גישור והנחיית הורים, אני מעניקה מקום מרכזי למשפחות לילדים מחוננים, לילדים עם ADHD, למעברים חינוכיים ולמשפחות בתהליך עלייה או חזרה לישראל.
            </p>
            <p>
              הרקע הלימודי שלי כולל משפטים בשערי משפט, ייעוץ זוגי במרכז י.נ.ר, הנחיית הורים קבוצתית ופרטנית במרכז להורות משמעותית באשדוד, וגישור במוסד הארצי לגישור של לשכת עורכי הדין. בנוסף, לימודי M.Teach (תואר שני בהוראה) בסמינר הקיבוצים.
            </p>
            <p>במאמר <a href="https://www.ynrcollege.org/Downloads/KS/85/Issue85.pdf#page=23" target="_blank" rel="noopener noreferrer">״ויקרא את שמם אדם״ — על התמודדות עם רווקות מאוחרת (כלים שלובים, מרכז י.נ.ר, גיליון 85, עמ׳ 23–25, PDF)</a> כתבתי על הקשיים בתהליך ההיכרות ועל בירור רצונות וצרכים לקראת זוגיות. זהו מאמר עיוני־מעשי, ולא תעודת הסמכה או מחקר קליני.</p>
            <p>הייעוץ וההדרכה כאן אינם אבחון, טיפול פסיכולוגי או תחליף לטיפול רפואי. אפשר להכיר את אופי הליווי ב<Link to="/lectures">הרצאות הקיימות באתר</Link> ולברר התאמה ב<Link to="/faq/how-to-book-first-session">פגישה ראשונה</Link>. אין צורך להתחייב מראש לתהליך ממושך.</p>
          </div>
        </div>
      </section>

      <section className={styles.values}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>מה אני מביאה לחדר?</h2>
            <p>לא פתרון מוכן מראש, אלא דרך מקצועית ומכבדת להבין את התמונה ולבנות שינוי שמתאים לחיים שלכם.</p>
          </div>
          <div className={styles.valuesGrid}>
            <article>
              <FiMessageCircle aria-hidden="true" />
              <h3>הקשבה לכל הקולות</h3>
              <p>מרחב שבו אפשר לומר גם את הדברים שקשה לנסח, בלי לוותר על הכבוד ועל הקשר.</p>
            </article>
            <article>
              <FiCompass aria-hidden="true" />
              <h3>ראייה מערכתית</h3>
              <p>הבנה של החיבור בין הזוגיות, ההורות, הילד, המסגרת והשינויים שהמשפחה עוברת.</p>
            </article>
            <article>
              <FiBookOpen aria-hidden="true" />
              <h3>כלים מעשיים</h3>
              <p>צעדים שאפשר לתרגל בין המפגשים ולבחון בתוך השגרה האמיתית של הבית.</p>
            </article>
          </div>
        </div>
      </section>

      <section className={styles.personal}>
        <div className={`container ${styles.personalGrid}`}>
          <div className={styles.personalContent}>
            <span className={styles.eyebrow}>גם האדם שמאחורי המקצוע</span>
            <h2>מקצועיות שמרגישה אישית</h2>
            <p className={styles.personalLead}>
              מעבר להכשרה, לניסיון ולכלים, קשר טוב מתחיל בתחושה שאפשר לדבר בגובה העיניים. לכן חשוב לי שתכירו גם את הדרך שבה אני עובדת: בגובה העיניים, בהקשבה ובבחירה של צעדים מעשיים.
            </p>
            <p>
              המטרה היא ליצור מרחב נעים, ברור ולא שיפוטי — כזה שאפשר להרגיש בו מספיק בטוחים כדי לדבר בכנות, להבין מה קורה ולבחור את הצעד הבא.
            </p>
            <SignatureMark tone="about" animated className={styles.personalSignature} />
          </div>
          <figure className={styles.momentsFigure}>
            <img
              src="/images/shira/shira-moments.webp"
              alt="שירה סהרוני"
              width="380"
              height="475"
              loading="lazy"
              decoding="async"
            />
          </figure>
        </div>
      </section>

      <section className={styles.focus}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>תחומי הליווי</h2>
            <p>אפשר להתחיל מהנושא שמעסיק אתכם עכשיו, ובהמשך לחבר בין החלקים השונים של התמונה המשפחתית.</p>
          </div>
          <div className={styles.focusGrid}>
            <Link to="/couples-counseling-ashdod">
              <FiHeart aria-hidden="true" />
              <strong>ייעוץ זוגי באשדוד</strong>
              <span>ליווי ממוקד בקליניקה באשדוד ואונליין לחידוש השיח והקרבה.</span>
            </Link>
            <Link to="/services/couples">
              <FiHeart aria-hidden="true" />
              <strong>ייעוץ זוגי — על התהליך</strong>
              <span>תקשורת, קרבה, אמון והכנה לחיים משותפים.</span>
            </Link>
            <Link to="/services/premarital-first-year">
              <FiHeart aria-hidden="true" />
              <strong>הכנה לנישואים והשנה הראשונה</strong>
              <span>כסף, בית, משפחות, תקשורת והסכמות לחיים המשותפים.</span>
            </Link>
            <Link to="/services/family-financial-guidance">
              <FiBookOpen aria-hidden="true" />
              <strong>ליווי כלכלי לזוגות ומשפחות</strong>
              <span>חינוך פיננסי, שיח על כסף, תקציב והסכמות בבית.</span>
            </Link>
            <Link to="/services/couples-aliyah-relocation">
              <FiCompass aria-hidden="true" />
              <strong>זוגיות בעלייה וברילוקיישן</strong>
              <span>תפקידים, הסתגלות ושייכות לפני מעבר מדינה, במהלכו ואחריו.</span>
            </Link>
            <Link to="/services/late-singleness">
              <FiHeart aria-hidden="true" />
              <strong>ייעוץ ברווקות מאוחרת</strong>
              <span>שחיקה, לחץ מהסביבה, בדידות ודפוסים חוזרים.</span>
            </Link>
            <Link to="/services/finding-relationship">
              <FiMessageCircle aria-hidden="true" />
              <strong>ליווי למציאת זוגיות</strong>
              <span>היכרויות, בחירת קשר, תקשורת והתקדמות לזוגיות.</span>
            </Link>
            <Link to="/services/mediation">
              <FiCompass aria-hidden="true" />
              <strong>גישור</strong>
              <span>בירור צרכים ובניית הסכמות מכבדות וישימות.</span>
            </Link>
            <Link to="/services/parenting">
              <FiUsers aria-hidden="true" />
              <strong>הדרכת הורים</strong>
              <span>גבולות, שגרה, ADHD, תפקודים ניהוליים ומעברים.</span>
            </Link>
            <Link to="/services/gifted-parenting">
              <FiBookOpen aria-hidden="true" />
              <strong>ילדים מחוננים</strong>
              <span>רגישות, פרפקציוניזם, שייכות והכנה למסגרת.</span>
            </Link>
            <Link to="/services/aliyah-families">
              <FiMessageCircle aria-hidden="true" />
              <strong>עולים ותושבים חוזרים</strong>
              <span>ליווי זוגי והורי בתקופה של הסתגלות ובניית בית.</span>
            </Link>
          </div>
        </div>
      </section>

      <section className={styles.belief}><div className="container"><div className={styles.beliefContent}><h2>להכיר אותי דרך ההרצאות והקריאה שלי</h2><p>בעמוד ההרצאות אפשר לצפות בהקלטות קיימות בנושא ADHD וחוסן משפחתי, ולהתרשם מתיעוד של סדנאות והרצאות. אפשר גם להכיר את <Link to="/friends">האנשים והאתרים שאני קוראת ועוקבת אחריהם</Link> ואת <Link to="/links">המקורות המקצועיים המרכזיים בתחום</Link>.</p><Link to="/lectures">לצפייה בהרצאות ובתיעוד מהשטח</Link></div></div></section>
      <section className={styles.belief}>
        <div className="container">
          <div className={styles.beliefContent}>
            <h2>האני המאמין שלי</h2>
            <p>
              אני מאמינה שזוגיות מיטיבה וחזקה היא הבסיס להורות יציבה, ולהפך. הקשרים בתוך המשפחה שזורים זה בזה, ולכן הגישה שלי מסתכלת על המערכת כולה: כשאנחנו מדייקים את ההורות שלנו, אנחנו מפנים מקום לזוגיות קרובה יותר, וכשאנחנו מטפלים בזוגיות, אנחנו בונים קומה נוספת של ביטחון עבור הילדים.
            </p>
            <p>
              שינוי אינו מתחיל כשמישהו במשפחה ״מתוקן״. הוא מתחיל כשאפשר להבין את הדפוס, לדבר אחרת ולבחור צעד קטן שאפשר לעמוד בו.
            </p>
            <p>
              התפקיד שלי הוא לעזור לכם ליצור בהירות, חיבור ושיתוף פעולה — בין בני זוג, בין הורים לילדים ובין המשפחה למסגרות שסביבה.
            </p>
            <Link to={SITE_CONFIG.links.appointment}>קביעת פגישת ייעוץ</Link>
          </div>
        </div>
      </section>
    </div>
  );
};

export default AboutPage;
