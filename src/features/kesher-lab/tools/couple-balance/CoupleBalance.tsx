import { useState } from 'react';
import GuideVisual from '../../core/GuideVisual';
import styles from '../../core/Lab.module.css';
import { prompts } from './prompts';
export default function CoupleBalance() {
 const [selected,setSelected]=useState(0);
 const item=prompts[selected];
 return <section className={styles.exercise} aria-labelledby="balance-title">
  <h2 id="balance-title">חמש שאלות לשיחה זוגית</h2>
  <p>איזון אינו בהכרח חלוקה שווה בכל רגע. בחרו נושא שמתאים לכם, והקדישו זמן להקשיב לשתי נקודות המבט. אין כאן מדד לזוגיות טובה או ציון לאחד הצדדים.</p>
  <GuideVisual mode="balance" value={selected}/>
  <div className={styles.actions} aria-label="נושאים לשיחה">{prompts.map((p,i)=><button key={p.id} type="button" aria-pressed={selected===i} onClick={()=>setSelected(i)}>{p.title}</button>)}</div>
  <div aria-live="polite" aria-atomic="true"><h3>{item.title}</h3><p>{item.question}</p><p><strong>הצעה מעשית:</strong> {item.action}</p></div>
  <button type="button" onClick={()=>setSelected(0)}>חזרה לנושא הראשון</button>
  <details className={styles.guide}><summary>כל השאלות לקריאה גם ללא המחשה</summary>{prompts.map(p=><section key={p.id}><h3>{p.title}</h3><p>{p.question}</p><p>{p.action}</p></section>)}</details>
  <p>לא צריך להקליד תשובות או להסכים על הכול. אין שמירת תשובות. במצב של פחד, כפייה או אלימות, בטיחות קודמת לשיחה משותפת ופנייה לעזרה מתאימה חשובה יותר מהתרגול.</p>
  <p>מקורות להרחבה: <a href="https://extension.usu.edu/relationships/faq/how-to-understand-what-your-partner-is-really-thinking" lang="en" dir="ltr">Utah State University Extension – Speaker-listener technique</a> · <a href="https://www.gottman.com/blog/how-to-communicate-better-with-your-partner/" lang="en" dir="ltr">The Gottman Institute – Communication</a>.</p>
 </section>;
}
