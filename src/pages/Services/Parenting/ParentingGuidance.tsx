import React from 'react';
import OriginalLecture from '../../../components/OriginalLecture/OriginalLecture';
import { Link } from 'react-router-dom';
import MetaTags from '../../../components/SEO/MetaTags';
import SchemaOrg from '../../../components/SEO/SchemaOrg';
import ServiceFAQ from '../../../components/FAQ/ServiceFAQ';
import TherapistBio from '../../../components/TherapistBio/TherapistBio';
import { FiTarget, FiZap, FiSmile } from 'react-icons/fi';
import { SITE_CONFIG } from '../../../constants/siteConfig';
import { SERVICE_FACTS } from '../../../data/serviceFacts';
import styles from './ParentingGuidance.module.css';


const schemaData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Service",
      "@id": `${SITE_CONFIG.url}/services/parenting#service`,
      "name": "הדרכת הורים",
      "serviceType": "הדרכת הורים",
      "url": `${SITE_CONFIG.url}/services/parenting`,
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
          "@type": "Country",
          "name": "ישראל"
        }
      ],
      "offers": {
        "@type": "Offer",
        "price": String(SERVICE_FACTS.standardPriceAmount),
        "priceCurrency": SERVICE_FACTS.standardCurrency,
        "url": `${SITE_CONFIG.url}/services/parenting`
      },
      "description": "הדרכת הורים באשדוד ובאונליין לגיל הרך, לילדים ולמתבגרים: סמכות הורית רגועה, גבולות, ויסות, ADHD, מחוננים והכנה לכיתה א'. פגישה בת 50 דקות, 500 ₪.",
      "image": `${SITE_CONFIG.url}/images/shira-saharoni-about.webp`
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}/services/parenting#breadcrumb`,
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
          "name": "הדרכת הורים",
          "item": `${SITE_CONFIG.url}/services/parenting`
        }
      ]
    },
  ]
};

const ParentingGuidance: React.FC = () => {

  return (
    <div className={styles.page}>
      <MetaTags
        canonical={`${SITE_CONFIG.url}/services/parenting`}
        title="הדרכת הורים אונליין – ADHD, מחוננים וכיתה א׳"
        description="הדרכת הורים באשדוד ובאונליין לגיל הרך, לילדים ולמתבגרים: סמכות הורית רגועה, גבולות, ויסות, ADHD, מחוננים והכנה לכיתה א׳. פגישה בת 50 דקות, 500 ₪."
        image="/images/shira-saharoni-about.webp"
      />
      <SchemaOrg data={schemaData} />
      
      <header className={styles.header}>
        <div className={`container ${styles.heroContainer}`}>
          <div className={styles.heroContent}>
            <div className={styles.badge}>אונליין (Zoom) ובאשדוד • מחוננים • ADHD • מעברים חינוכיים</div>
            <h1>הדרכת הורים באשדוד ובאונליין <br /><span>להבין מה מקשה ולבחור תגובה שעוזרת</span></h1>
            <p className={styles.subtitle}>הדרכת הורים במפגשי אונליין (Zoom) או בקליניקה (<Link to="/parenting-guidance-ashdod" style={{ color: 'inherit', textDecoration: 'underline' }}>להדרכת הורים באשדוד</Link>): מזהים מה מפעיל את החיכוך, בונים גבולות ושגרה ובוחרים תגובות מעשיות שמתאימות לגיל הילד ולבית. בדרך כלל נפגשים עם ההורים, ובהתאם לצורך אפשר לשלב גם מפגש עם הילד.</p>
            <Link to={SITE_CONFIG.links.appointment} className={styles.ctaBtn}>{SERVICE_FACTS.appointmentCtaLabel}</Link>
            <p style={{ marginTop: '0.65rem', fontSize: '0.92rem', opacity: 0.92 }}>{SERVICE_FACTS.standardSummaryLine}</p>
          </div>
          <div className={styles.heroImageWrapper}>
            <img src="/images/shira-saharoni-about.webp" alt="שירה סהרוני" width="477" height="1024" fetchPriority="high" />
          </div>
        </div>
      </header>

      <section className={styles.segments}>
        <div className="container">
          <h2 style={{ marginBottom: '1.5rem' }}>הדרכת הורים מעשית — מגיל רך ועד גיל ההתבגרות</h2>
          <div className={styles.segmentGrid}>
            <div className={styles.segment}>
              <FiZap className={styles.icon} />
              <h3>ADHD ואתגרי קשב</h3>
              <p>
                נבין מה מקשה על הילד להתארגן, לווסת ולהתמיד, ונבנה תמיכה שמחזקת עצמאות ושומרת על הדימוי העצמי. להורים שמחפשים מענה מקומי וממוקד יותר, אפשר לקרוא על <Link to="/parenting-adhd-ashdod">הדרכת הורים ל-ADHD באשדוד</Link>.
              </p>
            </div>
            <div className={styles.segment}>
              <FiTarget className={styles.icon} />
              <h3>גבולות וסמכות הורית רגועה</h3>
              <p>איך להציב גבולות ברורים ועקביים מתוך סמכות הורית שקטה, ולהפחית מאבקי כוח ורגשות אשמה בסוף היום.</p>
            </div>
            <div className={styles.segment}>
              <FiSmile className={styles.icon} />
              <h3>יותר רגעים של שיתוף פעולה</h3>
              <p>נחפש שינויים קטנים שמפחיתים חיכוך ומאפשרים גם קשר, משחק ושיחה בתוך היום העמוס.</p>
            </div>
          </div>
          <p style={{ marginTop: '1.5rem' }}>
            ההדרכה מותאמת לשלב ההתפתחותי של הילדים — מהגיל הרך (שגרה, שינה, גמילה מחיתולים, גבולות והתפרצויות), דרך שנות בית הספר היסודי ועד הדרכת הורים למתבגרים — ומתקיימת באשדוד (נגיש גם למשפחות מאשקלון, גן יבנה והסביבה) או כהדרכת הורים אונליין בזום. למענה ממוקד יותר, אפשר לקרוא על <Link to="/parenting-guidance-early-childhood">הדרכת הורים לגיל הרך</Link> ועל <Link to="/parenting-adhd-ashdod">הדרכת הורים לילדים עם ADHD</Link>, וכן במדריכי האתר על <Link to="/blog/potty-training-toddlers">גמילה מטיטול</Link>, <Link to="/blog/stool-withholding-potty-training">התאפקות בגמילה</Link> ו<Link to="/blog/teen-parental-authority-psychological-reactance">סמכות הורית בגיל ההתבגרות</Link>.
          </p>
          <p>למשפחות מהאזור: <Link to="/parenting-guidance-gan-yavne-shfela">הדרכת הורים בגן יבנה ובשפלה</Link>. אם הקושי קשור במיוחד לרעש, שינויים או הצפה, קראו על <Link to="/highly-sensitive-child-parenting">הדרכת הורים לילד עם רגישות גבוהה והתקפי זעם</Link>.</p>
        </div>
      </section>

      <section className={styles.giftedCallout}>
        <div className="container">
          <div className={styles.giftedContent}>
            <span>תחום ליווי מרכזי</span>
            <h2>הדרכת הורים לילדים מחוננים</h2>
            <p>
              יכולת גבוהה יכולה להגיע לצד רגישות, פרפקציוניזם, שעמום, קושי חברתי או פער בין ההבנה של הילד לבין יכולת ההתארגנות והוויסות שלו. הליווי מחבר בין הצרכים של הילד, ההורות והמסגרת החינוכית.
            </p>
            <Link to="/services/gifted-parenting">לעמוד המלא על הורים לילדים מחוננים</Link>
          </div>
        </div>
      </section>

      <section className={styles.howItWorks}>
        <div className="container">
          <h2>איך נראה ליווי הורי אצלי?</h2>
          <div className={styles.processSteps}>
            <div className={styles.step}>
              <div className={styles.stepNum}>01</div>
              <h3>מכירים את השגרה</h3>
              <p>נבין באילו רגעים קשה במיוחד, מה קורה לפני העימות ואיך כל אחד מגיב.</p>
            </div>
            <div className={styles.step}>
              <div className={styles.stepNum}>02</div>
              <h3>בוחרים שינוי אחד</h3>
              <p>נבחר תגובה או הרגל שמתאימים לגיל הילד ולמציאות בבית, ונגדיר איך לנסות אותם.</p>
            </div>
            <div className={styles.step}>
              <div className={styles.stepNum}>03</div>
              <h3>בודקים ומדייקים</h3>
              <p>בפגישה הבאה נבדוק מה עזר, מה לא היה ישים ומה כדאי לשנות.</p>
            </div>
          </div>
        </div>
      </section>

      <section className={styles.howItWorks} aria-labelledby="parenting-online-heading">
        <div className="container">
          <h2 id="parenting-online-heading">איך מתקיימת הדרכת הורים אונליין בזום?</h2>
          <p>נפגשים עם אחד ההורים או שניהם, גם כשגרים מחוץ לאשדוד. בפגישה הראשונה מתארים רגע שחוזר בבית, למשל התארגנות בוקר עם ילד עם קשיי קשב, בוחרים תגובה אחת לתרגול ומבררים איך לבדוק אם היא עזרה. מומלץ להכין מקום שקט ופרטי ולפנות את זמן השיחה.</p>
          <p>המחיר ומשך הפגישה זהים לקליניקה: {SERVICE_FACTS.standardPrice}, {SERVICE_FACTS.standardDuration}. הדרכה אינה מחליפה אבחון או טיפול בילד. אפשר לקרוא <Link to="/faq/do-you-work-online">עוד על מפגש בזום</Link>, <Link to="/faq/parent-guidance-adhd-child">על ליווי הורים לילד עם ADHD</Link> או <Link to="/appointment">לבחור מועד לפגישה</Link>.</p>
        </div>
      </section>

      <section className={styles.specialization}>
        <div className="container">
          <div className={styles.specializationIntro}>
            <span>הדרכת הורים למתבגרים</span>
            <h2>איך שומרים על קשר עם מתבגר שנסגר?</h2>
            <p>
              כשהמתבגר זקוק ליותר עצמאות ופרטיות, אפשר לשמור על נוכחות הורית בלי להפוך כל שיחה למאבק. נבחן גבולות ברורים, דרכי פנייה שמזמינות שיח ואפשרויות לחזור לקשר אחרי עימות.
            </p>
            <p>
              <a href="https://me.health.gov.il/mental-health/therapy-rehabilitation/public-care/kids-and-teens/supporting-teenagers/" target="_blank" rel="noopener noreferrer">משרד הבריאות</a> מדגיש שבגיל ההתבגרות עצמאות היא צורך התפתחותי משמעותי, לצד חשיבותה של נוכחות הורית, שיחה פתוחה וגבולות שמוסברים היטב. בהדרכת הורים מתרגמים את העקרונות האלה לכללים ותגובות שמתאימים למשפחה ולמצבים שחוזרים בבית.
            </p>
          </div>
          <div className={styles.specializationGrid}>
            <article>
              <h3>שיחה וגבולות מותאמים</h3>
              <p>איך לשאול ולהתעניין בלי להישמע חוקרים, מה עדיין באחריות ההורים ואיפה נכון לתת מרחב ועצמאות.</p>
            </article>
            <article>
              <h3>מסכים, שגרה ואחריות</h3>
              <p>בניית כללים סביב שינה, לימודים ומסכים ללא מאבק יומיומי, לצד העברת אחריות הדרגתית למתבגר.</p>
            </article>
            <article>
              <h3>קונפליקטים והתרחקות</h3>
              <p>איך להגיב כשהמתבגר נסגר או מבקש מרחק, ואיך לחזור לשיחה מקרבת אחרי רגעי כעס או חיכוך.</p>
            </article>
          </div>
          <p style={{ marginTop: '1.5rem', color: 'var(--color-text-muted)', fontSize: '0.95rem' }}>
            <strong>מתי צריך מענה נוסף?</strong> אם יש מצוקה מתמשכת, שינוי חד בתפקוד, הסתגרות חריגה, חשש לפגיעה עצמית או קושי רגשי משמעותי, הדרכת הורים אינה תחליף להערכה או טיפול ישיר במתבגר. במצב כזה כדאי לפנות לגורם מתאים בבריאות הנפש או ברפואה.
          </p>
          <Link to="/blog/connecting-with-withdrawn-teenager" className={styles.specializationLink}>
            למאמר על התמודדות עם מתבגר שמסתגר בחדר ואיך לשמור על ערוץ תקשורת פתוח
          </Link>
        </div>
      </section>

      <section className={styles.boundaries}>
        <div className="container">
          <div className={styles.boundariesContent}>
            <h2>מתי כדאי לשלב גורם מקצועי נוסף?</h2>
            <p>הדרכת הורים אינה מחליפה אבחון או טיפול בילד. לפעמים נכון לשלב אותה עם מענה נוסף:</p>
            <ul className={styles.boundariesList}>
              <li>כאשר עולה צורך בבירור התפתחותי, רגשי, לימודי או רפואי.</li>
              <li>כאשר הילד או ההורים נמצאים במצוקה שדורשת טיפול ישיר ומותאם.</li>
            </ul>
            <p>למשפחות שכבר מתמודדות עם שינוי במבנה המשפחה, קיים באתר מידע נפרד על <Link to="/parenting-guidance-divorce">הדרכת הורים במצב זה</Link> ועל <Link to="/services/parenting-coordination">תיאום הורי</Link>. אלה אינם מוקד הליווי המתואר כאן; תיאום הורי מחייב בירור התאמה נפרד.</p>
          </div>
        </div>
      </section>

      <section className={styles.specialization}>
        <div className="container">
          <div className={styles.specializationIntro}>
            <span>תחום התמחות</span>
            <h2>הכנה לכיתה א' דרך בניית תפקודים ניהוליים</h2>
            <p>
              המעבר מהגן לבית הספר דורש יותר מהיכרות עם אותיות ומספרים. לילדים עם ADHD ולכל ילד שזקוק לכך נבנה יחד שגרת בוקר,
              הרגלי התארגנות, מעבר בין משימות, כלים לוויסות רגשי ודרך ברורה לשיתוף פעולה עם הצוות החינוכי.
            </p>
            <p>
              העבודה מכוונת לילד ולהוריו: בדרך כלל מתחילים עם ההורים ומכינים תרגול מעשי שיבוצע עם הילד בבית. כשזה מתאים למטרת התהליך, אפשר לשלב גם מפגש בהשתתפות הילד. יחד בונים תמיכה עקבית שאפשר לקיים לאורך זמן.
            </p>
          </div>
          <div className={styles.specializationGrid}>
            <article>
              <h3>מוכנות רגשית</h3>
              <p>הפחתת אי-ודאות, היכרות מוקדמת עם המסגרת ותרגול תגובות למצבים חדשים.</p>
            </article>
            <article>
              <h3>תפקודים ניהוליים</h3>
              <p>בניית רצף בוקר, ארגון ילקוט וציוד, מעבר בין משימות, התמודדות עם הסחות וחיזוק עצמאות.</p>
            </article>
            <article>
              <h3>שותפות עם בית הספר</h3>
              <p>הצגת הצרכים של הילד באופן חיובי ויצירת תקשורת יעילה עם הצוות החינוכי.</p>
            </article>
          </div>
          <Link to="/blog?category=הדרכת הורים&subcategory=הכנה לכיתה א' ו-ADHD" className={styles.specializationLink}>
            למאמרים על הכנה לכיתה א', תפקודים ניהוליים ו-ADHD
          </Link>
        </div>
      </section>

      <section className={styles.specialization} aria-labelledby="parenting-reading">
        <div className="container">
          <h2 id="parenting-reading">מדריכים להורים לפי המצב בבית</h2>
          <div className={styles.specializationGrid}>
            <article>
              <h3>למידה ועצמאות</h3>
              <p>אם הילד מחכה שנפתור עבורו כל משימה, נסו לתת זמן לניסיון עצמאי ואז רמז קצר. קראו על <Link to="/blog/productive-failure-parents-learning-resilience">למידה מתוך ניסיון וקושי</Link>, <Link to="/blog/ai-homework-independent-learning">שימוש בבינה מלאכותית בשיעורי בית</Link> ו<Link to="/blog/exam-anxiety-children-coping-tools">חשש ממבחנים</Link>.</p>
            </article>
            <article>
              <h3>גבולות בשגרה ובחוגים</h3>
              <p>כדאי לברר אם מדובר בעייפות, קושי או צורך בקשר לפני שמחליטים איך להגיב. קראו על <Link to="/blog/bedtime-delay-tactics-parenting-boundaries">דחיית שעת השינה</Link>, <Link to="/blog/child-quitting-sports-when-to-insist">רצון לפרוש מחוג ספורט</Link> ו<Link to="/blog/black-friday-kids-shopping-boundaries">גבולות בקניות</Link>.</p>
            </article>
            <article>
              <h3>סקרנות ושיתוף פעולה</h3>
              <p>הציעו לילד משימה בטוחה שיש בה בחירה והקשבה. קראו על <Link to="/blog/children-curiosity-learning-through-discovery">למידה דרך התנסות</Link> ועל <Link to="/blog/guidance-75a5ccf5-189">שיתוף פעולה ותקשורת בבית</Link>. כשמשתפים תמונות ברשת, אפשר להיעזר במדריך על <Link to="/blog/child-photo-consent-sharenting-family-privacy">שמירה על פרטיות הילדים וכיבוד בקשתם</Link>.</p>
            </article>
          </div>
        </div>
      </section>

      <OriginalLecture topic="family" />

      <ServiceFAQ category="הדרכת הורים" />

      <TherapistBio />

      <section className={styles.ctaArea}>
        <div className="container">
          <div className={styles.finalCall}>
            <h2>אפשר להתחיל ממה שקורה אצלכם השבוע</h2>
            <p>הפגישה הראשונה נועדה להבין את התמונה ולבחור מוקד מעשי להמשך. ההדרכה מתקיימת באשדוד או אונליין; אפשר להתחיל גם עם הורה אחד.</p>
            <p>פגישת הדרכת הורים אורכת 50 דקות ומחירה 500 ₪ כולל מע״מ, כפי שמופיע בדף <Link to="/parenting-guidance-ashdod">הדרכת הורים באשדוד</Link>. שינוי או ביטול עד 24 שעות לפני הפגישה — ללא חיוב. בביטול מאוחר או אי־הגעה עשוי לחול חיוב של מחיר הפגישה, בכפוף לדין ולתנאים שנמסרו מראש בעת ההזמנה.</p>
            <p>רעיון קטן שאפשר לנסות כבר השבוע: בחרו רגע קבוע של חיכוך — התארגנות בוקר או כיבוי מסכים — והגדירו מראש מה מצופה מהילד במשפט קצר וברור. לעוד רעיונות אפשר לעיין ב<Link to="/blog?category=הדרכת הורים">מאמרי הדרכת הורים</Link>.</p>
            <Link to={SITE_CONFIG.links.appointment} className={styles.btnPrimary}>בחירת מועד לפגישה</Link>
          </div>
        </div>
      </section>
    </div>
  );
};

export default ParentingGuidance;
