import { readFile, mkdtemp, writeFile } from 'node:fs/promises';
import { existsSync, realpathSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { chromium } from 'playwright';
import { fontCSS } from './printables-pilot.mjs';
import { checkPdf } from './printables-review-pack.mjs';
export const advancedSources=JSON.parse(await readFile(new URL('./printables-advanced-sources.json',import.meta.url),'utf8'));
const names=JSON.parse(await readFile(new URL('../src/features/printables/download-names.json',import.meta.url),'utf8'));
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const sha=b=>createHash('sha256').update(b).digest('hex');
const command=(cmd,args)=>execFileSync(cmd,args,{encoding:'utf8',maxBuffer:8*1024*1024});
const css=`
@page{size:A4;margin:12mm 13mm}
*{box-sizing:border-box}body{margin:0;direction:rtl;font:11pt/1.4 "Kesher Hebrew",sans-serif;color:#263c32}
.sheet{height:272mm;display:flex;flex-direction:column;break-after:page}.sheet:last-child{break-after:auto}
header{display:flex;align-items:center;justify-content:space-between;border-top:4px solid #355b52;border-bottom:1px solid #cbd9ce;padding:8px 0}
.brand{font-size:15pt;font-weight:700}.sub,.draft{font-size:9pt;color:#405a4e}
h1{font-size:21pt;line-height:1.2;margin:10px 0 5px}h2{font-size:15pt;margin:8px 0 5px}h3{font-size:13pt;margin:0 0 5px}
p{margin:5px 0}.intro{background:#f1f5f0;padding:8px;border-radius:6px;border:1px solid #cbd9ce}
.cards{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(3,51mm);gap:3mm;margin:4mm 0;list-style:none;padding:0}
.card{border:1px dashed #6f8875;border-radius:6px;padding:4mm;break-inside:avoid;display:flex;flex-direction:column}
.card small{color:#405a4e;font-weight:bold}.card p:last-child{margin-top:auto}
.steps{list-style:none;display:grid;grid-template-columns:1fr 1fr;gap:3mm;margin:3mm 0;padding:0}.steps li{border:1px solid #cbd9ce;border-radius:6px;padding:3mm;min-height:34mm}
.write{margin:3mm 0;break-inside:avoid}.line{height:7mm;border-bottom:1px solid #b7c5ba}
table{width:100%;table-layout:fixed;border-collapse:collapse;margin:3mm 0;font-size:10pt}th,td{border:1px solid #9cae9f;padding:5px;text-align:right}thead th{background:#edf2eb}td{height:15mm}thead th:first-child{width:20%}
footer{margin-top:auto;border-top:1px solid #cbd9ce;padding-top:5px;font-size:8.5pt}a{color:#355b52;text-decoration:underline}
`;
function renderBlock(b){
 if(b.type==='steps')return '<ol class="steps">'+b.items.map(([title,text],i)=>'<li><h3>'+ (i+1)+'. '+esc(title)+'</h3><p>'+esc(text)+'</p></li>').join('')+'</ol>';
 if(b.type==='write')return '<section class="write"><h3>'+esc(b.title)+'</h3><p>'+esc(b.text)+'</p>'+'<div class="line" aria-hidden="true"></div>'.repeat(b.lines)+'</section>';
 if(b.type==='table')return '<table><thead><tr>'+b.headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+b.rows.map(r=>'<tr>'+r.map((c,i)=>i===0?'<th scope="row">'+esc(c)+'</th>':'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
 throw Error('Unknown advanced block: '+b.type);
}
export function renderAdvanced(w,fonts=''){
 if(w.status!=='draft'||w.expectedPages!==2||!names[w.slug]||!/^https:\/\/kesher\.saharoni\.com\/blog\//.test(w.article))throw Error('Invalid draft source');
 const pages=w.format==='cards'?[w.cards.slice(0,6),w.cards.slice(6)]:w.pages;
 if(!Array.isArray(pages)||pages.length!==w.expectedPages||(w.format==='cards'&&w.cards.length!==12))throw Error('Unexpected page or card count');
 const sections=pages.map((p,i)=>{
  const body=w.format==='cards'?'<ol class="cards">'+p.map(([title,text,hint],n)=>'<li class="card"><small>קלף '+(i*6+n+1)+'</small><h3>'+esc(title)+'</h3><p>'+esc(text)+'</p><p>'+esc(hint)+'</p></li>').join('')+'</ol>':'<h2>'+esc(p.heading)+'</h2>'+p.blocks.map(renderBlock).join('');
  return '<main class="sheet"><header><div><div class="brand">קשר | שירה סהרוני</div><div class="sub">ייעוץ זוגי, הדרכת הורים וגישור</div></div><span class="draft">טיוטה לבדיקה · '+esc(w.version)+'</span></header><h1>'+esc(w.title)+'</h1><p>'+esc(w.audience)+' · '+esc(w.minutes)+' דקות</p><div class="intro">'+esc(w.intro)+'</div>'+body+'<footer><p>'+esc(w.note)+'</p><p><a href="'+esc(w.article)+'">להעמקה באתר קשר</a> · <a href="'+esc(w.reference)+'">'+esc(w.referenceLabel)+'</a></p><p>kesher.saharoni.com · עמוד '+(i+1)+' מתוך '+pages.length+'</p></footer></main>';
 }).join('');
 return '<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="author" content="מערכת אתר קשר"><meta name="description" content="'+esc(w.intro)+'"><title>'+esc(w.title)+'</title><style>'+fonts+css+'</style></head><body>'+sections+'</body></html>';
}
export function advancedReadingContent(w){
 if(w.format==='cards'){
  const cards=w.cards.map(([title,text,hint])=>({title,text:text+'\n'+hint}));
  return {cards,sections:[...cards.map(c=>({heading:c.title,text:c.text})),{heading:'שימוש בטוח',text:w.note}]};
 }
 const sections=w.pages.flatMap(p=>p.blocks.flatMap(b=>{
  if(b.type==='steps')return b.items.map(([heading,text])=>({heading,text}));
  if(b.type==='write')return [{heading:b.title,text:b.text}];
  if(b.type==='table')return [{heading:'טבלה למילוי',text:[b.headers.join(' | '),...b.rows.map(r=>r.map(x=>x||'___').join(' | '))].join('\n')}];
  throw Error('Unknown reading block');
 }));
 return {sections:[...sections,{heading:'שימוש בטוח',text:w.note}]};
}
export async function generateAdvanced(){
 const out=await mkdtemp(join(tmpdir(),'kesher-advanced-review-'));
 const fonts=await fontCSS(); const browser=await chromium.launch({headless:true}); const records=[];
 try{
  for(const w of advancedSources){
   const filename=names[w.slug], pdfPath=join(out,filename), prefix=join(out,filename.slice(0,-4));
   const html=renderAdvanced(w,fonts), page=await browser.newPage({viewport:{width:695,height:1028}});
   try{
    await page.setContent(html,{waitUntil:'load'});await page.evaluate(()=>document.fonts.ready);await page.emulateMedia({media:'print'});
    const overflow=await page.locator('.sheet').evaluateAll(s=>s.some(el=>el.scrollHeight>el.clientHeight+2));
    if(overflow)throw Error('Advanced page overflow: '+w.slug);
    await page.pdf({path:pdfPath,format:'A4',preferCSSPageSize:true,printBackground:true,tagged:true});
   }finally{await page.close()}
   const checks=checkPdf(command('pdfinfo',[pdfPath]),command('pdftotext',[pdfPath,'-']),command('pdfinfo',['-url',pdfPath]),command('pdffonts',[pdfPath]),w,w.expectedPages);
   if(!checks.passed)throw Error(w.slug+' failed preflight: '+JSON.stringify(checks));
   command('pdftoppm',['-f','1','-l','1','-scale-to','1000','-png','-singlefile',pdfPath,prefix]);
   await writeFile(prefix+'.html',html);
   const pdf=await readFile(pdfPath),png=await readFile(prefix+'.png');
   records.push({slug:w.slug,filename,title:w.title,format:w.format,version:w.version,status:'awaiting-review',review:null,pages:w.expectedPages,bytes:pdf.length,sourceSha256:sha(JSON.stringify(w)),pdfSha256:sha(pdf),previewSha256:sha(png),category:w.category,audience:w.audience,minutes:w.minutes,description:w.intro,instructions:[w.intro],article:w.article,reference:w.reference,referenceLabel:w.referenceLabel,service:w.category==='זוגיות'?'/services/couples':'/services/parenting',...advancedReadingContent(w),checks});
  }
  await writeFile(join(out,'review-manifest.json'),JSON.stringify({status:'awaiting-review',resources:records},null,2)+'\n');
  return out;
 }finally{await browser.close()}
}
if(process.argv[1]&&existsSync(process.argv[1])&&import.meta.url===pathToFileURL(realpathSync(process.argv[1])).href)console.log(await generateAdvanced());
