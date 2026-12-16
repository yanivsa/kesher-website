import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import Breathing from '../../features/kesher-lab/tools/emotional-regulation/Breathing';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function RegulationPage() {
 useLabPageAnalytics('emotional-regulation');
 return <div className={styles.page} dir="rtl">
  <MetaTags title="רגע של ויסות רגשי" description="רגע של ויסות רגשי: תרגול נשימה עדינה ומודרכת בעברית בקצב נוח, עם בחירת משך הזמן ואפשרות להשהות או להפסיק בכל עת – ללא הרשמה." canonical="https://kesher.saharoni.com/tools/emotional-regulation" image="/images/generated/services/couples-room.jpg"/>
  <header className={styles.hero}><Link to="/tools">חזרה למעבדת הקשר</Link><h1>רגע של ויסות רגשי</h1><p>תרגול נשימה עדינה בקצב נוח. אפשר לבחור משך, להשהות או להפסיק בכל עת.</p></header>
  <Breathing/>
  <section className={styles.card}><h2>להעמיק בקשר</h2><p><Link to="/services/couples">ייעוץ זוגי</Link> · <Link to="/blog">מאמרים נוספים</Link> · <Link to="/tools/conflict-cycle">סימולטור מעגל המריבות</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'emotional-regulation', 'contact')}>פנייה לשירה</Link></section>
 </div>;
}
