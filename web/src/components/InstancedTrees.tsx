"use client";

import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { swayShader } from "@/lib/ambient";
import { buildCoconutPalm, buildRoyalPalm } from "@/lib/palms";
import type { TreePlacement, TreesData } from "@/types/campus";

const NO_SHADER = () => { };

interface InstancedTreesProps {
  treesData: TreesData | null;
  /** Fewer triangles per tree and no tree shadows, for touch devices. Every tree is still drawn. */
  simple?: boolean;
  castShadows?: boolean;
  sway?: boolean;
  /** Fuller, lumpy crowns for strong devices. */
  lush?: boolean;
  /** Low-power mode: omits outer hill scatter beyond campus bounds and swaps to Lambert foliage. */
  lowPower?: boolean;
  moving?: boolean;
}

const CORE_CELL_M = 320;
const CORE_LIMIT_M = 850;
// Distance from camera to a chunk's bounding sphere surface before switching to compact 3D LOD.
const LOD_IN_M = 140;
const LOD_OUT_M = 175;
// Option A: cast dynamic directional shadows only for trees close to the camera (distant trees use ground contact shadows).
const SHADOW_IN_M = 135;
const SHADOW_OUT_M = 165;
const SWAY_BOUND_PAD_M = 1.5;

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

function buildCanopyFarGeometries(): { trunk: THREE.BufferGeometry; crown: THREE.BufferGeometry } {
  const t = new THREE.CylinderGeometry(0.2, 0.32, 3.0, 3, 1, true);
  t.translate(0, 1.35, 0);
  const trunk = toFlatNonIndexed(t);
  t.dispose();

  const c = new THREE.OctahedronGeometry(2.45, 0);
  roughen(c, 0.14);
  c.scale(1.0, 0.86, 1.0);
  c.translate(0, 4.25, 0);
  const crown = shadeFoliage(toFlatNonIndexed(c), 0.65);
  c.dispose();
  return { trunk, crown };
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
    const out = toFlatNonIndexed(g);
    g.dispose();
    return out;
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
    g.dispose();
  }
  return {
    leaves: shadeFoliage(mergeGeometries(parts, false), 0.65),
    blooms: mergeGeometries(sprigs, false),
  };
}

function buildBushFarGeometry(): THREE.BufferGeometry {
  const g = new THREE.OctahedronGeometry(1.18, 0);
  roughen(g, 0.12);
  g.scale(1.0, 0.82, 1.0);
  g.translate(0, 0.66, 0);
  const out = shadeFoliage(toFlatNonIndexed(g), 0.65);
  g.dispose();
  return out;
}

interface TreeChunkData {
  key: string;
  isOuter: boolean;
  palms: TreePlacement[];
  royals: TreePlacement[];
  canopies: TreePlacement[];
  bushes: TreePlacement[];
  flowering: TreePlacement[];
}

interface ChunkHandles {
  isOuter: boolean;
  center: THREE.Vector3;
  radius: number;
  isNear: boolean;
  castsShadow: boolean;
  nearGroup: THREE.Group | null;
  farGroup: THREE.Group | null;
  shadowCasters: THREE.InstancedMesh[];
}

function createInstancedMatrices(
  list: TreePlacement[],
  yOffset: number,
  shades: string[],
  applyJitteredColor: boolean,
): { matrices: Float32Array; colors: Float32Array } {
  const dummy = new THREE.Object3D();
  const color = new THREE.Color();
  const matrices = new Float32Array(list.length * 16);
  const colors = new Float32Array(list.length * 3);

  for (let i = 0; i < list.length; i++) {
    const [x, y, z, scale, rotY, , shade] = list[i];
    dummy.position.set(x, y - yOffset, z);
    dummy.rotation.set(0, rotY, 0);
    dummy.scale.setScalar(scale);
    dummy.updateMatrix();
    dummy.matrix.toArray(matrices, i * 16);

    if (applyJitteredColor) {
      const jitter = Math.abs(Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1;
      color.set(shades[shade % shades.length]).offsetHSL((jitter - 0.5) * 0.045, 0, (jitter - 0.5) * 0.07);
    } else {
      const idx = shades === BLOOM_SHADES ? (shade - FIRST_BLOOM) % shades.length : shade % shades.length;
      color.set(shades[idx]);
    }
    colors[i * 3] = color.r;
    colors[i * 3 + 1] = color.g;
    colors[i * 3 + 2] = color.b;
  }

  return { matrices, colors };
}

function applyMeshInstances(
  mesh: THREE.InstancedMesh | null,
  matrices: Float32Array,
  colors: Float32Array | null,
) {
  if (!mesh) return;
  (mesh.instanceMatrix.array as Float32Array).set(matrices);
  mesh.instanceMatrix.needsUpdate = true;
  if (colors) {
    for (let i = 0; i < colors.length / 3; i++) {
      mesh.setColorAt(i, _tmpColor.setRGB(colors[i * 3], colors[i * 3 + 1], colors[i * 3 + 2]));
    }
    if (mesh.instanceColor) {
      mesh.instanceColor.needsUpdate = true;
    }
  }
  mesh.computeBoundingSphere();
  if (mesh.boundingSphere) {
    mesh.boundingSphere.radius += SWAY_BOUND_PAD_M;
  }
}

const _tmpColor = new THREE.Color();

function TreeChunk({
  chunk,
  geometries,
  materials,
  castShadows,
  lowPower,
  registerChunk,
}: {
  chunk: TreeChunkData;
  geometries: ReturnType<typeof createTreeGeometries>;
  materials: ReturnType<typeof createTreeMaterials>;
  castShadows: boolean;
  lowPower: boolean;
  registerChunk: (key: string, handle: ChunkHandles | null) => void;
}) {
  const nearGroupRef = useRef<THREE.Group | null>(null);
  const farGroupRef = useRef<THREE.Group | null>(null);

  const nearPalmTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const nearPalmCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const farPalmTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const farPalmCrownRef = useRef<THREE.InstancedMesh | null>(null);

  const nearRoyalTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const nearRoyalCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const farRoyalTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const farRoyalCrownRef = useRef<THREE.InstancedMesh | null>(null);

  const nearCanopyTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const nearCanopyCrownRef = useRef<THREE.InstancedMesh | null>(null);
  const farCanopyTrunkRef = useRef<THREE.InstancedMesh | null>(null);
  const farCanopyCrownRef = useRef<THREE.InstancedMesh | null>(null);

  const nearBushRef = useRef<THREE.InstancedMesh | null>(null);
  const farBushRef = useRef<THREE.InstancedMesh | null>(null);
  const bloomRef = useRef<THREE.InstancedMesh | null>(null);

  useLayoutEffect(() => {
    const bound = new THREE.Sphere();
    const unionMesh = (mesh: THREE.InstancedMesh | null) => {
      if (!mesh?.boundingSphere) return;
      if (bound.isEmpty()) bound.copy(mesh.boundingSphere);
      else bound.union(mesh.boundingSphere);
    };

    if (chunk.palms.length > 0) {
      const { matrices, colors } = createInstancedMatrices(chunk.palms, 0.18, PALM_SHADES, true);
      applyMeshInstances(nearPalmTrunkRef.current, matrices, null);
      applyMeshInstances(nearPalmCrownRef.current, matrices, colors);
      applyMeshInstances(farPalmTrunkRef.current, matrices, null);
      applyMeshInstances(farPalmCrownRef.current, matrices, colors);
      unionMesh(farPalmCrownRef.current ?? nearPalmCrownRef.current);
    }
    if (chunk.royals.length > 0) {
      const { matrices, colors } = createInstancedMatrices(chunk.royals, 0.18, PALM_SHADES, true);
      applyMeshInstances(nearRoyalTrunkRef.current, matrices, null);
      applyMeshInstances(nearRoyalCrownRef.current, matrices, colors);
      applyMeshInstances(farRoyalTrunkRef.current, matrices, null);
      applyMeshInstances(farRoyalCrownRef.current, matrices, colors);
      unionMesh(farRoyalCrownRef.current ?? nearRoyalCrownRef.current);
    }
    if (chunk.canopies.length > 0) {
      const { matrices, colors } = createInstancedMatrices(chunk.canopies, 0.18, CANOPY_SHADES, true);
      applyMeshInstances(nearCanopyTrunkRef.current, matrices, null);
      applyMeshInstances(nearCanopyCrownRef.current, matrices, colors);
      applyMeshInstances(farCanopyTrunkRef.current, matrices, null);
      applyMeshInstances(farCanopyCrownRef.current, matrices, colors);
      unionMesh(farCanopyCrownRef.current ?? nearCanopyCrownRef.current);
    }
    if (chunk.bushes.length > 0) {
      const { matrices, colors } = createInstancedMatrices(chunk.bushes, 0.1, BUSH_SHADES, false);
      applyMeshInstances(nearBushRef.current, matrices, colors);
      applyMeshInstances(farBushRef.current, matrices, colors);
      unionMesh(farBushRef.current ?? nearBushRef.current);
    }
    if (chunk.flowering.length > 0) {
      const { matrices, colors } = createInstancedMatrices(chunk.flowering, 0.1, BLOOM_SHADES, false);
      applyMeshInstances(bloomRef.current, matrices, colors);
    }

    const startNear = !chunk.isOuter && !lowPower;
    if (nearGroupRef.current) nearGroupRef.current.visible = startNear;
    if (farGroupRef.current) farGroupRef.current.visible = !startNear;

    const shadowCasters = [
      nearPalmCrownRef.current,
      nearRoyalCrownRef.current,
      nearBushRef.current,
      nearCanopyCrownRef.current,
    ].filter((m): m is THREE.InstancedMesh => m !== null);
    shadowCasters.forEach((m) => {
      m.castShadow = castShadows && startNear;
    });

    registerChunk(chunk.key, {
      isOuter: chunk.isOuter,
      center: bound.center.clone(),
      radius: bound.radius,
      isNear: startNear,
      castsShadow: castShadows && startNear,
      nearGroup: nearGroupRef.current,
      farGroup: farGroupRef.current,
      shadowCasters,
    });

    return () => registerChunk(chunk.key, null);
  }, [chunk, geometries, materials, castShadows, lowPower, registerChunk]);

  return (
    <group name={`TREE_CHUNK_${chunk.key}`}>
      {!chunk.isOuter && !lowPower && (
        <group ref={nearGroupRef}>
          {chunk.palms.length > 0 && (
            <>
              <instancedMesh
                ref={nearPalmTrunkRef}
                args={[geometries.palmNear.trunk, undefined, chunk.palms.length]}
                material={materials.palmTrunk}
              />
              <instancedMesh
                ref={nearPalmCrownRef}
                args={[geometries.palmNear.crown, undefined, chunk.palms.length]}
                material={materials.palmCrown}
                castShadow={castShadows}
              />
            </>
          )}
          {chunk.royals.length > 0 && (
            <>
              <instancedMesh
                ref={nearRoyalTrunkRef}
                args={[geometries.royalNear.trunk, undefined, chunk.royals.length]}
                material={materials.palmTrunk}
              />
              <instancedMesh
                ref={nearRoyalCrownRef}
                args={[geometries.royalNear.crown, undefined, chunk.royals.length]}
                material={materials.palmCrown}
                castShadow={castShadows}
              />
            </>
          )}
          {chunk.bushes.length > 0 && (
            <instancedMesh
              ref={nearBushRef}
              args={[geometries.bushNear.leaves, undefined, chunk.bushes.length]}
              material={materials.bush}
              castShadow={castShadows}
            />
          )}
          {chunk.flowering.length > 0 && (
            <instancedMesh
              ref={bloomRef}
              args={[geometries.bushNear.blooms, undefined, chunk.flowering.length]}
              material={materials.bloom}
            />
          )}
          {chunk.canopies.length > 0 && (
            <>
              <instancedMesh
                ref={nearCanopyTrunkRef}
                args={[geometries.canopyNear.trunk, undefined, chunk.canopies.length]}
                material={materials.canopyTrunk}
              />
              <instancedMesh
                ref={nearCanopyCrownRef}
                args={[geometries.canopyNear.crown, undefined, chunk.canopies.length]}
                material={materials.canopyCrown}
                castShadow={castShadows}
              />
            </>
          )}
        </group>
      )}

      <group ref={farGroupRef}>
        {chunk.palms.length > 0 && (
          <>
            <instancedMesh
              ref={farPalmTrunkRef}
              args={[geometries.palmFar.trunk, undefined, chunk.palms.length]}
              material={materials.palmTrunkFar}
            />
            <instancedMesh
              ref={farPalmCrownRef}
              args={[geometries.palmFar.crown, undefined, chunk.palms.length]}
              material={materials.palmCrownFar}
            />
          </>
        )}
        {chunk.royals.length > 0 && (
          <>
            <instancedMesh
              ref={farRoyalTrunkRef}
              args={[geometries.royalFar.trunk, undefined, chunk.royals.length]}
              material={materials.palmTrunkFar}
            />
            <instancedMesh
              ref={farRoyalCrownRef}
              args={[geometries.royalFar.crown, undefined, chunk.royals.length]}
              material={materials.palmCrownFar}
            />
          </>
        )}
        {chunk.bushes.length > 0 && (
          <instancedMesh
            ref={farBushRef}
            args={[geometries.bushFar, undefined, chunk.bushes.length]}
            material={materials.bush}
          />
        )}
        {chunk.canopies.length > 0 && (
          <>
            <instancedMesh
              ref={farCanopyTrunkRef}
              args={[geometries.canopyFar.trunk, undefined, chunk.canopies.length]}
              material={materials.canopyTrunk}
            />
            <instancedMesh
              ref={farCanopyCrownRef}
              args={[geometries.canopyFar.crown, undefined, chunk.canopies.length]}
              material={materials.canopyCrownFar}
            />
          </>
        )}
      </group>
    </group>
  );
}

function createTreeGeometries(simple: boolean, lush: boolean) {
  return {
    palmNear: buildCoconutPalm(lush ? "full" : "medium"),
    palmFar: buildCoconutPalm("far"),
    royalNear: buildRoyalPalm(lush ? "full" : "medium"),
    royalFar: buildRoyalPalm("far"),
    canopyNear: buildCanopyGeometries(simple, lush),
    canopyFar: buildCanopyFarGeometries(),
    bushNear: buildBushGeometries(simple),
    bushFar: buildBushFarGeometry(),
  };
}

function createTreeMaterials(sway: boolean) {
  const cacheKey = sway ? "tree-sway" : "tree-still";
  const applySway = (mat: THREE.MeshLambertMaterial): THREE.MeshLambertMaterial => {
    mat.onBeforeCompile = sway ? swayShader : NO_SHADER;
    mat.customProgramCacheKey = () => cacheKey;
    return mat;
  };

  // MeshLambertMaterial skips PBR GGX + PMREM environment cubemap fetches across foliage pixels.
  const palmTrunk = applySway(
    new THREE.MeshLambertMaterial({
      vertexColors: true,
      color: "#ffffff",
    }),
  );
  const palmTrunkFar = new THREE.MeshLambertMaterial({
    vertexColors: true,
    color: "#ffffff",
  });
  const palmCrown = applySway(
    new THREE.MeshLambertMaterial({
      vertexColors: true,
      side: THREE.DoubleSide,
      color: "#ffffff",
    }),
  );
  const palmCrownFar = new THREE.MeshLambertMaterial({
    vertexColors: true,
    side: THREE.FrontSide,
    color: "#ffffff",
  });
  const canopyTrunk = new THREE.MeshLambertMaterial({
    color: "#6B513B",
  });
  const canopyCrown = applySway(
    new THREE.MeshLambertMaterial({
      vertexColors: true,
      color: "#ffffff",
    }),
  );
  const canopyCrownFar = new THREE.MeshLambertMaterial({
    vertexColors: true,
    color: "#ffffff",
  });
  const bush = new THREE.MeshLambertMaterial({
    vertexColors: true,
    color: "#ffffff",
  });
  const bloom = new THREE.MeshLambertMaterial({
    color: "#ffffff",
  });

  return {
    palmTrunk,
    palmTrunkFar,
    palmCrown,
    palmCrownFar,
    canopyTrunk,
    canopyCrown,
    canopyCrownFar,
    bush,
    bloom,
  };
}

export default function InstancedTrees({
  treesData,
  simple = false,
  castShadows = false,
  sway = false,
  lush = false,
  lowPower = false,
  moving = false,
}: InstancedTreesProps) {
  const handlesRef = useRef<Map<string, ChunkHandles>>(new Map());
  const shadowRefreshNeededRef = useRef(false);

  const geometries = useMemo(() => createTreeGeometries(simple, lush), [simple, lush]);
  const materials = useMemo(() => createTreeMaterials(sway), [sway]);

  useEffect(() => {
    return () => {
      geometries.palmNear.trunk.dispose();
      geometries.palmNear.crown.dispose();
      geometries.palmFar.trunk.dispose();
      geometries.palmFar.crown.dispose();
      geometries.royalNear.trunk.dispose();
      geometries.royalNear.crown.dispose();
      geometries.royalFar.trunk.dispose();
      geometries.royalFar.crown.dispose();
      geometries.canopyNear.trunk.dispose();
      geometries.canopyNear.crown.dispose();
      geometries.canopyFar.trunk.dispose();
      geometries.canopyFar.crown.dispose();
      geometries.bushNear.leaves.dispose();
      geometries.bushNear.blooms.dispose();
      geometries.bushFar.dispose();
    };
  }, [geometries]);

  useEffect(() => {
    return () => {
      Object.values(materials).forEach((m) => m.dispose());
    };
  }, [materials]);

  const chunks = useMemo<TreeChunkData[]>(() => {
    const map = new Map<string, TreeChunkData>();
    const ensureChunk = (key: string, isOuter: boolean): TreeChunkData => {
      let chunk = map.get(key);
      if (!chunk) {
        chunk = { key, isOuter, palms: [], royals: [], canopies: [], bushes: [], flowering: [] };
        map.set(key, chunk);
      }
      return chunk;
    };

    for (const item of treesData?.trees ?? []) {
      const [x, , z, , , ttype, shade] = item;
      const isOuter = Math.abs(x) > CORE_LIMIT_M || Math.abs(z) > CORE_LIMIT_M;
      if (lowPower && (isOuter || ttype === 2)) continue;
      const key = isOuter
        ? `o_${x < 0 ? 0 : 1}_${z < 0 ? 0 : 1}`
        : `c_${Math.floor(x / CORE_CELL_M)}_${Math.floor(z / CORE_CELL_M)}`;
      const chunk = ensureChunk(key, isOuter);

      if (ttype === 2) {
        chunk.bushes.push(item);
        if (shade >= FIRST_BLOOM) chunk.flowering.push(item);
      } else if (ttype === 1) {
        chunk.canopies.push(item);
      } else if (ROYAL_PALM_AREAS.some(([x0, x1, z0, z1]) => x >= x0 && x <= x1 && z >= z0 && z <= z1)) {
        chunk.royals.push(item);
      } else {
        chunk.palms.push(item);
      }
    }
    return Array.from(map.values());
  }, [treesData, lowPower]);

  const registerChunk = useMemo(
    () => (key: string, handle: ChunkHandles | null) => {
      if (handle) {
        handlesRef.current.set(key, handle);
        shadowRefreshNeededRef.current = true;
      } else {
        handlesRef.current.delete(key);
      }
    },
    [],
  );

  useFrame(({ camera, gl }) => {
    const camPos = camera.position;
    let shadowsChanged = false;

    for (const chunk of handlesRef.current.values()) {
      if (chunk.isOuter || lowPower) continue;

      const surfaceDist = Math.max(0, camPos.distanceTo(chunk.center) - chunk.radius);
      const nextNear = chunk.isNear ? surfaceDist < LOD_OUT_M : surfaceDist <= LOD_IN_M;

      if (nextNear !== chunk.isNear) {
        chunk.isNear = nextNear;
        if (chunk.nearGroup) chunk.nearGroup.visible = nextNear;
        if (chunk.farGroup) chunk.farGroup.visible = !nextNear;
        if (castShadows) shadowsChanged = true;
      }

      const nextShadow =
        castShadows &&
        nextNear &&
        (chunk.castsShadow ? surfaceDist < SHADOW_OUT_M : surfaceDist <= SHADOW_IN_M);
      if (nextShadow !== chunk.castsShadow) {
        chunk.castsShadow = nextShadow;
        for (const m of chunk.shadowCasters) {
          m.castShadow = nextShadow;
        }
        shadowsChanged = true;
      }
    }

    // Coalesce tree LOD shadow changes into the first settled frame.
    if (shadowsChanged) shadowRefreshNeededRef.current = true;
    if (!moving && shadowRefreshNeededRef.current) {
      shadowRefreshNeededRef.current = false;
      gl.shadowMap.needsUpdate = true;
    }
  });

  if (chunks.length === 0) {
    return null;
  }

  return (
    <group name="INSTANCED_TREES">
      {chunks.map((chunk) => (
        <TreeChunk
          key={chunk.key}
          chunk={chunk}
          geometries={geometries}
          materials={materials}
          castShadows={castShadows}
          lowPower={lowPower}
          registerChunk={registerChunk}
        />
      ))}
    </group>
  );
}
