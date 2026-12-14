import { useState } from 'react';
import { scenarios, constructiveOption, professionalSources, type ResponseKind } from './scenarios';

const resultLabels: Record<ResponseKind, string> = {
  escalate: 'אפשרות להסלמה',
  withdraw: 'אפשרות להתרחקות',
  connect: 'אפשרות להתקרבות'
};

/** DOM-first interactive layer. A future optional 3D scene can mirror this state. */
export default function ConflictCycle() {
  const [index, setIndex] = useState(0);
  const [kind, setKind] = useState<ResponseKind | null>(null);
  const [complete, setComplete] = useState(false);
  const scenario = scenarios[index];
  const answer = scenario.options.find(option => option.kind === kind);
  const restart = () => { setIndex(0); setKind(null); setComplete(false); };
  const advance = () => {
    if (!answer) return;
    if (index === scenarios.length - 1) setComplete(true);
    else { setIndex(index + 1); setKind(null); }
  };

  return (
    <section aria-labelledby="conflict-cycle-title" dir="rtl">
      <h2 id="conflict-cycle-title">תרגול תגובות במעגל המריבות</h2>
      <p>בחרו תגובה לכל אחד מחמשת המצבים וקראו מה עשוי לקרות בהמשך. אין כאן ציון או תשובה שמבטיחה תוצאה.</p>
      {complete ? (
        <div>
          <h3>סיימתם את התרגול</h3>
          <p role="status">בחרו רעיון אחד שתרצו לנסות בשיחה רגועה, כאשר הדבר בטוח ומתאים לשניכם.</p>
          <button type="button" onClick={restart}>התחלה מחדש</button>
        </div>
      ) : (
        <>
          <p aria-live="polite">תרחיש {index + 1} מתוך {scenarios.length}: {scenario.title}</p>
          <fieldset>
            <legend>{scenario.situation}</legend>
            {scenario.options.map(option => (
              <div key={option.kind}>
                <label>
                  <input type="radio" name="conflict-response" value={option.kind}
                    checked={kind === option.kind} onChange={() => setKind(option.kind)} />
                  {' '}{option.text}
                </label>
              </div>
            ))}
          </fieldset>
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
      <h3>מקורות להרחבה</h3>
      <ul>{professionalSources.map(source => <li key={source.url}><a href={source.url} lang="en" dir="ltr">{source.title}</a></li>)}</ul>
    </section>
  );
}
