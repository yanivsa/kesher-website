import { useEffect } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import type { GuideMode } from './GuideVisual';
import styles from './Lab.module.css';
function Shapes({mode,value,onUnavailable}: {mode: GuideMode; value:number;onUnavailable:()=>void}) {
  const gl=useThree(state=>state.gl);
  useEffect(()=>{const canvas=gl.domElement;const lost=(e:Event)=>{e.preventDefault();onUnavailable();};canvas.addEventListener('webglcontextlost',lost);return()=>canvas.removeEventListener('webglcontextlost',lost);},[gl,onUnavailable]);
  return <><ambientLight intensity={1.4}/><directionalLight position={[3,4,5]} intensity={2}/>
    {mode==='breathing' ? <mesh scale={value}><sphereGeometry args={[.8,32,24]}/><meshStandardMaterial color="#527461" roughness={.5}/></mesh> :
      <><mesh><sphereGeometry args={[.34,24,18]}/><meshStandardMaterial color="#345b48"/></mesh>{Array.from({length:6},(_,i)=>{const x=Math.cos(i*Math.PI/3)*1.55,y=Math.sin(i*Math.PI/3)*1.05;return <group key={i}><mesh position={[x/2,y/2,0]} rotation={[0,0,Math.atan2(y,x)-Math.PI/2]}><cylinderGeometry args={[.025,.025,Math.hypot(x,y),12]}/><meshStandardMaterial color="#789181"/></mesh><mesh position={[x,y,0]} scale={i===value?1.3:1}><sphereGeometry args={[.25,24,18]}/><meshStandardMaterial color={i===value?'#ad7658':'#527461'}/></mesh></group>;})}</>}
  </>;
}
export default function GuideScene({mode,value,onUnavailable}: {mode:GuideMode;value:number;onUnavailable:()=>void}) {
 return <div className={styles.canvas} aria-hidden="true"><Canvas frameloop="demand" dpr={[1,1.5]} camera={{position:[0,0,6],fov:40}} fallback={<span>המחשה אינה זמינה.</span>}><color attach="background" args={['#e9eee7']}/><Shapes mode={mode} value={value} onUnavailable={onUnavailable}/></Canvas></div>;
}
