// Pilot only: drafts are never placed in public/ or connected to publishing.
import { chromium } from 'playwright';
import { existsSync, realpathSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { readFile, mkdtemp, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

import { wave2Worksheets } from './printables-wave2.mjs';
import { additionalWorksheets } from './printables-pilot-additional.mjs';

export const worksheets = [
  {
    slug: 'weekly-couple-check-in', category: 'זוגיות', format: 'worksheet', version: '0.1', status: 'draft',
    title: 'שיחה זוגית שבועית ב־15 דקות', audience: 'זוגות', minutes: 15,
    article: 'https://kesher.saharoni.com/blog/communication-breakdown',
    articleLabel: 'להעמקה: איך מחזירים את התקשורת לזוגיות?',
    service: 'https://kesher.saharoni.com/services/couples',
    reference: 'https://www.gottman.com/blog/how-to-have-a-state-of-the-union-meeting/',
    referenceLabel: 'Gottman Institute – השראה מקצועית לשיחה זוגית קבועה',
    intro: 'בחרו רגע שקט שבו שניכם רוצים לדבר. הקדישו 3 דקות להערכה, 8 דקות להקשבה ו־4 דקות להחלטה משותפת. כל אחד מדבר בתורו; השני מקשיב ומשקף לפני שהוא מציע פתרון.',
    example: 'למשל: שמחתי ששאלת איך עבר עליי היום. השבוע הייתי רוצה שנמצא ערב אחד בלי טלפונים.',
    prompts: [
      ['01','רגע טוב שהיה לנו השבוע','כל אחד משתף בדבר אחד שהעריך אצל השני.',3],
      ['02','מה הייתי רוצה שתבין או תביני עליי?','דברו על צורך או רגש אחד, בלי האשמות. אפשר לשאול: האם הבנתי אותך נכון?',3],
      ['03','מה נעשה אחרת בשבוע הקרוב?','בחרו שינוי אחד קטן ומעשי. מי יעשה מה, ומתי?',3],
    ],
    checkIn: 'המועד לשיחה הבאה: __________________',
    note: 'אם השיחה אינה בטוחה או שיש פחד, כפייה או אלימות, לא חייבים לקיים אותה יחד. אפשר לפנות לתמיכה מקצועית בנפרד. הכלי אינו אבחון או תחליף לייעוץ.',
  },
  {
    slug: 'family-screen-agreement', category: 'הדרכת הורים', format: 'agreement', version: '0.1', status: 'draft',
    title: 'הסכם מסכים משפחתי להדפסה', audience: 'הורים וילדים בגיל בית הספר', minutes: 15,
    article: 'https://kesher.saharoni.com/blog/parenting-back-to-school-screen-limits',
    articleLabel: 'להעמקה: גבולות מסכים בלי מלחמות',
    service: 'https://kesher.saharoni.com/services/parenting',
    reference: 'https://www.healthychildren.org/English/family-life/Media/Pages/How-to-Make-a-Family-Media-Use-Plan.aspx',
    referenceLabel: 'American Academy of Pediatrics – תכנון שימוש משפחתי במדיה',
    intro: 'בחרו כללים יחד בזמן רגוע. התאימו אותם לגיל, ללימודים, לקשרים חברתיים ולשינה. נסו שבוע אחד, ובדקו מה עבד לפני שמשנים את הכללים.',
    example: 'למשל: בסיום משחק נתאם מראש תזכורת ונבחר פעילות אחרת. גם ההורים מניחים את הטלפון בזמן הארוחה.',
    prompts: [
      ['01','מתי ואיפה נשתמש במסכים?','החליטו על זמן מתאים בימי לימודים ובסופי שבוע.',2],
      ['02','מתי כולנו בוחרים להיות בלי מסכים?','בחרו מקום או זמן אחד, למשל בזמן ארוחה או לפני השינה.',2],
      ['03','איך נסיים כשיגיע הזמן?','קבעו תזכורת, דרך לסיים בנחת ופעילות חלופית.',2],
      ['04','מה גם המבוגרים מתחייבים לעשות?','בחרו דוגמה אישית והסכמה לגבי חריגים, בלי ענישה או השפלה.',2],
    ],
    checkIn: 'נבדוק את ההסכם שוב בתאריך: ________________',
    note: 'אין כלל אחד שמתאים לכל ילד. הסכמות יש להתאים לצרכים, גיל ובטיחות. אין צורך לחתום או לשתף פרטים אישיים. הכלי אינו תחליף להדרכה מקצועית.',
  },
  ...additionalWorksheets
];

const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const CSS = `
@page { size:A4; margin:13mm; }
* {box-sizing:border-box}
body {margin:0;color:#263c32;font:12pt/1.45 "Kesher Hebrew",sans-serif;direction:rtl}
.sheet {min-height:269mm;display:flex;flex-direction:column;}
header {border-top:5px solid #345b48;padding:10px 0 9px;border-bottom:1px solid #cbd9ce;display:flex;align-items:center;justify-content:space-between;gap:8px}
.brandGroup {display:flex;align-items:center;gap:10px}
.brandMark {display:grid;place-items:center;width:36px;height:36px;flex:0 0 36px;border-radius:12px 12px 12px 4px;background:#355b52;color:#fff;font-size:18pt;font-weight:700}
.brand {font-size:17pt;font-weight:700}
.sub {font-size:10pt;color:#46564a}
.draft {font-size:9pt;border:1px solid #789181;border-radius:4px;padding:4px 7px;white-space:nowrap}
h1 {font-size:24pt;line-height:1.22;margin:12px 0 4px;letter-spacing:-.15px}
.meta {font-size:10pt;color:#46564a;margin:0 0 10px}
.intro {border:1px solid #cbd9ce;background:#f5f7f3;border-radius:7px;padding:9px 12px;margin-bottom:7px}
.example {font-size:10.5pt;margin:4px 0 11px;color:#46564a}
section {break-inside:avoid;margin:0 0 9px}
h2 {font-size:13pt;margin:0;display:flex;align-items:center;gap:8px}
.num {font-size:10pt;color:#345b48;border:1px solid #789181;border-radius:50%;width:24px;height:24px;display:inline-flex;align-items:center;justify-content:center}
.hint {font-size:10.5pt;margin:3px 32px 0 0;color:#46564a}
.line {height:11mm;border-bottom:1px solid #b8c9bd;margin-inline-start:32px}
.worktable{width:100%;border-collapse:collapse;table-layout:fixed;margin:8px 0 12px;font-size:10pt;break-inside:avoid}
.worktable th,.worktable td{border:1px solid #9cae9f;padding:5px 7px;text-align:right;vertical-align:middle;overflow-wrap:anywhere}
.worktable th{background:#edf2eb;font-weight:700}
.worktable th:first-child{width:23%}
.worktable td{height:14mm}
.routine{list-style:none;padding:0;margin:8px 0 12px;display:grid;grid-template-columns:1fr 1fr;gap:8px}
.routine li{display:flex;align-items:center;gap:9px;border:1px solid #9cae9f;border-radius:6px;min-height:21mm;padding:8px 10px;font-size:13pt;font-weight:700;break-inside:avoid}
.tick{display:inline-block;width:9mm;height:9mm;border:1.5px solid #345b48;flex:none}
.step{font-size:10pt;color:#46564a}
.check {border:1px solid #cbd9ce;padding:10px 12px;border-radius:6px;margin-top:7px;font-weight:700;font-size:11pt}
footer {margin-top:auto;border-top:1px solid #cbd9ce;padding-top:9px;font-size:9pt;line-height:1.4}
footer p {margin:3px 0}
a {color:#345b48;text-decoration:underline;text-underline-offset:2px}
.domain {direction:ltr;unicode-bidi:isolate;display:inline-block}
`;
function renderActivity(w) {
  if (w.table) return '<table class="worktable"><caption style="text-align:right;font-weight:700;margin-bottom:4px">ממלאים יחד או לבד, לפי הצורך</caption><thead><tr>'+w.table.headers.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+w.table.rows.map(r=>'<tr>'+r.map((c,i)=>i===0?'<th scope="row">'+esc(c)+'</th>':'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  if(w.checklist) return '<ol class="routine">'+w.checklist.map((item,i)=>'<li><span class="tick" aria-hidden="true"></span><span class="step">'+(i+1)+'.</span><span>'+esc(item)+'</span></li>').join('')+'</ol>';
  return '';
}
export function renderWorksheet(w, fonts = '', { releaseCandidate = false } = {}) {
  if (w.status !== 'draft' || !/^[a-z0-9-]+$/.test(w.slug) || !w.article.startsWith('https://kesher.saharoni.com/blog/')) throw new Error('Invalid pilot source');
  return '<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="author" content="KESHER"><meta name="description" content="'+esc(w.title)+'"><title>'+esc(w.title)+'</title><style>'+fonts+CSS+'</style></head><body><main class="sheet"><header><div class="brandGroup"><span class="brandMark" aria-hidden="true">ש</span><div><div class="brand">קשר | שירה סהרוני</div><div class="sub">ייעוץ זוגי, הדרכת הורים וגישור</div></div></div><span class="draft">'+(releaseCandidate ? 'גרסה 1.0' : 'טיוטה לבדיקה · '+esc(w.version))+'</span></header><h1>'+esc(w.title)+'</h1><p class="meta">'+esc(w.audience)+' · '+w.minutes+' דקות · תאריך: __________</p><div class="intro">'+esc(w.intro)+'</div><p class="example">'+esc(w.example)+'</p>'+renderActivity(w)+w.prompts.map(([n,title,hint,count])=>'<section><h2><span class="num">'+esc(n)+'</span>'+esc(title)+'</h2><p class="hint">'+esc(hint)+'</p>'+'<div class="line" aria-hidden="true"></div>'.repeat(count)+'</section>').join('')+'<div class="check">'+esc(w.checkIn)+'</div><footer><p>'+esc(w.note)+'</p><p><a href="'+esc(w.article)+'">'+esc(w.articleLabel)+'</a> · <span class="domain">kesher.saharoni.com</span></p><p><a href="'+esc(w.reference)+'">'+esc(w.referenceLabel)+'</a></p></footer></main></body></html>';
}
export async function fontCSS() {
  // Require an explicitly installed, licensed font rather than silently falling back.
  const faces = await Promise.all([['Regular',400],['Bold',700]].map(async ([style,weight])=>{
    const path = execFileSync('fc-match',['-f','%{file}', 'Noto Sans Hebrew:style='+style],{encoding:'utf8'}).trim();
    if (!/NotoSansHebrew[^/]*\.ttf$/i.test(path)) throw new Error('Install the licensed Noto Sans Hebrew '+style+' font before generating drafts.');
    const data = await readFile(path);
    return '@font-face{font-family:"Kesher Hebrew";font-weight:'+weight+';src:url(data:font/ttf;base64,'+data.toString('base64')+') format("truetype");}';
  }));
  return faces.join('\n');
}
export const worksheetsForWave = (wave = '1') => {
  if (wave === '1') return worksheets;
  if (wave === '2') return wave2Worksheets;
  throw new Error('Unknown printable wave: ' + wave);
};
export async function generatePilot({ releaseCandidate = false, wave = '1' } = {}) {
  const selected = worksheetsForWave(wave);
  const out = await mkdtemp(join(tmpdir(),'kesher-printables-'));
  const fonts = await fontCSS();
  const browser = await chromium.launch({headless:true});
  try {
    for(const w of selected) {
      const html = renderWorksheet(w,fonts,{ releaseCandidate });
      const page = await browser.newPage({viewport:{width:695,height:1024}});
      try {
        await page.setContent(html,{waitUntil:'load'});
        await page.evaluate(()=>document.fonts.ready);
        await page.emulateMedia({media:'print'});
        const height = await page.locator('.sheet').evaluate(el=>el.getBoundingClientRect().height);
        if(height > 271*96/25.4) throw new Error('A4 content overflow: '+w.slug);
        await page.pdf({path:join(out,w.slug+'.pdf'),format:'A4',preferCSSPageSize:true,printBackground:true,tagged:true});
        await writeFile(join(out,w.slug+'.html'),html,'utf8');
      } finally { await page.close(); }
    }
    await writeFile(join(out,'manifest.json'),JSON.stringify(selected,null,2),'utf8');
    return out;
  } finally { await browser.close(); }
}
if (process.argv[1] && existsSync(process.argv[1]) && import.meta.url===pathToFileURL(realpathSync(process.argv[1])).href) {
  console.log(await generatePilot({ releaseCandidate: process.argv.includes('--release-candidate'), wave: process.argv.includes('--wave-2') ? '2' : '1' }));
}
