import { describe, it, expect } from 'vitest';
import { worksheets, renderWorksheet } from '../scripts/printables-pilot.mjs';
describe('isolated printable drafts', () => {
  it('has six distinct, nonpublic draft records', () => {
    expect(worksheets).toHaveLength(6);
    expect(new Set(worksheets.map(w => w.slug)).size).toBe(worksheets.length);
    for (const w of worksheets) {
      expect(w.status).toBe('draft');
      expect(w.article).toMatch(/^https:\/\/kesher\.saharoni\.com\/blog\//);
      expect(w.reference).toMatch(/^https:\/\//);
      expect(w.prompts.length).toBeGreaterThanOrEqual(1);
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
  it('renders distinct structured activities without flattening them to images', () => {
    const tracker = worksheets.find(w => w.slug === 'screen-transition-tracker');
    const map = worksheets.find(w => w.slug === 'household-mental-load-map');
    const morning = worksheets.find(w => w.slug === 'morning-routine-checklist');
    expect(tracker.table.rows).toHaveLength(7);
    expect(map.table.rows).toHaveLength(6);
    expect(morning.checklist).toHaveLength(6);
    expect(renderWorksheet(tracker)).toContain('<table class="worktable">');
    expect(renderWorksheet(map)).toContain('scope="row"');
    expect(renderWorksheet(morning)).toContain('<ol class="routine">');
  });
  it('renders private release candidates without claiming professional approval', () => {
    for (const w of worksheets) {
      const html = renderWorksheet(w, '', { releaseCandidate: true });
      expect(html).toContain('גרסה 1.0');
      expect(html).not.toContain('טיוטה לבדיקה');
      expect(html).toContain('class="brandMark"');
      expect(w.status).toBe('draft');
      expect(html).toContain('href="' + w.article + '"');
    }
  });
  it('refuses non-draft records and external article links', () => {
    expect(() => renderWorksheet({...worksheets[0], status:'published'})).toThrow();
    expect(() => renderWorksheet({...worksheets[0], article:'https://example.org/'})).toThrow();
  });
});
