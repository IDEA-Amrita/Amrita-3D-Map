"use client";

import { useEffect, useRef, type ComponentRef, type RefObject } from "react";
import { useFrame } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { CameraNavInput } from "./MapNavigationControls";
import type { TourStop } from "@/data/tourStops";
import type { BuildingMeta, RouteResult, SlabBoundsXZ, TerrainBounds } from "@/types/campus";

type OrbitControlsHandle = ComponentRef<typeof OrbitControls>;

export const DEFAULT_CAMERA_POSITION: [number, number, number] = [1080, 760, 1140];
const DEFAULT_CAMERA_TARGET: [number, number, number] = [-90, 18, -110];

interface CustomFocusTarget {
  center: [number, number, number];
  offset?: [number, number, number];
  nonce: number;
}

interface CameraRigProps {
  selectedBuilding: BuildingMeta | null;
  activeRoute: RouteResult | null;
  activeTourStop: TourStop | null;
  tourBuilding: BuildingMeta | null;
  customFocusTarget?: CustomFocusTarget | null;
  terrainBounds?: TerrainBounds;
  extendedBounds?: SlabBoundsXZ;
  navInputRef?: RefObject<CameraNavInput>;
  compassNeedleRef?: RefObject<HTMLDivElement | null>;
  debugMode?: boolean;
  topDownNonce?: number;
  focusNonce: number;
  routeFocusNonce: number;
  tourFocusNonce: number;
  resetToken: number;
}

export default function CameraRig({
  selectedBuilding,
  activeRoute,
  activeTourStop,
  tourBuilding,
  customFocusTarget,
  terrainBounds,
  extendedBounds,
  navInputRef,
  compassNeedleRef,
  debugMode = false,
  topDownNonce = 0,
  focusNonce,
  routeFocusNonce,
  tourFocusNonce,
  resetToken,
}: CameraRigProps) {
  const controlsRef = useRef<OrbitControlsHandle | null>(null);

  const goalPosRef = useRef<THREE.Vector3 | null>(null);
  const goalTargetRef = useRef<THREE.Vector3 | null>(null);
  const isFlyingRef = useRef(false);
  const initializedRef = useRef(false);
  const keysRef = useRef<Set<string>>(new Set());
  const shiftHeldRef = useRef(false);
  const lastAlignNonceRef = useRef(0);
  const lastStepZoomTotalRef = useRef(0);
  const lastCompassDegRef = useRef<number | null>(null);

  const bounds = terrainBounds ?? {
    minX: -776,
    maxX: 754,
    minZ: -757,
    maxZ: 690,
    minY: -22,
    maxY: 132,
  };
  const panBounds = extendedBounds ?? bounds;

  // Set initial camera overview target once controls mount
  useEffect(() => {
    const controls = controlsRef.current;
    if (!controls || initializedRef.current) {
      return;
    }
    initializedRef.current = true;
    controls.object.position.set(...DEFAULT_CAMERA_POSITION);
    controls.target.set(...DEFAULT_CAMERA_TARGET);
    controls.update();
  }, []);

  // Trigger smooth fly-to when a building is selected or refocused (unless framing route/tour)
  useEffect(() => {
    if (!selectedBuilding || activeRoute || activeTourStop) {
      return;
    }
    const controls = controlsRef.current;
    const [cx, cy, cz] = selectedBuilding.center;
    const target = new THREE.Vector3(cx, cy, cz);

    const dist = Math.max(
      85,
      Math.min(230, selectedBuilding.boundingRadius * 2.55),
    );
    const pos = new THREE.Vector3(
      THREE.MathUtils.clamp(cx + dist * 0.56, bounds.minX + 40, bounds.maxX - 40),
      Math.max(cy + 24, cy + dist * 0.62),
      THREE.MathUtils.clamp(cz + dist * 0.58, bounds.minZ + 40, bounds.maxZ - 40),
    );

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion && controls) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }

    goalTargetRef.current = target;
    goalPosRef.current = pos;
    isFlyingRef.current = true;
  }, [
    selectedBuilding,
    activeRoute,
    activeTourStop,
    focusNonce,
    bounds.minX,
    bounds.maxX,
    bounds.minZ,
    bounds.maxZ,
  ]);

  // Smoothly frame each Fresher Orientation Tour stop
  useEffect(() => {
    if (!activeTourStop) {
      return;
    }
    const baseCenter =
      activeTourStop.targetOverride ?? tourBuilding?.center ?? [0, 5, 0];
    const [cx, cy, cz] = baseCenter;
    const target = new THREE.Vector3(cx, cy, cz);

    const offset = activeTourStop.cameraOffset ?? [120, 108, 128];
    const pos = new THREE.Vector3(
      THREE.MathUtils.clamp(cx + offset[0], bounds.minX + 40, bounds.maxX - 40),
      Math.max(cy + 24, cy + offset[1]),
      THREE.MathUtils.clamp(cz + offset[2], bounds.minZ + 40, bounds.maxZ - 40),
    );

    const controls = controlsRef.current;
    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion && controls) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }

    goalTargetRef.current = target;
    goalPosRef.current = pos;
    isFlyingRef.current = true;
  }, [
    activeTourStop,
    tourBuilding,
    tourFocusNonce,
    bounds.minX,
    bounds.maxX,
    bounds.minZ,
    bounds.maxZ,
  ]);

  // Auto-frame the full walking route when computed or refocused
  useEffect(() => {
    if (!activeRoute) {
      return;
    }
    const controls = controlsRef.current;
    const [cx, cy, cz] = activeRoute.bounds.center;
    const target = new THREE.Vector3(cx, cy, cz);

    const dist = Math.max(
      125,
      Math.min(680, activeRoute.bounds.radius * 2.35),
    );
    const pos = new THREE.Vector3(
      THREE.MathUtils.clamp(cx + dist * 0.45, bounds.minX + 40, bounds.maxX - 40),
      Math.max(cy + 48, cy + dist * 0.74),
      THREE.MathUtils.clamp(cz + dist * 0.55, bounds.minZ + 40, bounds.maxZ - 40),
    );

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion && controls) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }

    goalTargetRef.current = target;
    goalPosRef.current = pos;
    isFlyingRef.current = true;
  }, [
    activeRoute,
    routeFocusNonce,
    bounds.minX,
    bounds.maxX,
    bounds.minZ,
    bounds.maxZ,
  ]);

  // Smoothly fly to a custom campus coordinate (e.g. Sports Ground quick jump)
  useEffect(() => {
    if (!customFocusTarget || customFocusTarget.nonce === 0) {
      return;
    }
    const [cx, cy, cz] = customFocusTarget.center;
    const offset = customFocusTarget.offset ?? [135, 118, 155];
    const target = new THREE.Vector3(cx, cy, cz);
    const pos = new THREE.Vector3(
      THREE.MathUtils.clamp(cx + offset[0], bounds.minX + 40, bounds.maxX - 40),
      Math.max(cy + 24, cy + offset[1]),
      THREE.MathUtils.clamp(cz + offset[2], bounds.minZ + 40, bounds.maxZ - 40),
    );
    const controls = controlsRef.current;
    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion && controls) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }
    goalTargetRef.current = target;
    goalPosRef.current = pos;
    isFlyingRef.current = true;
  }, [customFocusTarget, bounds.minX, bounds.maxX, bounds.minZ, bounds.maxZ]);

  // Reset camera overview when requested
  useEffect(() => {
    if (resetToken === 0) {
      return;
    }
    const controls = controlsRef.current;
    const pos = new THREE.Vector3(...DEFAULT_CAMERA_POSITION);
    const target = new THREE.Vector3(...DEFAULT_CAMERA_TARGET);

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reducedMotion && controls) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }

    goalPosRef.current = pos;
    goalTargetRef.current = target;
    isFlyingRef.current = true;
  }, [resetToken]);

  // Move overhead directly above current OrbitControls target for top-down satellite tracing
  useEffect(() => {
    if (!topDownNonce) {
      return;
    }
    const controls = controlsRef.current;
    if (!controls) {
      return;
    }
    const tx = THREE.MathUtils.clamp(
      controls.target.x,
      panBounds.minX + 180,
      panBounds.maxX - 180,
    );
    const tz = THREE.MathUtils.clamp(
      controls.target.z,
      panBounds.minZ + 180,
      panBounds.maxZ - 180,
    );
    const ty = THREE.MathUtils.clamp(controls.target.y, -5, 85);
    const target = new THREE.Vector3(tx, ty, tz);
    const pos = new THREE.Vector3(tx, Math.max(ty + 420, 420), tz + 8);

    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducedMotion) {
      isFlyingRef.current = false;
      controls.object.position.copy(pos);
      controls.target.copy(target);
      controls.update();
      return;
    }
    goalTargetRef.current = target;
    goalPosRef.current = pos;
    isFlyingRef.current = true;
  }, [topDownNonce, panBounds.minX, panBounds.maxX, panBounds.minZ, panBounds.maxZ]);

  // Keyboard navigation (Arrows / WASD pan, Q / E rotate, +/- zoom, Shift+Drag trackpad rotate)
  useEffect(() => {
    const NAV_CODES = new Set([
      "ArrowUp",
      "ArrowDown",
      "ArrowLeft",
      "ArrowRight",
      "KeyW",
      "KeyA",
      "KeyS",
      "KeyD",
      "KeyQ",
      "KeyE",
      "Equal",
      "Minus",
      "NumpadAdd",
      "NumpadSubtract",
    ]);

    const isEditable = (target: EventTarget | null) => {
      if (!(target instanceof HTMLElement)) {
        return false;
      }
      const tag = target.tagName;
      return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
    };

    const syncShiftDragMode = (shift: boolean) => {
      shiftHeldRef.current = shift;
      const controls = controlsRef.current;
      if (controls) {
        controls.mouseButtons.LEFT = shift ? THREE.MOUSE.ROTATE : THREE.MOUSE.PAN;
      }
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Shift") {
        syncShiftDragMode(true);
      }
      if (e.ctrlKey || e.metaKey || e.altKey || isEditable(e.target)) {
        return;
      }
      if (NAV_CODES.has(e.code)) {
        if (e.code.startsWith("Arrow")) {
          e.preventDefault();
        }
        keysRef.current.add(e.code);
        syncShiftDragMode(e.shiftKey);
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      keysRef.current.delete(e.code);
      if (e.key === "Shift" || !e.shiftKey) {
        syncShiftDragMode(false);
      }
    };

    const onBlur = () => {
      keysRef.current.clear();
      syncShiftDragMode(false);
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onBlur);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
    };
  }, []);

  useFrame((state, delta) => {
    const controls = controlsRef.current;
    if (!controls) {
      return;
    }
    const cam = state.camera;
    const dt = Math.min(delta, 0.08);
    const nav = navInputRef?.current;

    // 1. Align North request from compass click
    if (nav && nav.alignNorthNonce !== lastAlignNonceRef.current) {
      lastAlignNonceRef.current = nav.alignNorthNonce;
      const offX = cam.position.x - controls.target.x;
      const offZ = cam.position.z - controls.target.z;
      const horizDist = Math.max(12, Math.hypot(offX, offZ));
      goalTargetRef.current = controls.target.clone();
      goalPosRef.current = new THREE.Vector3(controls.target.x, cam.position.y, controls.target.z + horizDist);
      isFlyingRef.current = true;
    }

    // 2. Gather continuous keyboard + on-screen arrow inputs
    const keys = keysRef.current;
    let panFwd = nav ? nav.panForward : 0;
    let panRight = nav ? nav.panRight : 0;
    let rotLeft = nav ? nav.rotateLeft : 0;
    let zoomIn = nav ? nav.zoomDelta : 0;

    if (keys.has("ArrowUp") || keys.has("KeyW")) panFwd += 1;
    if (keys.has("ArrowDown") || keys.has("KeyS")) panFwd -= 1;
    if (keys.has("ArrowLeft") || keys.has("KeyA")) {
      if (shiftHeldRef.current) rotLeft += 1;
      else panRight -= 1;
    }
    if (keys.has("ArrowRight") || keys.has("KeyD")) {
      if (shiftHeldRef.current) rotLeft -= 1;
      else panRight += 1;
    }
    if (keys.has("KeyQ")) rotLeft += 1;
    if (keys.has("KeyE")) rotLeft -= 1;
    if (keys.has("Equal") || keys.has("NumpadAdd")) zoomIn += 1;
    if (keys.has("Minus") || keys.has("NumpadSubtract")) zoomIn -= 1;

    panFwd = THREE.MathUtils.clamp(panFwd, -1, 1);
    panRight = THREE.MathUtils.clamp(panRight, -1, 1);
    rotLeft = THREE.MathUtils.clamp(rotLeft, -1, 1);
    zoomIn = THREE.MathUtils.clamp(zoomIn, -1, 1);

    const stepZoom = nav ? nav.stepZoomTotal - lastStepZoomTotalRef.current : 0;
    if (nav && stepZoom !== 0) {
      lastStepZoomTotalRef.current = nav.stepZoomTotal;
    }

    if (panFwd !== 0 || panRight !== 0 || rotLeft !== 0 || zoomIn !== 0 || stepZoom !== 0) {
      isFlyingRef.current = false;

      if (panFwd !== 0 || panRight !== 0) {
        let fx = controls.target.x - cam.position.x;
        let fz = controls.target.z - cam.position.z;
        const flen = Math.hypot(fx, fz);
        if (flen > 0.01) {
          fx /= flen;
          fz /= flen;
        } else {
          fx = 0;
          fz = -1;
        }
        const rx = -fz;
        const rz = fx;
        const mag = Math.hypot(panFwd, panRight);
        const nf = panFwd / mag;
        const nr = panRight / mag;
        const dist = cam.position.distanceTo(controls.target);
        const speed = THREE.MathUtils.clamp(dist * 0.95, 24, 420);
        const dx = (fx * nf + rx * nr) * speed * dt;
        const dz = (fz * nf + rz * nr) * speed * dt;

        const nextTx = THREE.MathUtils.clamp(controls.target.x + dx, panBounds.minX + 180, panBounds.maxX - 180);
        const nextTz = THREE.MathUtils.clamp(controls.target.z + dz, panBounds.minZ + 180, panBounds.maxZ - 180);
        const appliedDx = nextTx - controls.target.x;
        const appliedDz = nextTz - controls.target.z;
        controls.target.x = nextTx;
        controls.target.z = nextTz;
        cam.position.x += appliedDx;
        cam.position.z += appliedDz;
      }

      if (rotLeft !== 0) {
        const angle = rotLeft * 1.4 * dt;
        const ox = cam.position.x - controls.target.x;
        const oz = cam.position.z - controls.target.z;
        const ca = Math.cos(angle);
        const sa = Math.sin(angle);
        cam.position.x = controls.target.x + (ox * ca + oz * sa);
        cam.position.z = controls.target.z + (-ox * sa + oz * ca);
      }

      if (zoomIn !== 0 || stepZoom !== 0) {
        const off = cam.position.clone().sub(controls.target);
        const curLen = off.length();
        const factor = Math.exp(-zoomIn * 1.35 * dt - stepZoom * 0.22);
        const nextLen = THREE.MathUtils.clamp(curLen * factor, 18, 3100);
        if (curLen > 0.01) {
          off.multiplyScalar(nextLen / curLen);
          cam.position.copy(controls.target).add(off);
        }
      }
    }

    if (isFlyingRef.current && goalPosRef.current && goalTargetRef.current) {
      const alpha = 1 - Math.exp(-5.5 * dt);
      cam.position.lerp(goalPosRef.current, alpha);
      controls.target.lerp(goalTargetRef.current, alpha);

      if (
        cam.position.distanceTo(goalPosRef.current) < 0.5 &&
        controls.target.distanceTo(goalTargetRef.current) < 0.5
      ) {
        cam.position.copy(goalPosRef.current);
        controls.target.copy(goalTargetRef.current);
        isFlyingRef.current = false;
      }
    }

    // Keep pan target within expanded slab bounds and above terrain datum
    controls.target.x = THREE.MathUtils.clamp(
      controls.target.x,
      panBounds.minX + 180,
      panBounds.maxX - 180,
    );
    controls.target.z = THREE.MathUtils.clamp(
      controls.target.z,
      panBounds.minZ + 180,
      panBounds.maxZ - 180,
    );
    controls.target.y = THREE.MathUtils.clamp(controls.target.y, -5, 85);

    const minCamY = Math.max(8, controls.target.y + 4);
    if (cam.position.y < minCamY) {
      cam.position.y = minCamY;
    }

    controls.update();

    // Update live compass needle orientation (0 deg = facing due North toward -Z)
    if (compassNeedleRef?.current) {
      const deg = (Math.atan2(cam.position.x - controls.target.x, cam.position.z - controls.target.z) * 180) / Math.PI;
      if (lastCompassDegRef.current === null || Math.abs(deg - lastCompassDegRef.current) >= 0.4) {
        lastCompassDegRef.current = deg;
        compassNeedleRef.current.style.transform = `rotate(${-deg.toFixed(1)}deg)`;
      }
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.12}
      rotateSpeed={0.62}
      zoomSpeed={1.05}
      panSpeed={1.0}
      zoomToCursor
      mouseButtons={{
        LEFT: THREE.MOUSE.PAN,
        MIDDLE: THREE.MOUSE.DOLLY,
        RIGHT: THREE.MOUSE.ROTATE,
      }}
      touches={{
        ONE: THREE.TOUCH.PAN,
        TWO: THREE.TOUCH.DOLLY_ROTATE,
      }}
      screenSpacePanning={false}
      minPolarAngle={debugMode ? 0.02 : 0.2}
      maxPolarAngle={Math.PI / 2 - 0.14}
      minDistance={18}
      maxDistance={3100}
      onStart={() => {
        isFlyingRef.current = false;
      }}
    />
  );
}
