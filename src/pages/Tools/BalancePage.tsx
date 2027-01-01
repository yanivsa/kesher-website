import { Link } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import CoupleBalance from '../../features/kesher-lab/tools/couple-balance/CoupleBalance';
import { trackLabEvent, useLabPageAnalytics } from '../../features/kesher-lab/core/labAnalytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
export default function BalancePage() {
 useLabPageAnalytics('couple-balance');
 return <div className={styles.page} dir="rtl">
  <MetaTags title="איזון בזוגיות" description="חמש שאלות לשיחה זוגית על עומס, הקשבה, זמן, החלטות והערכה. בלי ציונים ובלי הרשמה." canonical="https://kesher.saharoni.com/tools/couple-balance" image="/images/generated/services/couples-room.jpg"/>
  <header className={styles.hero}><Link to="/tools">חזרה למעבדת הקשר</Link><h1>איזון בזוגיות</h1><p>חמש שאלות לשיחה זוגית על עומס, הקשבה, זמן, החלטות והערכה. בלי ציונים ובלי הרשמה.</p></header>
  <CoupleBalance/>
  <section className={styles.card} aria-labelledby="balance-practice">
    <h2 id="balance-practice">איך מנהלים שיחה על איזון בזוגיות?</h2>
    <p>איזון אינו ציון או חלוקה מדויקת של כל מטלה. בחרו תחום אחד, למשל זמן אישי או אחריות על הבית. כל אחד יתאר מה מכביד עליו ומה עוזר לו, בלי לדרג את בן הזוג.</p>
    <p>בחרו הסכמה קטנה לשבוע הקרוב וקבעו מתי לבדוק אותה. למשל, שני ערבים שבהם כל אחד מקבל חצי שעה לעצמו. אם אין הסכמה, אפשר להמשיך לברר את הצרכים במקום לכפות פתרון. גם ללא JavaScript אפשר להשתמש בהנחיות האלה.</p>
    <p>להעמקה: <Link to="/blog/marital-satisfaction-choosing-your-partner">שביעות רצון בזוגיות לאורך זמן</Link> · <Link to="/blog/returning-to-routine-after-infidelity">חזרה לשגרה ובניית אמון</Link>.</p>
    <p>הכלי אינו אבחון או תחליף לייעוץ אישי, ואינו מתאים לשיחה משותפת כשאין ביטחון או חופש בחירה.</p>
  </section>
  <section className={styles.card}><h2>רוצים להעמיק?</h2><p><Link to="/services/couples">ייעוץ זוגי אצל שירה</Link> · <Link to="/tools/conflict-cycle">סימולטור המריבות</Link> · <Link to="/blog">מאמרים</Link></p><Link className={styles.cta} to="/contact" onClick={() => trackLabEvent('lab_tool_cta_click', 'couple-balance', 'contact')}>פנייה לשירה</Link></section>
 </div>;
}
