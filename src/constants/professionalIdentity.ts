import { SITE_CONFIG } from './siteConfig';

// Existing site-linked social profiles; YouTube channel verified 2027-01-01.
export const PROFESSIONAL_IDENTITY = {
  businessName: SITE_CONFIG.brand,
  businessAlternateName: 'קשר - שירה סהרוני',
  telephone: '+' + SITE_CONFIG.contact.whatsapp,
  sameAs: [SITE_CONFIG.links.facebook, SITE_CONFIG.links.instagram, SITE_CONFIG.links.youtube],
  businessSameAs: [SITE_CONFIG.links.facebook, SITE_CONFIG.links.instagram, SITE_CONFIG.links.youtube, 'https://easy.co.il/page/10170558'],
} as const;
