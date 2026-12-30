import { describe, expect, it } from 'vitest';
import { checkPdf, reviewRecord } from '../scripts/printables-review-pack.mjs';
import { worksheets } from '../scripts/printables-pilot.mjs';
const w=worksheets[0];
const info='Pages: 1\nPage size: 595.28 x 841.89 pts (A4)\nTagged: yes\nJavaScript: no\nEncrypted: no\n';
const fonts='AAAAAA+NotoSansHebrew-Regular CID TrueType Identity-H yes yes yes 4 0';
const hebrew='תוכן בעברית '.repeat(15);
const urls='1 Annotation '+w.article+'\n1 Annotation '+w.reference;
describe('printable review pack',()=>{
 it('requires one safe, tagged A4 page, Hebrew text, embedded font and exact links',()=>{
  expect(checkPdf(info,hebrew,urls,fonts,w).passed).toBe(true);
  expect(checkPdf(info.replace('Pages: 1','Pages: 2'),hebrew,urls,fonts,w).passed).toBe(false);
  expect(checkPdf(info,hebrew,urls+' https://example.org',fonts,w).passed).toBe(false);
  expect(checkPdf(info,'English only',urls,fonts,w).passed).toBe(false);
  expect(checkPdf(info,hebrew,urls,fonts.replace('yes yes yes','no yes yes'),w).passed).toBe(false);
 });
 it('binds source and candidate bytes without claiming editorial approval',()=>{
  const checks=checkPdf(info,hebrew,urls,fonts,w);
  const a=reviewRecord(w,Buffer.from('pdf'),Buffer.from('png'),checks);
  expect(a.status).toBe('awaiting-review');
  expect(a.review).toBeNull();
  const final = reviewRecord(w,Buffer.from('pdf'),Buffer.from('png'),checks,{releaseCandidate:true});
  expect(final.version).toBe('1.0');
  expect(final.review).toBeNull();
  expect(final.sourceSha256).toBe(a.sourceSha256);
  expect(a.sourceSha256).toMatch(/^[a-f0-9]{64}$/);
  expect(a.pdfSha256).not.toBe(reviewRecord(w,Buffer.from('another'),Buffer.from('png'),checks).pdfSha256);
  expect(()=>reviewRecord(w,Buffer.from('pdf'),Buffer.from('png'),{passed:false})).toThrow();
 });
});
