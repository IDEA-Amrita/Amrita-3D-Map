"use client";

import { memo, Suspense, useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useProgress } from "@react-three/drei";
import * as THREE from "three";
import AmbientLife from "./AmbientLife";
import FrameScheduler from "./FrameScheduler";
import CampusModel from "./CampusModel";
import CategoryHighlights from "./CategoryHighlights";
import "../lib/depthTieBreak";
import CameraRig, { DEFAULT_CAMERA_POSITION } from "./CameraRig";
import { DevPerfProbe } from "./DevPerfMonitor";
import InstancedStreetlamps from "./InstancedStreetlamps";
import InstancedTrees from "./InstancedTrees";
import LandmarkLabels from "./LandmarkLabels";
import type { CameraNavInput } from "./MapNavigationControls";
import NightLights from "./NightLights";
import PostEffects from "./PostEffects";
import TennisFloodlights from "./TennisFloodlights";
import PolygonTracerLayer from "./PolygonTracerLayer";
import RouteRibbon from "./RouteRibbon";
import MultiStopRouteRibbon from "./MultiStopRouteRibbon";
import SatelliteOverlay from "./SatelliteOverlay";
import SkyDome from "./SkyDome";
import UserLocationMarker, { type UserLocation3D } from "./UserLocationMarker";
import type { TourStop } from "@/data/tourStops";
import { useCameraProfile, reportWebGlRenderer, type QualityPreference } from "@/lib/deviceProfile";
import { paintContactShadows, setGroundDetailEnabled } from "@/lib/ground";
import { setSurfaceDetailEnabled } from "@/lib/surfaces";
import type { SolarLightingState } from "@/lib/solar";
import type { MultiStopRouteResult, ResolvedTripStop } from "@/types/aiTrip";
import type {
  BuildingMeta,
  FilterCategory,
  InspectableFeature,
  OverturePoi,
  RouteResult,
  StreetlampsData,
  TerrainBounds,
  TreesData,
} from "@/types/campus";

const DEFAULT_ORIGIN: [number, number] = [10.9027, 76.9006];
const DEFAULT_BBOX: [number, number, number, number] = [
  10.8965, 76.8935, 10.9095, 76.9075,
];

interface CustomFocusTarget {
  center: [number, number, number];
  offset?: [number, number, number];
  nonce: number;
}

interface CampusCanvasProps {
  buildings: BuildingMeta[];
  inspectables: InspectableFeature[];
  overturePois?: OverturePoi[];
  origin?: [number, number];
  bbox?: [number, number, number, number];
  treesData: TreesData | null;
  lampsData: StreetlampsData | null;
  terrainBounds?: TerrainBounds;
  navInputRef?: RefObject<CameraNavInput>;
  compassNeedleRef?: RefObject<HTMLDivElement | null>;
  lighting: SolarLightingState;
  fogEnabled: boolean;
  shadowsEnabled?: boolean;
  qualityPreference?: QualityPreference;
  performanceMode: boolean;
  selectedId: string | null;
  hoveredId: string | null;
  debugMode: boolean;
  debugSatelliteEnabled: boolean;
  debugSatelliteOpacity: number;
  debugGhostBuildings: boolean;
  debugShowPois: boolean;
  debugTraceMode: boolean;
  tracedPoints: Array<[number, number, number]>;
  tracedHoverPoint: [number, number, number] | null;
  topDownNonce: number;
  isTourActive: boolean;
  debugSelected: InspectableFeature | null;
  debugHovered: InspectableFeature | null;
  activeCategory: FilterCategory;
  activeRoute: RouteResult | null;
  activeMultiStopRoute?: MultiStopRouteResult | null;
  activeLegIndex?: number;
  onSelectMultiStopStop?: (stop: ResolvedTripStop) => void;
  activeTourStop: TourStop | null;
  customFocusTarget: CustomFocusTarget | null;
  focusNonce: number;
  routeFocusNonce: number;
  tourFocusNonce: number;
  resetToken: number;
  onHover: (id: string | null) => void;
  onSelect: (id: string | null) => void;
  onSelectLandmark: (building: BuildingMeta) => void;
  onDebugHover: (feature: InspectableFeature | null) => void;
  onDebugSelect: (feature: InspectableFeature | null) => void;
  onTraceClick: (point: { x: number; y: number; z: number }) => void;
  onTraceHover: (point: { x: number; y: number; z: number } | null) => void;
  onSatelliteStatusChange: (status: "idle" | "loading" | "ready" | "error") => void;
  onProgress: (pct: number) => void;
  onReady: () => void;
  userLocation?: UserLocation3D | null;
}

function ProgressTracker({ onProgress }: { onProgress: (pct: number) => void }) {
  const { progress, active, loaded } = useProgress();

  useEffect(() => {
    if (active || loaded > 0) {
      onProgress(active ? progress : 100);
    }
  }, [progress, active, loaded, onProgress]);

  return null;
}

function ShadowTypeSync({
  basic,
  modelReady,
}: {
  basic: boolean;
  modelReady: boolean;
}) {
  const get = useThree((s) => s.get);

  useEffect(() => {
    const { gl, scene } = get();
    const targetType = basic ? THREE.BasicShadowMap : THREE.PCFShadowMap;
    if (gl.shadowMap.type !== targetType) {
      gl.shadowMap.type = targetType;
      scene.traverse((obj) => {
        if (!(obj instanceof THREE.Mesh)) return;
        for (const mat of [obj.material].flat()) {
          if (mat) mat.needsUpdate = true;
        }
      });
      gl.shadowMap.needsUpdate = true;
      get().invalidate();
    }
  }, [get, basic, modelReady]);

  return null;
}
function ExposureSync({ exposure }: { exposure: number }) {
  useFrame((state) => {
    if (Math.abs(state.gl.toneMappingExposure - exposure) > 0.002) {
      state.gl.toneMappingExposure = exposure;
    }
  });
  return null;
}

/**
 * Ensures any DPR, tier, lighting, fog, shadow, or viewport resize redraws immediately
 * under frameloop="demand" so a cleared WebGL buffer can never stay frozen on screen.
 */
function RenderSync({
  dpr,
  tier,
  shadowsEnabled,
  fogEnabled,
  minutesIst,
}: {
  dpr: number | [number, number];
  tier: string;
  shadowsEnabled: boolean;
  fogEnabled: boolean;
  minutesIst: number;
}) {
  const invalidate = useThree((state) => state.invalidate);
  useLayoutEffect(() => {
    invalidate();
  }, [invalidate, dpr, tier, shadowsEnabled, fogEnabled, minutesIst]);
  useEffect(() => {
    const onResize = () => invalidate();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [invalidate]);
  return null;
}

const _sunDir = new THREE.Vector3();
const _camDir = new THREE.Vector3();
const _focus = new THREE.Vector3();
const _lightRight = new THREE.Vector3();
const _lightUp = new THREE.Vector3();
const _worldUp = new THREE.Vector3(0, 1, 0);
const _altUp = new THREE.Vector3(0, 0, 1);
const _snappedFocus = new THREE.Vector3();

const CAMPUS_OVERVIEW_CENTER_X = 28;
const CAMPUS_OVERVIEW_CENTER_Z = -170;
const SHADOW_STEP_SIZE = 60;
const SHADOW_MIN_HALF = 140;
const SHADOW_MAX_HALF = 760;
const SHADOW_HYSTERESIS = 20;
const SUN_LIGHT_DISTANCE = 1100;

function SunShadowLight({
  lighting,
  shadowsEnabled,
  shadowMapSize,
  staticShadows,
  moving,
  modelReady,
  treesData,
}: {
  lighting: SolarLightingState;
  shadowsEnabled: boolean;
  shadowMapSize: number;
  staticShadows: boolean;
  moving: boolean;
  modelReady: boolean;
  treesData: TreesData | null;
}) {
  const invalidate = useThree((state) => state.invalidate);
  const shadowKeyRef = useRef("");
  const lightRef = useRef<THREE.DirectionalLight | null>(null);
  const targetRef = useRef<THREE.Object3D | null>(null);
  const halfExtentRef = useRef<number>(440);
  const lastProjHalfRef = useRef<number>(-1);

  // Invalidate when a new caster arrives or the sunlight changes, even at rest.
  useLayoutEffect(() => {
    const light = lightRef.current;
    const target = targetRef.current;
    if (light && target) {
      light.target = target;
      lastProjHalfRef.current = -1;
    }
    shadowKeyRef.current = "";
    invalidate();
  }, [shadowsEnabled, shadowMapSize, staticShadows, modelReady, treesData, lighting.sunPosition, invalidate]);

  useFrame((state) => {
    const light = lightRef.current;
    const target = targetRef.current;
    if (!light || !target) {
      return;
    }

    if (light.target !== target) {
      light.target = target;
    }

    if (!shadowsEnabled) {
      target.position.set(0, 0, 0);
      light.position.set(...lighting.sunPosition);
      target.updateMatrixWorld();
      light.updateMatrixWorld();
      return;
    }

    // Freeze both light and shadow projection during motion. Refocus once settled.
    if (shadowKeyRef.current && (staticShadows || moving)) return;

    _sunDir.set(...lighting.sunPosition);
    if (_sunDir.lengthSq() < 1e-6) {
      _sunDir.set(0.4, 0.85, 0.35);
    }
    _sunDir.normalize();

    const cam = state.camera;
    cam.getWorldDirection(_camDir);
    if (_camDir.y < -0.05) {
      const t = THREE.MathUtils.clamp(-cam.position.y / _camDir.y, 20, 1200);
      _focus.copy(cam.position).addScaledVector(_camDir, t);
      _focus.y = 0;
    } else {
      _focus.set(cam.position.x, 0, cam.position.z);
    }
    _focus.x = THREE.MathUtils.clamp(_focus.x, -680, 720);
    _focus.z = THREE.MathUtils.clamp(_focus.z, -740, 420);

    const camDist = cam.position.distanceTo(_focus);
    const rawHalf = THREE.MathUtils.clamp(
      camDist * 0.58,
      SHADOW_MIN_HALF,
      SHADOW_MAX_HALF,
    );

    const prevHalf = halfExtentRef.current;
    if (
      Math.abs(rawHalf - prevHalf) > SHADOW_STEP_SIZE * 0.5 + SHADOW_HYSTERESIS ||
      (rawHalf >= SHADOW_MAX_HALF - 5 && prevHalf < SHADOW_MAX_HALF) ||
      (rawHalf <= SHADOW_MIN_HALF + 5 && prevHalf > SHADOW_MIN_HALF)
    ) {
      const stepped =
        SHADOW_MIN_HALF +
        Math.round((rawHalf - SHADOW_MIN_HALF) / SHADOW_STEP_SIZE) *
          SHADOW_STEP_SIZE;
      halfExtentRef.current =
        rawHalf >= 730 || stepped >= 740
          ? SHADOW_MAX_HALF
          : THREE.MathUtils.clamp(stepped, SHADOW_MIN_HALF, SHADOW_MAX_HALF);
    }
    // weaker devices keep one whole-campus map, so it never has to follow the camera
    const halfExtent = staticShadows ? SHADOW_MAX_HALF : halfExtentRef.current;
    if (staticShadows) {
      _focus.set(CAMPUS_OVERVIEW_CENTER_X, 0, CAMPUS_OVERVIEW_CENTER_Z);
    }

    if (halfExtent >= 680) {
      const overviewBlend = THREE.MathUtils.smoothstep(
        halfExtent,
        620,
        SHADOW_MAX_HALF,
      );
      _focus.x = THREE.MathUtils.lerp(
        _focus.x,
        CAMPUS_OVERVIEW_CENTER_X,
        overviewBlend,
      );
      _focus.z = THREE.MathUtils.lerp(
        _focus.z,
        CAMPUS_OVERVIEW_CENTER_Z,
        overviewBlend,
      );
    }

    const texelSize = (2 * halfExtent) / shadowMapSize;
    const upRef = Math.abs(_sunDir.y) > 0.98 ? _altUp : _worldUp;
    _lightRight.crossVectors(upRef, _sunDir).normalize();
    _lightUp.crossVectors(_sunDir, _lightRight).normalize();

    const rx = Math.round(_focus.dot(_lightRight) / texelSize) * texelSize;
    const ry = Math.round(_focus.dot(_lightUp) / texelSize) * texelSize;
    const rz = _focus.dot(_sunDir);
    _snappedFocus
      .set(0, 0, 0)
      .addScaledVector(_lightRight, rx)
      .addScaledVector(_lightUp, ry)
      .addScaledVector(_sunDir, rz);

    target.position.copy(_snappedFocus);
    light.position
      .copy(_snappedFocus)
      .addScaledVector(_sunDir, SUN_LIGHT_DISTANCE);
    target.updateMatrixWorld();
    light.updateMatrixWorld();

    const shadowCam = light.shadow.camera;
    if (lastProjHalfRef.current !== halfExtent) {
      shadowCam.left = -halfExtent;
      shadowCam.right = halfExtent;
      shadowCam.top = halfExtent;
      shadowCam.bottom = -halfExtent;
      shadowCam.near = 150;
      shadowCam.far = 2300;
      shadowCam.updateProjectionMatrix();
      lastProjHalfRef.current = halfExtent;
    }

    light.shadow.normalBias = Math.max(0.12, texelSize * 0.95);
    light.shadow.bias = -0.00025;
    light.shadow.radius = 2.0;

    state.gl.shadowMap.autoUpdate = false;
    const key = `${rx}|${ry}|${halfExtent}`;
    if (key !== shadowKeyRef.current) {
      shadowKeyRef.current = key;
      state.gl.shadowMap.needsUpdate = true;
    }
  });

  return (
    <>
      <object3D ref={targetRef} />
      <directionalLight
        ref={lightRef}
        position={lighting.sunPosition}
        intensity={lighting.sunIntensity}
        color={lighting.sunColor}
        castShadow={shadowsEnabled}
        key={`${shadowMapSize}-${shadowsEnabled}`}
        shadow-mapSize={[shadowMapSize, shadowMapSize]}
        shadow-bias={-0.00025}
        shadow-normalBias={0.35}
        shadow-radius={2.0}
        shadow-camera-left={-760}
        shadow-camera-right={760}
        shadow-camera-top={760}
        shadow-camera-bottom={-760}
        shadow-camera-near={150}
        shadow-camera-far={2300}
      />
    </>
  );
}

function CampusCanvas({
  buildings,
  inspectables,
  overturePois,
  origin,
  bbox,
  treesData,
  lampsData,
  terrainBounds,
  navInputRef,
  compassNeedleRef,
  lighting,
  fogEnabled,
  shadowsEnabled = false,
  qualityPreference = "auto",
  performanceMode,
  selectedId,
  hoveredId,
  debugMode,
  debugSatelliteEnabled,
  debugSatelliteOpacity,
  debugGhostBuildings,
  debugShowPois,
  debugTraceMode,
  tracedPoints,
  tracedHoverPoint,
  topDownNonce,
  isTourActive,
  debugSelected,
  debugHovered,
  activeCategory,
  activeRoute,
  activeMultiStopRoute = null,
  activeLegIndex = 0,
  onSelectMultiStopStop,
  activeTourStop,
  customFocusTarget,
  focusNonce,
  routeFocusNonce,
  tourFocusNonce,
  resetToken,
  onHover,
  onSelect,
  onSelectLandmark,
  onDebugHover,
  onDebugSelect,
  onTraceClick,
  onTraceHover,
  onSatelliteStatusChange,
  onProgress,
  onReady,
  userLocation = null,
}: CampusCanvasProps) {
  const { profile, dpr, moving, onMotionChange, adjust, reducedMotion, highEnd, adaptive } = useCameraProfile(qualityPreference);
  const [modelReady, setModelReady] = useState(false);
  const animateMarkers = !reducedMotion && !performanceMode;
  const lowPower = profile.tier === "low";

  useLayoutEffect(() => {
    setGroundDetailEnabled(!lowPower);
    setSurfaceDetailEnabled(!lowPower);
  }, [lowPower]);
  const handleReady = useCallback(() => {
    setModelReady(true);
    onReady();
  }, [onReady]);

  // A static texture only needs to be painted once per campus data set.
  const [contactSize] = useState(() => profile.tier === "low" ? 1024 : 2048);
  useEffect(() => {
    const texture = paintContactShadows(inspectables, treesData, contactSize);
    return () => texture?.dispose();
  }, [inspectables, treesData, contactSize]);

  const selectedBuilding =
    selectedId ? buildings.find((b) => b.id === selectedId) ?? null : null;

  const tourBuilding = activeTourStop
    ? buildings.find((b) => b.id === activeTourStop.buildingId) ?? null
    : null;

  return (
    <div className="relative h-full w-full touch-none select-none">
      <Canvas
        shadows={shadowsEnabled ? (lowPower ? "basic" : "percentage") : false}
        frameloop="demand"
        dpr={dpr}
        camera={{
          position: DEFAULT_CAMERA_POSITION,
          fov: 42,
          near: 2,
          far: 4500,
        }}
        gl={{
          // Context MSAA is fixed at creation. Avoid it on Low and on the offscreen High path.
          antialias: profile.tier === "medium",
          logarithmicDepthBuffer: true,
          powerPreference: "high-performance",
          toneMapping: THREE.NeutralToneMapping,
          toneMappingExposure: lighting.toneMappingExposure,
        }}
        onCreated={({ gl }) => {
          reportWebGlRenderer(gl.getContext());
        }}
      >
        <color attach="background" args={[lighting.skyHorizonColor]} />
        <SkyDome
          horizonColor={lighting.skyHorizonColor}
          topColor={lighting.skyTopColor}
          groundColor={lighting.hemiGround}
          sunPosition={lighting.sunPosition}
          nightFactor={lighting.nightFactor}
          goldenFactor={lighting.goldenFactor}
          exposure={lighting.toneMappingExposure}
          environmentIntensity={lighting.environmentIntensity}
          simple={lowPower}
        />
        {fogEnabled && (
          <fog
            attach="fog"
            args={[lighting.fogColor, lighting.fogNear, lighting.fogFar]}
          />
        )}

        <hemisphereLight
          args={[
            lighting.hemiSky,
            lighting.hemiGround,
            lighting.hemiIntensity * (lowPower ? 1.18 : 1.0),
          ]}
        />
        <SunShadowLight
          lighting={lighting}
          shadowsEnabled={shadowsEnabled}
          shadowMapSize={profile.shadowMapSize}
          staticShadows={profile.staticShadows}
          moving={moving}
          modelReady={modelReady}
          treesData={profile.treeShadows ? treesData : null}
        />
        <ShadowTypeSync basic={lowPower} modelReady={modelReady} />
        <directionalLight
          position={[-340, 220, -280]}
          intensity={lighting.fillIntensity}
          color={lighting.fillColor}
        />

        <FrameScheduler
          ready={modelReady}
          moving={moving}
          animateMarkers={animateMarkers && Boolean(activeRoute || activeMultiStopRoute || userLocation)}
          adaptive={adaptive}
          onMotionChange={onMotionChange}
          onAdjust={adjust}
        />
        <AmbientLife enabled={profile.ambientMotion} nightFactor={lighting.nightFactor} />

        <ExposureSync exposure={lighting.toneMappingExposure} />
        <RenderSync
          dpr={dpr}
          tier={profile.tier}
          shadowsEnabled={shadowsEnabled}
          fogEnabled={fogEnabled}
          minutesIst={lighting.minutesIst}
        />
        <ProgressTracker onProgress={onProgress} />

        {process.env.NODE_ENV === "development" && <DevPerfProbe />}

        <Suspense fallback={null}>
          <CampusModel
            buildings={buildings}
            inspectables={inspectables}
            origin={origin}
            selectedId={selectedId}
            hoveredId={hoveredId}
            debugMode={debugMode}
            ghostBuildings={debugGhostBuildings}
            traceMode={debugTraceMode}
            debugSelected={debugSelected}
            debugHovered={debugHovered}
            activeCategory={activeCategory}
            nightFactor={lighting.nightFactor}
            isNight={lighting.isNight}
            onHover={onHover}
            onSelect={onSelect}
            onDebugHover={onDebugHover}
            onDebugSelect={onDebugSelect}
            onTraceClick={onTraceClick}
            onTraceHover={onTraceHover}
            onReady={handleReady}
          />
          {debugMode && (
            <SatelliteOverlay
              enabled={debugSatelliteEnabled}
              opacity={debugSatelliteOpacity}
              bbox={bbox ?? DEFAULT_BBOX}
              origin={origin ?? DEFAULT_ORIGIN}
              traceActive={debugTraceMode}
              onTraceClick={onTraceClick}
              onTraceHover={onTraceHover}
              onStatusChange={onSatelliteStatusChange}
            />
          )}
        </Suspense>

        {debugMode && (
          <PolygonTracerLayer
            points={tracedPoints}
            hoverPoint={tracedHoverPoint}
            overturePois={overturePois}
            showPois={debugShowPois}
            isNight={lighting.isNight}
          />
        )}

        <InstancedTrees
          treesData={treesData}
          simple={profile.simpleTrees}
          lush={profile.lushTrees}
          castShadows={profile.treeShadows}
          sway={profile.ambientMotion}
          moving={moving}
          lowPower={lowPower}
        />
        <InstancedStreetlamps
          lampsData={lampsData}
          nightFactor={lighting.nightFactor}
        />
        <NightLights nightFactor={lighting.nightFactor} />
        {/* Keep the same scene output across automatic tier changes. Switching
            between a render target and the canvas recompiles every material. */}
        {highEnd && (
          <PostEffects nightFactor={lighting.nightFactor} lightweight={!profile.postEffects} />
        )}
        <TennisFloodlights nightFactor={lighting.nightFactor} />
        <CategoryHighlights
          buildings={buildings}
          activeCategory={activeCategory}
          selectedId={selectedId}
          debugMode={debugMode}
          isNight={lighting.isNight}
          onSelect={onSelectLandmark}
        />
        <LandmarkLabels
          buildings={buildings}
          activeCategory={activeCategory}
          selectedId={selectedId}
          hoveredId={hoveredId}
          debugMode={debugMode}
          isTourActive={isTourActive}
          onSelect={onSelectLandmark}
        />
        {activeMultiStopRoute ? (
          <MultiStopRouteRibbon
            route={activeMultiStopRoute}
            animate={animateMarkers}
            activeLegIndex={activeLegIndex}
            onSelectStop={onSelectMultiStopStop}
          />
        ) : (
          activeRoute && <RouteRibbon route={activeRoute} animate={animateMarkers} />
        )}
        {userLocation && <UserLocationMarker location={userLocation} animate={animateMarkers} />}

        <CameraRig
          selectedBuilding={selectedBuilding}
          activeRoute={activeMultiStopRoute ?? activeRoute}
          activeTourStop={activeTourStop}
          tourBuilding={tourBuilding}
          customFocusTarget={customFocusTarget}
          terrainBounds={terrainBounds}
          navInputRef={navInputRef}
          compassNeedleRef={compassNeedleRef}
          debugMode={debugMode}
          topDownNonce={topDownNonce}
          focusNonce={focusNonce}
          routeFocusNonce={routeFocusNonce}
          tourFocusNonce={tourFocusNonce}
          resetToken={resetToken}
        />
      </Canvas>
    </div>
  );
}

export default memo(CampusCanvas);
