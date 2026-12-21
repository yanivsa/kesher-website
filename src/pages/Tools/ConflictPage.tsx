import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import ConflictCycle from '../../features/kesher-lab/tools/conflict-cycle/ConflictCycle';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function ConflictPage() {
  useLabPageAnalytics('conflict-cycle');
  return <div className={styles.page} dir="rtl">
    <MetaTags title="איך להפסיק לריב בזוגיות – סימולטור מעגל המריבות" description="תרגלו תגובות שונות לחמש סיטואציות זוגיות מוכרות. המחשה אינטראקטיבית, רעיונות לשיחה ותרגילים מעשיים." canonical="https://kesher.saharoni.com/tools/conflict-cycle" image="/images/generated/services/couples-room.jpg"/>
    <header className={styles.hero}><Link to="/tools">חזרה למעבדת הקשר</Link><h1>איך שוברים את מעגל המריבות?</h1><p>לפעמים הדרך שבה פותחים שיחה משפיעה על המשכה. אפשר לתרגל ניסוח של רגש, צורך ובקשה ממוקדת, בלי להניח מה הצד השני חושב.</p></header>
    <ConflictCycle/>
    <section className={styles.card}><h2>כשהוויכוחים חוזרים על עצמם</h2><p>אם אתם מרגישים תקועים, אפשר ללמוד עוד על דפוסי תקשורת ולבדוק אם ליווי מקצועי מתאים לכם.</p><p><Link to="/services/couples">על ייעוץ זוגי אצל שירה</Link> · <Link to="/blog">מאמרים נוספים</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'conflict-cycle', 'contact')}>פנייה לשירה</Link></section>
  </div>;
}
