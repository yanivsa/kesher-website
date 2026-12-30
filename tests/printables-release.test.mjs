import { createRequire } from 'node:module';
import { describe, expect, it } from 'vitest';
const require = createRequire(import.meta.url);
const { validateRelease, printableRoutes, publishedPrintableRoutes } = require('../scripts/printables-release.cjs');
const manifest = require('../src/features/printables/published.json');
const example = {
  sourceSha256:'a'.repeat(64),pdfSha256:'b'.repeat(64),previewSha256:'c'.repeat(64),
  slug:'test-resource',status:'published',title:'כלי לבדיקה',description:'תיאור',category:'זוגיות',audience:'זוגות',version:'1.0',updatedAt:'2026-12-30',minutes:15,pages:1,bytes:100,
  pdf:'/printables/test-resource.pdf',preview:'/printables/test-resource.png',instructions:['הוראה'],sections:[{heading:'כותרת',text:'טקסט'}],
  article:'/blog/test',articleLabel:'מאמר',service:'/services/couples',serviceLabel:'שירות',sources:[{label:'מקור',url:'https://example.org/'}],review:{reviewer:'Test fixture only',date:'2026-12-30'}
};
describe('printable release gate',()=>{
  it('routes exactly the validated published resources and never drafts',()=>{
    expect(publishedPrintableRoutes).toEqual(printableRoutes(validateRelease(manifest)));
    expect(printableRoutes([])).toEqual([]);
    expect(printableRoutes(validateRelease([example],false))).toEqual(['/tools/printables','/tools/printables/test-resource']);
    expect(()=>validateRelease([{...example,status:'draft'}],false)).toThrow();
  });
  it('validates optional interactive cards only in a published resource',()=>{
    const cards=[{title:'אחד',text:'שאלה ראשונה'},{title:'שניים',text:'שאלה שנייה'}];
    expect(validateRelease([{...example,cards}],false)).toHaveLength(1);
    for(const bad of [[],[{title:'',text:'שאלה'}],cards.map(x=>({...x,text:''}))]){
      expect(()=>validateRelease([{...example,cards:bad}],false)).toThrow();
    }
  });
  it('requires real review metadata and prevents duplicates, traversal and missing accessible text',()=>{
    for(const patch of [{review:null},{review:{reviewer:'',date:'2026-12-30'}},{slug:'../bad'},{pdf:'/elsewhere.pdf'},{sections:[]},{bytes:0},{pdfSha256:''},{previewSha256:'bad'},{updatedAt:'2026-02-31'}]){
      expect(()=>validateRelease([{...example,...patch}],false)).toThrow();
    }
    expect(()=>validateRelease([example,example],false)).toThrow();
    expect(()=>validateRelease([example])).toThrow();
  });
});
