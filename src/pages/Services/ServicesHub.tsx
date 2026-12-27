import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import SchemaOrg from '../../components/SEO/SchemaOrg';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { SERVICE_FACTS } from '../../data/serviceFacts';
import styles from './ServicesHub.module.css';

const groups = [
  { title: 'זוגיות וקשר', description: 'ליווי במעברים, במשברים ובבניית תקשורת וקרבה.', links: [
    ['ייעוץ זוגי ואונליין', '/services/couples'], ['הכנה לנישואים והשנה הראשונה', '/services/premarital-first-year'], ['התמודדות עם משבר זוגי', '/services/couples/crisis'], ['ייעוץ לפני פרידה', '/services/couples/before-separation'], ['אחרי בגידה', '/couples-counseling-after-infidelity'], ['זוגיות וקשב', '/couples-adhd'], ['זוגיות בפרק ב׳', '/couples-second-chapter'],
  ] },
  { title: 'הורות ומשפחה', description: 'כלים מעשיים לשגרה, גבולות ויחסים בבית.', links: [
    ['הדרכת הורים', '/services/parenting'], ['הורות לילדים מחוננים', '/services/gifted-parenting'], ['הורות בגיל הרך', '/parenting-guidance-early-childhood'], ['הדרכת הורים סביב גירושין', '/parenting-guidance-divorce'],
  ] },
  { title: 'גישור ותיאום הורי', description: 'בירור מחלוקות, בניית הסכמות ושמירה על התקשורת ההורית.', links: [
    ['גישור זוגי ומשפחתי', '/services/mediation'], ['תיאום הורי – בירור התאמה', '/services/parenting-coordination'],
  ] },
  { title: 'רווקות והיכרויות', description: 'ליווי אישי בבחירת קשר, בגבולות ובהתמודדות עם שחיקה.', links: [
    ['ייעוץ במצבי רווקות מאוחרת', '/services/late-singleness'], ['ליווי למציאת זוגיות', '/services/finding-relationship'],
  ] },
  { title: 'עלייה ורילוקיישן', description: 'ליווי זוגי והורי סביב מעבר מדינה ושינויים במשפחה.', links: [
    ['ייעוץ זוגי ברילוקיישן', '/services/couples-aliyah-relocation'], ['משפחות עולים ותושבים חוזרים', '/services/aliyah-families'],
  ] },
  { title: 'כלכלת המשפחה', description: 'שיחות על כסף, תכנון וחלוקת אחריות.', links: [
    ['ליווי כלכלי לזוגות ומשפחות', '/services/family-financial-guidance'], ['מדריכים על כסף וזוגיות', '/blog/category/family-finances'],
  ] },
];
const local = [
  ['ייעוץ זוגי באשדוד', '/couples-counseling-ashdod'], ['הדרכת הורים באשדוד', '/parenting-guidance-ashdod'], ['גישור זוגי באשדוד', '/couples-mediation-ashdod'], ['הדרכת הורים וקשב באשדוד', '/parenting-adhd-ashdod'],
];
export default function ServicesHub() {
  const url = SITE_CONFIG.url + '/services';
  const image = '/images/shira-saharoni-about.webp';
  const schemaData = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'CollectionPage',
        '@id': `${url}#webpage`,
        url,
        name: 'כל השירותים – ייעוץ זוגי, הדרכת הורים וגישור',
        description: 'הכירו את שירותי שירה סהרוני: ייעוץ זוגי, הדרכת הורים, גישור, תיאום הורי וליווי במעברי חיים. פגישות באשדוד ובאונליין בהתאם לשירות.',
        inLanguage: 'he-IL',
        isPartOf: { '@id': `${SITE_CONFIG.url}/#website` },
        about: { '@type': 'LocalBusiness', '@id': `${SITE_CONFIG.url}/#business` },
        publisher: { '@type': 'LocalBusiness', '@id': `${SITE_CONFIG.url}/#business` },
        author: { '@type': 'Person', '@id': `${SITE_CONFIG.url}/#shira` },
        mainEntity: { '@id': `${url}#catalog` },
      },
      {
        '@type': 'OfferCatalog',
        '@id': `${url}#catalog`,
        name: 'שירותי קשר – ייעוץ זוגי, הדרכת הורים וגישור',
        url,
        provider: { '@type': 'LocalBusiness', '@id': `${SITE_CONFIG.url}/#business` },
        itemListElement: groups.map((group) => ({
          '@type': 'OfferCatalog',
          name: group.title,
          description: group.description,
          itemListElement: group.links.map(([name, path]) => ({
            '@type': 'Offer',
            itemOffered: {
              '@type': 'Service',
              name,
              url: `${SITE_CONFIG.url}${path}`,
              provider: { '@type': 'LocalBusiness', '@id': `${SITE_CONFIG.url}/#business` },
            },
          })),
        })),
      },
      {
        '@type': 'BreadcrumbList',
        '@id': `${url}#breadcrumb`,
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'דף הבית', item: SITE_CONFIG.url },
          { '@type': 'ListItem', position: 2, name: 'כל השירותים', item: url },
        ],
      },
    ],
  };
  return <div className={styles.page} dir="rtl">
    <MetaTags title="כל השירותים – ייעוץ זוגי, הדרכת הורים וגישור" description="הכירו את שירותי שירה סהרוני: ייעוץ זוגי, הדרכת הורים, גישור, תיאום הורי וליווי במעברי חיים. פגישות באשדוד ובאונליין בהתאם לשירות." canonical={url} image={image} />
    <SchemaOrg data={schemaData} />
    <div className="container">
      <nav className={styles.crumb} aria-label="נתיב ניווט"><Link to="/">דף הבית</Link><span aria-hidden="true"> / </span><span aria-current="page">כל השירותים</span></nav>
      <section className={styles.hero}>
        <div><span className={styles.eyebrow}>קשר | שירה סהרוני</span><h1>ייעוץ זוגי, הדרכת הורים וגישור – לבחור את הליווי המתאים</h1><p>כשהקשר, ההורות או השגרה משתנים, לא תמיד ברור מאיפה להתחיל. כאן אפשר להכיר את תחומי הליווי, להבין במה כל שירות עוסק ולבחור את הצעד המתאים לכם. מפגשים באשדוד ובאונליין בהתאם לסוג השירות.</p>
        <div className={styles.actions}><Link className={styles.primary} to={SITE_CONFIG.links.appointment}>{SERVICE_FACTS.appointmentCtaLabel}</Link><a className={styles.secondary} href={SITE_CONFIG.links.whatsapp}>יש לכם שאלה? כתבו ב־WhatsApp</a></div><p className={styles.terms}>{SERVICE_FACTS.standardSummaryLine}</p></div>
        <img className={styles.portrait} src={image} alt="שירה סהרוני, יועצת זוגית ומנחת הורים" width="477" height="1024" fetchPriority="high" />
      </section>
      <section aria-labelledby="services-heading"><h2 id="services-heading">איך אפשר לעזור לכם?</h2><div className={styles.grid}>{groups.map(group => <article key={group.title} className={styles.card}><h3>{group.title}</h3><p>{group.description}</p><ul>{group.links.map(([name,path]) => <li key={path}><Link to={path}>{name}</Link></li>)}</ul></article>)}</div></section>
      <section className={styles.local}><h2>מפגשים באשדוד ובאונליין</h2><p>אם אתם מחפשים ליווי באזור אשדוד, כאן תמצאו מידע ממוקד. אפשר גם לברר התאמה למפגש מרחוק. לתושבי גן יבנה, המפגשים בקליניקה באשדוד או אונליין בהתאם לשירות.</p><ul>{local.map(([name,path]) => <li key={path}><Link to={path}>{name}</Link></li>)}</ul></section>
      <section className={styles.local}><h2>מה ההבדל בין ייעוץ זוגי, הדרכת הורים וגישור?</h2><p>ייעוץ זוגי מתמקד בתקשורת ובקשר בין בני הזוג. הדרכת הורים מתמקדת בהתמודדות עם מצבים שחוזרים בבית ובבחירת תגובות וכלים הוריים. גישור מסייע לצדדים לברר מחלוקות ולבחון הסכמות, בלי להכריע במקומם. כאשר הורים פרודים מתקשים ליישם הסדרי הורות קיימים, אפשר לברר התאמה לתיאום הורי.</p><p>לקריאה נוספת: <Link to="/faq/couples-mediation-vs-couples-counseling">מה ההבדל בין גישור לייעוץ זוגי?</Link> · <Link to="/faq/do-you-work-online">האם אפשר להיפגש אונליין?</Link></p></section>
      <section className={styles.local}><h2>להכיר את שירה דרך ההרצאות</h2><p>אפשר להתרשם מהגישה המקצועית של שירה באמצעות הרצאות מוקלטות בנושא ADHD וחוסן משפחתי, ותיעוד סדנאות לזוגות.</p><ul><li><a href="/lectures#adhd-lecture">הרצאה על הדרכת הורים לילדים עם ADHD</a></li><li><a href="/lectures#family-lecture">הרצאה על חוסן משפחתי</a></li><li><a href="/lectures#couples-workshop">תיעוד סדנה בנושא הומור בזוגיות</a></li></ul><Link to="/lectures">כל ההרצאות והסדנאות</Link></section>
      <section className={styles.local}><h2>כלים לתרגול בבית</h2><p>אם אתם רוצים להתחיל בצעד קטן לפני הפגישה, מעבדת הקשר כוללת תרגילים ללא הרשמה. הם מיועדים ללמידה עצמית ואינם תחליף לייעוץ אישי או לאבחון.</p><ul><li><Link to="/tools/conflict-cycle">לזהות את מעגל המריבות בזוגיות</Link></li><li><Link to="/tools/emotional-regulation">תרגול ויסות רגשי</Link></li><li><Link to="/tools/family-connections">מפת קשרים במשפחה</Link></li></ul><Link to="/tools">לכל הכלים במעבדת הקשר</Link></section>
      <section className={styles.local}><h2>לא בטוחים במה לבחור?</h2><p>אפשר להתחיל בבירור קצר על הצורך שלכם. לתיאום הורי יש <Link to="/contact/parenting-coordination">מסלול בירור התאמה נפרד</Link>. אפשר גם לקרוא <Link to="/about">על שירה</Link> או לעיין ב<Link to="/blog">מאמרים</Link>.</p><div className={styles.actions}><Link className={styles.primary} to="/contact">יצירת קשר</Link><a className={styles.secondary} href={'tel:' + SITE_CONFIG.contact.phone.replace(/\D/g, '')}>טלפון: <bdi>{SITE_CONFIG.contact.phone}</bdi></a></div></section>
    </div>
  </div>;
}
