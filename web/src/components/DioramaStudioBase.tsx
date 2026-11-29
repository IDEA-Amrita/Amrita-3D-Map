"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { SolarLightingState } from "@/lib/solar";
import type { BuildingMeta, SlabBoundsXZ, TerrainBounds } from "@/types/campus";

interface DioramaStudioBaseProps {
  buildings: BuildingMeta[];
  terrainBounds?: TerrainBounds;
  extendedBounds?: SlabBoundsXZ;
  lighting: SolarLightingState;
}

interface CloudSpec {
  id: number;
  startX: number;
  y: number;
  z: number;
  scaleX: number;
  scaleY: number;
  scaleZ: number;
  speed: number;
  rotY: number;
}

const CLOUD_SPECS: CloudSpec[] = [
  { id: 0, startX: -1150, y: 345, z: -1300, scaleX: 1.65, scaleY: 0.75, scaleZ: 1.20, speed: 6.2, rotY: 0.3 },
  { id: 1, startX: -580, y: 385, z: -1200, scaleX: 1.95, scaleY: 0.82, scaleZ: 1.25, speed: 4.8, rotY: 1.1 },
  { id: 2, startX: 120, y: 348, z: -1260, scaleX: 1.48, scaleY: 0.68, scaleZ: 1.10, speed: 5.5, rotY: 2.0 },
  { id: 3, startX: -940, y: 340, z: -960, scaleX: 1.38, scaleY: 0.65, scaleZ: 1.04, speed: 7.0, rotY: 0.8 },
  { id: 4, startX: -180, y: 336, z: -890, scaleX: 1.52, scaleY: 0.70, scaleZ: 1.12, speed: 5.1, rotY: 1.7 },
  { id: 5, startX: 500, y: 335, z: -960, scaleX: 1.32, scaleY: 0.60, scaleZ: 1.00, speed: 6.5, rotY: 2.6 },
];

function createStudioDropShadowTexture(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") {
    return null;
  }
  const size = 512;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return null;
  }
  ctx.clearRect(0, 0, size, size);
  ctx.filter = "blur(26px)";
  ctx.fillStyle = "rgba(18, 28, 36, 0.92)";
  const pad = 74;
  const radius = 44;
  ctx.beginPath();
  ctx.roundRect(pad, pad, size - pad * 2, size - pad * 2, radius);
  ctx.fill();

  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

function createContactAoTexture(): THREE.CanvasTexture | null {
  if (typeof document === "undefined") {
    return null;
  }
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return null;
  }
  const half = size * 0.5;
  const grad = ctx.createRadialGradient(half, half, size * 0.10, half, half, half);
  grad.addColorStop(0.0, "rgba(18, 28, 22, 0.90)");
  grad.addColorStop(0.55, "rgba(18, 28, 22, 0.45)");
  grad.addColorStop(1.0, "rgba(18, 28, 22, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

function buildLowPolyCloudGeometry(): THREE.BufferGeometry {
  // 3 merged Octahedrons -> 24 tris per cloud puff (< 150 tris total across all 6 clouds!)
  const lobes: Array<[number, number, number, number, number]> = [
    [34, 0, 0, 0, 0.85],
    [25, -24, -4, 4, 0.78],
    [24, 24, -5, -3, 0.76],
  ];
  const parts: THREE.BufferGeometry[] = [];
  for (const [radius, x, y, z, sy] of lobes) {
    const g = new THREE.OctahedronGeometry(radius, 0);
    g.scale(1.22, sy, 0.92);
    g.translate(x, y, z);
    const flat = g.index ? g.toNonIndexed() : g;
    if (flat.getAttribute("uv")) {
      flat.deleteAttribute("uv");
    }
    flat.computeVertexNormals();
    parts.push(flat);
    if (flat !== g) {
      g.dispose();
    }
  }
  return mergeGeometries(parts, false);
}

export default function DioramaStudioBase({
  buildings,
  terrainBounds,
  extendedBounds,
  lighting,
}: DioramaStudioBaseProps) {
  const aoMeshRef = useRef<THREE.InstancedMesh | null>(null);
  const cloudRefs = useRef<Array<THREE.Mesh | null>>([]);
  const cloudMatRefs = useRef<Array<THREE.MeshStandardMaterial | null>>([]);
  const cloudOffsetsRef = useRef<number[]>(CLOUD_SPECS.map((c) => c.startX));

  const slab = useMemo(() => {
    const minX = extendedBounds?.minX ?? -1420;
    const maxX = extendedBounds?.maxX ?? 1260;
    const minZ = extendedBounds?.minZ ?? -1440;
    const maxZ = extendedBounds?.maxZ ?? 940;
    const baseY = terrainBounds?.skirtBaseY ?? -80;
    return {
      minX,
      maxX,
      minZ,
      maxZ,
      centerX: 0.5 * (minX + maxX),
      centerZ: 0.5 * (minZ + maxZ),
      width: maxX - minX,
      depth: maxZ - minZ,
      baseY,
    };
  }, [extendedBounds, terrainBounds]);

  const dropTex = useMemo(() => createStudioDropShadowTexture(), []);
  const aoTex = useMemo(() => createContactAoTexture(), []);
  const cloudGeom = useMemo(() => buildLowPolyCloudGeometry(), []);
  const aoQuadGeom = useMemo(() => {
    const g = new THREE.PlaneGeometry(1, 1);
    g.rotateX(-Math.PI / 2);
    return g;
  }, []);

  useEffect(() => {
    return () => {
      dropTex?.dispose();
      aoTex?.dispose();
      cloudGeom.dispose();
      aoQuadGeom.dispose();
    };
  }, [dropTex, aoTex, cloudGeom, aoQuadGeom]);

  useLayoutEffect(() => {
    const mesh = aoMeshRef.current;
    if (!mesh || buildings.length === 0) {
      return;
    }
    const dummy = new THREE.Object3D();
    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      const groundY = (b.baseY ?? b.center[1] - b.heightM * 0.5) + 0.16;
      const footprintDiameter = Math.max(18, Math.min(180, b.boundingRadius * 2.15));
      dummy.position.set(b.center[0], groundY, b.center[2]);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(footprintDiameter, 1, footprintDiameter);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  }, [buildings]);

  useFrame((_, delta) => {
    const dt = Math.min(delta, 0.1);
    const driftMin = slab.minX + 90;
    const driftMax = slab.maxX - 180;
    const span = Math.max(200, driftMax - driftMin);
    const fadeBand = 160;
    const baseOpacity = lighting.isNight ? 0.45 : 0.88;

    for (let i = 0; i < CLOUD_SPECS.length; i++) {
      const spec = CLOUD_SPECS[i];
      const mesh = cloudRefs.current[i];
      const mat = cloudMatRefs.current[i];
      if (!mesh || !mat) {
        continue;
      }
      let nextX = cloudOffsetsRef.current[i] + spec.speed * dt;
      if (nextX > driftMax) {
        nextX = driftMin + ((nextX - driftMax) % span);
      }
      cloudOffsetsRef.current[i] = nextX;
      mesh.position.x = nextX;

      const edgeFadeIn = Math.min(1, Math.max(0, (nextX - driftMin) / fadeBand));
      const edgeFadeOut = Math.min(1, Math.max(0, (driftMax - nextX) / fadeBand));
      mat.opacity = baseOpacity * Math.min(edgeFadeIn, edgeFadeOut);
    }
  });

  return (
    <group name="DIORAMA_STUDIO_BASE">
      {/* Floating architectural model drop shadow beneath the entire diorama slab */}
      {dropTex && (
        <mesh
          position={[slab.centerX + 24, slab.baseY - 3.2, slab.centerZ + 28]}
          rotation={[-Math.PI / 2, 0, 0]}
          renderOrder={-2}
        >
          <planeGeometry args={[slab.width * 1.18, slab.depth * 1.18]} />
          <meshBasicMaterial
            map={dropTex}
            color={lighting.dropShadowColor}
            transparent
            opacity={lighting.dropShadowOpacity}
            depthWrite={false}
          />
        </mesh>
      )}

      {/* Ground contact fake-AO shadows beneath campus buildings */}
      {aoTex && buildings.length > 0 && (
        <instancedMesh
          ref={aoMeshRef}
          args={[aoQuadGeom, undefined, buildings.length]}
          frustumCulled={false}
          renderOrder={1}
        >
          <meshBasicMaterial
            map={aoTex}
            color="#101C14"
            transparent
            opacity={lighting.contactShadowOpacity}
            depthWrite={false}
            polygonOffset
            polygonOffsetFactor={-1}
          />
        </instancedMesh>
      )}

      {/* 6 stylized ultra-low-poly clouds drifting softly across rear Western Ghats crests (144 tris total) */}
      <group name="DIORAMA_MOUNTAIN_CLOUDS">
        {CLOUD_SPECS.map((spec, idx) => (
          <mesh
            key={spec.id}
            ref={(el) => {
              cloudRefs.current[idx] = el;
            }}
            geometry={cloudGeom}
            position={[spec.startX, spec.y, spec.z]}
            rotation={[0, spec.rotY, 0]}
            scale={[spec.scaleX, spec.scaleY, spec.scaleZ]}
          >
            <meshStandardMaterial
              ref={(el) => {
                cloudMatRefs.current[idx] = el;
              }}
              color={lighting.cloudColor}
              roughness={0.94}
              transparent
              opacity={0.86}
            />
          </mesh>
        ))}
      </group>
    </group>
  );
}
