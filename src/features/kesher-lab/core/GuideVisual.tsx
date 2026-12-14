import { Component, lazy, Suspense, useState, type ReactNode } from 'react';
import styles from './Lab.module.css';
const Scene = lazy(() => import('./GuideScene'));
export type GuideMode = 'breathing' | 'family';
class Boundary extends Component<{children: ReactNode; fallback: ReactNode; fail: () => void},{failed: boolean}> {
  state = {failed: false};
  static getDerivedStateFromError() { return {failed: true}; }
  componentDidCatch() { this.props.fail(); }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}
export const nodePosition = (index: number) => ({x: Math.cos(index*Math.PI/3), y: Math.sin(index*Math.PI/3)});
export default function GuideVisual({mode, value}: {mode: GuideMode; value: number}) {
  const [enabled,setEnabled] = useState(false);
  const [unavailable,setUnavailable] = useState(false);
  const fail = () => {setEnabled(false);setUnavailable(true);};
  const toggle = () => {
    if (enabled) {setEnabled(false);return;}
    try {
      const gl=document.createElement('canvas').getContext('webgl2');
      if (!gl) {fail();return;}
      gl.getExtension('WEBGL_lose_context')?.loseContext();setEnabled(true);
    } catch {fail();}
  };
  const diagram = <svg className={styles.diagram} viewBox="0 0 320 180" aria-hidden="true" focusable="false">
    <rect width="320" height="180" rx="18" fill="#e9eee7"/>
    {mode==='breathing' ? <circle cx="160" cy="90" r={45} className={styles.breathShape} style={{transform: 'scale('+value+')'}} fill="#527461"/> : <>
      {Array.from({length:6},(_,i)=>{const p=nodePosition(i);const x=160+100*p.x,y=90+64*p.y;return <g key={i}><path d={'M160 90 L'+x+' '+y} stroke="#789181" strokeWidth="2"/><circle cx={x} cy={y} r={i===value?19:15} fill={i===value?'#ad7658':'#527461'}/><text x={x} y={y+4} textAnchor="middle" fontSize="12" fontWeight="700" fill="#fff">{i+1}</text></g>})}
      <circle cx="160" cy="90" r="22" fill="#345b48"/>
    </>}
  </svg>;
  return <div className={styles.visual} data-testid="lab-guide-visual">
    {enabled ? <Boundary fail={fail} fallback={diagram}><Suspense fallback={diagram}><Scene mode={mode} value={value} onUnavailable={fail}/></Suspense></Boundary> : diagram}
    {unavailable ? <p role="status">תלת־ממד אינו זמין. אפשר להמשיך בתרגול הרגיל.</p> : <button type="button" onClick={toggle} aria-pressed={enabled}>{enabled?'חזרה להמחשה רגילה':'הצגת המחשה בתלת־ממד'}</button>}
    <p className={styles.caption}>המחשה חזותית בלבד. כל הפעולות זמינות גם בלעדיה.</p>
  </div>;
}
