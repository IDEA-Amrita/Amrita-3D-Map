"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { swayShader } from "@/lib/ambient";

const NO_SHADER = () => {};
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { TreePlacement, TreesData } from "@/types/campus";

interface InstancedTreesProps {
  treesData: TreesData | null;
  /** Fewer triangles per tree and no tree shadows, for touch devices. Every tree is still drawn. */
  simple?: boolean;
  castShadows?: boolean;
  sway?: boolean;
  /** Fuller, lumpy crowns for strong devices. */
  lush?: boolean;
}

// Shades 0-3 are the campus-wide greens; 4 and 5 are the lighter planting of the AB-1 garden
const PALM_SHADES = ["#5A8A3A", "#689A40", "#4E7C34", "#79A24A", "#80B440", "#97C84C"];
// 0-5 greens; 6 flowering flame tree (red-orange crowns in the satellite imagery); 7 dry-season olive crown
const CANOPY_SHADES = ["#477536", "#5E8C3C", "#76A044", "#3D6832", "#86B040", "#9FBE48", "#CE6330", "#98903F"];

function toFlatNonIndexed(geom: THREE.BufferGeometry): THREE.BufferGeometry {
  const nonIdx = geom.index ? geom.toNonIndexed() : geom;
  if (nonIdx.getAttribute("uv")) {
    nonIdx.deleteAttribute("uv");
  }
  nonIdx.computeVertexNormals();
  return nonIdx;
}

/**
 * Paint a crown darker underneath and lighter on top, and bend its normals outward from the middle so it
 * reads as one soft mass of leaves instead of flat facets.
 */
function shadeFoliage(geom: THREE.BufferGeometry, softness: number): THREE.BufferGeometry {
  geom.computeBoundingBox();
  const box = geom.boundingBox!;
  const centre = box.getCenter(new THREE.Vector3());
  const height = Math.max(0.001, box.max.y - box.min.y);
  const position = geom.getAttribute("position");
  const normal = geom.getAttribute("normal");
  const colors = new Float32Array(position.count * 3);
  const v = new THREE.Vector3();
  const n = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    v.fromBufferAttribute(position, i);
    const up = (v.y - box.min.y) / height;
    const light = 0.46 + 0.86 * up * up + 0.12 * up;
    colors.set([light * (1.0 + 0.10 * up), light, light * (1.0 - 0.22 * up)], i * 3);
    n.fromBufferAttribute(normal, i).lerp(v.sub(centre).normalize(), softness).normalize();
    normal.setXYZ(i, n.x, n.y, n.z);
  }
  geom.setAttribute("color", new THREE.BufferAttribute(colors, 3));
  return geom;
}

/** Push corners in and out so a crown has a leafy, irregular outline. */
function roughen(geom: THREE.BufferGeometry, amount: number): void {
  const position = geom.getAttribute("position");
  for (let i = 0; i < position.count; i++) {
    const x = position.getX(i), y = position.getY(i), z = position.getZ(i);
    // depends only on the corner's position, so shared corners stay joined
    const k = 1 + amount * Math.sin(x * 4.1 + y * 2.3) * Math.sin(y * 3.7 + z * 4.9);
    position.setXYZ(i, x * k, y * k, z * k);
  }
}

function buildPalmGeometries(simple: boolean): {
  trunk: THREE.BufferGeometry;
  crown: THREE.BufferGeometry;
} {
  // Slightly curved palm trunk (~8.2m tall)
  const trunkParts: THREE.BufferGeometry[] = [];
  const segSpecs: Array<[number, number, number, number, number, number]> = simple
    ? [
        [0.25, 0.19, 4.0, 0.1, 2.0, 0.0],
        [0.19, 0.13, 4.2, 0.35, 6.0, -0.1],
      ]
    : [
        [0.25, 0.21, 2.8, 0.06, 1.3, 0.0],
        [0.21, 0.17, 2.8, 0.22, 4.0, -0.05],
        [0.17, 0.13, 2.8, 0.42, 6.6, -0.14],
      ];
  for (let i = 0; i < segSpecs.length; i++) {
    const [rB, rT, h, x, y, tiltZ] = segSpecs[i];
    const g = new THREE.CylinderGeometry(rT, rB, h, simple ? 4 : 6, 1, simple);
    g.rotateZ(tiltZ);
    g.translate(x, y, 0);
    trunkParts.push(toFlatNonIndexed(g));
    g.dispose();
  }

  // Arched palm fronds radiating from top of trunk
  const crownParts: THREE.BufferGeometry[] = [];
  const frondCount = simple ? 4 : 7;
  for (let i = 0; i < frondCount; i++) {
    const ang = (Math.PI * 2 * i) / frondCount + (i % 2) * 0.14;
    const inner = new THREE.BoxGeometry(0.42, 0.08, 1.55);
    inner.translate(0, 0, 0.85);
    inner.rotateX(-0.24);

    const outer = new THREE.BoxGeometry(0.28, 0.06, 1.25);
    outer.translate(0, -0.04, 2.05);
    outer.rotateX(0.32);

    for (const part of [inner, outer]) {
      part.rotateY(ang);
      part.translate(0.50, 7.95, 0);
      crownParts.push(toFlatNonIndexed(part));
      part.dispose();
    }
  }

  const head = new THREE.IcosahedronGeometry(0.38, 0);
  head.translate(0.50, 7.75, 0);
  crownParts.push(toFlatNonIndexed(head));
  head.dispose();

  return {
    trunk: mergeGeometries(trunkParts, false),
    crown: shadeFoliage(mergeGeometries(crownParts, false), 0.3),
  };
}

function buildCanopyGeometries(simple: boolean, lush: boolean): {
  trunk: THREE.BufferGeometry;
  crown: THREE.BufferGeometry;
} {
  const t = new THREE.CylinderGeometry(0.18, 0.30, 3.0, simple ? 4 : 5, 1, false);
  t.translate(0, 1.35, 0);
  const trunk = toFlatNonIndexed(t);
  t.dispose();

  const lobes: Array<[number, number, number, number, number]> = lush
    ? [
        [1.95, 0.0, 4.35, 0.0, 0.86],
        [1.25, 1.45, 3.7, 0.5, 0.88],
        [1.18, -1.35, 3.8, -0.7, 0.9],
        [1.10, -0.4, 3.6, 1.4, 0.86],
        [1.02, 0.5, 3.75, -1.45, 0.88],
        [1.08, 0.25, 5.65, -0.1, 0.82],
      ]
    : simple
    ? [
        [2.05, 0.0, 4.35, 0.0, 0.88],
        [1.52, 0.8, 3.75, 0.45, 0.9],
      ]
    : [
        [2.05, 0.0, 4.35, 0.0, 0.88],
        [1.52, 1.0, 3.65, 0.56, 0.92],
        [1.45, -0.92, 3.72, -0.62, 0.90],
      ];
  const crownParts: THREE.BufferGeometry[] = [];
  for (const [index, [radius, x, y, z, sy]] of lobes.entries()) {
    const g = new THREE.IcosahedronGeometry(radius, lush && index === 0 ? 1 : 0);
    if (lush) roughen(g, 0.2);
    g.scale(1.0, sy, 1.0);
    g.translate(x, y, z);
    crownParts.push(toFlatNonIndexed(g));
    g.dispose();
  }

  return {
    trunk,
    crown: shadeFoliage(mergeGeometries(crownParts, false), 0.65),
  };
}

export default function InstancedTrees({
  treesData,
  simple = false,
  castShadows = false,
  sway = false,
  lush = false,
}: InstancedTreesProps) {
  const palmTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const palmCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyCrownRef = useRef<THREE.InstancedMesh | null>(null);

  const geometries = useMemo(() => {
    const palm = buildPalmGeometries(simple);
    const canopy = buildCanopyGeometries(simple, lush);
    return { palm, canopy };
  }, [simple, lush]);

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

        // no two crowns quite the same green
        const jitter = Math.abs(Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1;
        color.set(shades[shade % shades.length]).offsetHSL((jitter - 0.5) * 0.045, 0, (jitter - 0.5) * 0.07);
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
            <meshStandardMaterial color="#7E6449" roughness={0.92} />
          </instancedMesh>
          <instancedMesh
            ref={palmCrownRef}
            args={[geometries.palm.crown, undefined, palms.length]}
            castShadow={castShadows}
            frustumCulled={false}
          >
            <meshStandardMaterial key={sway ? "sway" : "still"}
              vertexColors
              color="#ffffff"
              roughness={0.82}
              onBeforeCompile={sway ? swayShader : NO_SHADER}
              customProgramCacheKey={() => (sway ? "tree-sway" : "tree-still")} />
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
            <meshStandardMaterial color="#6B513B" roughness={0.92} />
          </instancedMesh>
          <instancedMesh
            ref={canopyCrownRef}
            args={[geometries.canopy.crown, undefined, canopies.length]}
            castShadow={castShadows}
            frustumCulled={false}
          >
            <meshStandardMaterial key={sway ? "sway" : "still"}
              vertexColors
              color="#ffffff"
              roughness={0.86}
              onBeforeCompile={sway ? swayShader : NO_SHADER}
              customProgramCacheKey={() => (sway ? "tree-sway" : "tree-still")} />
          </instancedMesh>
        </>
      )}
    </group>
  );
}
