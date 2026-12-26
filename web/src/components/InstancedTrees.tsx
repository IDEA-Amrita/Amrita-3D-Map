"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { swayShader } from "@/lib/ambient";

const NO_SHADER = () => {};
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { buildCoconutPalm, buildRoyalPalm } from "@/lib/palms";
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
/** Areas (x0, x1, z0, z1) whose palms are royal palms; everywhere else they are coconut palms. */
const ROYAL_PALM_AREAS: ReadonlyArray<readonly [number, number, number, number]> = [
  [195, 300, 268, 372], // in front of AB-1
  [-267, -212, -96, -57], // round the Nataraja fountain at AB-2
  [-189, -119, -149, -107], // on the Central Library lawn
];
const CANOPY_SHADES = ["#477536", "#5E8C3C", "#76A044", "#3D6832", "#86B040", "#9FBE48", "#CE6330", "#98903F"];
const BUSH_SHADES = ["#4C7F38", "#639640", "#7FA83F", "#3B6A33"];
/** Bush shades from here on are flowering: red, orange, yellow. */
const FIRST_BLOOM = 4;
const BLOOM_SHADES = ["#D2402F", "#E8802A", "#F0C233"];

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

/** A big rounded bush about 2.4 m across, and the sprigs of blossom that sit on a flowering one. */
function buildBushGeometries(simple: boolean): { leaves: THREE.BufferGeometry; blooms: THREE.BufferGeometry } {
  const lobes: Array<[number, number, number, number]> = [
    [0.9, 0.0, 0.72, 0.0],
    [0.64, 0.66, 0.46, 0.22],
    [0.6, -0.62, 0.44, -0.3],
    [0.56, -0.08, 0.42, 0.68],
    [0.52, 0.12, 0.4, -0.66],
  ];
  const parts = lobes.slice(0, simple ? 3 : 5).map(([radius, x, y, z], index) => {
    const g = new THREE.IcosahedronGeometry(radius, !simple && index === 0 ? 1 : 0);
    roughen(g, 0.16);
    g.scale(1.0, 0.86, 1.0);
    g.translate(x, y, z);
    return toFlatNonIndexed(g);
  });
  const sprigs: THREE.BufferGeometry[] = [];
  const count = simple ? 10 : 20;
  for (let i = 0; i < count; i++) {
    // spread evenly over the top of the main mass by the golden angle
    const lift = 0.2 + 0.8 * ((i + 0.5) / count);
    const turn = i * 2.39996;
    const ring = Math.sqrt(1 - lift * lift);
    const g = new THREE.OctahedronGeometry(0.25, 0);
    g.translate(Math.cos(turn) * ring * 0.98, 0.72 + lift * 0.8, Math.sin(turn) * ring * 0.98);
    sprigs.push(toFlatNonIndexed(g));
  }
  return {
    leaves: shadeFoliage(mergeGeometries(parts, false), 0.65),
    blooms: mergeGeometries(sprigs, false),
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
  const royalTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const royalCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const canopyCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const bushRef = useRef<THREE.InstancedMesh | null>(null);
  const bloomRef = useRef<THREE.InstancedMesh | null>(null);

  const geometries = useMemo(() => {
    const palm = buildCoconutPalm(lush);
    const royal = buildRoyalPalm(lush);
    const canopy = buildCanopyGeometries(simple, lush);
    return { palm, royal, canopy, bush: buildBushGeometries(simple) };
  }, [simple, lush]);

  useEffect(() => {
    return () => {
      geometries.palm.trunk.dispose();
      geometries.palm.crown.dispose();
      geometries.royal.trunk.dispose();
      geometries.royal.crown.dispose();
      geometries.canopy.trunk.dispose();
      geometries.canopy.crown.dispose();
      geometries.bush.leaves.dispose();
      geometries.bush.blooms.dispose();
    };
  }, [geometries]);

  const { palms, royals, canopies, bushes, flowering } = useMemo(() => {
    const palmList: TreePlacement[] = [];
    const royalList: TreePlacement[] = [];
    const canopyList: TreePlacement[] = [];
    const bushList: TreePlacement[] = [];
    for (const item of treesData?.trees ?? []) {
      if (item[5] === 2) {
        bushList.push(item);
      } else if (item[5] === 1) {
        canopyList.push(item);
      } else if (ROYAL_PALM_AREAS.some(([x0, x1, z0, z1]) => item[0] >= x0 && item[0] <= x1 && item[2] >= z0 && item[2] <= z1)) {
        royalList.push(item);
      } else {
        palmList.push(item);
      }
    }
    const floweringList = bushList.filter((item) => item[6] >= FIRST_BLOOM);
    return { palms: palmList, royals: royalList, canopies: canopyList, bushes: bushList, flowering: floweringList };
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
    applyList(royals, royalTrunkRef.current, royalCrownRef.current, PALM_SHADES);
    applyList(canopies, canopyTrunkRef.current, canopyCrownRef.current, CANOPY_SHADES);

    const applyBushes = (list: TreePlacement[], mesh: THREE.InstancedMesh | null, shade: (s: number) => string) => {
      if (!mesh || list.length === 0) {
        return;
      }
      for (let i = 0; i < list.length; i++) {
        const [x, y, z, scale, rotY, , s] = list[i];
        dummy.position.set(x, y - 0.1, z);
        dummy.rotation.set(0, rotY, 0);
        dummy.scale.setScalar(scale);
        dummy.updateMatrix();
        mesh.setMatrixAt(i, dummy.matrix);
        mesh.setColorAt(i, color.set(shade(s)));
      }
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) {
        mesh.instanceColor.needsUpdate = true;
      }
    };
    applyBushes(bushes, bushRef.current, (s) => BUSH_SHADES[s % BUSH_SHADES.length]);
    applyBushes(flowering, bloomRef.current, (s) => BLOOM_SHADES[(s - FIRST_BLOOM) % BLOOM_SHADES.length]);
  }, [palms, royals, canopies, bushes, flowering, geometries]);

  if (!treesData || treesData.trees.length === 0) {
    return null;
  }

  return (
    <group name="INSTANCED_TREES">
      {(
        [
          ["coconut", palms, geometries.palm, palmTrunkRef, palmCrownRef],
          ["royal", royals, geometries.royal, royalTrunkRef, royalCrownRef],
        ] as const
      ).map(
        ([kind, list, shape, trunkRef, crownRef]) =>
          list.length > 0 && (
            <group key={kind}>
              {/* trunk and fronds sway together, so the crown never leaves the trunk */}
              <instancedMesh ref={trunkRef} args={[shape.trunk, undefined, list.length]} frustumCulled={false}>
                <meshStandardMaterial key={sway ? "sway" : "still"}
                  vertexColors
                  color="#ffffff"
                  roughness={0.92}
                  onBeforeCompile={sway ? swayShader : NO_SHADER}
                  customProgramCacheKey={() => (sway ? "tree-sway" : "tree-still")} />
              </instancedMesh>
              <instancedMesh
                ref={crownRef}
                args={[shape.crown, undefined, list.length]}
                castShadow={castShadows}
                frustumCulled={false}
              >
                <meshStandardMaterial key={sway ? "sway" : "still"}
                  vertexColors
                  side={THREE.DoubleSide}
                  color="#ffffff"
                  roughness={0.82}
                  onBeforeCompile={sway ? swayShader : NO_SHADER}
                  customProgramCacheKey={() => (sway ? "tree-sway" : "tree-still")} />
              </instancedMesh>
            </group>
          ),
      )}

      {bushes.length > 0 && (
        <instancedMesh
          ref={bushRef}
          args={[geometries.bush.leaves, undefined, bushes.length]}
          castShadow={castShadows}
          frustumCulled={false}
        >
          <meshStandardMaterial vertexColors color="#ffffff" roughness={0.86} />
        </instancedMesh>
      )}
      {flowering.length > 0 && (
        <instancedMesh ref={bloomRef} args={[geometries.bush.blooms, undefined, flowering.length]} frustumCulled={false}>
          <meshStandardMaterial color="#ffffff" roughness={0.7} />
        </instancedMesh>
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
