import { useEffect, useRef, useState } from 'react';
import OptionalScene from '../../core/OptionalScene';
import styles from '../../core/Lab.module.css';
import { scenarios, constructiveOption, professionalSources, type ResponseKind } from './scenarios';

const resultLabels: Record<ResponseKind, string> = {
  escalate: 'אפשרות להסלמה',
  withdraw: 'אפשרות להתרחקות',
  connect: 'אפשרות להתקרבות'
};

/** DOM-first educational exercise; the optional visual never controls progress. */
export default function ConflictCycle() {
  const [index, setIndex] = useState(0);
  const [kind, setKind] = useState<ResponseKind | null>(null);
  const [complete, setComplete] = useState(false);
  const focusTarget = useRef<HTMLHeadingElement>(null);
  const shouldFocus = useRef(false);
  useEffect(() => { if (shouldFocus.current) { focusTarget.current?.focus(); shouldFocus.current = false; } }, [index, complete]);
  const scenario = scenarios[index];
  const answer = scenario.options.find(option => option.kind === kind);
  const restart = () => { if (index === 0 && !complete) focusTarget.current?.focus(); else shouldFocus.current = true; setIndex(0); setKind(null); setComplete(false); };
  const advance = () => {
    if (!answer) return;
    shouldFocus.current = true;
    if (index === scenarios.length - 1) setComplete(true);
    else { setIndex(index + 1); setKind(null); }
  };

  return (
    <section className={styles.exercise} aria-labelledby="conflict-cycle-title" dir="rtl">
      <h2 id="conflict-cycle-title">תרגול תגובות במעגל המריבות</h2>
      <p>בחרו תגובה לכל אחד מחמשת המצבים וקראו מה עשוי לקרות בהמשך. אין כאן ציון או תשובה שמבטיחה תוצאה.</p>
      <h3 ref={focusTarget} tabIndex={-1}>{complete ? "סיימתם את התרגול" : `תרחיש ${index + 1} מתוך ${scenarios.length}: ${scenario.title}`}</h3>
      {complete ? (
        <div>
          <p role="status">בחרו רעיון אחד שתרצו לנסות בשיחה רגועה, כאשר הדבר בטוח ומתאים לשניכם.</p>
          <button type="button" onClick={restart}>התחלה מחדש</button>
        </div>
      ) : (
        <>
          <fieldset>
            <legend>{scenario.situation}</legend>
            {scenario.options.map(option => (
              <div key={option.kind} className={styles.option}>
                <label>
                  <input type="radio" name="conflict-response" value={option.kind}
                    checked={kind === option.kind} onChange={() => setKind(option.kind)} />
                  {' '}{option.text}
                </label>
              </div>
            ))}
          </fieldset>
          <OptionalScene kind={kind} />
          <div aria-live="polite" aria-atomic="true">
            {answer && (
              <>
                <h3>{resultLabels[answer.kind]}</h3>
                <p>{answer.consequence}</p>
                <p><strong>ניסוח אפשרי:</strong> {constructiveOption(scenario)?.text}</p>
                <p><strong>תרגיל:</strong> {scenario.exercise}</p>
              </>
            )}
          </div>
          <button type="button" disabled={!answer} onClick={advance}>
            {index === scenarios.length - 1 ? 'סיום התרגול' : 'לתרחיש הבא'}
          </button>
          <button type="button" onClick={restart}>התחלה מחדש</button>
        </>
      )}
      <p>התרגול מיועד ללמידה בלבד ואינו אבחון או תחליף לייעוץ מקצועי. במצב של פחד, כפייה או אלימות, אין להשתמש בו כדי לנסות לתקן את המצב באמצעות שיחה זוגית; עדיף לפנות לעזרה מתאימה באופן בטוח.</p>
      <details className={styles.guide}><summary>כל חמשת התרחישים והצעות לשיחה (גם בלי תלת־ממד)</summary>{scenarios.map(item => <section key={item.id}><h3>{item.title}</h3><p>{item.situation}</p><p>{constructiveOption(item)?.text}</p><p>{item.exercise}</p></section>)}</details>
      <h3>מקורות להרחבה</h3>
      <ul>{professionalSources.map(source => <li key={source.url}><a href={source.url} lang="en" dir="ltr">{source.title}</a></li>)}</ul>
    </section>
  );
}
