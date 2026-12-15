import { useEffect, useMemo, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { DoubleSide, type Group } from 'three';
import styles from './BrandRibbon.module.css';
function Strip({side,color}:{side:number;color:string}){
 const data=useMemo(()=>{
  const positions:number[]=[],indices:number[]=[];const count=80;
  for(let i=0;i<=count;i++){
   const t=i/count,x=(t-.5)*3.8,y=side*.55*Math.sin(t*Math.PI*2),z=side*.18*Math.cos(t*Math.PI*2);
   for(const width of [-.13,.13])positions.push(x,y+width,z+width*.45*Math.sin(t*Math.PI*4));
   if(i<count){const k=i*2;indices.push(k,k+1,k+2,k+1,k+3,k+2);}
  }
  return {positions:new Float32Array(positions),indices:new Uint16Array(indices)};
 },[side]);
 return <mesh><bufferGeometry><bufferAttribute attach="attributes-position" args={[data.positions,3]}/><bufferAttribute attach="index" args={[data.indices,1]}/></bufferGeometry><meshBasicMaterial color={color} side={DoubleSide}/></mesh>;
}
function Ribbons({animate,onUnavailable}:{animate:boolean;onUnavailable:()=>void}){
 const group=useRef<Group>(null);const elapsed=useRef(0);const gl=useThree(s=>s.gl);
 useEffect(()=>{const canvas=gl.domElement;const lost=(e:Event)=>{e.preventDefault();onUnavailable();};canvas.addEventListener('webglcontextlost',lost);return()=>canvas.removeEventListener('webglcontextlost',lost);},[gl,onUnavailable]);
 useFrame((_,delta)=>{if(!animate||!group.current)return;elapsed.current+=Math.min(delta,.05);group.current.rotation.y=.38*Math.sin(elapsed.current*.6);group.current.rotation.x=.18*Math.sin(elapsed.current*.4);});
 return <group ref={group}><Strip side={1} color="#527461"/><Strip side={-1} color="#ad7658"/></group>;
}
export default function RibbonScene({animate,onUnavailable}:{animate:boolean;onUnavailable:()=>void}){
 return <div className={styles.visual} aria-hidden="true"><Canvas frameloop={animate?'always':'demand'} dpr={[1,1.5]} camera={{position:[0,0,6],fov:43}} fallback={<span>המחשה אינה זמינה.</span>}><color attach="background" args={['#e9eee7']}/><Ribbons animate={animate} onUnavailable={onUnavailable}/></Canvas></div>;
}
