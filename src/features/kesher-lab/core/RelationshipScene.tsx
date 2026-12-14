import { useEffect } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import type { ResponseKind } from '../tools/conflict-cycle/scenarios';
import styles from './Lab.module.css';
function SceneContent({ kind, onUnavailable }: { kind: ResponseKind | null; onUnavailable: () => void }) {
  const gl = useThree(state => state.gl);
  useEffect(() => {
    const canvas = gl.domElement;
    const lost = (event: Event) => { event.preventDefault(); onUnavailable(); };
    canvas.addEventListener('webglcontextlost', lost);
    return () => canvas.removeEventListener('webglcontextlost', lost);
  }, [gl, onUnavailable]);
  const distance = kind === 'connect' ? .72 : kind === 'withdraw' ? 1.55 : 1.15;
  return <>
    <ambientLight intensity={1.3}/>
    <directionalLight position={[3, 5, 4]} intensity={2}/>
    <mesh position={[-distance, 0, 0]}><sphereGeometry args={[.52, 32, 24]}/><meshStandardMaterial color="#527461" roughness={.45}/></mesh>
    <mesh position={[distance, 0, 0]}><sphereGeometry args={[.52, 32, 24]}/><meshStandardMaterial color="#ad7658" roughness={.45}/></mesh>
    {kind !== 'withdraw' && <mesh rotation={[0,0,Math.PI/2]}><torusGeometry args={[distance*.72,.025,8,48]}/><meshStandardMaterial color={kind === 'escalate' ? '#a65342' : '#527461'}/></mesh>}
  </>;
}
export default function RelationshipScene({ kind, onUnavailable }: { kind: ResponseKind | null; onUnavailable: () => void }) {
  return <div className={styles.canvas} aria-hidden="true">
    <Canvas frameloop="demand" dpr={[1,1.5]} camera={{ position:[0,1.6,6],fov:40 }} fallback={<span>המחשה בתלת־ממד אינה זמינה.</span>}>
      <color attach="background" args={['#e9eee7']}/>
      <SceneContent kind={kind} onUnavailable={onUnavailable}/>
    </Canvas>
  </div>;
}
