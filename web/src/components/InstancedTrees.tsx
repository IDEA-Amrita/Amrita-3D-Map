"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { TreePlacement, TreesData } from "@/types/campus";

interface InstancedTreesProps {
  treesData: TreesData | null;
  /** Fewer shadow updates on touch devices while preserving full silhouette. */
  simple?: boolean;
}

// Sunlit architectural diorama palette matching the meadow & foothill slopes
const PALM_SHADES = ["#5D964B", "#6FA857", "#77AD5C", "#82B862", "#95C46B", "#9ED174"];
const CANOPY_SHADES = ["#6FA857", "#82B862", "#5D964B", "#95C46B", "#77AD5C", "#9ED174"];

function toFlatNonIndexed(geom: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIdx = geom.index ? geom.toNonIndexed() : geom;
  if (nonIdx.getAttribute("uv")) {
    nonIdx.deleteAttribute("uv");
  }
  nonIdx.computeVertexNormals();
  return nonIdx;
}

function makeDiamondFrondBlade(length: number, width: number, archDrop: number): THREE.BufferGeometry {
  const halfW = width * 0.5;
  const midZ = length * 0.45;
  const midY = 0.24;
  // 2 triangles forming a gently arched diamond palm frond extending along +Z
  const positions = new Float32Array([
    0, 0, 0,
    -halfW, midY, midZ,
    halfW, midY, midZ,

    -halfW, midY, midZ,
    0, -archDrop, length,
    halfW, midY, midZ,
  ]);
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geom.computeVertexNormals();
  return geom;
}

function buildPalmGeometries(): {
  trunk: THREE.BufferGeometry;
  crown: THREE.BufferGeometry;
} {
  // Thin 2-segment slightly curved 3-sided open trunk (12 tris total)
  const trunkParts: THREE.BufferGeometry[] = [];
  const segSpecs: Array<[number, number, number, number, number, number]> = [
    [0.24, 0.18, 4.1, 0.08, 2.0, -0.02],
    [0.18, 0.12, 4.2, 0.36, 6.0, -0.11],
  ];
  for (const [rB, rT, h, x, y, tiltZ] of segSpecs) {
    const g = new THREE.CylinderGeometry(rT, rB, h, 3, 1, true);
    g.rotateZ(tiltZ);
    g.translate(x, y, 0);
    trunkParts.push(toFlatNonIndexed(g));
    g.dispose();
  }

  // 5 simple radiating arched palm frond cards (10 tris total -> 22 tris/palm)
  const crownParts: THREE.BufferGeometry[] = [];
  const frondCount = 5;
  for (let i = 0; i < frondCount; i++) {
    const ang = (Math.PI * 2 * i) / frondCount + (i % 2) * 0.18;
    const blade = makeDiamondFrondBlade(2.75, 1.05, 0.85);
    blade.rotateX(-0.08 + (i % 2) * 0.08);
    blade.rotateY(ang);
    blade.translate(0.52, 8.05, 0);
    crownParts.push(blade);
  }

  return {
    trunk: mergeGeometries(trunkParts, false),
    crown: mergeGeometries(crownParts, false),
  };
}

function buildCanopyGeometries(): {
  trunk: THREE.BufferGeometry;
  crown: THREE.BufferGeometry;
} {
  // Open 3-sided slim trunk (6 tris) + crisp 5-sided faceted diorama dome (10 tris) = 16 tris/tree
  const t = new THREE.CylinderGeometry(0.16, 0.28, 3.0, 3, 1, true);
  t.translate(0, 1.35, 0);
  const trunk = toFlatNonIndexed(t);
  t.dispose();

  const canopy = new THREE.SphereGeometry(3.65, 5, 2);
  canopy.scale(1.12, 0.86, 1.06);
  canopy.translate(0, 4.9, 0);
  const crown = toFlatNonIndexed(canopy);
  canopy.dispose();

  return { trunk, crown };
}

export default function InstancedTrees({ treesData }: InstancedTreesProps) {
  const palmTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const palmCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyCrownRef = useRef<THREE.InstancedMesh | null>(null);

  const geometries = useMemo(() => {
    const palm = buildPalmGeometries();
    const canopy = buildCanopyGeometries();
    return { palm, canopy };
  }, []);

  useEffect(() => {
    return () => {
      geometries.palm.trunk.dispose();
      geometries.palm.crown.dispose();
      geometries.canopy.trunk.dispose();
      geometries.canopy.crown.dispose();
    };
  }, [geometries]);

  const { palms, canopies } = useMemo(() => {
    const palmList: TreePlacement[] = [];
    const canopyList: TreePlacement[] = [];
    for (const item of treesData?.trees ?? []) {
      if (item[5] === 0) {
        palmList.push(item);
      } else {
        canopyList.push(item);
      }
    }
    return { palms: palmList, canopies: canopyList };
  }, [treesData]);

  useLayoutEffect(() => {
    const dummy = new THREE.Object3D();
    const color = new THREE.Color();

    const applyList = (
      list: TreePlacement[],
      trunkMesh: THREE.InstancedMesh | null,
      crownMesh: THREE.InstancedMesh | null,
      shades: string[],
    ) => {
      if (!trunkMesh || !crownMesh || list.length === 0) {
        return;
      }
      for (let i = 0; i < list.length; i++) {
        const [x, y, z, scale, rotY, , shade] = list[i];
        dummy.position.set(x, y - 0.18, z);
        dummy.rotation.set(0, rotY, 0);
        dummy.scale.setScalar(scale);
        dummy.updateMatrix();
        trunkMesh.setMatrixAt(i, dummy.matrix);
        crownMesh.setMatrixAt(i, dummy.matrix);

        color.set(shades[shade % shades.length]);
        crownMesh.setColorAt(i, color);
      }
      trunkMesh.instanceMatrix.needsUpdate = true;
      crownMesh.instanceMatrix.needsUpdate = true;
      if (crownMesh.instanceColor) {
        crownMesh.instanceColor.needsUpdate = true;
      }
    };

    applyList(palms, palmTrunkRef.current, palmCrownRef.current, PALM_SHADES);
    applyList(canopies, canopyTrunkRef.current, canopyCrownRef.current, CANOPY_SHADES);
  }, [palms, canopies, geometries]);

  if (!treesData || treesData.trees.length === 0) {
    return null;
  }

  return (
    <group name="INSTANCED_TREES">
      {palms.length > 0 && (
        <>
          <instancedMesh
            ref={palmTrunkRef}
            args={[geometries.palm.trunk, undefined, palms.length]}
            frustumCulled={false}
          >
            <meshStandardMaterial color="#876E54" roughness={0.92} />
          </instancedMesh>
          <instancedMesh
            ref={palmCrownRef}
            args={[geometries.palm.crown, undefined, palms.length]}
            castShadow={false}
            frustumCulled={false}
          >
            <meshStandardMaterial color="#ffffff" roughness={0.82} side={THREE.DoubleSide} />
          </instancedMesh>
        </>
      )}

      {canopies.length > 0 && (
        <>
          <instancedMesh
            ref={canopyTrunkRef}
            args={[geometries.canopy.trunk, undefined, canopies.length]}
            frustumCulled={false}
          >
            <meshStandardMaterial color="#785E47" roughness={0.92} />
          </instancedMesh>
          <instancedMesh
            ref={canopyCrownRef}
            args={[geometries.canopy.crown, undefined, canopies.length]}
            castShadow={false}
            frustumCulled={false}
          >
            <meshStandardMaterial color="#ffffff" roughness={0.85} />
          </instancedMesh>
        </>
      )}
    </group>
  );
}
