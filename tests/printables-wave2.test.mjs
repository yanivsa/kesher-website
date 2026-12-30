import { describe, expect, it } from 'vitest';
import { worksheets, worksheetsForWave, renderWorksheet } from '../scripts/printables-pilot.mjs';
describe('printable draft inventory',()=>{
  it('keeps first six candidates unchanged and adds six separate original drafts',()=>{
    expect(worksheetsForWave()).toEqual(worksheets);
    expect(worksheetsForWave('1')).toHaveLength(6);
    const next=worksheetsForWave('2');
    expect(next).toHaveLength(6);
    expect(new Set([...worksheets,...next].map(p=>p.slug)).size).toBe(12);
    for(const w of next){
      expect(w.status).toBe('draft');
      expect(renderWorksheet(w)).toContain('טיוטה לבדיקה');
      expect(renderWorksheet(w)).toContain(w.reference);
      expect(renderWorksheet(w)).toContain(w.article);
    }
    expect(()=>worksheetsForWave('3')).toThrow();
  });
});
