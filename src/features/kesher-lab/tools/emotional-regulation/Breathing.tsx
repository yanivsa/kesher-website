import { useEffect, useState } from 'react';
import GuideVisual from '../../core/GuideVisual';
import styles from '../../core/Lab.module.css';
export function breathPhase(elapsed: number) {return elapsed%8<4?'in':'out';}
export default function Breathing() {
 const [duration,setDuration]=useState(60);
 const [elapsed,setElapsed]=useState(0);
 const [active,setActive]=useState(false);
 const complete=elapsed>=duration;
 const running=active&&!complete;
 const remaining=duration-elapsed;
 const phase=breathPhase(elapsed);
 useEffect(()=>{
  if(!running)return;
  const timer=window.setInterval(()=>setElapsed(s=>Math.min(duration,s+1)),1000);
  const onHidden=()=>{if(document.hidden)setActive(false);};
  document.addEventListener('visibilitychange',onHidden);
  return()=>{window.clearInterval(timer);document.removeEventListener('visibilitychange',onHidden);};
 },[running,duration]);
 const reset=()=>{setActive(false);setElapsed(0);};
 const start=()=>{if(complete)setElapsed(0);setActive(true);};
 return <section className={styles.exercise} aria-labelledby="regulation-title">
  <h2 id="regulation-title">תרגול נשימה עדינה</h2>
  <p>שבו בנוחות. אם מתאים לכם, שאפו ונשפו בעדינות, בלי לעצור את הנשימה או להכריח את הגוף לעמוד בקצב. אפשר לנשום בקצב טבעי במקום לעקוב אחר ההמחשה.</p>
  <label>משך התרגול<select value={duration} disabled={running} onChange={e=>{reset();setDuration(Number(e.target.value));}}><option value={60}>דקה אחת</option><option value={120}>שתי דקות</option><option value={300}>חמש דקות</option></select></label>
  <p className={styles.timer} role="timer" aria-label="זמן נותר" dir="ltr">{Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')}</p>
  <p aria-live="polite" aria-atomic="true">{complete?'התרגול הסתיים. חזרו לנשימה טבעית.':running?(phase==='in'?'שאיפה עדינה':'נשיפה עדינה'):(elapsed?'התרגול בהשהיה. נשמו כרגיל.':'מוכנים? התחילו רק כשנוח לכם.')}</p>
  <GuideVisual mode="breathing" value={running&&phase==='in'?1.25:.88}/>
  <div className={styles.actions}><button type="button" onClick={running?()=>setActive(false):start}>{running?'השהיה':complete?'תרגול נוסף':elapsed?'המשך':'התחלת תרגול'}</button><button type="button" onClick={reset} disabled={!running&&!elapsed}>עצירה ואיפוס</button></div>
  <h3>אפשר גם ללא מסך</h3><p>נשמו בעדינות דרך האף, אם נוח, ושחררו את האוויר בנינוחות. אם הספירה אינה נוחה, ותרו עליה. הפסיקו אם אתם חשים סחרחורת, קוצר נשימה או אי נוחות. התרגול אינו טיפול רפואי או תחליף לייעוץ; במקרה של תסמינים חריגים או חמורים פנו לעזרה רפואית.</p>
  <p>מקור להרחבה: <a href="https://www.nhs.uk/mental-health/self-help/guides-tools-and-activities/breathing-exercises-for-stress/" lang="en" dir="ltr">NHS – Breathing exercises for stress</a>.</p>
 </section>;
}
