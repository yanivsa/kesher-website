import { useState } from 'react';
import { Link } from 'react-router-dom';
import GuideVisual from '../../core/GuideVisual';
import styles from '../../core/Lab.module.css';
import { topics } from './topics';
export default function FamilyConnections() {
 const [selected,setSelected]=useState(0);
 return <section className={styles.exercise} aria-labelledby="family-title">
  <h2 id="family-title">בחרו תחום אחד לחיזוק הקשר</h2>
  <p>המפה אינה אבחון של המשפחה שלכם. כל נקודה מייצגת נושא לשיחה. בחרו נושא או קראו את המאמרים ישירות.</p>
  <GuideVisual mode="family" value={selected}/>
  <ul className={styles.topicGrid}>{topics.map((topic,i)=><li key={topic.id}><h3>{i+1}. {topic.title}</h3><p>{topic.tip}</p><button type="button" aria-pressed={i===selected} onClick={()=>setSelected(i)}>בחירה: {topic.title}</button><p><Link to={'/blog/'+topic.slug}>למאמר על {topic.title}</Link></p></li>)}</ul>
  <p role="status">הנושא שנבחר: <strong>{topics[selected].title}</strong></p>
  <p>הצעות לתרגול בלבד. אפשר להתאים לגיל, לצרכים ולמצב המשפחתי. במצב של פחד או אלימות, בטיחות קודמת לתרגילי תקשורת.</p>
  <p>מקורות להרחבה: <a href="https://www.unicef.org/parenting/child-care/9-tips-for-better-communication" lang="en" dir="ltr">UNICEF – Communication with your young child</a> · <a href="https://www.unicef.org/parenting/child-care/11-tips-communicating-your-teen" lang="en" dir="ltr">UNICEF – Communication with your teen</a>.</p>
 </section>;
}
