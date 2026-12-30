import manifest from './published.json';

export type PrintableCategory = 'זוגיות' | 'הדרכת הורים' | 'ADHD' | 'גישור' | 'מחוננים' | 'משפחה' | 'ויסות רגשי' | 'כלכלת המשפחה' | 'מעברים';
export interface PublishedPrintable {
  slug: string;
  status: 'published';
  title: string;
  description: string;
  category: PrintableCategory;
  audience: string;
  version: string;
  updatedAt: string;
  minutes: number;
  pages: number;
  bytes: number;
  pdf: string;
  preview: string;
  instructions: string[];
  cards?: { title: string; text: string }[];
  sections: { heading: string; text: string }[];
  article: string;
  articleLabel: string;
  service: string;
  serviceLabel: string;
  sources: { label: string; url: string }[];
  review: { reviewer: string; date: string };
}

// The build validates the exact same manifest before generating public routes.
// Draft sources live outside src and are never imported by the browser.
export const publishedPrintables = manifest as PublishedPrintable[];
export const printablePath = (slug: string) => '/tools/printables/' + slug;
export const hasPrintables = publishedPrintables.length > 0;
export const getPrintable = (slug: string | undefined) => publishedPrintables.find(p => p.slug === slug);
export const filterPrintables = (items: readonly PublishedPrintable[], category: string, query: string) => {
  const term = query.trim().toLocaleLowerCase('he');
  return items.filter(p => (!category || p.category === category) && (!term || [p.title, p.description, p.audience, p.category].join(' ').toLocaleLowerCase('he').includes(term)));
};

export const printablesForArticle = (articleId: string) => publishedPrintables.filter(p => p.article === '/blog/' + articleId);
