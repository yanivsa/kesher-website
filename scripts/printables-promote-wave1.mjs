import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { worksheetsForWave } from './printables-pilot.mjs';
import { reviewRecord } from './printables-review-pack.mjs';
import releaseGate from './printables-release.cjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sha256 = b => createHash('sha256').update(b).digest('hex');
const serviceLabels = {'/services/couples':'ייעוץ זוגי','/services/parenting':'הדרכת הורים','/services/mediation':'גישור'};
const localPath = url => {
  const u = new URL(url);
  if (u.origin !== 'https://kesher.saharoni.com' || u.search || u.hash) throw Error('Unexpected site URL');
  return u.pathname;
};
export function approvedRow(w, staged, pdf, png, approval) {
  const expected = approval.pdfSha256[w.slug];
  if (approval.status !== 'approved-by-owner-attestation' || approval.scope !== 'wave-1' || approval.version !== '1.0' || !expected || sha256(pdf) !== expected) throw Error('PDF not in approved wave-one set: '+w.slug);
  if (!staged || staged.status !== 'awaiting-review' || staged.review !== null || staged.version !== '1.0' || staged.slug !== w.slug || !staged.checks?.passed) throw Error('Invalid staged review evidence: '+w.slug);
  const r = reviewRecord(w,pdf,png,staged.checks,{releaseCandidate:true});
  for (const key of ['sourceSha256','pdfSha256','previewSha256','bytes','pages']) if(r[key]!==staged[key]) throw Error('Staged evidence mismatch '+key+': '+w.slug);
  if(pdf.subarray(0,5).toString()!=='%PDF-' || png.subarray(0,8).toString('hex')!=='89504e470d0a1a0a') throw Error('Invalid asset magic: '+w.slug);
  const service = localPath(r.service);
  if (!serviceLabels[service]) throw Error('Unknown service: '+service);
  return {
    slug:r.slug,status:'published',title:r.title,description:r.description,category:r.category,audience:r.audience,
    version:r.version,updatedAt:approval.date,minutes:r.minutes,pages:r.pages,bytes:r.bytes,
    pdf:r.intendedPdfPath,preview:r.intendedPreviewPath,instructions:r.instructions,sections:r.sections,
    article:localPath(r.article),articleLabel:r.articleLabel,service,serviceLabel:serviceLabels[service],
    sources:[{label:r.referenceLabel,url:r.reference}],
    review:{reviewer:'אישור מקצועי נמסר על ידי בעל האתר',date:approval.date},
    sourceSha256:r.sourceSha256,pdfSha256:r.pdfSha256,previewSha256:r.previewSha256
  };
}
export function prepareFirstRelease(stage, { apply = false } = {}) {
  const approval = JSON.parse(fs.readFileSync(path.join(root,'scripts/printables-wave1-approval.json'),'utf8'));
  const staged = JSON.parse(fs.readFileSync(path.join(stage,'review-manifest.json'),'utf8'));
  if(staged.status!=='awaiting-review' || !Array.isArray(staged.resources) || staged.resources.length!==6 || Object.keys(approval.pdfSha256).length!==6) throw Error('Expected the six approved candidates only');
  const sources=worksheetsForWave('1');
  if(sources.length!==6 || new Set(staged.resources.map(r=>r.slug)).size!==6) throw Error('Unexpected review inventory');
  const assets=path.join(stage,'assets');
  const items=sources.map(w=>{
    const pdf=fs.readFileSync(path.join(assets,w.slug+'.pdf'));
    const png=fs.readFileSync(path.join(assets,w.slug+'.png'));
    return {row:approvedRow(w,staged.resources.find(r=>r.slug===w.slug),pdf,png,approval),pdf,png};
  });
  const rows=items.map(i=>i.row);
  releaseGate.validateRelease(rows,false);
  const manifest=path.join(root,'src/features/printables/published.json');
  const existing=JSON.parse(fs.readFileSync(manifest,'utf8'));
  if(existing.length!==0) throw Error('First-release helper requires empty published manifest; do not overwrite existing resources');
  const dir=path.join(root,'public/printables');
  if(items.some(i=>['.pdf','.png'].some(ext=>fs.existsSync(path.join(dir,i.row.slug+ext))))) throw Error('Destination file already exists; inspect manually');
  if(!apply) return {status:'ready-for-release-pr',resources:rows.map(r=>r.slug)};
  // Explicit local staging only. No git push, deployment, or workflow dispatch.
  const written=[];
  fs.mkdirSync(dir,{recursive:true});
  try {
    for(const i of items) for(const ext of ['pdf','png']){
      const dest=path.join(dir,i.row.slug+'.'+ext);
      fs.writeFileSync(dest,i[ext],{flag:'wx'}); written.push(dest);
    }
    releaseGate.validateRelease(rows,true);
    const tmp=manifest+'.release-tmp';
    fs.writeFileSync(tmp,JSON.stringify(rows,null,2)+'\n',{flag:'wx'});
    try {fs.renameSync(tmp,manifest);} catch(e){fs.unlinkSync(tmp);throw e;}
  } catch(e) {
    for(const p of written)fs.unlinkSync(p);
    throw e;
  }
  return {status:'staged-for-release-pr',resources:rows.map(r=>r.slug)};
}
if(process.argv[1] && fs.existsSync(process.argv[1]) && import.meta.url===pathToFileURL(fs.realpathSync(process.argv[1])).href){
  const stage=process.argv[2];
  if(!stage || stage.startsWith('--') || process.argv.slice(3).some(x=>x!=='--apply')) throw Error('Usage: node scripts/printables-promote-wave1.mjs <private-stage-directory> [--apply]');
  console.log(JSON.stringify(prepareFirstRelease(path.resolve(stage),{apply:process.argv.includes('--apply')}),null,2));
}
