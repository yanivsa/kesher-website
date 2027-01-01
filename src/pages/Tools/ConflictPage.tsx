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
    <section className={styles.card} aria-labelledby="conflict-practice">
      <h2 id="conflict-practice">איך משתמשים בתרגיל גם בלי להפעיל את הסימולטור?</h2>
      <ol>
        <li>בחרו ויכוח אחד שחוזר, למשל על מטלות בסוף היום. תארו מה קרה בלי לייחס כוונה לצד השני.</li>
        <li>נסו לומר: ״כשאני מגיע הביתה והכול עדיין מחכה לי, אני מרגיש עומס. אפשר לחלק בינינו שתי משימות?״</li>
        <li>הקשיבו לתשובה ובדקו אם אפשר להסכים על צעד אחד. אם השיחה מתחממת, קבעו זמן לחזור אליה כששניכם מוכנים.</li>
      </ol>
      <p>התרגיל אינו מבחן או אבחון. אם יש פחד, כפייה, איומים או אלימות, אל תשתמשו בו כדי ליזום שיחה משותפת שאינה בטוחה; פנו לעזרה מתאימה.</p>
      <p>להעמקה: <Link to="/blog/relationship-code-7500">סימנים של תקשורת זוגית שנקלעה למשבר</Link> · <Link to="/tools/couple-balance">שאלות לאיזון בזוגיות</Link>.</p>
    </section>
    <section className={styles.card}><h2>כשהוויכוחים חוזרים על עצמם</h2><p>אם אתם מרגישים תקועים, אפשר ללמוד עוד על דפוסי תקשורת ולבדוק אם ליווי מקצועי מתאים לכם.</p><p><Link to="/services/couples">על ייעוץ זוגי אצל שירה</Link> · <Link to="/blog">מאמרים נוספים</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'conflict-cycle', 'contact')}>פנייה לשירה</Link></section>
  </div>;
}
