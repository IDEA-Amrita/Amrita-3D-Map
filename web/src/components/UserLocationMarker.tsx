"use client";

import { useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";

export interface UserLocation3D {
  x: number;
  y: number;
  z: number;
  accuracyM: number;
}

/** Blue "you are here" puck with a pulsing ring and a translucent accuracy disc. */
export default function UserLocationMarker({ location }: { location: UserLocation3D }) {
  const ringRef = useRef<THREE.Mesh | null>(null);
  const ringMat = useRef<THREE.MeshBasicMaterial | null>(null);
  const accuracy = Math.max(4, Math.min(80, location.accuracyM));

  useFrame((state) => {
    const reduced =
      typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const t = reduced ? 0.35 : (state.clock.elapsedTime * 0.7) % 1;
    if (ringRef.current) {
      const s = 1 + t * 2.4;
      ringRef.current.scale.set(s, s, s);
    }
    if (ringMat.current) {
      ringMat.current.opacity = reduced ? 0.35 : 0.55 * (1 - t);
    }
  });

  return (
    <group name="USER_LOCATION" position={[location.x, location.y + 0.4, location.z]}>
      {/* accuracy disc */}
      <mesh rotation-x={-Math.PI / 2} renderOrder={4}>
        <circleGeometry args={[accuracy, 40]} />
        <meshBasicMaterial color="#3B82F6" transparent opacity={0.14} depthWrite={false} />
      </mesh>
      {/* pulse ring */}
      <mesh ref={ringRef} rotation-x={-Math.PI / 2} position-y={0.05} renderOrder={5}>
        <ringGeometry args={[2.6, 3.4, 40]} />
        <meshBasicMaterial ref={ringMat} color="#60A5FA" transparent opacity={0.5} depthWrite={false} />
      </mesh>
      {/* white rim + blue core */}
      <mesh position-y={0.6} renderOrder={6}>
        <cylinderGeometry args={[3.0, 3.0, 0.8, 28]} />
        <meshStandardMaterial color="#FFFFFF" roughness={0.4} />
      </mesh>
      <mesh position-y={1.05} renderOrder={7}>
        <cylinderGeometry args={[2.2, 2.2, 0.3, 28]} />
        <meshStandardMaterial color="#2563EB" emissive="#3B82F6" emissiveIntensity={0.7} roughness={0.35} />
      </mesh>
    </group>
  );
}
