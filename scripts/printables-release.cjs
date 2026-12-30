const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const root = path.resolve(__dirname, '..');
const manifest = require('../src/features/printables/published.json');
const categories = new Set(['זוגיות','הדרכת הורים','ADHD','גישור','מחוננים','משפחה','ויסות רגשי','כלכלת המשפחה','מעברים']);
const nonempty = x => typeof x === 'string' && x.trim().length > 0;
const isDate = x => typeof x === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(x) && !Number.isNaN(Date.parse(x)) && new Date(x).toISOString().slice(0,10) === x;
const assetPath = x => path.join(root, 'public', x);
function validateRelease(items, verifyAssets = true) {
  if (!Array.isArray(items)) throw new Error('Invalid printable manifest');
  const seen = new Set();
  for (const p of items) {
    if (!p || p.status !== 'published' || typeof p.slug !== 'string' || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(p.slug) || seen.has(p.slug)) throw new Error('Invalid or duplicate published printable');
    seen.add(p.slug);
    if (!p.review || !nonempty(p.review.reviewer) || !isDate(p.review.date) || !isDate(p.updatedAt)) throw new Error('Missing printable review: '+p.slug);
    if (!['title','description','audience','version','articleLabel','serviceLabel'].every(k=>nonempty(p[k])) || !categories.has(p.category)) throw new Error('Missing printable metadata: '+p.slug);
    if (!['minutes','pages','bytes'].every(k=>Number.isSafeInteger(p[k]) && p[k]>0)) throw new Error('Invalid printable dimensions: '+p.slug);
    if (p.pdf !== '/printables/'+p.slug+'.pdf' || p.preview !== '/printables/'+p.slug+'.png') throw new Error('Noncanonical printable asset path: '+p.slug);
    if (!/^\/blog\/[a-z0-9-]+$/.test(p.article) || !/^\/services\/[a-z0-9-]+$/.test(p.service)) throw new Error('Invalid related route: '+p.slug);
    if (!Array.isArray(p.instructions) || !p.instructions.length || !p.instructions.every(nonempty) || !Array.isArray(p.sections) || !p.sections.length || !p.sections.every(s=>s && nonempty(s.heading) && nonempty(s.text))) throw new Error('Missing accessible HTML equivalent: '+p.slug);
    if (!Array.isArray(p.sources) || !p.sources.length || !p.sources.every(s=>s && nonempty(s.label) && typeof s.url==='string' && /^https:\/\//.test(s.url))) throw new Error('Missing professional sources: '+p.slug);
    if (!['sourceSha256','pdfSha256','previewSha256'].every(k=>typeof p[k]==='string' && /^[a-f0-9]{64}$/.test(p[k]))) throw new Error('Missing printable fingerprints: '+p.slug);
    if (p.cards !== undefined && (!Array.isArray(p.cards) || p.cards.length < 2 || p.cards.length > 60 || !p.cards.every(c=>c && nonempty(c.title) && nonempty(c.text)))) throw new Error('Invalid approved card deck: '+p.slug);
    if (verifyAssets) {
      const pdf = fs.readFileSync(assetPath(p.pdf));
      const png = fs.readFileSync(assetPath(p.preview));
      if (sha256(pdf)!==p.pdfSha256 || sha256(png)!==p.previewSha256) throw new Error('Printable asset fingerprint mismatch: '+p.slug);
      if (pdf.subarray(0,5).toString()!=='%PDF-' || pdf.length!==p.bytes || png.subarray(0,8).toString('hex')!=='89504e470d0a1a0a') throw new Error('Invalid or stale printable files: '+p.slug);
    }
  }
  return items;
}
const printableRoutes = items => items.length ? ['/tools/printables', ...items.map(p=>'/tools/printables/'+p.slug)] : [];
module.exports = { validateRelease, printableRoutes, publishedPrintableRoutes: printableRoutes(validateRelease(manifest)) };
