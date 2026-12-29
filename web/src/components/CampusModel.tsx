"use client";

import { memo, useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { useThree, type ThreeEvent } from "@react-three/fiber";
import { useGLTF } from "@react-three/drei";
import ScreenLabel from "./ScreenLabel";
import * as THREE from "three";
import { batchStaticMeshes } from "@/lib/batchStaticMeshes";
import { detailSurfaces } from "@/lib/surfaces";
import { pavingShader, terrainShader } from "@/lib/ground";
import { waterShader } from "@/lib/water";
import { resolveDebugHit } from "@/lib/debugPicking";
import { buildGridRaycast } from "@/lib/gridRaycast";
import {
  CATEGORY_META,
  type BuildingMeta,
  type FilterCategory,
  type InspectableFeature,
} from "@/types/campus";

const DRACO_PATH = "/draco/";
const MODEL_PATH = "/models/campus.glb";

const HOVER_EMISSIVE = new THREE.Color("#8A4356");
const SELECT_EMISSIVE = new THREE.Color("#8E1238");
const NIGHT_HOVER_EMISSIVE = new THREE.Color("#38BDF8");
const NIGHT_SELECT_EMISSIVE = new THREE.Color("#E23B6B");
const CATEGORY_HIGHLIGHT_EMISSIVE: Record<Exclude<FilterCategory, "all">, THREE.Color> = {
  academic: new THREE.Color(CATEGORY_META.academic.highlightColor),
  hostel: new THREE.Color(CATEGORY_META.hostel.highlightColor),
  food: new THREE.Color(CATEGORY_META.food.highlightColor),
  sports: new THREE.Color(CATEGORY_META.sports.highlightColor),
};
const WARM_FACADE_EMISSIVE = new THREE.Color("#D99148");
const WARM_WINDOW_EMISSIVE = new THREE.Color("#FFC466");
/** Warm light spilling onto walls at night. Kept faint: any stronger and whole buildings look painted orange. */
const NIGHT_SPILL = 0.008;
const DIM_COLOR_FACTOR = 0.56;
const STATIC_WINDOW_KEY = "__STATIC_WINDOW__";
const STATIC_WINDOW_LIT_KEY = "__STATIC_WINDOW_LIT__";
const STATIC_WINDOW_DARK_KEY = "__STATIC_WINDOW_DARK__";
const STATIC_BLDG_KEY = "__STATIC_BLDG__";

/** Linear colour multiplier for the baked terrain */
const GROUND_TONE = new THREE.Color().setRGB(2.5, 1.75, 1.6);

interface MaterialRecord {
  material: THREE.MeshStandardMaterial;
  baseColor: THREE.Color;
  baseEmissive: THREE.Color;
  baseOpacity: number;
  baseTransparent: boolean;
  baseDepthWrite: boolean;
}

interface RestoreEntry {
  mesh: THREE.Mesh;
  prevMaterial: THREE.Material | THREE.Material[];
  cloned: THREE.MeshStandardMaterial[];
}

function cloneMeshMaterialsIntoMap(
  mesh: THREE.Mesh,
  key: string,
  recordsMap: Map<string, MaterialRecord[]>,
  restoreQueue: RestoreEntry[],
) {
  const prevMaterial = mesh.material;
  const clonedList: THREE.MeshStandardMaterial[] = [];

  const cloneOne = (mat: THREE.Material): THREE.Material => {
    if (!(mat instanceof THREE.MeshStandardMaterial)) {
      return mat;
    }
    const copy = mat.clone();
    clonedList.push(copy);
    const list = recordsMap.get(key) ?? [];
    list.push({
      material: copy,
      baseColor: mat.color.clone(),
      baseEmissive: mat.emissive.clone(),
      baseOpacity: mat.opacity,
      baseTransparent: mat.transparent,
      baseDepthWrite: mat.depthWrite,
    });
    recordsMap.set(key, list);
    return copy;
  };

  mesh.material = Array.isArray(prevMaterial)
    ? prevMaterial.map(cloneOne)
    : cloneOne(prevMaterial);
  restoreQueue.push({ mesh, prevMaterial, cloned: clonedList });
}

function setRecordGhostOpacity(
  rec: MaterialRecord,
  ghosted: boolean,
  ghostOpacity: number,
) {
  const nextTransparent = ghosted ? true : rec.baseTransparent;
  const nextOpacity = ghosted ? ghostOpacity : rec.baseOpacity;
  const nextDepthWrite = ghosted ? false : rec.baseDepthWrite;
  const changed = rec.material.transparent !== nextTransparent;
  rec.material.transparent = nextTransparent;
  rec.material.opacity = nextOpacity;
  rec.material.depthWrite = nextDepthWrite;
  if (changed) {
    rec.material.needsUpdate = true;
  }
}

const NOOP_RAYCAST = () => { };

interface CampusModelProps {
  buildings: BuildingMeta[];
  inspectables: InspectableFeature[];
  origin?: [number, number];
  selectedId: string | null;
  hoveredId: string | null;
  debugMode: boolean;
  ghostBuildings?: boolean;
  traceMode?: boolean;
  debugSelected: InspectableFeature | null;
  debugHovered: InspectableFeature | null;
  activeCategory: FilterCategory;
  nightFactor: number;
  isNight: boolean;
  onHover: (id: string | null) => void;
  onSelect: (id: string | null) => void;
  onDebugHover: (feature: InspectableFeature | null) => void;
  onDebugSelect: (feature: InspectableFeature | null) => void;
  onTraceClick?: (point: THREE.Vector3) => void;
  onTraceHover?: (point: THREE.Vector3 | null) => void;
  onReady: () => void;
}

/** Meshes from hand-made models that do not follow the BLDG_ naming, mapped to their card. */
const MODEL_ALIASES: Array<[RegExp, string]> = [
  [/^01_Kashyapa/, "BLDG_custom_kashyapa_annexe"],
  [/^0[2-5]_Kashyapa/, "BLDG_custom_kashyapa_bhavanam"],
];

function findBuildingNodeName(obj: THREE.Object3D | null): string | null {
  let curr: THREE.Object3D | null = obj;
  while (curr) {
    if (curr.name.startsWith("BLDG_")) {
      return curr.name;
    }
    const alias = MODEL_ALIASES.find(([pattern]) => pattern.test(curr!.name));
    if (alias) {
      return alias[1];
    }
    curr = curr.parent;
  }
  return null;
}

function DebugWireframeHighlight({
  feature,
  color,
}: {
  feature: InspectableFeature;
  color: string;
}) {
  if (!feature.boundsXZ) {
    return null;
  }
  const [minX, minZ, maxX, maxZ] = feature.boundsXZ;
  const width = Math.max(2, maxX - minX + 1.0);
  const depth = Math.max(2, maxZ - minZ + 1.0);
  const height = Math.max(2, feature.heightM + 1.0);

  return (
    <mesh position={feature.center} raycast={NOOP_RAYCAST}>
      <boxGeometry args={[width, height, depth]} />
      <meshBasicMaterial color={color} wireframe transparent opacity={0.85} />
    </mesh>
  );
}

function CampusModel({
  buildings,
  inspectables,
  origin,
  selectedId,
  hoveredId,
  debugMode,
  ghostBuildings = false,
  traceMode = false,
  debugSelected,
  debugHovered,
  activeCategory,
  nightFactor,
  isNight,
  onHover,
  onSelect,
  onDebugHover,
  onDebugSelect,
  onTraceClick,
  onTraceHover,
  onReady,
}: CampusModelProps) {
  const invalidate = useThree((state) => state.invalidate);
  const { scene } = useGLTF(MODEL_PATH, DRACO_PATH);
  const multiDraw = useThree((state) => state.gl.extensions.has("WEBGL_multi_draw"));
  const recordsByIdRef = useRef<Map<string, MaterialRecord[]>>(new Map());
  const debugModeRef = useRef(debugMode);
  const prevStyleRef = useRef<{
    selectedId: string | null;
    hoveredId: string | null;
    debugSelectedId: string | null;
    debugSelectedMesh: string | null;
    debugHoveredId: string | null;
    debugHoveredMesh: string | null;
    activeCategory: FilterCategory;
    nightFactor: number;
    isNight: boolean;
    debugMode: boolean;
    ghostBuildings: boolean;
    initialized: boolean;
  }>({
    selectedId: null,
    hoveredId: null,
    debugSelectedId: null,
    debugSelectedMesh: null,
    debugHoveredId: null,
    debugHoveredMesh: null,
    activeCategory: "all",
    nightFactor: 0,
    isNight: false,
    debugMode: false,
    ghostBuildings: false,
    initialized: false,
  });

  const buildingByMesh = useMemo(() => {
    const map = new Map<string, BuildingMeta>();
    for (const b of buildings) {
      map.set(b.meshName, b);
    }
    return map;
  }, [buildings]);

  const buildingById = useMemo(() => {
    const map = new Map<string, BuildingMeta>();
    for (const b of buildings) {
      map.set(b.id, b);
    }
    return map;
  }, [buildings]);

  // Kashyapa Annexe and Bhrigu are each a single named campus complex made of
  // several connected roof masses. Keep the individual mesh records for
  // highlighting/search, but route hover/click state through one canonical
  // record so the label never changes as the pointer crosses a wing.
  const hoverGroupCanonical = useMemo(() => {
    const groups = new Map<string, string>();
    for (const b of buildings) {
      const name = b.name.trim().toLowerCase();
      const group =
        name === "kashyapa bhavan annexe"
          ? "kashyapa-annexe"
          : name === "bhrigu bhavanam"
            ? "bhrigu-bhavanam"
            : null;
      if (group && !groups.has(group)) {
        groups.set(group, b.id);
      }
    }
    return groups;
  }, [buildings]);

  const inspectableByMesh = useMemo(() => {
    const map = new Map<string, InspectableFeature>();
    for (const item of inspectables) {
      if (item.meshName !== "STATIC_Buildings") {
        map.set(item.meshName, item);
      }
    }
    return map;
  }, [inspectables]);

  const staticInspectables = useMemo(
    () => inspectables.filter((item) => item.meshName === "STATIC_Buildings"),
    [inspectables],
  );

  useLayoutEffect(() => {
    // Without multi-draw the renderer already draws each mesh separately. Keep the
    // original hierarchy for the inspector, where names and face indices matter.
    const restoreBatches = multiDraw && !debugMode ? batchStaticMeshes(scene) : undefined;
    const recordsMap = new Map<string, MaterialRecord[]>();
    const restoreRaycasts: Array<{
      mesh: THREE.Mesh;
      prevRaycast: THREE.Mesh["raycast"];
    }> = [];
    const restoreQueue: RestoreEntry[] = [];

    scene.traverse((obj) => {
      if (!(obj instanceof THREE.Mesh)) {
        return;
      }

      // Three's raycaster still visits hidden source meshes. Preserve their grid
      // tests and decoration filters, but don't build another grid for the batch.
      if (obj.name.startsWith("STATIC_WindowGlass")) {
        obj.castShadow = false;
        obj.receiveShadow = false;
        restoreRaycasts.push({ mesh: obj, prevRaycast: obj.raycast });
        obj.raycast = NOOP_RAYCAST;
        const winKey = obj.name.startsWith("STATIC_WindowGlassDark")
          ? STATIC_WINDOW_DARK_KEY
          : obj.name.startsWith("STATIC_WindowGlassLit")
            ? STATIC_WINDOW_LIT_KEY
            : STATIC_WINDOW_KEY;
        cloneMeshMaterialsIntoMap(obj, winKey, recordsMap, restoreQueue);
        for (const mat of [obj.material].flat()) {
          mat.defines = { ...mat.defines, DEPTH_LIFT: "" }; // see lib/depthTieBreak.ts
        }
        return;
      }

      const isDecorative = /^(ROADS_|GROUND_|SITE_|WATER_|TREES_|STATIC_HeroAccents)/.test(obj.name);
      const origRaycast = obj.raycast;
      const accelRaycast = obj instanceof THREE.BatchedMesh ? NOOP_RAYCAST : buildGridRaycast(obj);
      restoreRaycasts.push({ mesh: obj, prevRaycast: origRaycast });
      obj.raycast = isDecorative
        ? function debugOnlyRaycast(
            this: THREE.Mesh,
            raycaster: THREE.Raycaster,
            intersects: THREE.Intersection[],
          ) {
            if (debugModeRef.current) {
              accelRaycast.call(this, raycaster, intersects);
            }
          }
        : accelRaycast;

      if (!obj.visible) return;

      if (obj.name.startsWith("STATIC_Buildings")) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        cloneMeshMaterialsIntoMap(obj, STATIC_BLDG_KEY, recordsMap, restoreQueue);
        return;
      }

      if (obj.name.startsWith("BRIDGE_")) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        cloneMeshMaterialsIntoMap(obj, obj.name, recordsMap, restoreQueue);
        return;
      }

      const bldgMeshName = findBuildingNodeName(obj);
      if (bldgMeshName) {
        obj.castShadow = true;
        obj.receiveShadow = true;

        const meta = buildingByMesh.get(bldgMeshName);
        if (!meta) {
          return;
        }

        const metaName = meta.name.trim().toLowerCase();
        const hoverGroup =
          metaName === "kashyapa bhavan annexe"
            ? "kashyapa-annexe"
            : metaName === "bhrigu bhavanam"
              ? "bhrigu-bhavanam"
              : null;
        const canonicalId = hoverGroup
          ? hoverGroupCanonical.get(hoverGroup) ?? meta.id
          : meta.id;
        obj.userData.buildingId = canonicalId;
        cloneMeshMaterialsIntoMap(obj, canonicalId, recordsMap, restoreQueue);
        return;
      }

      if (obj.name.startsWith("WATER_")) {
        obj.castShadow = false;
        obj.receiveShadow = true;
        const prevMaterial = obj.material as THREE.MeshStandardMaterial;
        const water = prevMaterial.clone();
        water.roughness = 0.12;
        water.onBeforeCompile = waterShader;
        water.customProgramCacheKey = () => "garden-water";
        obj.material = water;
        restoreQueue.push({ mesh: obj, prevMaterial, cloned: [water] });
        return;
      }

      if (["TERRAIN_", "ROADS_", "GROUND_", "SITE_"].some((prefix) => obj.name.startsWith(prefix))) {
        // lighter, warmer, textured ground with contact shadows and drifting cloud shadows
        const isTerrain = obj.name.startsWith("TERRAIN_");
        obj.castShadow = false;
        obj.receiveShadow = true;
        const prevMaterial = obj.material;
        const source = Array.isArray(prevMaterial) ? prevMaterial : [prevMaterial];
        const toned = source.map((mat) => {
          const next = mat.clone() as THREE.MeshStandardMaterial;
          if (isTerrain) next.color.multiply(GROUND_TONE);
          next.onBeforeCompile = isTerrain ? terrainShader : pavingShader;
          next.customProgramCacheKey = () => (isTerrain ? "ground-terrain" : "ground-paving");
          return next;
        });
        obj.material = Array.isArray(prevMaterial) ? toned : toned[0];
        restoreQueue.push({ mesh: obj, prevMaterial, cloned: toned });
        return;
      }

      if (obj.name.startsWith("TREES_")) {
        obj.castShadow = true;
        obj.receiveShadow = false;
      } else if (obj.name.startsWith("STATIC_HeroAccents")) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      } else {
        obj.castShadow = false;
        obj.receiveShadow = true;
      }
    });

    detailSurfaces(scene);
    recordsByIdRef.current = recordsMap;
    prevStyleRef.current.initialized = false;
    onReady();

    return () => {
      for (const entry of restoreQueue) {
        entry.mesh.material = entry.prevMaterial;
        delete entry.mesh.userData.buildingId;
        for (const clonedMat of entry.cloned) {
          clonedMat.dispose();
        }
      }
      for (const rc of restoreRaycasts) {
        rc.mesh.raycast = rc.prevRaycast;
      }
      restoreBatches?.();
      recordsMap.clear();
      document.body.style.cursor = "auto";
    };
  }, [scene, buildingByMesh, hoverGroupCanonical, onReady, debugMode, multiDraw]);

  useEffect(() => {
    debugModeRef.current = debugMode;
  }, [debugMode]);

  // Apply hover, selection, category filter, bridge/ghost debug highlights, and nocturnal window/facade glow
  useEffect(() => {
    // Imperative material edits don't trigger a frame on their own.
    invalidate();
    const ghosted = debugMode && ghostBuildings;
    const prev = prevStyleRef.current;
    const fullSync =
      !prev.initialized ||
      prev.activeCategory !== activeCategory ||
      Math.abs(prev.nightFactor - nightFactor) > 1e-4 ||
      prev.isNight !== isNight ||
      prev.debugMode !== debugMode ||
      prev.ghostBuildings !== ghostBuildings;

    const applyEntry = (id: string, records: MaterialRecord[]) => {
      if (id === STATIC_WINDOW_KEY || id === STATIC_WINDOW_LIT_KEY) {
        const strength = id === STATIC_WINDOW_LIT_KEY ? 1.45 : 1.25;
        for (const rec of records) {
          setRecordGhostOpacity(rec, ghosted, 0.16);
          if (nightFactor > 0.01) {
            rec.material.emissive.copy(WARM_WINDOW_EMISSIVE);
            rec.material.emissiveIntensity = strength * nightFactor;
          } else {
            rec.material.emissive.copy(rec.baseEmissive);
            rec.material.emissiveIntensity = 0;
          }
        }
        return;
      }

      if (id === STATIC_WINDOW_DARK_KEY) {
        for (const rec of records) {
          setRecordGhostOpacity(rec, ghosted, 0.16);
          if (nightFactor > 0.01) {
            rec.material.emissive.copy(WARM_WINDOW_EMISSIVE);
            rec.material.emissiveIntensity = 0.04 * nightFactor;
          } else {
            rec.material.emissive.copy(rec.baseEmissive);
            rec.material.emissiveIntensity = 0;
          }
        }
        return;
      }

      if (id === STATIC_BLDG_KEY) {
        for (const rec of records) {
          setRecordGhostOpacity(rec, ghosted, 0.34);
          rec.material.color.copy(rec.baseColor);
          if (activeCategory !== "all") {
            rec.material.color.multiplyScalar(DIM_COLOR_FACTOR);
          }
          if (nightFactor > 0.01) {
            rec.material.emissive.copy(WARM_FACADE_EMISSIVE);
            rec.material.emissiveIntensity = NIGHT_SPILL * nightFactor;
          } else {
            rec.material.emissive.copy(rec.baseEmissive);
            rec.material.emissiveIntensity = 0;
          }
        }
        return;
      }

      if (id.startsWith("BRIDGE_")) {
        const isDbgSelected = debugMode && debugSelected?.meshName === id;
        const isDbgHovered = debugMode && debugHovered?.meshName === id;
        for (const rec of records) {
          setRecordGhostOpacity(rec, ghosted, 0.34);
          rec.material.color.copy(rec.baseColor);
          if (activeCategory !== "all" && !isDbgSelected && !isDbgHovered) {
            rec.material.color.multiplyScalar(DIM_COLOR_FACTOR);
          }
          rec.material.emissive.copy(rec.baseEmissive);
          rec.material.emissiveIntensity = 0;
          if (isDbgSelected) {
            rec.material.emissive.copy(isNight ? NIGHT_SELECT_EMISSIVE : SELECT_EMISSIVE);
            rec.material.emissiveIntensity = isNight ? 0.55 : 0.42;
          } else if (isDbgHovered) {
            rec.material.emissive.copy(isNight ? NIGHT_HOVER_EMISSIVE : HOVER_EMISSIVE);
            rec.material.emissiveIntensity = isNight ? 0.4 : 0.28;
          } else if (nightFactor > 0.01) {
            rec.material.emissive.copy(WARM_FACADE_EMISSIVE);
            rec.material.emissiveIntensity = NIGHT_SPILL * nightFactor;
          }
        }
        return;
      }

      const meta = buildingById.get(id);
      const isSelected = id === selectedId || (debugMode && debugSelected?.id === id);
      const isHovered = id === hoveredId || (debugMode && debugHovered?.id === id);
      const matchesFilter =
        activeCategory === "all" || meta?.category === activeCategory;

      for (const rec of records) {
        setRecordGhostOpacity(rec, ghosted, 0.34);
        rec.material.color.copy(rec.baseColor);
        rec.material.emissive.copy(rec.baseEmissive);
        rec.material.emissiveIntensity = 0;

        if (!matchesFilter && !isSelected && !isHovered) {
          rec.material.color.multiplyScalar(DIM_COLOR_FACTOR);
        }

        if (isSelected) {
          rec.material.emissive.copy(
            isNight ? NIGHT_SELECT_EMISSIVE : SELECT_EMISSIVE,
          );
          rec.material.emissiveIntensity = isNight ? 0.55 : 0.42;
        } else if (isHovered) {
          rec.material.emissive.copy(
            isNight ? NIGHT_HOVER_EMISSIVE : HOVER_EMISSIVE,
          );
          rec.material.emissiveIntensity = isNight ? 0.4 : 0.28;
        } else if (activeCategory !== "all" && matchesFilter) {
          rec.material.color.multiplyScalar(1.06);
          rec.material.emissive.copy(CATEGORY_HIGHLIGHT_EMISSIVE[activeCategory]);
          rec.material.emissiveIntensity = isNight ? 0.62 : 0.44;
        } else if (nightFactor > 0.01) {
          rec.material.emissive.copy(WARM_FACADE_EMISSIVE);
          rec.material.emissiveIntensity = NIGHT_SPILL * nightFactor;
        }
      }
    };

    if (fullSync) {
      for (const [id, records] of recordsByIdRef.current.entries()) {
        applyEntry(id, records);
      }
    } else {
      const dirty = new Set<string>();
      for (const id of [
        prev.selectedId,
        selectedId,
        prev.hoveredId,
        hoveredId,
        prev.debugSelectedId,
        debugSelected?.id ?? null,
        prev.debugSelectedMesh,
        debugSelected?.meshName ?? null,
        prev.debugHoveredId,
        debugHovered?.id ?? null,
        prev.debugHoveredMesh,
        debugHovered?.meshName ?? null,
      ]) {
        if (id) dirty.add(id);
      }
      for (const id of dirty) {
        const records = recordsByIdRef.current.get(id);
        if (records) applyEntry(id, records);
      }
    }

    prevStyleRef.current = {
      selectedId,
      hoveredId,
      debugSelectedId: debugSelected?.id ?? null,
      debugSelectedMesh: debugSelected?.meshName ?? null,
      debugHoveredId: debugHovered?.id ?? null,
      debugHoveredMesh: debugHovered?.meshName ?? null,
      activeCategory,
      nightFactor,
      isNight,
      debugMode,
      ghostBuildings,
      initialized: true,
    };
  }, [
    invalidate,
    selectedId,
    hoveredId,
    activeCategory,
    nightFactor,
    isNight,
    buildingById,
    debugMode,
    ghostBuildings,
    debugSelected,
    debugHovered,
  ]);

  const handlePointerMove = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (debugMode && traceMode) {
      onTraceHover?.(e.point);
      document.body.style.cursor = "crosshair";
      return;
    }
    const bid = (e.object.userData.buildingId as string | undefined) ?? null;
    if (bid !== hoveredId) {
      onHover(bid);
    }
    let hasDebugHit = false;
    if (debugMode) {
      const dbg = resolveDebugHit(
        e.object,
        e.point,
        inspectableByMesh,
        staticInspectables,
        origin,
        false,
      );
      hasDebugHit = dbg !== null;
      if ((dbg?.id ?? null) !== (debugHovered?.id ?? null)) {
        onDebugHover(dbg);
      }
    }
    document.body.style.cursor = bid || hasDebugHit ? "pointer" : "auto";
  };

  const handlePointerOut = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    if (debugMode && traceMode) {
      onTraceHover?.(null);
      document.body.style.cursor = "auto";
      return;
    }
    if (hoveredId !== null) {
      onHover(null);
    }
    if (debugMode && debugHovered !== null) {
      onDebugHover(null);
    }
    document.body.style.cursor = "auto";
  };

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    if (e.delta > 6) {
      return;
    }
    e.stopPropagation();
    if (debugMode && traceMode) {
      onTraceClick?.(e.point);
      return;
    }
    const bid = (e.object.userData.buildingId as string | undefined) ?? null;
    if (debugMode) {
      const dbg = resolveDebugHit(
        e.object,
        e.point,
        inspectableByMesh,
        staticInspectables,
        origin,
        true,
      );
      onDebugSelect(dbg);
    }
    onSelect(bid);
  };

  const hoveredBuilding =
    !debugMode && hoveredId ? buildingById.get(hoveredId) ?? null : null;

  return (
    <group>
      <primitive
        object={scene}
        onPointerMove={handlePointerMove}
        onPointerOut={handlePointerOut}
        onClick={handleClick}
      />

      {debugMode &&
        debugHovered &&
        (debugHovered.meshName === "STATIC_Buildings" ||
          debugHovered.kind === "bridge") && (
          <DebugWireframeHighlight feature={debugHovered} color="#38bdf8" />
        )}

      {debugMode &&
        debugSelected &&
        (debugSelected.meshName === "STATIC_Buildings" ||
          debugSelected.kind === "bridge") && (
          <DebugWireframeHighlight feature={debugSelected} color="#f59e0b" />
        )}

      {debugMode && debugHovered && (
        <ScreenLabel
          position={[
            debugHovered.center[0],
            debugHovered.center[1] + Math.max(4, debugHovered.heightM * 0.5 + 5),
            debugHovered.center[2],
          ]}
          center
          zIndexRange={[10, 0]}
          style={{ pointerEvents: "none" }}
        >
          <div
            className={`pointer-events-none select-none whitespace-nowrap rounded-md border px-2 py-0.5 font-mono text-xs opacity-80 shadow-sm backdrop-blur-sm ${isNight
              ? "border-amber-400/25 bg-slate-950/82 text-amber-200"
              : "border-slate-900/15 bg-[#FAFBF9]/85 text-slate-800"
              }`}
          >
            <span>{debugHovered.id}</span>
            {debugHovered.isNamed && (
              <span className="ml-1.5 opacity-75">
                · {debugHovered.name} ({debugHovered.floors}F)
              </span>
            )}
          </div>
        </ScreenLabel>
      )}

      {hoveredBuilding && (
        <ScreenLabel
          position={[
            hoveredBuilding.center[0],
            hoveredBuilding.center[1] + hoveredBuilding.heightM * 0.5 + 8,
            hoveredBuilding.center[2],
          ]}
          center
          zIndexRange={[10, 0]}
          style={{ pointerEvents: "none" }}
        >
          <div
            className="pointer-events-none select-none whitespace-nowrap brand-glass rounded-full border border-white/30 px-3 py-1 text-xs font-semibold tracking-wide text-white shadow-[0_4px_12px_-2px_rgba(30,0,10,0.5)]"
          >
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-2 w-2 shrink-0 rounded-full"
                style={{
                  backgroundColor: CATEGORY_META[hoveredBuilding.category].dotColor,
                }}
              />
              <span>{hoveredBuilding.name}</span>
            </span>
          </div>
        </ScreenLabel>
      )}
    </group>
  );
}

export default memo(CampusModel);

useGLTF.preload(MODEL_PATH, DRACO_PATH);
