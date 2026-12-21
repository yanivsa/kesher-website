import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { isParentingCoordinationPath, PARENTING_COORDINATION_CONTACT_URL } from '../../lib/parentingCoordination';
import SignatureMark from '../Signature/SignatureMark';
import styles from './Footer.module.css';

const Footer: React.FC<{ onPhoneClick?: () => void }> = ({ onPhoneClick }) => {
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
            <span className={styles.subtitle}>ייעוץ זוגי, הדרכת הורים וגישור</span>
          </div>
          <p>יועצת זוגית, מנחת הורים ומגשרת מוסמכת.</p>
        </div>
        <div className={styles.links}>
          <h2>ניווט מהיר</h2>
          <Link to="/">דף הבית</Link>
          <Link to="/about">אודות</Link>
          <Link to="/services">כל השירותים</Link>
          <Link to="/services/couples">ייעוץ זוגי</Link>
          <Link to="/services/parenting">הדרכת הורים</Link>
          <Link to="/services/mediation">גישור</Link>
          <Link to="/services/parenting-coordination">תיאום הורי</Link>
          <Link to="/services/family-financial-guidance">ליווי כלכלי למשפחה</Link>
          <Link to="/blog/category/family-finances">מאמרים על כלכלת המשפחה</Link>
          <Link to="/lectures">הרצאות וסדנאות</Link>
          <Link to="/blog">מאמרים</Link>
          <Link to="/tools">מעבדת הקשר – כלים אינטראקטיביים</Link>
          <Link to="/faq">שאלות נפוצות</Link>
          <Link to={coordinationInquiry ? PARENTING_COORDINATION_CONTACT_URL : SITE_CONFIG.links.appointment}>{coordinationInquiry ? "בירור התאמה לתיאום הורי" : "קביעת פגישה"}</Link>
          <Link to="/contact">צור קשר</Link>
        </div>
        <div className={styles.contact}>
          <h2>פרטי התקשרות</h2>
          <a href={`tel:${SITE_CONFIG.contact.phone.replace(/\D/g, "")}`} onClick={onPhoneClick}>טלפון: <bdi>{SITE_CONFIG.contact.phone}</bdi></a>
          <a href={SITE_CONFIG.links.whatsapp}>WhatsApp – שליחת הודעה</a>
          <a href={`mailto:${SITE_CONFIG.contact.email}`}>אימייל: <bdi>{SITE_CONFIG.contact.email}</bdi></a>
          <p>{`מיקום: ${SITE_CONFIG.contact.location}`}</p>
          <h2>עקבו אחרי קשר</h2>
          <a href={SITE_CONFIG.links.facebook}>קשר בפייסבוק</a>
          <a href={SITE_CONFIG.links.instagram}>קשר באינסטגרם</a>
          <a href={SITE_CONFIG.links.youtube}>ערוץ קשר ביוטיוב</a>
        </div>
        <div className={styles.legal}>
          <h2>מידע משפטי ומקורות</h2>
          <Link to="/links">מקורות מקצועיים</Link>
          <Link to="/now">עמוד Now</Link>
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
