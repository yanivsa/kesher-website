import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import { hasPrintables } from '../../features/printables/registry';
import { publishedTools } from '../../features/kesher-lab/core/ToolRegistry';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function ToolsHub() {
  useLabPageAnalytics('hub');
  return <div className={styles.page} dir="rtl">
    <MetaTags title="מעבדת הקשר – כלים לזוגיות ולהורות" description="מעבדת הקשר: כלים אינטראקטיביים בעברית לתרגול תקשורת זוגית ומשפחתית, ויסות רגשי, מעגל המריבות, איזון זוגי ומסע השינוי – ללא הרשמה וללא אבחון." canonical="https://kesher.saharoni.com/tools" image="/images/generated/services/couples-room.jpg"/>
    <header className={styles.hero}><span className={styles.eyebrow}>KESHER LAB</span><h1>מעבדת הקשר</h1><p>כלים קטנים לחיים טובים יותר יחד. מתנסים, מגלים דרך נוספת להגיב, ובוחרים מה מתאים לנו.</p><p>ללא הרשמה. התרגילים אינם אבחון ואין צורך למסור תשובות אישיות.</p></header>
    {hasPrintables && <article className={styles.card}><h2>ארגז הכלים של קשר – דפי עבודה להדפסה</h2><p>כלים מעשיים לזוגות, להורים ולמשפחות, בחינם וללא הרשמה.</p><Link className={styles.cta} to="/tools/printables">לספריית דפי העבודה</Link></article>}
    {publishedTools.map(tool => <article className={styles.card} key={tool.slug}><h2>{tool.title}</h2><p>{tool.description}</p><Link className={styles.cta} to={`/tools/${tool.slug}`} onClick={() => trackLabEvent('lab_tool_cta_click', tool.slug, 'tool_card')}>{tool.cta}</Link></article>)}
    <section><h2>רוצים להעמיק?</h2><p><Link to="/services">כל השירותים</Link> · <Link to="/blog">מאמרים מקצועיים</Link> · <Link to="/services/couples">ייעוץ זוגי</Link> · <Link to="/services/parenting">הדרכת הורים</Link></p></section>
  </div>;
}
