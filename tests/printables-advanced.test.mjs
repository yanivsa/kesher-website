import { describe, expect, it } from 'vitest';
import { createRequire } from 'node:module';
import { advancedSources, renderAdvanced } from '../scripts/printables-advanced.mjs';
import { checkPdf } from '../scripts/printables-review-pack.mjs';
import { worksheetsForWave } from '../scripts/printables-pilot.mjs';
import { printableDownloadName } from '../src/features/printables/downloadName';
const require=createRequire(import.meta.url);
const names=require('../src/features/printables/download-names.json');
describe('Hebrew and advanced printables',()=>{
 it('covers all sixteen unique resource IDs with safe Hebrew filenames',()=>{
  const all=[...worksheetsForWave('1'),...worksheetsForWave('2'),...advancedSources];
  expect(all).toHaveLength(16);
  expect(new Set(all.map(x=>x.slug)).size).toBe(16);
  expect(Object.keys(names)).toHaveLength(16);
  expect(new Set(Object.values(names)).size).toBe(16);
  for(const w of all){
   expect(printableDownloadName(w.slug,w.title)).toBe(names[w.slug]);
   expect(names[w.slug]).toMatch(/^[א-ת0-9]+(?:-[א-ת0-9]+)*\.pdf$/u);
  }
  expect(printableDownloadName('future','../שם: כלי / חדש?')).toBe('שם-כלי-חדש.pdf');
 });
 it('renders exactly two structured draft sheets and refuses publication status',()=>{
  for(const w of advancedSources){
   const html=renderAdvanced(w);
   expect(html.match(/class="sheet"/g)).toHaveLength(2);
   expect(html).toContain('lang="he" dir="rtl"');
   expect(html).toContain('טיוטה לבדיקה');
   expect(html).toContain(w.article);
   expect(html).toContain(w.reference);
   if(w.format==='cards')expect(html.match(/class="card"/g)).toHaveLength(12);
   expect(()=>renderAdvanced({...w,status:'published'})).toThrow();
  }
  expect(renderAdvanced(advancedSources.find(w=>w.format==='workbook'))).toContain('scope="row"');
 });
 it('keeps one-page preflight as default but allows exact two-page checks',()=>{
  const w=advancedSources[0];
  const info='Pages: 2\nPage size: 595.28 x 841.89 pts (A4)\nTagged: yes\nJavaScript: no\nEncrypted: no\n';
  const text='טקסט בעברית '.repeat(20);
  const urls=w.article+' '+w.reference;
  const fonts='AAAAAA+NotoSansHebrew-Regular CID TrueType Identity-H yes yes yes 4 0';
  expect(checkPdf(info,text,urls,fonts,w).passed).toBe(false);
  expect(checkPdf(info,text,urls,fonts,w,2).passed).toBe(true);
 });
});
