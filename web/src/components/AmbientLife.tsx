"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { ambientUniforms } from "@/lib/ambient";

const BIRD_COUNT = 16;
const CENTRE: [number, number] = [-60, -40];

/** Runs the ambient clock and flies two small flocks over campus by day. */
export default function AmbientLife({ enabled, nightFactor }: { enabled: boolean; nightFactor: number }) {
  const birdsRef = useRef<THREE.InstancedMesh | null>(null);
  const geometry = useMemo(() => {
    // two swept wings; the tips sit at y = 1 so the instance y-scale makes them flap
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute([
      0, 0, 1, -3.2, 1, -0.6, 0, 0, -0.5,
      0, 0, 1, 0, 0, -0.5, 3.2, 1, -0.6,
    ], 3));
    return g;
  }, []);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const showBirds = enabled && nightFactor < 0.5;

  useEffect(() => () => geometry.dispose(), [geometry]);
  useLayoutEffect(() => {
    ambientUniforms.uCloudStrength.value = enabled ? 0.22 * (1 - nightFactor) : 0;
  }, [enabled, nightFactor]);

  useFrame((_, delta) => {
    if (!enabled || document.hidden) return;
    ambientUniforms.uAmbientTime.value += Math.min(delta, 0.1);
    const mesh = birdsRef.current;
    if (!mesh) return;
    const t = ambientUniforms.uAmbientTime.value;
    for (let i = 0; i < BIRD_COUNT; i++) {
      const flock = i % 2;
      const rank = Math.floor(i / 2);
      const radius = (flock ? 300 : 190) + rank * 7;
      const angle = t * (flock ? -0.045 : 0.06) + flock * 2.4 - rank * 0.035 * (flock ? -1 : 1);
      dummy.position.set(
        CENTRE[0] + Math.cos(angle) * radius,
        (flock ? 125 : 95) + Math.sin(t * 0.7 + i) * 4,
        CENTRE[1] + Math.sin(angle) * radius,
      );
      dummy.rotation.set(0, -angle + (flock ? Math.PI : 0), 0);
      dummy.scale.set(1, Math.sin(t * 7 + i * 1.7) * 1.4, 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  });

  if (!showBirds) return null;
  return (
    <instancedMesh ref={birdsRef} args={[geometry, undefined, BIRD_COUNT]} frustumCulled={false}>
      <meshBasicMaterial color="#2E333B" side={THREE.DoubleSide} />
    </instancedMesh>
  );
}
