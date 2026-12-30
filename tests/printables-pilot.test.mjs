import { describe, it, expect } from 'vitest';
import { worksheets, renderWorksheet } from '../scripts/printables-pilot.mjs';
describe('isolated printable drafts', () => {
  it('has two distinct, nonpublic draft records', () => {
    expect(worksheets).toHaveLength(2);
    expect(new Set(worksheets.map(w => w.slug)).size).toBe(worksheets.length);
    for (const w of worksheets) {
      expect(w.status).toBe('draft');
      expect(w.article).toMatch(/^https:\/\/kesher\.saharoni\.com\/blog\//);
      expect(w.reference).toMatch(/^https:\/\//);
      expect(w.prompts.length).toBeGreaterThanOrEqual(3);
      expect(w.prompts.every(p => p[3] >= 2)).toBe(true);
    }
  });
  it('creates real RTL Hebrew HTML with source and reference links', () => {
    for (const w of worksheets) {
      const html = renderWorksheet(w);
      expect(html).toContain('lang="he" dir="rtl"');
      expect(html).toContain(w.title);
      expect(html).toContain('טיוטה לבדיקה');
      expect(html).toContain('ייעוץ זוגי, הדרכת הורים וגישור');
      expect(html).toContain('href="' + w.article + '"');
      expect(html).toContain('href="' + w.reference + '"');
      expect(html).not.toContain('<script');
    }
  });
  it('refuses non-draft records and external article links', () => {
    expect(() => renderWorksheet({...worksheets[0], status:'published'})).toThrow();
    expect(() => renderWorksheet({...worksheets[0], article:'https://example.org/'})).toThrow();
  });
});
