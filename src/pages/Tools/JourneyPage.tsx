import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import ChangeJourney from '../../features/kesher-lab/tools/change-journey/ChangeJourney';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function JourneyPage() {
 useLabPageAnalytics('change-journey');
 return <div className={styles.page} dir="rtl">
  <MetaTags title="מסע השינוי הזוגי" description="הכירו ארבע תחנות להכנה וליווי זוגי אצל שירה, עם המחשה אינטראקטיבית וללא התחייבות." canonical="https://kesher.saharoni.com/tools/change-journey" image="/images/generated/services/couples-room.jpg"/>
  <header className={styles.hero}><Link to="/tools">חזרה למעבדת הקשר</Link><h1>מסע השינוי הזוגי</h1><p>הכירו ארבע תחנות להכנה וליווי זוגי אצל שירה, עם המחשה אינטראקטיבית וללא התחייבות.</p></header>
  <ChangeJourney/>
  <section className={styles.card}><h2>רוצים להעמיק?</h2><p><Link to="/services/couples">ייעוץ זוגי אצל שירה</Link> · <Link to="/tools/conflict-cycle">סימולטור המריבות</Link> · <Link to="/blog">מאמרים</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'change-journey', 'contact')}>פנייה לשירה</Link></section>
 </div>;
}
