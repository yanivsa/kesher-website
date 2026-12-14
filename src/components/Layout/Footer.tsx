import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { isParentingCoordinationPath, PARENTING_COORDINATION_CONTACT_URL } from '../../lib/parentingCoordination';
import SignatureMark from '../Signature/SignatureMark';
import styles from './Footer.module.css';

const Footer: React.FC = () => {
  const { pathname, search } = useLocation();
  const coordinationInquiry = isParentingCoordinationPath(pathname, search);
  return (
    <footer className={styles.footer}>
      <div className={`container ${styles.signatureRow}`}>
        <SignatureMark tone="footer" animated className={styles.signature} />
      </div>
      <div className={`container ${styles.container}`}>
        <div className={styles.info}>
          <div className={styles.logo}>
            <span className={styles.brand}>{SITE_CONFIG.brand}</span>
            <span className={styles.subtitle}>ייעוץ זוגי, הנחיית הורים וגישור</span>
          </div>
          <p>יועצת זוגית, מנחת הורים ומגשרת מוסמכת.</p>
        </div>
        <div className={styles.links}>
          <h4>ניווט מהיר</h4>
          <Link to="/">דף הבית</Link>
          <Link to="/about">אודות</Link>
          <Link to="/couples-counseling-ashdod">ייעוץ זוגי באשדוד</Link>
          <Link to="/parenting-guidance-ashdod">הדרכת הורים באשדוד</Link>
          <Link to="/couples-mediation-ashdod">גישור זוגי באשדוד</Link>
          <Link to="/lectures">הרצאות וסדנאות</Link>
          <Link to="/services/couples">ייעוץ זוגי</Link>
          <Link to="/services/family-financial-guidance">ליווי כלכלי לזוגות ומשפחות</Link>
          <Link to="/blog/category/family-finances">מאמרים על כלכלת המשפחה</Link>
          <Link to="/services/parenting">הדרכת הורים</Link>
          <Link to="/services/mediation">גישור</Link>
          <Link to="/services/parenting-coordination">תיאום הורי</Link>
          <Link to="/services/premarital-first-year">הכנה לנישואים והשנה הראשונה</Link>
          <Link to="/services/couples-aliyah-relocation">זוגיות בעלייה וברילוקיישן</Link>
          <Link to="/services/late-singleness">ייעוץ ברווקות מאוחרת</Link>
          <Link to="/services/finding-relationship">ליווי למציאת זוגיות</Link>
          <Link to="/services/gifted-parenting">הורים לילדים מחוננים</Link>
          <Link to="/services/aliyah-families">עולים ותושבים חוזרים</Link>
          <Link to="/tools">מעבדת הקשר – כלים אינטראקטיביים</Link>
          <Link to="/faq">שאלות נפוצות</Link>
          <Link to={coordinationInquiry ? PARENTING_COORDINATION_CONTACT_URL : SITE_CONFIG.links.appointment}>{coordinationInquiry ? "בירור התאמה לתיאום הורי" : "קביעת פגישה"}</Link>
          <Link to="/contact">צור קשר</Link>
        </div>
        <div className={styles.contact}>
          <h4>פרטי התקשרות</h4>
          <p>{`טלפון: ${SITE_CONFIG.contact.phone}`}</p>
          <p>{`אימייל: ${SITE_CONFIG.contact.email}`}</p>
          <p>{`מיקום: ${SITE_CONFIG.contact.location}`}</p>
        </div>
        <div className={styles.legal}>
          <h4>מידע משפטי ורשת</h4>
          <Link to="/now">עמוד Now</Link>
          <Link to="/friends">דף שותפים וקישורים</Link>
          <Link to="/accessibility">הצהרת נגישות</Link>
          <Link to="/privacy">מדיניות פרטיות</Link>
          <Link to="/terms">תנאי שימוש</Link>
        </div>
      </div>
      <div className={styles.bottom}>
        <div className="container">
          <p>{`© ${new Date().getFullYear()} ${SITE_CONFIG.brand}. כל הזכויות שמורות.`}</p>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
