import { Component, lazy, Suspense, useState, type ReactNode } from 'react';
import type { ResponseKind } from '../tools/conflict-cycle/scenarios';
import styles from './Lab.module.css';
const Scene = lazy(() => import('./RelationshipScene'));
class SceneBoundary extends Component<{ children: ReactNode; fallback: ReactNode; onUnavailable: () => void }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() { this.props.onUnavailable(); }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}
function Diagram({ kind }: { kind: ResponseKind | null }) {
  const distance = kind === 'connect' ? 50 : kind === 'withdraw' ? 106 : 80;
  return <svg className={styles.diagram} viewBox="0 0 320 130" aria-hidden="true" focusable="false">
    <rect width="320" height="130" rx="18" fill="#e9eee7" />
    <path d={kind === 'escalate' ? 'M80 65 L105 40 L135 86 L160 40 L185 86 L215 40 L240 65' : `M${160-distance} 65 Q160 20 ${160+distance} 65`} fill="none" stroke="#49685a" strokeWidth="4" strokeDasharray={kind === 'withdraw' ? '6 8' : undefined}/>
    <circle cx={160-distance} cy="65" r="26" fill="#527461"/><circle cx={160+distance} cy="65" r="26" fill="#ad7658"/>
  </svg>;
}
export default function OptionalScene({ kind }: { kind: ResponseKind | null }) {
  const [enabled, setEnabled] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const activate = () => {
    try {
      const canvas = document.createElement('canvas');
      const gl = canvas.getContext('webgl2');
      if (!gl) { setUnavailable(true); return; }
      // Release the capability-probe context before creating the scene.
      gl.getExtension('WEBGL_lose_context')?.loseContext();
      setEnabled(true);
    } catch { setUnavailable(true); }
  };
  const fail = () => { setEnabled(false); setUnavailable(true); };
  return <div className={styles.visual} data-testid="lab-visual">
    {enabled ? <SceneBoundary onUnavailable={fail} fallback={<><Diagram kind={kind}/><p role="status">תלת־ממד אינו זמין. אפשר להמשיך בתרגול.</p></>}>
      <Suspense fallback={<Diagram kind={kind}/>}><Scene kind={kind} onUnavailable={fail}/></Suspense>
    </SceneBoundary> : <Diagram kind={kind}/>}
    {unavailable ? <p role="status">תלת־ממד אינו זמין במכשיר זה. כל התרגול זמין כרגיל.</p> : <button type="button" aria-pressed={enabled} onClick={enabled ? () => setEnabled(false) : activate}>{enabled ? 'חזרה להמחשה רגילה' : 'הצגת המחשה בתלת־ממד'}</button>}
    <p className={styles.caption}>המחשה בלבד – לא חיזוי של תגובת בן או בת הזוג.</p>
  </div>;
}
