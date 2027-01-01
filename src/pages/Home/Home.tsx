import Footer from '../../components/Layout/Footer';
import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FiArrowLeft,
  FiCalendar,
  FiCheck,
  FiChevronDown,
  FiCompass,
  FiHeart,
  FiMapPin,
  FiMenu,
  FiMessageCircle,
  FiMonitor,
  FiShield,
  FiTrendingUp,
  FiUsers,
  FiX,
} from 'react-icons/fi';
import MetaTags from '../../components/SEO/MetaTags';
import SchemaOrg from '../../components/SEO/SchemaOrg';
import SignatureMark from '../../components/Signature/SignatureMark';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { PROFESSIONAL_IDENTITY } from '../../constants/professionalIdentity';
import { SERVICE_FACTS } from '../../data/serviceFacts';
import ContactSection from './ContactSection';
import BlogPreview from './BlogPreview';
import BrandRibbon from './BrandRibbon';
import styles from './Home.module.css';

const schemaData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "LocalBusiness",
      "@id": `${SITE_CONFIG.url}/#business`,
      "name": PROFESSIONAL_IDENTITY.businessName,
      "alternateName": PROFESSIONAL_IDENTITY.businessAlternateName,
      "url": SITE_CONFIG.url,
      "telephone": PROFESSIONAL_IDENTITY.telephone,
      "sameAs": PROFESSIONAL_IDENTITY.businessSameAs,
      "description": SITE_CONFIG.description,
      "areaServed": [
        {
          "@type": "City",
          "name": "אשדוד"
        },
        {
          "@type": "Country",
          "name": "ישראל"
        }
      ],
      "availableLanguage": "he",
      "address": {
        "@type": "PostalAddress",
        "addressLocality": "אשדוד",
        "addressCountry": "IL"
      },
      "knowsAbout": [
        "ייעוץ זוגי",
        "הדרכת הורים",
        "גישור",
        "ילדים מחוננים",
        "הכנה למסגרת מחוננים",
        "משפחות עולים",
        "תושבים חוזרים",
        "זוגיות ברילוקיישן",
        "הכנה לנישואים",
        "השנה הראשונה לנישואים",
        "רווקות מאוחרת",
        "מציאת זוגיות",
        "דייטים",
        "ADHD",
        "תקשורת בזוגיות",
        "חינוך פיננסי",
        "ניהול תקציב משפחתי",
        "הורות משותפת",
        "תיאום הורי"
      ],
      "makesOffer": [
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "@id": `${SITE_CONFIG.url}/services/premarital-first-year#service`,
            "name": "ייעוץ זוגי לפני חתונה והכנה לנישואים",
            "url": `${SITE_CONFIG.url}/services/premarital-first-year`,
            "description": "פגישות הכנה זוגיות סביב כסף, בית, משפחות, אינטימיות, חלוקת אחריות ותקשורת."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ייעוץ זוגי לעולים ולזוגות ברילוקיישן",
            "url": `${SITE_CONFIG.url}/services/couples-aliyah-relocation`,
            "description": "ייעוץ זוגי לפני מעבר מדינה, בתקופת ההסתגלות ולאחר החזרה."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ייעוץ במצבי רווקות מאוחרת",
            "url": `${SITE_CONFIG.url}/services/late-singleness`,
            "description": "ייעוץ אישי סביב שחיקה, לחץ מהסביבה, בדידות ודפוסים חוזרים."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ליווי למציאת זוגיות",
            "url": `${SITE_CONFIG.url}/services/finding-relationship`,
            "description": "ליווי אישי סביב היכרויות, בחירת קשר, תקשורת, גבולות ובניית קשר."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ליווי כלכלי לזוגות ומשפחות",
            "url": `${SITE_CONFIG.url}/services/family-financial-guidance`,
            "description": "חינוך פיננסי, שיחה זוגית על כסף, תקציב משפחתי והסכמות להתנהלות הבית."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ייעוץ זוגי",
            "url": `${SITE_CONFIG.url}/services/couples`,
            "description": "ייעוץ זוגי לשיפור תקשורת, התמודדות עם משברים וחיזוק הקשר."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "הדרכת הורים",
            "url": `${SITE_CONFIG.url}/services/parenting`,
            "description": "הדרכה להורים לילדים מחוננים ולילדים עם ADHD, כולל מעברים חינוכיים ותפקודים ניהוליים."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "גישור",
            "url": `${SITE_CONFIG.url}/services/mediation`,
            "description": "גישור לבני זוג, משפחות, הורים, שכנים ושותפים לצורך בניית הסכמות מעשיות."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "תיאום הורי",
            "url": `${SITE_CONFIG.url}/services/parenting-coordination`,
            "description": "מידע ובירור התאמה לתיאום הורי עבור הורים פרודים או גרושים עם מחלוקות מתמשכות סביב הילדים."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "הנחיית הורים לילדים מחוננים",
            "url": `${SITE_CONFIG.url}/services/gifted-parenting`,
            "description": "הנחיית הורים סביב מחוננות, רגישות, שייכות, תפקודים ניהוליים והכנה למסגרת מחוננים."
          }
        },
        {
          "@type": "Offer",
          "itemOffered": {
            "@type": "Service",
            "name": "ליווי משפחות עולים ותושבים חוזרים",
            "url": `${SITE_CONFIG.url}/services/aliyah-families`,
            "description": "ייעוץ זוגי והנחיית הורים למשפחות בתקופת עלייה לישראל או חזרה אליה."
          }
        }
      ],
      "image": `${SITE_CONFIG.url}/images/shira-saharoni-about.webp`,
      "priceRange": "$$",
      "potentialAction": {
        "@type": "ReserveAction",
        "target": {
          "@type": "EntryPoint",
          "urlTemplate": `${SITE_CONFIG.url}/appointment`,
          "inLanguage": "he"
        }
      }
    },
    {
      "@type": "WebSite",
      "@id": `${SITE_CONFIG.url}/#website`,
      "url": SITE_CONFIG.url,
      "name": SITE_CONFIG.title,
      "description": SITE_CONFIG.description,
      "publisher": {
        "@id": `${SITE_CONFIG.url}/#business`
      },
      "inLanguage": "he"
    },
    {
      "@type": "Person",
      "@id": `${SITE_CONFIG.url}/#shira`,
      "name": SITE_CONFIG.author,
      "alternateName": "Shira Saharoni",
      "sameAs": PROFESSIONAL_IDENTITY.sameAs,
      "url": `${SITE_CONFIG.url}/about`,
      "image": `${SITE_CONFIG.url}/images/shira-saharoni.webp`,
      "jobTitle": [
        "יועצת זוגית",
        "מנחת הורים",
        "מגשרת מוסמכת"
      ],
      "worksFor": {
        "@id": `${SITE_CONFIG.url}/#business`
      },
      "knowsAbout": [
        "ייעוץ זוגי",
        "הנחיית הורים",
        "גישור",
        "ילדים מחוננים",
        "תפקודים ניהוליים",
        "משפחות עולים ותושבים חוזרים",
        "זוגיות בעלייה וברילוקיישן",
        "הכנה לנישואים והשנה הראשונה",
        "רווקות מאוחרת",
        "מציאת זוגיות"
      ]
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}#breadcrumb`,
      "itemListElement": [
        {
          "@type": "ListItem",
          "position": 1,
          "name": "עמוד הבית",
          "item": SITE_CONFIG.url
        }
      ]
    }
  ]
};

const services = [
  {
    title: 'ייעוץ זוגי',
    description: 'כשהשיחות מסתיימות שוב באותו מקום, נלמד לזהות את הדפוס וליצור דרך חדשה להיפגש.',
    link: '/services/couples',
    icon: FiHeart,
    accent: 'rose',
    tags: ['תקשורת', 'קרבה', 'אמון'],
  },
  {
    title: 'הדרכת הורים',
    description: 'גבולות ושגרה שנשענים על הבנה וקשר — גם בתקופות עמוסות, רגישות ומבלבלות.',
    link: '/services/parenting',
    icon: FiUsers,
    accent: 'sage',
    tags: ['גבולות', 'שגרה', 'וויסות'],
  },
  {
    title: 'גישור',
    description: 'מרחב ענייני לניהול מחלוקת, הפחתת המתח וניסוח הסכמות שאפשר באמת לקיים.',
    link: '/services/mediation',
    icon: FiCompass,
    accent: 'sand',
    tags: ['הקשבה', 'הסכמות', 'בהירות'],
  },
  {
    title: 'תיאום הורי',
    description: 'כשהפרידה מאחור אבל המחלוקות סביב הילדים נמשכות — מידע וכלים לבירור התאמה לתהליך תיאום הורי.',
    link: '/services/parenting-coordination',
    icon: FiMessageCircle,
    accent: 'sage',
    tags: ['הורות משותפת', 'פרידה', 'תקשורת'],
  },
  {
    title: 'ליווי כלכלי לזוגות ומשפחות',
    description: 'עושים סדר בכסף ובשיח סביבו — תקציב משפחתי, חינוך פיננסי והסכמות זוגיות שמתאימות לחיים בבית.',
    link: '/services/family-financial-guidance',
    icon: FiTrendingUp,
    accent: 'sage',
    tags: ['שיחה על כסף', 'תקציב משפחתי', 'חינוך פיננסי'],
  },
];

const focusAreas = [
  'זוגיות בתקופות של ריחוק ושחיקה',
  'הורות לילדים מחוננים וילדים עם ADHD',
  'הכנה לנישואים והשנה הראשונה',
  'כסף וזוגיות, תקציב משפחתי וחינוך פיננסי',
  'משפחות בעלייה, בחזרה לישראל וברילוקיישן',
  'רווקות מאוחרת וליווי למציאת זוגיות',
];

const process = [
  {
    number: '01',
    title: 'מתחילים במה שקורה עכשיו',
    text: 'ממפים יחד את הקושי, את הרגעים שבהם הוא מופיע ואת השינוי שהכי חשוב לכם להרגיש.',
  },
  {
    number: '02',
    title: 'מבינים את הדפוס',
    text: 'מזהים מה מפעיל אתכם, מה משמר את התקיעות ואיפה אפשר לייצר תגובה חדשה.',
  },
  {
    number: '03',
    title: 'מתרגלים דרך אחרת',
    text: 'יוצאים מהפגישה עם כיוון ברור וכלים שאפשר לנסות בבית, בקצב שמתאים לכם.',
  },
];

const situations = [
  {
    title: 'זוג עם קשיי תקשורת',
    text: 'כשהשיחות הופכות לוויכוחים שחוזרים על עצמם, או כשיש תחושה ש"אין עם מי לדבר" והמרחק רק הולך וגדל.',
  },
  {
    title: 'זוג במשבר או אחרי פגיעה באמון',
    text: 'כשאירוע משמעותי, משבר אמון או תקופה מתוחה מטלטלים את הקשר וקשה למצוא יחד דרך קדימה.',
  },
  {
    title: 'זוג שחווה שחיקה והתרחקות',
    text: 'כשיש בדידות בתוך הזוגיות, ירידה באינטימיות או שגרה עמוסה שמרחיקה במקום לחבר.',
  },
  {
    title: 'משפחה בתקופת שינוי או אתגרי הורות',
    text: 'כשהורות, מעבר או פערים בגישות החינוך יוצרים עומס בבית, וקשה למצוא שוב דרך משותפת.',
  },
];

const testimonials = [
  {
    text: 'הגענו לשירה בשיא המשבר. היא עזרה לנו להוריד את גובה הלהבות ולדבר בפעם הראשונה מזה שנים.',
    author: 'א׳ ו־מ׳, אשדוד',
    type: 'ייעוץ זוגי',
  },
  {
    text: 'הדרכת ההורים עזרה לנו להבין טוב יותר את הקושי של הבן שלנו ולבנות שגרה רגועה וברורה יותר.',
    author: 'משפחת ל׳, גן יבנה',
    type: 'הדרכת הורים',
  },
  {
    text: 'הרגישות והכלים המעשיים נתנו לנו דרך להתחיל להתקרב מחדש.',
    author: 'ד׳ ס׳, דרום',
    type: 'ליווי זוגי',
  },
];

const ScrollProgress = () => {
  return <div className={styles.scrollProgress} aria-hidden="true" />;
};

const InteractiveHeroVisual = () => {
  const handlePointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.pointerType === 'touch') return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    event.currentTarget.style.setProperty('--tilt-x', `${(0.5 - y) * 5}deg`);
    event.currentTarget.style.setProperty('--tilt-y', `${(x - 0.5) * 7}deg`);
    event.currentTarget.style.setProperty('--glow-x', `${x * 100}%`);
    event.currentTarget.style.setProperty('--glow-y', `${y * 100}%`);
  };

  const resetTilt = (event: React.PointerEvent<HTMLDivElement>) => {
    event.currentTarget.style.removeProperty('--tilt-x');
    event.currentTarget.style.removeProperty('--tilt-y');
    event.currentTarget.style.removeProperty('--glow-x');
    event.currentTarget.style.removeProperty('--glow-y');
  };

  return (
    <div className={styles.heroVisualStage}>
      <div
        className={styles.heroVisual}
        onPointerMove={handlePointerMove}
        onPointerLeave={resetTilt}
      >
        <div className={styles.imageFrame}>
          <img
            src="/images/shira-saharoni.webp"
            alt="שירה סהרוני, יועצת זוגית, מנחת הורים ומגשרת"
            width="477"
            height="1024"
            fetchPriority="high"
          />
          <div className={styles.imageWash} />
          <span className={styles.visualReflection} aria-hidden="true" />
        </div>
        <div className={styles.glassNote}>
          <span className={styles.noteIcon}><FiHeart aria-hidden="true" /></span>
          <p>
            <strong>יועצת זוגית ומנחת הורים</strong>
          </p>
        </div>
      </div>
      <span className={styles.visualHalo} aria-hidden="true" />
    </div>
  );
};

const Home: React.FC = () => {
  const [menuOpen, setMenuOpen] = useState(false);
  const [showQuickDock, setShowQuickDock] = useState(false);
  const heroActionsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const target = heroActionsRef.current;
    if (!target || typeof IntersectionObserver === 'undefined') return undefined;

    const observer = new IntersectionObserver(
      ([entry]) => {
        setShowQuickDock(!entry.isIntersecting && entry.boundingClientRect.bottom < 0);
      },
      { threshold: 0 },
    );
    observer.observe(target);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false);
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [menuOpen]);

  return (
    <div className={styles.page} dir="rtl">
      <MetaTags
        canonical={SITE_CONFIG.url}
        title="ייעוץ זוגי והדרכת הורים באשדוד ובאונליין | שירה סהרוני"
        description={SITE_CONFIG.description}
      />
      <SchemaOrg data={schemaData} />
      <ScrollProgress />

      <div className={styles.ambient} aria-hidden="true">
        <span className={styles.orbOne} />
        <span className={styles.orbTwo} />
        <span className={styles.gridTexture} />
      </div>

      <header className={styles.header}>
        <div className={styles.headerInner}>
          <a href="#top" className={styles.brand} aria-label="שירה סהרוני — לראש העמוד">
            <span className={styles.brandMark}>ש</span>
            <span>
              <strong>שירה סהרוני</strong>
              <small>ייעוץ זוגי, הדרכת הורים וגישור</small>
            </span>
          </a>

          <nav className={styles.desktopNav} aria-label="ניווט ראשי">
            <Link to="/services">כל השירותים</Link>
            <a href="#about">קצת עליי</a>
            <Link to="/about">אודות שירה</Link>
            <a href="#process">איך זה עובד</a>
            <Link to="/blog">מאמרים</Link>
          </nav>

          <div className={styles.headerActions}>
            <Link to={SITE_CONFIG.links.appointment} className={styles.headerCta}>
              {SERVICE_FACTS.appointmentCtaLabel}
              <FiArrowLeft aria-hidden="true" />
            </Link>
            <button
              type="button"
              className={styles.menuButton}
              aria-label={menuOpen ? 'סגירת תפריט' : 'פתיחת תפריט'}
              aria-expanded={menuOpen}
              aria-controls="main-mobile-menu"
              onClick={() => setMenuOpen((open) => !open)}
            >
              {menuOpen ? <FiX aria-hidden="true" /> : <FiMenu aria-hidden="true" />}
            </button>
          </div>
        </div>

        {menuOpen && (
          <nav id="main-mobile-menu" className={styles.mobileNav} aria-label="ניווט ראשי">
            <Link to="/services" onClick={() => setMenuOpen(false)}>כל השירותים</Link>
            <a href="#about" onClick={() => setMenuOpen(false)}>קצת עליי</a>
            <Link to="/about" onClick={() => setMenuOpen(false)}>אודות שירה</Link>
            <a href="#process" onClick={() => setMenuOpen(false)}>איך זה עובד</a>
            <Link to="/blog" onClick={() => setMenuOpen(false)}>מאמרים</Link>
            <Link to="/tools" onClick={() => setMenuOpen(false)}>מעבדת הקשר</Link>
            <Link to={SITE_CONFIG.links.appointment} onClick={() => setMenuOpen(false)}>{SERVICE_FACTS.appointmentCtaLabel}</Link>
          </nav>
        )}
      </header>

      <main id="main-content" className={styles.main}>
        <section id="top" className={styles.hero}>
          <div className={styles.heroCopy}>
            <div className={styles.eyebrow}>
              <span className={styles.pulse} aria-hidden="true" />
              פגישות {SERVICE_FACTS.locationShort}
            </div>
            <h1>
              ייעוץ זוגי והדרכת הורים
              <span> באשדוד ובאונליין</span>
            </h1>
            <p className={styles.heroLead}><strong>אפשר לבחור לבנות את הקשר אחרת. יחד.</strong></p>
            <p className={styles.heroLead}>
              אני שירה סהרוני — יועצת זוגית, מנחת הורים ומגשרת מוסמכת {SERVICE_FACTS.locationShort}.
              אני מלווה זוגות והורים כשהתקשורת נתקעת, הקונפליקטים חוזרים או הבית עובר שינוי, כדי לזהות את הדפוס ולבחור צעדים מעשיים.
            </p>
            <div ref={heroActionsRef} className={styles.heroActions}>
              <Link to={SITE_CONFIG.links.appointment} className={styles.primaryCta}>
                <FiCalendar aria-hidden="true" />
                {SERVICE_FACTS.appointmentCtaLabel}
              </Link>
              <a href="#services" className={styles.secondaryCta}>
                למצוא את הליווי המתאים
                <FiChevronDown aria-hidden="true" />
              </a>
            </div>
            <p className={styles.heroTerms}>{SERVICE_FACTS.standardSummaryLine}</p>
            <a href={SITE_CONFIG.links.whatsapp} className={styles.heroWhatsapp}>
              <FiMessageCircle aria-hidden="true" />
              יש לכם שאלה לפני שקובעים? כתבו לי ב־WhatsApp
              <FiArrowLeft aria-hidden="true" />
            </a>
            <div className={styles.trustRow} aria-label="פרטי השירות">
              <span><FiMapPin aria-hidden="true" /> {SERVICE_FACTS.locationShort}</span>
              <span><FiMonitor aria-hidden="true" /> ייעוץ זוגי, הדרכת הורים וגישור</span>
              <span><FiShield aria-hidden="true" /> מרחב אישי ומכבד</span>
            </div>
          </div>

          <InteractiveHeroVisual />
        </section>

        <section className={styles.signalBar} aria-label="תחומי העיסוק של שירה">
          <span>ייעוץ זוגי</span>
          <i aria-hidden="true" />
          <span>הדרכת הורים</span>
          <i aria-hidden="true" />
          <span>גישור</span>
          <i aria-hidden="true" />
          <span>ליווי בתקופות מעבר</span>
        </section>

        <section id="services" className={`${styles.section} ${styles.revealSection}`}>
          <div className={styles.sectionHeading}>
            <span className={styles.kicker}>לא צריך לדעת מראש מה הכותרת המדויקת לקושי.</span>
            <h2>מתחילים מהמקום שבו<br />הקשר מבקש שינוי.</h2>
            <p>אפשר להתחיל מהנושא שהכי מעסיק אתכם עכשיו. את החיבורים בין הדברים נבין יחד.</p>
          </div>

          <div className={styles.serviceGrid}>
            {services.map(({ title, description, link, icon: Icon, accent, tags }, index) => (
              <Link
                to={link}
                className={`${styles.serviceCard} ${styles[accent]} ${index === services.length - 1 ? styles.secondaryService : styles.primaryService}`}
                key={title}
                style={{ '--delay': `${index * 90}ms` } as React.CSSProperties}
              >
                <span className={styles.serviceIcon}><Icon aria-hidden="true" /></span>
                <span
                  className={styles.serviceIndex}
                  data-index={`0${index + 1}`}
                  aria-hidden="true"
                />
                <h3>{title}</h3>
                <p>{description}</p>
                <span className={styles.serviceTags} aria-label={`נושאים מרכזיים ב${title}`}>
                  {tags.map((tag) => <small key={tag}>{tag}</small>)}
                </span>
                <span className={styles.cardLink}>
                  לקריאה נוספת
                  <FiArrowLeft aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
        </section>

        <section id="situations" className={`${styles.section} ${styles.processSection} ${styles.revealSection}`}>
          <div className={styles.sectionHeading}>
            <span className={styles.kicker}>מצבים בהם ייעוץ יכול לעזור</span>
            <h2>מתי כדאי לפנות לייעוץ?</h2>
            <p>זוגות והורים פונים לליווי כשהדרכים המוכרות מפסיקות לעבוד, כשהמתח בבית גובר או כשהמשפחה עוברת שינוי. יחד נברר מה חוזר על עצמו ונבחר צעד מעשי שמתאים לכם.</p>
          </div>
          <div className={styles.processGrid}>
            {situations.map((item, idx) => (
              <article
                className={styles.processCard}
                key={item.title}
                style={{ '--process-delay': `${idx * 65}ms` } as React.CSSProperties}
              >
                <span className={styles.processNumber}>{(idx + 1).toString().padStart(2, '0')}</span>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className={`${styles.section} ${styles.trustSection} ${styles.revealSection}`}>
          <div className={styles.trustHeading}>
            <span className={styles.kicker}>אמון נבנה בחוויה</span>
            <h2>מה משתנה כשמצליחים לדבר אחרת</h2>
            <p>הפרטים המזהים הושמטו כדי לשמור על פרטיות הפונים.</p>
          </div>
          <div className={styles.quoteGrid}>
            {testimonials.map((testimonial, index) => (
              <blockquote
                className={`${styles.quoteCard} ${index === 0 ? styles.featuredQuote : ''}`}
                key={testimonial.author}
              >
                <span className={styles.quoteType}>{testimonial.type}</span>
                <FiMessageCircle aria-hidden="true" />
                <p>“{testimonial.text}”</p>
                <footer>{testimonial.author}</footer>
              </blockquote>
            ))}
          </div>
        </section>

        <section id="about" className={`${styles.section} ${styles.aboutSection} ${styles.revealSection}`}>
          <div className={styles.aboutVisual}>
            <div className={styles.aboutImage}>
              <img
                src="/images/shira-saharoni-about.webp"
                alt="שירה סהרוני, יועצת זוגית ומנחת הורים"
                width="477"
                height="1024"
                loading="lazy"
              />
            </div>
            <div className={styles.aboutQuote}>
              <FiMessageCircle aria-hidden="true" />
              <p><strong>יש דרך לדבר.</strong><br />גם כשכבר קשה לשמוע.</p>
            </div>
          </div>

          <div className={styles.aboutCopy}>
            <span className={styles.kicker}>נעים מאוד, שירה</span>
            <h2>מקצועיות שמחזיקה את המורכבות, ושיחה שנשארת אנושית</h2>
            <p className={styles.aboutLead}>
              בעבודה שלי אני מחברת בין השיח הזוגי, ההורות וההסכמות שמחזיקות את הבית.
              קושי שנראה נקודתי עשוי להיות קשור גם לעומס, למעבר או לדפוס שחוזר במשפחה.
              יחד ננסה להבין את התמונה הרחבה ולבחור צעדים שמתאימים לחיים שלכם.
            </p>
            <p>
              יחד נפרק מצבים שנראים מסובכים, נזהה את הדפוסים שחוזרים
              ונבנה אפשרות אחרת — רגישה, בהירה ומותאמת למשפחה שלכם.
            </p>
            <ul className={styles.focusList}>
              {focusAreas.map((area) => (
                <li key={area}><FiCheck aria-hidden="true" />{area}</li>
              ))}
            </ul>
            <aside className={styles.professionalProfile} aria-label="הכשרה מקצועית">
              <span>רקע והכשרה מקצועית</span>
              <p>
                העשייה שלי נשענת על הכשרה בייעוץ זוגי ומשפחתי, בהנחיית הורים
                קבוצתית ופרטנית, עם מקום מרכזי למשפחות לילדים עם ADHD, ובגישור.
              </p>
              <small>
                פרטים על מוסדות הלימוד ועל כתיבה מקצועית שפורסמה מחוץ לאתר מופיעים ב<Link to="/about">דף האודות</Link>.
              </small>
            </aside>
            <SignatureMark tone="homeAbout" animated className={styles.aboutSignature} />
            <div style={{ display: 'flex', gap: '1.5rem', flexWrap: 'wrap' }}>
              <Link to="/about" className={styles.textLink}>
                עוד עליי ועל אופן העבודה
                <FiArrowLeft aria-hidden="true" />
              </Link>
              <Link to="/lectures" className={styles.textLink}>
                צפו בהרצאות ובסדנאות
                <FiArrowLeft aria-hidden="true" />
              </Link>
            </div>
            <p className={styles.legalBackground}>רקע נוסף: עורכת דין בהכשרתי. במסגרת הגישור איני מנסחת הסכמים משפטיים או מעניקה ייעוץ וייצוג משפטיים.</p>
          </div>
        </section>

        <section id="process" className={`${styles.section} ${styles.processSection} ${styles.revealSection}`}>
          <div className={styles.sectionHeading}>
            <span className={styles.kicker}>איך מתחילים</span>
            <h2>בהירות לפני הכול.</h2>
            <p>לא צריך להגיע עם ניסוח מדויק. מתחילים ממה שקשה עכשיו ומתקדמים צעד אחר צעד.</p>
          </div>
          <div className={styles.processGrid}>
            {process.map((step) => (
              <article
                className={styles.processCard}
                key={step.number}
                style={{ '--process-delay': `${Number(step.number) * 65}ms` } as React.CSSProperties}
              >
                <span className={styles.processNumber}>{step.number}</span>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </article>
            ))}
          </div>
        </section>


        <section id="faq" className={`${styles.section} ${styles.faqSection} ${styles.revealSection}`}>
          <div className={styles.sectionHeading}>
            <span className={styles.kicker}>שאלות נפוצות</span>
            <h2>מידע נוסף שכדאי לדעת.</h2>
            <p>אם השאלה שלכם לא מופיעה כאן, אפשר תמיד לפנות אליי ישירות לבירור.</p>
          </div>
          <div className={styles.faqGrid}>
            <article className={styles.faqCard}>
              <h3 className={styles.faqQuestion}>האם ייעוץ זוגי מתאים רק לזוגות במשבר?</h3>
              <p className={styles.faqAnswer}>לא. גם זוגות שרוצים לחזק את הקשר, לשפר את התקשורת ביניהם או לעבור יחד תקופה מאתגרת, מוזמנים להגיע. המפגשים יכולים להעניק כלים נוספים להתמודדות משותפת עם השגרה והאתגרים.</p>
            </article>
            <article className={styles.faqCard}>
              <h3 className={styles.faqQuestion}>מה עושים אם בן או בת הזוג לא רוצים להגיע לייעוץ?</h3>
              <p className={styles.faqAnswer}>אפשר וכדאי להתחיל לבד. פעמים רבות, מספיק שצד אחד עושה שינוי בדרך שבה הוא מגיב או מתקשר כדי לייצר תנועה חדשה בקשר. בנוסף, ההתחלה של אחד מבני הזוג מעודדת לא פעם את הצד השני להצטרף בהמשך.</p>
            </article>
            <article className={styles.faqCard}>
              <h3 className={styles.faqQuestion}>האם הדרכת הורים מתקיימת עם הילדים?</h3>
              <p className={styles.faqAnswer}>בדרך כלל ההדרכה מיועדת להורים, אך בהתאם לגיל הילד ולמטרת הליווי אפשר לשלב גם מפגש בהשתתפותו. נבחן יחד מה נכון לכל משפחה.</p>
            </article>
            <article className={styles.faqCard}>
              <h3 className={styles.faqQuestion}>האם ניתן לקיים פגישות מרחוק (אונליין)?</h3>
              <p className={styles.faqAnswer}>כן. חלק מהפגישות יכולות להתקיים באונליין, בהתאם לנוחות ולהעדפה שלכם. ניתן לשלב בין מפגשים בקליניקה למפגשים מקוונים.</p>
            </article>
          </div>
        </section>

        <section className="container" aria-labelledby="kesher-lab-home-title" style={{paddingBlock:'2.5rem'}}>
          <h2 id="kesher-lab-home-title">מעבדת הקשר</h2>
          <p>תרגול אינטראקטיבי למצבים מוכרים בזוגיות. אפשר לנסות דרך נוספת להגיב, ללא הרשמה.</p>
          <Link to="/tools">לכלים של מעבדת הקשר ←</Link>
          <BrandRibbon />
        </section>
        <BlogPreview />

        <ContactSection />
      </main>

      {showQuickDock && (
        <aside
          className={styles.quickDock}
          aria-label="אפשרויות ליצירת קשר"
        >
          <span className={styles.quickDockLabel}>אפשר להתחיל בדרך שנוחה לכם</span>
          <Link to={SITE_CONFIG.links.appointment}>
            <FiCalendar aria-hidden="true" />
            <span>פגישה</span>
          </Link>
          <a href={SITE_CONFIG.links.whatsapp}>
            <FiMessageCircle aria-hidden="true" />
            <span>WhatsApp</span>
          </a>
        </aside>
      )}

      <Footer />
    </div>
  );
};

export default Home;