import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { readFile, writeFile } from 'node:fs/promises';
import { existsSync, realpathSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { generatePilot, worksheetsForWave } from './printables-pilot.mjs';

const sha256 = data => createHash('sha256').update(data).digest('hex');
const run = (cmd,args) => execFileSync(cmd,args,{encoding:'utf8',maxBuffer:8*1024*1024});
export function reviewRecord(w, pdf, preview, checks, { releaseCandidate = false } = {}) {
  if (w.status !== 'draft' || !checks?.passed || !pdf.length || !preview.length) throw new Error('Unchecked candidate: '+w.slug);
  return {
    slug:w.slug,title:w.title,category:w.category,version:releaseCandidate?'1.0':w.version,status:'awaiting-review',
    sourceSha256:sha256(JSON.stringify(w)),pdfSha256:sha256(pdf),previewSha256:sha256(preview),
    bytes:pdf.length,pages:checks.pages,article:w.article,reference:w.reference,
    audience:w.audience,minutes:w.minutes,description:w.intro,articleLabel:w.articleLabel,service:w.service,referenceLabel:w.referenceLabel,
    intendedPdfPath:'/printables/'+w.slug+'.pdf',intendedPreviewPath:'/printables/'+w.slug+'.png',
    instructions:[w.intro,w.example],sections:[
      ...(w.table?[{heading:'טבלה למילוי',text:[w.table.headers.join(' | '),...w.table.rows.map(r=>r.map(c=>c||'___').join(' | '))].join('\n')}]:[]),
      ...(w.checklist?[{heading:'פעולות לסימון',text:w.checklist.join('\n')}]:[]),
      ...w.prompts.map(([,heading,text])=>({heading,text})),
      {heading:'המשך ומעקב',text:w.checkIn},{heading:'הערה לשימוש בטוח',text:w.note}
    ],review:null,checks
  };
}
export function checkPdf(info,text,urls,fonts,w,expectedPages=1) {
  const pages=Number(info.match(/^Pages:\s+(\d+)/m)?.[1]);
  const size=info.match(/^Page size:\s+([\d.]+)\s+x\s+([\d.]+)\s+pts/m);
  const a4=!!size && Math.abs(Number(size[1])-595.28)<2 && Math.abs(Number(size[2])-841.89)<2;
  const hebrew=(text.match(/[\u0590-\u05ff]/g)||[]).length>=80;
  const linkSet=new Set(urls.split(/\s+/).filter(s=>/^https?:\/\//.test(s)));
  const links=linkSet.size===2 && linkSet.has(w.article) && linkSet.has(w.reference);
  const embeddedHebrew=fonts.split('\n').some(l=>/NotoSansHebrew/i.test(l)&&/\byes\s+(?:yes|no)\s+yes\s+\d+\s+\d+\s*$/.test(l));
  const tagged=/^Tagged:\s+yes/im.test(info);
  const safe=/^JavaScript:\s+no/im.test(info)&&/^Encrypted:\s+no/im.test(info);
  return {pages,a4,hebrew,links,embeddedHebrew,tagged,safe,passed:pages===expectedPages&&a4&&hebrew&&links&&embeddedHebrew&&tagged&&safe};
}
export async function prepareReviewPack({ releaseCandidate = false, wave = '1' } = {}) {
  const out=await generatePilot({ releaseCandidate, wave });
  const records=[];
  for(const w of worksheetsForWave(wave)){
    const pdfPath=join(out,w.slug+'.pdf');
    const checks=checkPdf(run('pdfinfo',[pdfPath]),run('pdftotext',[pdfPath,'-']),run('pdfinfo',['-url',pdfPath]),run('pdffonts',[pdfPath]),w);
    if(!checks.passed) throw new Error(w.slug+' failed PDF checks: '+JSON.stringify(checks));
    const prefix=join(out,w.slug);
    run('pdftoppm',['-f','1','-l','1','-scale-to','1000','-png','-singlefile',pdfPath,prefix]);
    records.push(reviewRecord(w,await readFile(pdfPath),await readFile(prefix+'.png'),checks,{ releaseCandidate }));
  }
  await writeFile(join(out,'review-manifest.json'),JSON.stringify({status:'awaiting-review',resources:records},null,2)+'\n','utf8');
  return out;
}
if(process.argv[1] && existsSync(process.argv[1]) && import.meta.url===pathToFileURL(realpathSync(process.argv[1])).href) console.log(await prepareReviewPack({ releaseCandidate: process.argv.includes('--release-candidate'), wave: process.argv.includes('--wave-2') ? '2' : '1' }));
