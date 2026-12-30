import { describe, it, expect } from 'vitest';
import { createHash } from 'node:crypto';
import { worksheetsForWave } from '../scripts/printables-pilot.mjs';
import { reviewRecord } from '../scripts/printables-review-pack.mjs';
import { approvedRow } from '../scripts/printables-promote-wave1.mjs';
const w=worksheetsForWave('1')[0];
const pdf=Buffer.from('%PDF-fixture');
const png=Buffer.from('89504e470d0a1a0a','hex');
const approval={status:'approved-by-owner-attestation',scope:'wave-1',version:'1.0',date:'2026-12-30',pdfSha256:{[w.slug]:createHash('sha256').update(pdf).digest('hex')}};
const staged=reviewRecord(w,pdf,png,{passed:true,pages:1},{releaseCandidate:true});
describe('exact first-wave promotion',()=>{
 it('reconstructs public metadata from the approved source and exact assets',()=>{
   const row=approvedRow(w,staged,pdf,png,approval);
   expect(row.status).toBe('published');
   expect(row.pdfSha256).toBe(approval.pdfSha256[w.slug]);
   expect(row.article).toMatch(/^\/blog\//);
   expect(row.review.reviewer).toContain('בעל האתר');
   expect(staged.review).toBeNull();
 });
 it('refuses changed bytes, previews, source content, draft version and approval scope',()=>{
   expect(()=>approvedRow(w,staged,Buffer.from('%PDF-altered'),png,approval)).toThrow();
   expect(()=>approvedRow(w,staged,pdf,Buffer.concat([png,Buffer.from('x')]),approval)).toThrow();
   expect(()=>approvedRow({...w,title:'changed'},staged,pdf,png,approval)).toThrow();
   expect(()=>approvedRow(w,{...staged,version:'0.1'},pdf,png,approval)).toThrow();
   expect(()=>approvedRow(w,staged,pdf,png,{...approval,scope:'wave-2'})).toThrow();
 });
});
