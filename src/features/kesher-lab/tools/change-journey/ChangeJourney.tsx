import { useState } from 'react';
import { Link } from 'react-router-dom';
import GuideVisual from '../../core/GuideVisual';
import styles from '../../core/Lab.module.css';
import { steps } from './steps';
export default function ChangeJourney() {
 const [selected,setSelected]=useState(0);
 return <section className={styles.exercise} aria-labelledby="journey-title">
  <h2 id="journey-title">ארבע תחנות להיכרות עם הדרך</h2>
  <p>התחנה הראשונה היא הכנה עצמית; שלוש התחנות הבאות מבוססות על תיאור הליווי באתר של שירה. זו המחשה, לא התחייבות למספר מפגשים או לתוצאה.</p>
  <GuideVisual mode="journey" value={selected}/>
  <div className={styles.actions} aria-label="תחנות המסע">{steps.map((s,i)=><button type="button" key={s.id} aria-pressed={i===selected} onClick={()=>setSelected(i)}>{i+1}. {s.title}</button>)}</div>
  <div aria-live="polite" aria-atomic="true"><h3>תחנה {selected+1}: {steps[selected].title}</h3><p>{steps[selected].description}</p></div>
  <div className={styles.actions}><button type="button" disabled={selected===0} onClick={()=>setSelected(i=>Math.max(0,i-1))}>לתחנה הקודמת</button><button type="button" disabled={selected===steps.length-1} onClick={()=>setSelected(i=>Math.min(steps.length-1,i+1))}>לתחנה הבאה</button><button type="button" onClick={()=>setSelected(0)}>חזרה להתחלה</button></div>
  <details className={styles.guide}><summary>כל ארבע התחנות לקריאה</summary><ol>{steps.map(s=><li key={s.id}><h3>{s.title}</h3><p>{s.description}</p></li>)}</ol></details>
  <p>הליווי מותאם לזוג ולנסיבות. במצבי אלימות או סכנה, ליווי זוגי משותף אינו המענה המתאים.</p>
  <p>מקור: <Link to="/services/couples">תיאור הליווי הזוגי אצל שירה סהרוני</Link>.</p>
 </section>;
}
