"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame, type RootState } from "@react-three/fiber";
import * as THREE from "three";
import ScreenLabel from "./ScreenLabel";
import type { MultiStopRouteResult, ResolvedTripStop, RouteLeg } from "@/types/aiTrip";

export interface MultiStopRouteRibbonProps {
  route: MultiStopRouteResult;
  animate: boolean;
  activeLegIndex?: number;
  onSelectStop?: (stop: ResolvedTripStop) => void;
}

const LEG_COLORS = ["#941342", "#0EA5E9", "#D97706", "#059669"];
const START_COLOUR = "#059669";
const FINAL_COLOUR = "#941342";
const OFFICIAL_CANTEEN_NAMES = ["Sopanam", "Samudra", "Prasada"];

const ROUTE_Y_OFFSET = 0.6;
const DRAW_IN_SECONDS = 1.2;
const SAMPLE_M = 2;

// sizes in screen pixels
const CORE_HALF_PX = 5;
const CASING_HALF_PX = 7.5;
const ACTIVE_CORE_HALF_PX = 6;
const ACTIVE_CASING_HALF_PX = 9;
const ARROW_PX = 7.5;
const ARROW_GAP_PX = 48;
const START_PX = 10;
const WAYPOINT_PX = 9;
const PIN_UNIT_PX = 11;
const MAX_ARROWS_PER_LEG = 250;
const AXIS_Z = new THREE.Vector3(0, 0, 1);

const PULL_FORWARD = /* glsl */ `
  #include <logdepthbuf_vertex>
  #ifdef USE_LOGARITHMIC_DEPTH_BUFFER
    vFragDepth = max(1.0, vFragDepth - (3.0 + 0.015 * gl_Position.w));
  #endif
`;

const LINE_VERTEX = /* glsl */ `
  #include <common>
  #include <logdepthbuf_pars_vertex>
  attribute vec3 aPrev;
  attribute vec3 aNext;
  attribute float aSide;
  uniform vec2 uResolution;
  uniform float uHalfWidth;
  varying float vBehind;

  vec4 inFront(vec3 p) {
    vec4 v = modelViewMatrix * vec4(p, 1.0);
    v.z = min(v.z, -2.0);
    return projectionMatrix * v;
  }

  void main() {
    vBehind = step(-2.0, (modelViewMatrix * vec4(position, 1.0)).z);
    vec4 clip = inFront(position);
    vec4 before = inFront(aPrev);
    vec4 after = inFront(aNext);
    vec2 here = clip.xy / clip.w * uResolution;
    vec2 inDir = here - before.xy / before.w * uResolution;
    vec2 outDir = after.xy / after.w * uResolution - here;
    if (length(inDir) < 1e-4) inDir = outDir;
    if (length(outDir) < 1e-4) outDir = inDir;
    inDir = length(inDir) < 1e-4 ? vec2(1.0, 0.0) : normalize(inDir);
    outDir = length(outDir) < 1e-4 ? inDir : normalize(outDir);
    vec2 tangent = inDir + outDir;
    tangent = length(tangent) < 1e-3 ? inDir : normalize(tangent);
    vec2 normal = vec2(-tangent.y, tangent.x);
    float miter = 1.0 / max(dot(normal, vec2(-inDir.y, inDir.x)), 0.5);
    clip.xy += normal * aSide * uHalfWidth * miter * 2.0 / uResolution * clip.w;
    gl_Position = clip;
    ${PULL_FORWARD}
  }
`;

const LINE_FRAGMENT = /* glsl */ `
  #include <logdepthbuf_pars_fragment>
  uniform vec3 uColor;
  uniform float uOpacity;
  varying float vBehind;
  void main() {
    if (vBehind > 0.001) discard;
    #include <logdepthbuf_fragment>
    gl_FragColor = vec4(uColor, uOpacity);
    #include <colorspace_fragment>
  }
`;

function lineMaterial(colour: string, halfWidth: number, opacity: number, depthTest: boolean) {
  return new THREE.ShaderMaterial({
    vertexShader: LINE_VERTEX,
    fragmentShader: LINE_FRAGMENT,
    uniforms: {
      uColor: { value: new THREE.Color(colour) },
      uOpacity: { value: opacity },
      uHalfWidth: { value: halfWidth },
      uResolution: { value: new THREE.Vector2(1, 1) },
    },
    side: THREE.DoubleSide,
    transparent: true,
    depthWrite: false,
    depthTest,
  });
}

function stripGeometry(samples: THREE.Vector3[]): THREE.BufferGeometry {
  const n = samples.length;
  const position = new Float32Array(n * 6);
  const prev = new Float32Array(n * 6);
  const next = new Float32Array(n * 6);
  const side = new Float32Array(n * 2);
  const index: number[] = [];
  for (let i = 0; i < n; i++) {
    for (let k = 0; k < 2; k++) {
      const at = i * 2 + k;
      samples[i].toArray(position, at * 3);
      samples[Math.max(0, i - 1)].toArray(prev, at * 3);
      samples[Math.min(n - 1, i + 1)].toArray(next, at * 3);
      side[at] = k === 0 ? 1 : -1;
    }
    if (i < n - 1) {
      const a = i * 2;
      index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(position, 3));
  geometry.setAttribute("aPrev", new THREE.BufferAttribute(prev, 3));
  geometry.setAttribute("aNext", new THREE.BufferAttribute(next, 3));
  geometry.setAttribute("aSide", new THREE.BufferAttribute(side, 1));
  geometry.setIndex(index);
  return geometry;
}

function arrowShape(): THREE.Shape {
  const shape = new THREE.Shape();
  shape.moveTo(-0.38, 0.5);
  shape.lineTo(0.02, 0.5);
  shape.lineTo(0.48, 0);
  shape.lineTo(0.02, -0.5);
  shape.lineTo(-0.38, -0.5);
  shape.lineTo(0.08, 0);
  shape.closePath();
  return shape;
}

function pinShape(): THREE.Shape {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  shape.bezierCurveTo(-0.15, 0.8, -1, 1.45, -1, 2.2);
  shape.absarc(0, 2.2, 1, Math.PI, 0, true);
  shape.bezierCurveTo(1, 1.45, 0.15, 0.8, 0, 0);
  return shape;
}

function liftArrows(shader: { vertexShader: string }) {
  shader.vertexShader = shader.vertexShader.replace("#include <logdepthbuf_vertex>", PULL_FORWARD);
}

function metresPerPixel(state: RootState, point: THREE.Vector3): number {
  const camera = state.camera as THREE.PerspectiveCamera;
  const half = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
  return (2 * half * camera.position.distanceTo(point)) / state.size.height;
}

function displayStopText(stop: ResolvedTripStop): string {
  const sub = stop.subtitle?.trim();
  if (!sub) {
    return stop.name;
  }
  const official = OFFICIAL_CANTEEN_NAMES.find(
    (name) =>
      sub.toLowerCase().includes(name.toLowerCase()) &&
      !stop.name.toLowerCase().includes(name.toLowerCase()),
  );
  return official ? `${stop.name} (${official})` : stop.name;
}

const FLAT = { transparent: true, depthTest: false, depthWrite: false, toneMapped: false } as const;

interface LegRibbonProps {
  animate: boolean;
  leg: RouteLeg;
  color: string;
  isEmphasized: boolean;
  isDimmed: boolean;
  arrowGeometry: THREE.ShapeGeometry;
  renderOrderBase: number;
}

function LegRibbon({
  animate,
  leg,
  color,
  isEmphasized,
  isDimmed,
  arrowGeometry,
  renderOrderBase,
}: LegRibbonProps) {
  const linesRef = useRef<THREE.Group>(null);
  const arrowsRef = useRef<THREE.InstancedMesh>(null);
  const drawStartRef = useRef<number | null>(null);
  const phaseRef = useRef(0);
  const scratch = useMemo(() => ({
    object: new THREE.Object3D(),
    turn: new THREE.Quaternion(),
    view: new THREE.Vector3(),
    at: new THREE.Vector3(),
    ahead: new THREE.Vector3(),
  }), []);

  const built = useMemo(() => {
    const points: THREE.Vector3[] = [];
    for (const [x, y, z] of leg.route.points) {
      const v = new THREE.Vector3(x, y + ROUTE_Y_OFFSET, z);
      if (points.length === 0 || points[points.length - 1].distanceTo(v) >= 0.05) {
        points.push(v);
      }
    }
    if (points.length < 2) {
      return null;
    }
    const curve = new THREE.CatmullRomCurve3(points, false, "centripetal", 0.45);
    curve.arcLengthDivisions = Math.max(300, points.length * 8);
    const length = curve.getLength();
    const count = THREE.MathUtils.clamp(Math.ceil(length / SAMPLE_M), 24, 1500);
    const samples = curve.getSpacedPoints(count);
    return { samples, length, middle: curve.getPointAt(0.5), geometry: stripGeometry(samples) };
  }, [leg]);

  const materials = useMemo(
    () => [
      lineMaterial(color, CORE_HALF_PX, 0.35, false),
      lineMaterial("#FFFFFF", CASING_HALF_PX, 1, true),
      lineMaterial(color, CORE_HALF_PX, 1, true),
    ],
    [color],
  );

  const style = {
    coreHalf: isEmphasized ? ACTIVE_CORE_HALF_PX : CORE_HALF_PX,
    casingHalf: isEmphasized ? ACTIVE_CASING_HALF_PX : CASING_HALF_PX,
    ghostOpacity: isDimmed ? 0.18 : 0.38,
    casingOpacity: isDimmed ? 0.55 : 1.0,
    coreOpacity: isDimmed ? 0.48 : 1.0,
  };

  useEffect(() => {
    drawStartRef.current = null;
    return () => {
      built?.geometry.dispose();
    };
  }, [built]);

  useEffect(() => {
    return () => {
      for (const mat of materials) {
        mat.dispose();
      }
    };
  }, [materials]);

  useFrame((state, delta) => {
    const lines = linesRef.current;
    const arrows = arrowsRef.current;
    if (!built || !lines || !arrows) {
      return;
    }
    const still = !animate;
    const elapsed = state.clock.elapsedTime;
    const camera = state.camera;

    drawStartRef.current ??= elapsed;
    const drawT = still ? 1 : Math.min(1, (elapsed - drawStartRef.current) / DRAW_IN_SECONDS);
    const drawn = 1 - Math.pow(1 - drawT, 3);
    for (let i = 0; i < lines.children.length; i++) {
      const mesh = lines.children[i] as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
      mesh.material.uniforms.uResolution.value.set(state.size.width, state.size.height);
      mesh.material.uniforms.uHalfWidth.value = i === 1 ? style.casingHalf : style.coreHalf;
      mesh.material.uniforms.uOpacity.value =
        i === 0 ? style.ghostOpacity : i === 1 ? style.casingOpacity : style.coreOpacity;
      mesh.geometry.setDrawRange(0, Math.floor((mesh.geometry.index!.count / 6) * drawn) * 6);
    }

    const { object, turn, view, at, ahead } = scratch;
    camera.getWorldDirection(view);
    const { middle, samples } = built;
    const reach = view.y < -0.05 ? (middle.y - camera.position.y) / view.y : camera.position.distanceTo(middle);
    const looking = view.multiplyScalar(reach).add(camera.position);
    const gap = 2 ** Math.round(Math.log2(Math.max(1, metresPerPixel(state, looking) * ARROW_GAP_PX)));
    phaseRef.current = still ? 0.5 : (phaseRef.current + Math.min(delta, 0.1) * (isEmphasized ? 0.85 : 0.45)) % 1;

    const total = Math.min(MAX_ARROWS_PER_LEG, Math.floor(built.length / gap));
    let shown = 0;
    for (let i = 0; i < total; i++) {
      const along = ((i + phaseRef.current) * gap) / built.length;
      if (along > drawn) {
        break;
      }
      const index = along * (samples.length - 1);
      const segment = Math.min(samples.length - 2, Math.floor(index));
      const a = samples[segment], b = samples[segment + 1];
      at.lerpVectors(a, b, index - segment);
      if (view.copy(at).applyMatrix4(camera.matrixWorldInverse).z > -3) {
        continue;
      }
      const scale = metresPerPixel(state, at) * ARROW_PX;
      ahead.subVectors(b, a).normalize().add(at).project(camera);
      view.copy(at).project(camera);
      const angle = Math.atan2((ahead.y - view.y) * state.size.height, (ahead.x - view.x) * state.size.width);
      object.position.copy(at);
      object.quaternion.copy(camera.quaternion).multiply(turn.setFromAxisAngle(AXIS_Z, angle));
      object.scale.setScalar(scale);
      object.updateMatrix();
      arrows.setMatrixAt(shown++, object.matrix);
    }
    arrows.count = shown;
    arrows.instanceMatrix.needsUpdate = true;
  });

  if (!built) {
    return null;
  }

  return (
    <group name={`MULTI_STOP_LEG_${leg.index}`}>
      <group ref={linesRef}>
        {materials.map((material, i) => (
          <mesh
            key={i}
            geometry={built.geometry}
            material={material}
            renderOrder={renderOrderBase + i}
            frustumCulled={false}
          />
        ))}
      </group>
      <instancedMesh
        ref={arrowsRef}
        args={[arrowGeometry, undefined, MAX_ARROWS_PER_LEG]}
        renderOrder={renderOrderBase + 3}
        frustumCulled={false}
      >
        <meshBasicMaterial
          color="#FFFFFF"
          transparent
          opacity={isDimmed ? 0.5 : 0.95}
          depthWrite={false}
          toneMapped={false}
          onBeforeCompile={liftArrows}
        />
      </instancedMesh>
    </group>
  );
}

interface StopMarkerProps {
  position: THREE.Vector3;
  color: string;
  pixelSize: number;
  discGeometry: THREE.CircleGeometry;
  renderOrderBase: number;
}

function StopDot({ position, color, pixelSize, discGeometry, renderOrderBase }: StopMarkerProps) {
  const ref = useRef<THREE.Group>(null);
  useFrame((state) => {
    if (!ref.current) return;
    ref.current.quaternion.copy(state.camera.quaternion);
    ref.current.scale.setScalar(metresPerPixel(state, position) * pixelSize);
  });
  return (
    <group ref={ref} position={position}>
      <mesh geometry={discGeometry} renderOrder={renderOrderBase} scale={1.08}>
        <meshBasicMaterial color="#FFFFFF" {...FLAT} />
      </mesh>
      <mesh geometry={discGeometry} renderOrder={renderOrderBase + 1} scale={0.68}>
        <meshBasicMaterial color={color} {...FLAT} />
      </mesh>
    </group>
  );
}

interface DestinationPinProps {
  animate: boolean;
  position: THREE.Vector3;
  color: string;
  pinGeometry: THREE.ShapeGeometry;
  discGeometry: THREE.CircleGeometry;
  ringGeometry: THREE.RingGeometry;
}

function DestinationPin({ animate, position, color, pinGeometry, discGeometry, ringGeometry }: DestinationPinProps) {
  const pinRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);

  useFrame((state) => {
    const still = !animate;
    const unit = metresPerPixel(state, position) * PIN_UNIT_PX;
    if (pinRef.current) {
      pinRef.current.quaternion.copy(state.camera.quaternion);
      pinRef.current.scale.setScalar(unit);
    }
    if (ringRef.current) {
      const pulse = still ? 0.4 : (state.clock.elapsedTime * 0.7) % 1;
      ringRef.current.scale.setScalar(unit * (1 + pulse * 2.1));
      (ringRef.current.material as THREE.MeshBasicMaterial).opacity = 0.85 * (1 - pulse);
    }
  });

  return (
    <>
      <mesh ref={ringRef} geometry={ringGeometry} position={position} rotation={[-Math.PI / 2, 0, 0]} renderOrder={32}>
        <meshBasicMaterial color={color} {...FLAT} />
      </mesh>
      <group ref={pinRef} position={position}>
        <mesh geometry={pinGeometry} renderOrder={33} scale={1.22} position={[0, -0.36, 0]}>
          <meshBasicMaterial color="#FFFFFF" {...FLAT} />
        </mesh>
        <mesh geometry={pinGeometry} renderOrder={34}>
          <meshBasicMaterial color={color} {...FLAT} />
        </mesh>
        <mesh geometry={discGeometry} renderOrder={35} scale={0.38} position={[0, 2.2, 0]}>
          <meshBasicMaterial color="#FFFFFF" {...FLAT} />
        </mesh>
      </group>
    </>
  );
}

/**
 * Renders a multi-leg walking route with distinct leg colors, active-leg emphasis,
 * animated directional arrows, numbered waypoint pills, and a pulsing final destination pin.
 */
export default function MultiStopRouteRibbon({
  animate,
  route,
  activeLegIndex,
  onSelectStop,
}: MultiStopRouteRibbonProps) {
  const shared = useMemo(
    () => ({
      arrow: new THREE.ShapeGeometry(arrowShape()),
      pin: new THREE.ShapeGeometry(pinShape(), 24),
      disc: new THREE.CircleGeometry(1, 32),
      ring: new THREE.RingGeometry(0.68, 1.0, 48),
    }),
    [],
  );

  useEffect(() => {
    return () => {
      shared.arrow.dispose();
      shared.pin.dispose();
      shared.disc.dispose();
      shared.ring.dispose();
    };
  }, [shared]);

  const markerPositions = useMemo(() => {
    if (route.legs.length === 0) {
      return null;
    }
    const firstPt = route.legs[0].route.points[0];
    const startPos = new THREE.Vector3(firstPt[0], firstPt[1] + ROUTE_Y_OFFSET, firstPt[2]);
    const stopPositions = route.legs.map((leg) => {
      const pts = leg.route.points;
      const lastPt = pts[pts.length - 1];
      return new THREE.Vector3(lastPt[0], lastPt[1] + ROUTE_Y_OFFSET, lastPt[2]);
    });
    return { startPos, stopPositions };
  }, [route]);

  if (!markerPositions || route.legs.length === 0) {
    return null;
  }

  const hasActiveFilter = activeLegIndex !== undefined;
  const finalStopPos = markerPositions.stopPositions[markerPositions.stopPositions.length - 1];
  const visitedStops = route.stops.slice(1);

  return (
    <group name="MULTI_STOP_ROUTE_RIBBON">
      {route.legs.map((leg) => {
        const color = LEG_COLORS[leg.index % LEG_COLORS.length];
        const isEmphasized = !hasActiveFilter || activeLegIndex === leg.index;
        const isDimmed = hasActiveFilter && activeLegIndex !== leg.index;
        return (
          <LegRibbon
            animate={animate}
            key={`${leg.from.id}-${leg.to.id}-${leg.index}`}
            leg={leg}
            color={color}
            isEmphasized={isEmphasized}
            isDimmed={isDimmed}
            arrowGeometry={shared.arrow}
            renderOrderBase={(isEmphasized ? 16 : 10) + leg.index * 4}
          />
        );
      })}

      {/* Start marker */}
      <StopDot
        position={markerPositions.startPos}
        color={START_COLOUR}
        pixelSize={START_PX}
        discGeometry={shared.disc}
        renderOrderBase={28}
      />

      {/* Intermediate stop junction dots */}
      {markerPositions.stopPositions.slice(0, -1).map((pos, idx) => (
        <StopDot
          key={`dot-${idx}`}
          position={pos}
          color={LEG_COLORS[idx % LEG_COLORS.length]}
          pixelSize={WAYPOINT_PX}
          discGeometry={shared.disc}
          renderOrderBase={30}
        />
      ))}

      {/* Final destination pulsing ring + pin */}
      <DestinationPin
        animate={animate}
        position={finalStopPos}
        color={FINAL_COLOUR}
        pinGeometry={shared.pin}
        discGeometry={shared.disc}
        ringGeometry={shared.ring}
      />

      {/* Clickable numbered waypoint pills */}
      {visitedStops.map((stop, idx) => {
        const isFinal = idx === visitedStops.length - 1;
        const badgeColor = isFinal ? FINAL_COLOUR : LEG_COLORS[idx % LEG_COLORS.length];
        const anchor = markerPositions.stopPositions[idx];
        if (!anchor) return null;

        return (
          <ScreenLabel
            key={`${stop.id}-${stop.order}`}
            position={[anchor.x, anchor.y + 12, anchor.z]}
            center
            zIndexRange={[10, 0]}
          >
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelectStop?.(stop);
              }}
              style={{ borderColor: badgeColor }}
              className="animate-pop-in hover-glow inline-flex cursor-pointer select-none items-center gap-1.5 whitespace-nowrap rounded-full border-2 bg-slate-950/90 py-0.5 pl-1 pr-2.5 text-xs font-semibold text-white shadow-[0_6px_18px_-2px_rgba(0,0,0,0.55)] backdrop-blur-md transition-transform hover:scale-105"
            >
              <span
                className="grid h-4 w-4 shrink-0 place-items-center rounded-full text-[10px] font-bold text-white"
                style={{ backgroundColor: badgeColor }}
                aria-hidden="true"
              >
                {idx + 1}
              </span>
              <span>{displayStopText(stop)}</span>
            </button>
          </ScreenLabel>
        );
      })}
    </group>
  );
}
