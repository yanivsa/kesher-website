import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import faqs from '../src/data/faqs';
import { getArticleNextStep } from '../src/lib/articleNextStep';
import { getRelatedFaqs } from '../src/lib/relatedFaqs';

const require = createRequire(import.meta.url);
const { STATIC_ROUTES } = require('../scripts/content-policy.cjs') as { STATIC_ROUTES: string[] };
const root = process.cwd();

describe('site review regression protections', () => {
  it('tailors end-of-article next steps so parenting/sleep/pacifier posts do not show the couples conflict lead magnet', () => {
    const pacifier = getArticleNextStep({
      id: 'pacifier-weaning',
      title: 'גמילה ממוצץ בגיל שנתיים או שלוש',
      category: 'הדרכת הורים',
    });
    expect(pacifier.showConflictLeadMagnet).toBe(false);
    expect(pacifier.primaryLink.to).toBe('/tools/emotional-regulation');

    const conflict = getArticleNextStep({
      id: 'conflict-avoidance-emotional-distance-couples',
      title: 'הימנעות מריבים בזוגיות',
      category: 'זוגיות',
    });
    expect(conflict.showConflictLeadMagnet).toBe(true);
    expect(conflict.primaryLink.to).toBe('/tools/conflict-cycle');
  });

  it('recommends topic-relevant follow-up FAQs instead of the first 5 couples FAQs', () => {
    const giftedFaq = faqs.find((item) => item.slug === 'gifted-and-adhd-guidance');
    expect(giftedFaq).toBeDefined();
    const related = getRelatedFaqs(giftedFaq!, faqs, 4);
    expect(related.length).toBeGreaterThanOrEqual(2);
    for (const item of related) {
      expect(item.category).not.toBe('ייעוץ זוגי');
    }
    expect(related.some((item) => item.slug === 'gifted-child-parent-guidance')).toBe(true);
  });

  it('includes every FAQ slug in STATIC_ROUTES, sitemap.xml, and llms-full.txt', () => {
    const sitemap = readFileSync(path.join(root, 'public/sitemap.xml'), 'utf8');
    const llmsFull = readFileSync(path.join(root, 'public/llms-full.txt'), 'utf8');
    const faqSection = llmsFull.split('## שאלות ותשובות מפורטות (FAQ)')[1]?.split('## עמודי שירות מפורטים')[0] || '';

    const slugs = faqs.filter((item) => Boolean(item.slug)).map((item) => item.slug!);
    expect(slugs.length).toBeGreaterThanOrEqual(35);

    for (const slug of slugs) {
      expect(STATIC_ROUTES).toContain(`/faq/${slug}`);
      expect(sitemap).toContain(`<loc>https://kesher.saharoni.com/faq/${slug}</loc>`);
      expect(faqSection).toContain(`/faq/${slug}`);
    }
  });
});
