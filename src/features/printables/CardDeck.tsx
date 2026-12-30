import { useState } from 'react';
export interface PrintableCard { title:string; text:string }
export default function CardDeck({cards}:{cards:readonly PrintableCard[]}) {
  const [index,setIndex]=useState(0);
  if (!cards.length) return null;
  const i=index%cards.length;
  const next=()=>setIndex(v=>(v+1)%cards.length);
  const random=()=>setIndex(v=>cards.length<2?0:(v+1+Math.floor(Math.random()*(cards.length-1)))%cards.length);
  return <section aria-label="משחק קלפים אינטראקטיבי" style={{border:'1px solid #cbd9ce',borderRadius:16,padding:'1rem',marginBlock:'1.5rem'}}>
    <h2>משחק קלפים בטלפון או במחשב</h2><p>בחרו קלף, שוחחו או דלגו. אין ניקוד ואין חובה לענות. לא נשמרות תשובות.</p>
    <div aria-live="polite" aria-atomic="true"><p>קלף {i+1} מתוך {cards.length}</p><h3>{cards[i].title}</h3><p style={{whiteSpace:'pre-line'}}>{cards[i].text}</p></div>
    <div style={{display:'flex',gap:12,flexWrap:'wrap'}}>
      <button type="button" onClick={next} style={{minHeight:44,padding:'0.65rem 1rem'}}>הקלף הבא</button>
      <button type="button" onClick={random} style={{minHeight:44,padding:'0.65rem 1rem'}}>שלפו קלף אקראי</button>
      <button type="button" onClick={()=>setIndex(0)} style={{minHeight:44,padding:'0.65rem 1rem'}}>התחלה מחדש</button>
    </div>
  </section>;
}
