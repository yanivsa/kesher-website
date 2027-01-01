import React from 'react';
import { Link } from 'react-router-dom';
import MetaTags from '../../../components/SEO/MetaTags';
import SchemaOrg from '../../../components/SEO/SchemaOrg';
import LeadMagnet from '../../../components/LeadMagnet/LeadMagnet';
import ServiceFAQ from '../../../components/FAQ/ServiceFAQ';
import TherapistBio from '../../../components/TherapistBio/TherapistBio';
import { FiMessageCircle, FiShield, FiStar, FiCheckCircle } from 'react-icons/fi';
import { FaWhatsapp } from 'react-icons/fa';
import { SITE_CONFIG } from '../../../constants/siteConfig';
import { SERVICE_FACTS } from '../../../data/serviceFacts';
import styles from './CouplesCounseling.module.css';


const schemaData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Service",
      "@id": `${SITE_CONFIG.url}/services/couples#service`,
      "name": "ייעוץ זוגי",
      "serviceType": "ייעוץ זוגי",
      "url": `${SITE_CONFIG.url}/services/couples`,
      "provider": {
        "@type": "LocalBusiness",
        "@id": `${SITE_CONFIG.url}/#business`
      },
      "areaServed": [
        {
          "@type": "City",
          "name": "אשדוד"
        },
        {
          "@type": "City",
          "name": "גן יבנה"
        },
        {
          "@type": "City",
          "name": "אשקלון"
        },
        {
          "@type": "AdministrativeArea",
          "name": "אזור הדרום והשפלה"
        },
        {
          "@type": "Country",
          "name": "ישראל"
        }
      ],
      "offers": {
        "@type": "Offer",
        "price": String(SERVICE_FACTS.standardPriceAmount),
        "priceCurrency": SERVICE_FACTS.standardCurrency,
        "url": `${SITE_CONFIG.url}/services/couples`
      },
      "description": "ייעוץ זוגי ממוקד ומעשי באשדוד, באזור הדרום ובאונליין לזוגות המתמודדים עם קשיי תקשורת, ריבים חוזרים ומשברים. פגישה בת 50 דקות, 500 ₪.",
      "image": `${SITE_CONFIG.url}/images/shira-saharoni-about.webp`
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}/services/couples#breadcrumb`,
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
          "name": "ייעוץ זוגי",
          "item": `${SITE_CONFIG.url}/services/couples`
        }
      ]
    },
  ]
};

const CouplesCounseling: React.FC = () => {

  return (
    <div className={styles.page}>
      <MetaTags 
        title="ייעוץ זוגי אונליין – ליווי זוגות ותקשורת"
        description="ייעוץ זוגי מעשי באונליין (Zoom) ובקליניקה באשדוד (נגיש גם מגן יבנה, אשקלון והשפלה). שיפור תקשורת, ריבים חוזרים, משברי אמון וקרבה. פגישה בת 50 דקות, 500 ₪."
        canonical={`${SITE_CONFIG.url}/services/couples`}
        image="/images/shira-saharoni-about.webp"
      />
      <SchemaOrg data={schemaData} />
      
      <header className={styles.hero}>
        <div className={`container ${styles.heroContainer}`}>
          <div className={styles.heroContent}>
            <Link to="/couples-counseling-ashdod" className={styles.badge}>לייעוץ זוגי באשדוד ←</Link>
            <h1>ייעוץ זוגי באונליין ובאשדוד <br /><span>לדבר ולהתקרב מחדש</span></h1>
            <p className={styles.subtitle}>ייעוץ זוגי באונליין (Zoom) ובקליניקה באשדוד, סביב מתחים וקשיי תקשורת בזוגיות. מזהים יחד את מעגל הוויכוחים, מפנים מקום לקרבה ומתרגלים דרך אחרת לתקשר — בלי להאשים.</p>
            <div className={styles.heroActions}>
              <Link to={SITE_CONFIG.links.appointment} className={styles.ctaBtn}>
                {SERVICE_FACTS.appointmentCtaLabel}
              </Link>
              <a
                href={SITE_CONFIG.links.whatsapp}
                target="_blank"
                rel="noopener noreferrer"
                className={styles.whatsappBtn}
              >
                <FaWhatsapp aria-hidden="true" />
                <span>יש לכם שאלה? כתבו ב־WhatsApp</span>
              </a>
            </div>
            <p style={{ marginTop: '0.65rem', fontSize: '0.92rem', opacity: 0.92 }}>{SERVICE_FACTS.standardSummaryLine}</p>
          </div>
          <div className={styles.heroImageWrapper}>
            <img src="/images/shira-saharoni-about.webp" alt="שירה סהרוני" width="477" height="1024" fetchPriority="high" />
          </div>
        </div>
      </header>

      <section className={styles.painPoints}>
        <div className="container">
          <h2 className={styles.sectionTitle}>מתי כדאי לפנות לייעוץ זוגי?</h2>
          <div className={styles.grid}>
            <div className={styles.card}>
              <FiMessageCircle className={styles.icon} />
              <h3>התקשורת תקועה</h3>
              <p>כשהשיחות הופכות לוויכוחים שחוזרים על עצמם, או כשיש תחושה שאין עם מי לדבר והמרחק רק גדל.</p>
            </div>
            <div className={styles.card}>
              <FiStar className={styles.icon} />
              <h3>האינטימיות נעלמה</h3>
              <p>כשיש בדידות בתוך הזוגיות, ירידה בקרבה או שגרה עמוסה שמרחיקה במקום לחבר.</p>
            </div>
            <div className={styles.card}>
              <FiShield className={styles.icon} />
              <h3>משבר אמון</h3>
              <p>כשאירוע משמעותי, פגיעה באמון או תקופה מתוחה מטלטלים את הקשר וקשה למצוא דרך קדימה.</p>
            </div>
          </div>
          <p style={{ marginTop: '1.5rem' }}>
            אם הקושי ממוקד יותר, אפשר לקרוא גם על <Link to="/couples-counseling-after-infidelity">ייעוץ זוגי אחרי בגידה ושיקום אמון</Link>, על <Link to="/couples-adhd">ייעוץ זוגי כש-ADHD משפיע על הקשר</Link>, או על <Link to="/couples-second-chapter">ייעוץ זוגי לפרק ב׳ ולמשפחה משולבת</Link>.
          </p>
        </div>
      </section>

      <section className={styles.outcomes}>
        <div className="container">
          <div className={styles.sectionHeader}>
            <h2>מה משתנה בייעוץ?</h2>
            <p>בתהליך נזהה דפוסים שחוזרים וננסה דרכי שיחה נוספות, כדי לאפשר יותר הקשבה ושיתוף פעולה — בלי להבטיח תוצאה זהה לכל זוג.</p>
          </div>
          <div className={styles.outcomesGrid}>
            <div className={styles.outcomeCard}>
              <FiCheckCircle className={styles.outcomeIcon} />
              <h3>התקרבות וחיבור רגשי</h3>
              <p>ננסה להבין מה הרחיק ביניכם ולפנות מקום לקרבה רגשית, גם בתוך שגרה עמוסה.</p>
            </div>
            <div className={styles.outcomeCard}>
              <FiCheckCircle className={styles.outcomeIcon} />
              <h3>תקשורת בטוחה וברורה</h3>
              <p>לומדים להביע צרכים וקשיים בלי להאשים, ולנהל חילוקי דעות מתוך הקשבה.</p>
            </div>
            <div className={styles.outcomeCard}>
              <FiCheckCircle className={styles.outcomeIcon} />
              <h3>יצירת הסכמות חדשות</h3>
              <p>מגבשים דרכי פעולה משותפות שמתאימות לשניכם בניהול השגרה, המשפחה והקשר.</p>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.approach}>
        <div className="container">
          <div className={styles.approachContent}>
            <h2>איך אני עוזרת לכם?</h2>
            <p>המטרה אינה להכריע מי צודק. נבדוק איך השיחה מתנהלת, מה כל אחד שומע ברגעים טעונים ומה יעזור לכם להישאר באותה שיחה בלי להסלים או להתרחק.</p>
            <ul className={styles.approachList}>
              <li>זיהוי 'מעגלי המריבה' שלכם וכלים לעצירה בזמן אמת.</li>
              <li>תרגול שפת רגש במקום שפת האשמה.</li>
              <li>יצירת זמן וקביעות לקשר בתוך שגרה עמוסה.</li>
              <li>ליווי רגיש בשיקום אמון אחרי משברים עמוקים.</li>
            </ul>
            <p>אפשר להתחיל גם בתרגול קצר, ללא הרשמה: <Link to="/tools/conflict-cycle">איך יוצאים ממעגל המריבות</Link> או <Link to="/tools/couple-balance">שיחה על איזון, עומס והקשבה בזוגיות</Link>. אם הפגיעה באמון מעסיקה אתכם, קראו גם על <Link to="/blog/returning-to-routine-after-infidelity">ההבדל בין חזרה לשגרה לבין חזרת האמון</Link>.</p>
            <p>לזוגות שמרגישים שהשגרה הרחיקה ביניהם, אפשר לקרוא על <Link to="/blog/couples-longing-novelty-shared-routine">געגוע וקרבה בתוך שגרה משותפת</Link> ועל <Link to="/blog/silent-treatment-emotional-distance-repair">חזרה לשיחה אחרי שתיקה ממושכת</Link>. כשעזרה כלכלית ממשפחת המוצא מעוררת מחלוקות, קראו על <Link to="/blog/parents-financial-help-couples-boundaries">הצבת גבולות סביב עזרה מההורים</Link>.</p>
          </div>
        </div>
      </section>

      <section className={styles.howItWorks}>
        <div className="container">
          <h2>איך נראה ליווי זוגי אצלי?</h2>
          <div className={styles.processSteps}>
            <div className={styles.step}>
              <div className={styles.stepNum}>01</div>
              <h3>ממפים את התמונה</h3>
              <p>נבין את "מעגלי המריבה" שלכם, באילו רגעים קשה במיוחד ואיך כל אחד מגיב כשמתחיל החיכוך.</p>
            </div>
            <div className={styles.step}>
              <div className={styles.stepNum}>02</div>
              <h3>בוחרים שינוי אפשרי</h3>
              <p>נזהה מוקד אחד שאפשר להתחיל ממנו ונבחר תגובה או כלים מעשיים לעצירה והקשבה שאפשר לנסות כבר השבוע.</p>
            </div>
            <div className={styles.step}>
              <div className={styles.stepNum}>03</div>
              <h3>בודקים ומדייקים</h3>
              <p>נבחן בין הפגישות מה עזר בבית, מה עדיין קשה, ונדייק את הדרך עד שנוצרת תחושת ביטחון ושותפות מחודשת.</p>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.onlineSection}>
        <div className="container">
          <div className={styles.approachContent}>
            <h2>איך עובד ייעוץ זוגי אונליין?</h2>
            <p>ייעוץ זוגי אונליין הוא פגישת ייעוץ של 50 דקות בזום, שבה עובדים על דפוסי שיחה שחוזרים על עצמם, קונפליקטים, ריחוק, תיאום ציפיות וקבלת החלטות משותפת. הפורמט מתאים במיוחד כשקשה להגיע לקליניקה באשדוד בגלל מרחק, שעות עבודה, מגורים בחו״ל או תקופה של רילוקיישן.</p>
            
            <p>פגישה בזום עולה 500 ₪ כולל מע״מ ונמשכת 50 דקות, כמו בקליניקה. כשבוחרים יועצת זוגית אונליין, כדאי לבדוק את ההכשרה, את אופי העבודה, את האפשרות לדבר בפרטיות ואת ההתאמה לצורך שלכם. אין צורך להתחייב מראש למספר פגישות. אפשר לקרוא <Link to="/faq/do-you-work-online">איך מתקיימת פגישה אונליין</Link> או <Link to="/appointment">לבחור מועד לפגישה</Link>.</p>
            <h3 style={{ marginTop: '2rem', marginBottom: '0.75rem' }}>מה כדאי לבדוק לפני שבוחרים יועצת זוגית אונליין?</h3>
            <ul className={styles.approachList}>
              <li>בררו מה כוללת ההכשרה והאם הניסיון מתאים לקושי שלכם. אם מוצגת הסמכה או חברות באגודה, אפשר לבקש אסמכתה. מידע על הרקע של שירה מופיע ב<Link to="/about">עמוד אודות</Link>.</li>
              <li>שאלו איך מתחילה הפגישה, איך ניתן מקום לשניכם ואיך בוחרים נושא ראשון לעבודה.</li>
              <li>בררו מראש מה עושים אם אחד מבני הזוג לא יכול להגיע, ואם אפשר לקבוע מחדש במקום לנהל שיחה זוגית ללא הסכמתו.</li>
              <li>בדקו פרטיות, עלות ומשך הפגישה. היזהרו מהבטחות לתוצאה או למספר מפגשים קבוע מראש.</li>
            </ul>
            <h3 style={{ marginTop: '2rem', marginBottom: '0.75rem' }}>איך מתכוננים לפגישה אונליין?</h3>
            <ul className={styles.approachList}>
              <li>בחרו מקום שבו שניכם יכולים לדבר בפרטיות וללא הפרעות.</li>
              <li>נסו להתחבר כמה דקות מראש ולבדוק שהמצלמה, הקול והחיבור לאינטרנט עובדים.</li>
              <li>אם אפשר, שבו מול מחשב או מסך שמאפשר לשניכם להשתתף בנוחות.</li>
              <li>כדאי לפנות את זמן הפגישה ולא לנסות לקיים אותה במקביל לטיפול בילדים, נהיגה או משימות אחרות.</li>
            </ul>

            <h3 style={{ marginTop: '2rem', marginBottom: '0.75rem' }}>מתי ייעוץ זוגי אונליין יכול להתאים?</h3>
            <p>אונליין יכול להיות פתרון מעשי לזוגות שאינם גרים באשדוד, לזוגות שנמצאים בתקופת מעבר או רילוקיישן, או כששגרת החיים מקשה על הגעה קבועה לקליניקה. אם אין בבית מקום שקט ופרטי לשיחה זוגית, כדאי לברר מראש אם פגישה בקליניקה מתאימה יותר.</p>

            <h3 style={{ marginTop: '2rem', marginBottom: '0.75rem' }}>מה ההבדל בין ייעוץ זוגי לטיפול זוגי?</h3>
            <p>זוגות רבים מחפשים "טיפול זוגי באשדוד" או "טיפול זוגי בדרום" כשהם מרגישים שהתקשורת תקועה, אך חשוב להכיר את ההבדל בין השניים. טיפול זוגי קליני ניתן על ידי מטפלים בעלי רישיון קליני (כגון פסיכולוגים או עובדים סוציאליים קליניים) ומתאים במיוחד כשיש ברקע טראומה מורכבת או מצוקה נפשית קלינית. ייעוץ זוגי — התחום שבו פועלת שירה סהרוני כיועצת זוגית ומנחת הורים — מתמקד בזיהוי דפוסי התקשורת בהווה, בהפחתת מעגלי הוויכוחים ובבניית כלים מעשיים לשיחה, גבולות ושיתוף פעולה בחיי היומיום. המפגשים מתקיימים בקליניקה באשדוד (נגיש גם לזוגות מאשקלון, גן יבנה, השפלה והדרום) או אונליין בזום, באורך 50 דקות ובעלות של 500 ₪ כולל מע״מ למפגש.</p>

            <h3 style={{ marginTop: '2rem', marginBottom: '0.75rem' }}>האם צריך לבחור בין אונליין לקליניקה?</h3>
            <p>לא בהכרח. אפשר לקיים פגישות בקליניקה באשדוד או אונליין, ובמידת הצורך לשלב בין הפורמטים בהתאם לנוחות ולנסיבות.</p>
            <p style={{ marginTop: '1rem' }}>
              לזוגות שנמצאים בתהליך עלייה, רילוקיישן או חזרה לישראל יש גם מידע ממוקד בעמוד <Link to="/services/couples-aliyah-relocation">ייעוץ זוגי לעולים ולזוגות ברילוקיישן</Link>.
            </p>
          </div>
        </div>
      </section>

      <section className={styles.boundaries}>
        <div className="container">
          <div className={styles.boundariesContent}>
            <h2>מתי צריך מענה אחר או נוסף?</h2>
            <p>פגישה זוגית משותפת דורשת נכונות של שני הצדדים להשתתף. יש מצבים שבהם נכון להתחיל בפורמט אחר או במענה ייעודי:</p>
            <ul className={styles.boundariesList}>
              <li>כאשר רק צד אחד מעוניין להגיע, אפשר להתחיל בליווי אישי ולבחון את הדפוסים והתגובות שלו; אם הצד השני יצטרף בהמשך, אפשר לעבור לעבודה זוגית משותפת.</li>
              <li>כאשר המטרה היחידה היא לשנות את בן או בת הזוג, בלי לבחון את הדינמיקה המשותפת.</li>
              <li>במצבים של אלימות או סכנה בבית, ייעוץ זוגי משותף אינו המענה המתאים. יש לפנות קודם למענה מוגן: מוקד 118 של משרד הרווחה, או מוקד 100 של המשטרה במקרה של סכנה מיידית. למידע נוסף ראו <a href="https://me.health.gov.il/parenting/learn-more/family-parental-welfare/warning-signs-of-domestic-violence/" target="_blank" rel="noopener noreferrer">מידע רשמי ממשרד הבריאות</a>.</li>
            </ul>
          </div>
        </div>
      </section>

      <section className={styles.specializations}>
        <div className="container">
          <div className={styles.specializationsHeader}>
            <span>תחום התמחות מרכזי</span>
            <h2>הכנה לחתונה לזוגות שרוצים להתחיל נכון</h2>
            <p>תהליך ממוקד לבניית שפה זוגית, הסכמות וכלים מעשיים לפני החתונה. בתוך התהליך ניתן מקום מיוחד לסיפורי המשפחה ולדרך שבה ADHD משפיע על הקשר.</p>
            <Link to="/services/premarital-first-year">לעמוד המלא על הכנה לנישואים וליווי בשנה הראשונה</Link>
          </div>
          <div className={styles.specializationsGrid}>
            <article className={styles.specializationCard}>
              <h3>מתחתנים כשההורים גרושים</h3>
              <p>
                נותנים מקום לחששות, לנאמנויות משפחתיות ולדפוסים שנלמדו בבית, בלי להפוך את הסיפור של ההורים לנבואה.
                בונים יחד דרך חדשה לניהול מחלוקות, גבולות וקשר עם משפחות המוצא.
              </p>
              <Link to="/blog?category=זוגיות&subcategory=הכנה לחתונה">למאמרים על הכנה לחתונה</Link>
            </article>
            <article className={styles.specializationCard}>
              <h3>זוגות שמתמודדים עם ADHD</h3>
              <p>
                כאשר אחד או שני בני הזוג מתמודדים עם ADHD, מכינים מראש כללים שמתאימים לניהול זמן, משימות, עומס ותקשורת.
                המטרה היא להתחיל את החיים המשותפים כשותפים, בלי שאחד יהפוך למנהל של השני.
              </p>
              <Link to="/blog?category=זוגיות&subcategory=הכנה לחתונה">למאמרים על הכנה לחתונה ו-ADHD</Link>
            </article>
          </div>
        </div>
      </section>

      <ServiceFAQ category="ייעוץ זוגי" />

      <TherapistBio />

      <section className="container" style={{ paddingBlock: '1.5rem' }}>
        <h2>הומור ותקשורת בזוגיות</h2>
        <p>אפשר להכיר זווית נוספת של הגישה של שירה דרך <a href="/lectures#couples-workshop">תיעוד הסדנה על נישואין בהומור במדרשת רבבה</a>, המוצג בעמוד ההרצאות.</p>
      </section>

      <section className={styles.ctaSection}>
        <div className="container">
          <LeadMagnet />
          <div className={styles.bottomCta}>
            <h2>כל מה שצריך לדעת לפני שקובעים</h2>
            <p>פגישת ייעוץ זוגי נמשכת 50 דקות ועלותה 500 ₪ כולל מע״מ, בהתאם למחיר המפורסם בעמוד <Link to="/couples-counseling-ashdod" style={{ color: 'inherit', textDecoration: 'underline' }}>ייעוץ זוגי באשדוד</Link>. אפשר להיפגש בקליניקה באשדוד או אונליין ב־Zoom. לקביעת מועד השתמשו ביומן באתר. שינוי או ביטול עד 24 שעות לפני הפגישה — ללא חיוב. בביטול מאוחר או אי־הגעה עשוי לחול חיוב של מחיר הפגישה, בכפוף לדין ולתנאים שנמסרו מראש בעת ההזמנה.</p>
            <p>כשהמחלוקת חוזרת סביב הוצאות או תקציב, אפשר לשלב גם <Link to="/services/family-financial-guidance">ליווי כלכלי לזוגות ומשפחות</Link>, הממוקד בשיחה ובהתנהלות כלכלת הבית.</p>
            <Link to={SITE_CONFIG.links.appointment} className={styles.finalBtn}>בחירת מועד לפגישה</Link>
          </div>
        </div>
      </section>
    </div>
  );
};

export default CouplesCounseling;
