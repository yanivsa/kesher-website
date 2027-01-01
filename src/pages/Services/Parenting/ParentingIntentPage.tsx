import React from 'react';
import { Link } from 'react-router-dom';
import MetaTags from '../../../components/SEO/MetaTags';
import SchemaOrg from '../../../components/SEO/SchemaOrg';
import { SITE_CONFIG } from '../../../constants/siteConfig';
import { SERVICE_FACTS } from '../../../data/serviceFacts';
import styles from '../shared/SpecialtyServicePage.module.css';

type Faq = { question: string; answer: string };
type Props = { path: string; title: string; heading: string; description: string; answer: string; faq: Faq[]; children: React.ReactNode };

export default function ParentingIntentPage({ path, title, heading, description, answer, faq, children }: Props) {
  const url = SITE_CONFIG.url + path;
  const schema = {
    '@context': 'https://schema.org',
    '@graph': [
      { '@type': 'Service', '@id': url + '#service', name: heading, serviceType: 'הדרכת הורים', url,
        provider: { '@type': 'LocalBusiness', '@id': SITE_CONFIG.url + '/#business' },
        areaServed: [{ '@type': 'City', name: 'אשדוד' }, { '@type': 'City', name: 'גן יבנה' },
          { '@type': 'AdministrativeArea', name: 'השפלה' }, { '@type': 'AdministrativeArea', name: 'הדרום' },
          { '@type': 'Country', name: 'ישראל' }],
        description, offers: { '@type': 'Offer', price: String(SERVICE_FACTS.standardPriceAmount), priceCurrency: SERVICE_FACTS.standardCurrency, url } },
      { '@type': 'BreadcrumbList', '@id': url + '#breadcrumb', itemListElement: [
        { '@type': 'ListItem', position: 1, name: 'עמוד הבית', item: SITE_CONFIG.url },
        { '@type': 'ListItem', position: 2, name: 'הדרכת הורים', item: SITE_CONFIG.url + '/services/parenting' },
        { '@type': 'ListItem', position: 3, name: heading, item: url }] },
      { '@type': 'FAQPage', '@id': url + '#faq', mainEntity: faq.map(({question, answer}) => ({
        '@type': 'Question', name: question, acceptedAnswer: { '@type': 'Answer', text: answer }
      })) }
    ]
  };
  return <div className={styles.page}>
    <MetaTags title={title} description={description} canonical={url} image="/images/shira-saharoni-about.webp" />
    <SchemaOrg data={schema} />
    <header className={styles.hero}><div className="container">
      <h1>{heading}</h1>
      <h2>בקצרה: למי מתאימה ההדרכה?</h2>
      <p className={styles.lead}>{answer}</p>
      <p>{SERVICE_FACTS.standardSummaryLine}</p>
      <div className={styles.heroActions}>
        <Link to="/appointment" className={styles.primaryButton}>{SERVICE_FACTS.appointmentCtaLabel}</Link>
        <a href={SITE_CONFIG.links.whatsapp} className={styles.secondaryButton}>שאלה בוואטסאפ</a>
        <a href={'tel:' + SITE_CONFIG.contact.phone.replace(/-/g, '')} className={styles.secondaryButton}>{SITE_CONFIG.contact.phone}</a>
      </div>
    </div></header>
    <section className={styles.section}><div className="container">{children}</div></section>
    <section className={styles.softSection}><div className="container">
      <h2>שאלות נפוצות</h2>
      {faq.map(item => <details key={item.question} className={styles.note}>
        <summary>{item.question}</summary><p>{item.answer}</p>
      </details>)}
    </div></section>
    <section className={styles.cta}><div className="container">
      <h2>אפשר לברר התאמה לפני שקובעים</h2>
      <p><Link to="/about">הרקע המקצועי של שירה</Link> · <Link to="/services/parenting">מידע על הדרכת הורים</Link></p>
      <a href={SITE_CONFIG.links.whatsapp} className={styles.primaryButton}>שליחת הודעה לשירה</a>
      <p><a href={'tel:' + SITE_CONFIG.contact.phone.replace(/-/g, '')}>{SITE_CONFIG.contact.phone}</a></p>
    </div></section>
  </div>;
}
