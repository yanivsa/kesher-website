import names from './download-names.json';
const localized = names as Record<string,string>;
export function printableDownloadName(slug:string,title:string):string {
  if(Object.prototype.hasOwnProperty.call(localized,slug)) return localized[slug];
  const cleaned = title.normalize('NFC').replace(/[\u0591-\u05c7]/g, c=>/[\u05be\u05c0\u05c3\u05c6]/.test(c)?'-':'').replace(/[^\p{L}\p{N}]+/gu,'-').replace(/^-+|-+$/g,'');
  const safe=Array.from(cleaned).slice(0,72).join('').replace(/-+$/g,'');
  return (safe||'כלי-קשר-להדפסה')+'.pdf';
}
