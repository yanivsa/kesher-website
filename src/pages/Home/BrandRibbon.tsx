import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import styles from './BrandRibbon.module.css';
const RibbonScene=lazy(()=>import('./RibbonScene'));
class Boundary extends Component<{children:ReactNode;fallback:ReactNode;fail:()=>void},{failed:boolean}> {
 state={failed:false};
 static getDerivedStateFromError(){return {failed:true};}
 componentDidCatch(){this.props.fail();}
 render(){return this.state.failed?this.props.fallback:this.props.children;}
}
export default function BrandRibbon(){
 const [enabled,setEnabled]=useState(false);
 const [unavailable,setUnavailable]=useState(false);
 const [motion,setMotion]=useState(false);
 const [reduced,setReduced]=useState(true);
 const [visible,setVisible]=useState(false);
 const root=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  const media=window.matchMedia('(prefers-reduced-motion: reduce)');
  const update=()=>setReduced(media.matches);update();media.addEventListener('change',update);
  return()=>media.removeEventListener('change',update);
 },[]);
 useEffect(()=>{
  if(!enabled)return;
  const element=root.current;if(!element)return;
  const visibility=()=>{if(document.hidden)setMotion(false);};
  document.addEventListener('visibilitychange',visibility);
  if(typeof IntersectionObserver==='undefined'){setVisible(true);return()=>document.removeEventListener('visibilitychange',visibility);}
  const observer=new IntersectionObserver(entries=>setVisible(entries.some(entry=>entry.isIntersecting)),{threshold:.1});
  observer.observe(element);return()=>{observer.disconnect();document.removeEventListener('visibilitychange',visibility);};
 },[enabled]);
 const fail=()=>{setEnabled(false);setMotion(false);setUnavailable(true);};
 const toggle=()=>{
  if(enabled){setEnabled(false);setMotion(false);return;}
  try{const gl=document.createElement('canvas').getContext('webgl2');if(!gl){fail();return;}gl.getExtension('WEBGL_lose_context')?.loseContext();setEnabled(true);}catch{fail();}
 };
 const still=<svg viewBox="0 0 360 140" aria-hidden="true" focusable="false" className={styles.visual}>
   <rect width="360" height="140" rx="16" fill="#e9eee7"/>
   <path d="M35 77 C100 5 129 5 180 70 S264 135 325 63" stroke="#527461" strokeWidth="17" strokeLinecap="round" fill="none"/>
   <path d="M35 63 C100 135 129 135 180 70 S264 5 325 77" stroke="#ad7658" strokeWidth="17" strokeLinecap="round" fill="none"/>
   <path d="M156 43 Q180 70 204 97" stroke="#527461" strokeWidth="17" strokeLinecap="round" fill="none"/>
 </svg>;
 return <div ref={root} className={styles.ribbon} data-testid="home-brand-ribbon">
  {enabled?<Boundary fallback={still} fail={fail}><Suspense fallback={still}><RibbonScene animate={motion&&!reduced&&visible} onUnavailable={fail}/></Suspense></Boundary>:still}
  <div className={styles.controls}>
   {unavailable?<p role="status">תלת־ממד אינו זמין במכשיר זה. אפשר להמשיך באתר כרגיל.</p>:<button type="button" aria-pressed={enabled} onClick={toggle}>{enabled?'חזרה להמחשה רגילה':'הצגת המחשת הקשר בתלת־ממד'}</button>}
   {enabled&&!reduced&&<button type="button" aria-pressed={motion} onClick={()=>setMotion(v=>!v)}>{motion?'השהיית ההנפשה':'הפעלת ההנפשה'}</button>}
   {enabled&&reduced&&<p>המחשה ללא תנועה בהתאם להעדפת המכשיר.</p>}
  </div>
 </div>;
}
