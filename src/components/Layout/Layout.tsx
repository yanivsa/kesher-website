import React from 'react';
import { useLocation } from 'react-router-dom';
import Header from './Header';
import Footer from './Footer';
import FloatingWhatsApp from './FloatingWhatsApp';
import GeoBanner from '../GEO/GeoBanner';
import MobileStickyBar from './MobileStickyBar';
import AIChatbot from '../AIChatbot/AIChatbot';
import ConsentBanner from '../Analytics/ConsentBanner';
import SiteAttributionTracker from '../Analytics/SiteAttributionTracker';
import GlobalConversionTracker from '../Analytics/GlobalConversionTracker';
import styles from './Layout.module.css';

interface LayoutProps {
  children: React.ReactNode;
}

const Layout: React.FC<LayoutProps> = ({ children }) => {
  const { pathname } = useLocation();
  const cleanPath = pathname.replace(/\/$/, '');
  const usesStandaloneHomepage = cleanPath === ''
    || cleanPath === '/beta'
    || cleanPath === '/beta3'
    || cleanPath === '/b'
    || cleanPath === '/couples-counseling-ashdod'
    || cleanPath === '/parenting-guidance-ashdod'
    || cleanPath === '/couples-mediation-ashdod'
    || cleanPath === '/couples-crisis-ashdod'
    || cleanPath === '/parenting-adhd-ashdod'
    || cleanPath === '/couples-counseling-gan-yavne'
    || cleanPath === '/services/couples/ashdod'
    || cleanPath === '/services/couples/crisis'
    || cleanPath === '/services/couples/before-separation'
    || cleanPath === '/couples-counseling-after-infidelity'
    || cleanPath === '/parenting-guidance-divorce'
    || cleanPath === '/parenting-guidance-early-childhood'
    || cleanPath === '/couples-adhd'
    || cleanPath === '/couples-second-chapter'
    || cleanPath === '/thank-you-booked'
    || cleanPath === '/thank-you-contact';

  if (usesStandaloneHomepage) {
    return (
      <div className={styles.wrapper}>
        <SiteAttributionTracker />
        <GlobalConversionTracker />
        <ConsentBanner />
        <a className="skip-link" href="#main-content">דילוג לתוכן הראשי</a>
        {children}
      </div>
    );
  }

  return (
    <div className={styles.wrapper}>
      <SiteAttributionTracker />
      <GlobalConversionTracker />
      <ConsentBanner />
      <a className="skip-link" href="#main-content">דילוג לתוכן הראשי</a>
      <GeoBanner />
      <Header />
      <main id="main-content" className={styles.main}>
        {children}
      </main>
      <Footer />
      <FloatingWhatsApp />
      <MobileStickyBar />
      <AIChatbot />
    </div>
  );
};

export default Layout;
