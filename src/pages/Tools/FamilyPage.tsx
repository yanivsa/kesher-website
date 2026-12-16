import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import FamilyConnections from '../../features/kesher-lab/tools/family-connections/FamilyConnections';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function FamilyPage() {
 useLabPageAnalytics('family-connections');
 return <div className={styles.page} dir="rtl">
  <MetaTags title="מפת הקשרים המשפחתית" description="מפת הקשרים המשפחתית: שישה נושאים מעשיים לחיזוק התקשורת בבית, הצעות לתרגול משותף ומאמרים להרחבה ממעבדת הקשר – ללא הרשמה." canonical="https://kesher.saharoni.com/tools/family-connections" image="/images/generated/services/couples-room.jpg"/>
  <header className={styles.hero}><Link to="/tools">חזרה למעבדת הקשר</Link><h1>מפת הקשרים המשפחתית</h1><p>שישה נושאים לחיזוק התקשורת בבית, הצעות לתרגול משותף ומאמרים להרחבה.</p></header>
  <FamilyConnections/>
  <section className={styles.card}><h2>להעמיק בקשר</h2><p><Link to="/services/parenting">הדרכת הורים</Link> · <Link to="/blog">מאמרים נוספים</Link> · <Link to="/tools/conflict-cycle">סימולטור מעגל המריבות</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'family-connections', 'contact')}>פנייה לשירה</Link></section>
 </div>;
}
