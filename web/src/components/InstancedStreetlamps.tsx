"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { StreetlampsData } from "@/types/campus";

interface InstancedStreetlampsProps {
  lampsData: StreetlampsData | null;
  nightFactor: number;
}

function toFlatNonIndexed(geom: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIdx = geom.index ? geom.toNonIndexed() : geom;
  if (nonIdx.getAttribute("uv")) {
    nonIdx.deleteAttribute("uv");
  }
  nonIdx.computeVertexNormals();
  return nonIdx;
}

function buildStreetlampGeometries(): {
  pole: THREE.BufferGeometry;
  head: THREE.BufferGeometry;
} {
  // Slim 3-sided open post (6 tris) + cantilevered 3-sided hood (6 tris) + 3-sided bulb (6 tris) = 18 tris/lamp
  const post = new THREE.CylinderGeometry(0.08, 0.13, 5.4, 3, 1, true);
  post.translate(0, 2.7, 0);

  const hood = new THREE.CylinderGeometry(0.18, 0.18, 0.92, 3, 1, true);
  hood.rotateX(Math.PI / 2 - 0.14);
  hood.translate(0, 5.52, 0.45);

  const bulb = new THREE.CylinderGeometry(0.18, 0.22, 0.12, 3, 1, true);
  bulb.translate(0, 5.42, 0.82);

  const poleParts = [post, hood].map((g) => {
    const out = toFlatNonIndexed(g);
    g.dispose();
    return out;
  });
  const head = toFlatNonIndexed(bulb);
  bulb.dispose();

  return {
    pole: mergeGeometries(poleParts, false),
    head,
  };
}

// Lamp head in the lamp's local frame (see buildStreetlampGeometries): arm reaches +z over the kerb.
const HEAD_LOCAL = new THREE.Vector3(0, 5.5, 1.2);
const POOL_RADIUS = 7.5;
const HALO_SIZE = 4.6;

function makeGlowTexture(stops: Array<[number, string]>): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    for (const [at, color] of stops) {
      g.addColorStop(at, color);
    }
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export default function InstancedStreetlamps({
  lampsData,
  nightFactor,
}: InstancedStreetlampsProps) {
  const poleRef = useRef<THREE.InstancedMesh | null>(null);
  const headRef = useRef<THREE.InstancedMesh | null>(null);
  const poolRef = useRef<THREE.InstancedMesh | null>(null);

  const geometries = useMemo(() => buildStreetlampGeometries(), []);
  const glow = useMemo(() => {
    const pool = new THREE.PlaneGeometry(POOL_RADIUS * 2, POOL_RADIUS * 2);
    pool.rotateX(-Math.PI / 2);
    return {
      pool,
      poolTex: makeGlowTexture([
        [0, "rgba(255,214,150,0.95)"],
        [0.45, "rgba(255,190,110,0.5)"],
        [1, "rgba(255,170,90,0)"],
      ]),
      haloTex: makeGlowTexture([
        [0, "rgba(255,250,235,1)"],
        [0.2, "rgba(255,220,160,0.8)"],
        [0.55, "rgba(255,190,110,0.2)"],
        [1, "rgba(255,180,100,0)"],
      ]),
    };
  }, []);

  useEffect(() => {
    return () => {
      geometries.pole.dispose();
      geometries.head.dispose();
      glow.pool.dispose();
      glow.poolTex.dispose();
      glow.haloTex.dispose();
    };
  }, [geometries, glow]);

  const lamps = useMemo(() => lampsData?.lamps ?? [], [lampsData]);

  // World positions of the lamp heads (halo sprites) and of the lit ground under them (light pools)
  const glowPoints = useMemo(() => {
    const heads = new Float32Array(lamps.length * 3);
    const pools: Array<[number, number, number]> = [];
    const v = new THREE.Vector3();
    for (let i = 0; i < lamps.length; i++) {
      const [x, y, z, rotY] = lamps[i];
      v.copy(HEAD_LOCAL).applyAxisAngle(THREE.Object3D.DEFAULT_UP, rotY);
      heads[i * 3] = x + v.x;
      heads[i * 3 + 1] = y + v.y;
      heads[i * 3 + 2] = z + v.z;
      pools.push([x + v.x * 1.6, y + 0.22, z + v.z * 1.6]);
    }
    const headGeom = new THREE.BufferGeometry();
    headGeom.setAttribute("position", new THREE.BufferAttribute(heads, 3));
    return { headGeom, pools };
  }, [lamps]);

  useEffect(() => () => glowPoints.headGeom.dispose(), [glowPoints]);

  useLayoutEffect(() => {
    const poleMesh = poleRef.current;
    const headMesh = headRef.current;
    if (!poleMesh || !headMesh || lamps.length === 0) {
      return;
    }
    const dummy = new THREE.Object3D();
    for (let i = 0; i < lamps.length; i++) {
      const [x, y, z, rotY] = lamps[i];
      dummy.position.set(x, y - 0.05, z);
      dummy.rotation.set(0, rotY, 0);
      dummy.scale.setScalar(1);
      dummy.updateMatrix();
      poleMesh.setMatrixAt(i, dummy.matrix);
      headMesh.setMatrixAt(i, dummy.matrix);
    }
    poleMesh.instanceMatrix.needsUpdate = true;
    headMesh.instanceMatrix.needsUpdate = true;

    const poolMesh = poolRef.current;
    if (poolMesh) {
      dummy.rotation.set(0, 0, 0);
      glowPoints.pools.forEach(([px, py, pz], i) => {
        dummy.position.set(px, py, pz);
        dummy.updateMatrix();
        poolMesh.setMatrixAt(i, dummy.matrix);
      });
      poolMesh.instanceMatrix.needsUpdate = true;
    }
  }, [lamps, glowPoints]);

  if (lamps.length === 0) {
    return null;
  }

  const lit = nightFactor > 0.02;

  return (
    <group name="INSTANCED_STREETLAMP_POLES">
      <instancedMesh
        ref={poleRef}
        args={[geometries.pole, undefined, lamps.length]}
        frustumCulled={false}
      >
        <meshStandardMaterial color="#30363C" roughness={0.65} metalness={0.35} />
      </instancedMesh>
      <instancedMesh
        ref={headRef}
        args={[geometries.head, undefined, lamps.length]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={lit ? "#FFE6A6" : "#EAE6DB"}
          emissive="#FFC45E"
          emissiveIntensity={lit ? 1.9 * nightFactor : 0}
          roughness={0.35}
        />
      </instancedMesh>
      {/* Night glow: warm light pools on the road and soft halos round the heads (two draw calls in all) */}
      <instancedMesh
        ref={poolRef}
        args={[glow.pool, undefined, lamps.length]}
        frustumCulled={false}
        visible={lit}
        renderOrder={2}
      >
        <meshBasicMaterial
          map={glow.poolTex}
          transparent
          opacity={0.75 * nightFactor}
          depthWrite={false}
          blending={THREE.AdditiveBlending}
          polygonOffset
          polygonOffsetFactor={-4}
          toneMapped={false}
        />
      </instancedMesh>
      <points geometry={glowPoints.headGeom} frustumCulled={false} visible={lit} renderOrder={3}>
        <pointsMaterial
          map={glow.haloTex}
          size={HALO_SIZE}
          sizeAttenuation
          transparent
          opacity={0.9 * nightFactor}
          depthWrite={false}
          blending={THREE.AdditiveBlending}
          toneMapped={false}
        />
      </points>
    </group>
  );
}
