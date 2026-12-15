import { useEffect } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import type { GuideMode } from './GuideVisual';
import styles from './Lab.module.css';
function Shapes({mode,value,onUnavailable}: {mode: GuideMode; value:number;onUnavailable:()=>void}) {
  const gl=useThree(state=>state.gl);
  useEffect(()=>{const canvas=gl.domElement;const lost=(e:Event)=>{e.preventDefault();onUnavailable();};canvas.addEventListener('webglcontextlost',lost);return()=>canvas.removeEventListener('webglcontextlost',lost);},[gl,onUnavailable]);
  return <><ambientLight intensity={1.4}/><directionalLight position={[3,4,5]} intensity={2}/>
    {mode==='breathing' ? <mesh scale={value}><sphereGeometry args={[.8,32,24]}/><meshStandardMaterial color="#527461" roughness={.5}/></mesh> : mode==='balance' ? <>
      <mesh position={[0,-.3,0]}><boxGeometry args={[2.9,.08,.22]}/><meshStandardMaterial color="#345b48"/></mesh>
      <mesh position={[0,-.85,0]}><coneGeometry args={[.45,1,4]}/><meshStandardMaterial color="#789181"/></mesh>
      {[-1.15,1.15].map((x,i)=><mesh key={i} position={[x,.22,0]}><sphereGeometry args={[.46,32,24]}/><meshStandardMaterial color={i?'#ad7658':'#527461'}/></mesh>)}
      {Array.from({length:5},(_,i)=><mesh key={i} position={[(i-2)*.27,-1.25,0]} scale={i===value?1.5:1}><sphereGeometry args={[.07,16,12]}/><meshStandardMaterial color={i===value?'#345b48':'#789181'}/></mesh>)}
    </> : mode==='journey' ? <>
      <mesh><boxGeometry args={[3.3,.06,.12]}/><meshStandardMaterial color="#789181"/></mesh>
      {Array.from({length:4},(_,i)=><mesh key={i} position={[(i-1.5)*1.05,0,0]} scale={i===value?1.35:1}><sphereGeometry args={[.27,24,18]}/><meshStandardMaterial color={i===value?'#ad7658':'#527461'}/></mesh>)}
    </> :
      <><mesh><sphereGeometry args={[.34,24,18]}/><meshStandardMaterial color="#345b48"/></mesh>{Array.from({length:6},(_,i)=>{const x=Math.cos(i*Math.PI/3)*1.55,y=Math.sin(i*Math.PI/3)*1.05;return <group key={i}><mesh position={[x/2,y/2,0]} rotation={[0,0,Math.atan2(y,x)-Math.PI/2]}><cylinderGeometry args={[.025,.025,Math.hypot(x,y),12]}/><meshStandardMaterial color="#789181"/></mesh><mesh position={[x,y,0]} scale={i===value?1.3:1}><sphereGeometry args={[.25,24,18]}/><meshStandardMaterial color={i===value?'#ad7658':'#527461'}/></mesh></group>;})}</>}
  </>;
}
export default function GuideScene({mode,value,onUnavailable}: {mode:GuideMode;value:number;onUnavailable:()=>void}) {
 return <div className={styles.canvas} aria-hidden="true"><Canvas frameloop="demand" dpr={[1,1.5]} camera={{position:[0,0,6],fov:40}} fallback={<span>המחשה אינה זמינה.</span>}><color attach="background" args={['#e9eee7']}/><Shapes mode={mode} value={value} onUnavailable={onUnavailable}/></Canvas></div>;
}
