import type { FAQItem } from '../data/faqs';

const TOPIC_TOKENS = [
  'מחונן',
  'מחוננים',
  'ADHD',
  'קשב',
  'כיתה א',
  'גישור',
  'עלייה',
  'רילוקיישן',
  'נישואים',
  'חתונה',
  'רווקות',
  'היכרויות',
  'דייט',
  'בגידה',
  'אמון',
  'הורים',
  'ילד',
  'זוגי',
];

const getDomainFamily = (category: string): string => {
  if (category === 'הדרכת הורים' || category === 'תחומי התמחות') return 'parenting';
  if (category === 'גישור') return 'mediation';
  if (category === 'מציאת זוגיות' || category === 'רווקות מאוחרת') return 'singles';
  if (
    category === 'ייעוץ זוגי'
    || category === 'הכנה לנישואים והשנה הראשונה'
    || category === 'זוגיות בעלייה וברילוקיישן'
  ) {
    return 'couples';
  }
  return 'general';
};

const extractTopics = (faq: FAQItem): string[] => {
  const text = `${faq.category} ${faq.question} ${faq.slug ?? ''}`;
  return TOPIC_TOKENS.filter((token) => text.includes(token));
};

export function getRelatedFaqs(
  currentFaq: FAQItem,
  allFaqs: FAQItem[],
  maxCount = 4,
): FAQItem[] {
  const candidates = allFaqs.filter(
    (item) => Boolean(item.slug) && item.slug !== currentFaq.slug,
  );
  const currentFamily = getDomainFamily(currentFaq.category);
  const currentTopics = new Set(extractTopics(currentFaq));

  const scored = candidates.map((item, index) => {
    const sameCategory = item.category === currentFaq.category ? 1 : 0;
    const sameFamily = getDomainFamily(item.category) === currentFamily ? 1 : 0;
    const sharedTopics = extractTopics(item).filter((token) => currentTopics.has(token)).length;
    const isGeneral = item.category === 'כללי' ? 1 : 0;

    return {
      item,
      sameCategory,
      sameFamily,
      sharedTopics,
      isGeneral,
      index,
    };
  });

  const inFamily = scored
    .filter((entry) => entry.sameCategory > 0 || (entry.sameFamily > 0 && currentFamily !== 'general'))
    .sort((a, b) =>
      (b.sameCategory - a.sameCategory)
      || (b.sharedTopics - a.sharedTopics)
      || (a.index - b.index),
    )
    .map((entry) => entry.item);

  if (inFamily.length >= 2) {
    return inFamily.slice(0, maxCount);
  }

  const chosenSlugs = new Set(inFamily.map((item) => item.slug));
  const generalFallbacks = scored
    .filter((entry) => entry.isGeneral > 0 && !chosenSlugs.has(entry.item.slug))
    .map((entry) => entry.item);

  return [...inFamily, ...generalFallbacks].slice(0, Math.min(maxCount, 3));
}
