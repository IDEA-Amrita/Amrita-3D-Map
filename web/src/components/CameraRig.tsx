"use client";

import { useEffect, useRef, type ComponentRef, type RefObject } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { useIsMobile } from "@/lib/ui";
import type { CameraNavInput } from "./MapNavigationControls";
import type { TourStop } from "@/data/tourStops";
import type { BuildingMeta, RouteResult, TerrainBounds } from "@/types/campus";

type OrbitControlsHandle = ComponentRef<typeof OrbitControls>;

export const DEFAULT_CAMERA_POSITION: [number, number, number] = [285, 215, 410];
const DEFAULT_CAMERA_TARGET: [number, number, number] = [-80, 32, -70];

interface CustomFocusTarget {
  center: [number, number, number];
  offset?: [number, number, number];
  nonce: number;
}

interface CameraRigProps {
  selectedBuilding: BuildingMeta | null;
  activeRoute: Pick<RouteResult, "bounds"> | null;
  activeTourStop: TourStop | null;
  tourBuilding: BuildingMeta | null;
  customFocusTarget?: CustomFocusTarget | null;
  terrainBounds?: TerrainBounds;
  navInputRef?: RefObject<CameraNavInput>;
  compassNeedleRef?: RefObject<HTMLDivElement | null>;
  debugMode?: boolean;
  topDownNonce?: number;
  focusNonce: number;
  routeFocusNonce: number;
  tourFocusNonce: number;
  resetToken: number;
}

const PHONE_MAX_WIDTH = 767;
const MAX_DISTANCE = 1150;
const MIN_NEAR = 2;
const MAX_NEAR = 45;
const NEAR_PER_DIST = 0.02;
/** Portrait phones see ~45% of the desktop width at the same distance, so allow pulling back further. */
const MAX_DISTANCE_PHONE = 2000;

function isPhoneViewport(): boolean {
  return typeof window !== "undefined" && window.innerWidth <= PHONE_MAX_WIDTH;
}

/**
 * Slide a look-at point along the ground so the subject appears `screenFracUp` of the viewport height
 * above screen centre (negative = below), for a camera sitting at `offset` from the target. Used on phones,
 * where a bottom sheet or the directions panel covers part of the screen.
 */
function shiftForPanel(
  cx: number,
  cz: number,
  offset: [number, number, number],
  screenFracUp: number,
  cam: THREE.Camera | undefined,
): [number, number] {
  if (!(cam instanceof THREE.PerspectiveCamera) || screenFracUp === 0) {
    return [cx, cz];
  }
  const [ox, oy, oz] = offset;
  const viewDist = Math.hypot(ox, oy, oz);
  const h = Math.hypot(ox, oz);
  if (h < 1e-3) {
    return [cx, cz];
  }
  const sinPitch = Math.max(0.2, oy / viewDist);
  const d = (screenFracUp * 2 * viewDist * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2))) / sinPitch;
  return [cx + (ox / h) * d, cz + (oz / h) * d];
}

export default function CameraRig({
  selectedBuilding,
  activeRoute,
  activeTourStop,
  tourBuilding,
  customFocusTarget,
  terrainBounds,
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
  const isPhone = useIsMobile();
  const invalidate = useThree((state) => state.invalidate);
  const getThree = useThree((state) => state.get);
  const prevTourActiveRef = useRef(false);
  useEffect(() => navInputRef?.current.connect(invalidate), [invalidate, navInputRef]);
  const maxDistance = isPhone ? MAX_DISTANCE_PHONE : MAX_DISTANCE;

  // iOS Safari / WebKit pointer hygiene:
  // three-stdlib OrbitControls calls releasePointerCapture() on pointerup without calling
  // setPointerCapture(), which throws NotFoundError on iOS Safari and aborts cleanup before
  // pointers[] is cleared — leaving 1-finger drag stuck in 2-finger zoom mode.
  useEffect(() => {
    const domElement = getThree().gl.domElement;
    if (!domElement) {
      return;
    }

    const origRelease = domElement.releasePointerCapture?.bind(domElement);
    if (origRelease) {
      domElement.releasePointerCapture = (pointerId: number) => {
        try {
          if (typeof domElement.hasPointerCapture === "function" && !domElement.hasPointerCapture(pointerId)) {
            return;
          }
          origRelease(pointerId);
        } catch {
          // Ignore NotFoundError when OrbitControls releases an uncaptured pointer.
        }
      };
    }

    const activeTouchIds = new Set<number>();
    let touchendTimer: number | null = null;

    const resetStuckPointers = () => {
      const controls = controlsRef.current;
      activeTouchIds.clear();
      if (!controls) {
        return;
      }
      const savedPos = controls.object.position.clone();
      const savedTarget = controls.target.clone();
      controls.dispose();
      controls.connect(domElement);
      controls.object.position.copy(savedPos);
      controls.target.copy(savedTarget);
      controls.update();
    };

    const onPointerDown = (e: PointerEvent) => {
      if (e.pointerType === "touch") {
        activeTouchIds.add(e.pointerId);
      }
    };
    const onPointerUp = (e: PointerEvent) => {
      if (e.pointerType === "touch") {
        activeTouchIds.delete(e.pointerId);
      }
    };
    const onPointerCancel = (e: PointerEvent) => {
      if (e.pointerType === "touch") {
        activeTouchIds.delete(e.pointerId);
        resetStuckPointers();
      }
    };
    const onTouchCancel = () => {
      if (activeTouchIds.size > 0) {
        resetStuckPointers();
      }
    };
    const onTouchEnd = (e: TouchEvent) => {
      if (e.touches.length === 0 && activeTouchIds.size > 0) {
        if (touchendTimer !== null) {
          window.clearTimeout(touchendTimer);
        }
        touchendTimer = window.setTimeout(() => {
          touchendTimer = null;
          if (activeTouchIds.size > 0) {
            resetStuckPointers();
          }
        }, 50);
      }
    };
    const onInterrupt = () => {
      if (activeTouchIds.size > 0) {
        resetStuckPointers();
      }
    };

    domElement.addEventListener("pointerdown", onPointerDown, true);
    window.addEventListener("pointerup", onPointerUp, true);
    window.addEventListener("pointercancel", onPointerCancel, true);
    window.addEventListener("touchcancel", onTouchCancel, { passive: true });
    window.addEventListener("touchend", onTouchEnd, { passive: true });
    window.addEventListener("blur", onInterrupt);
    document.addEventListener("visibilitychange", onInterrupt);

    return () => {
      if (touchendTimer !== null) {
        window.clearTimeout(touchendTimer);
      }
      domElement.removeEventListener("pointerdown", onPointerDown, true);
      window.removeEventListener("pointerup", onPointerUp, true);
      window.removeEventListener("pointercancel", onPointerCancel, true);
      window.removeEventListener("touchcancel", onTouchCancel);
      window.removeEventListener("touchend", onTouchEnd);
      window.removeEventListener("blur", onInterrupt);
      document.removeEventListener("visibilitychange", onInterrupt);
      if (origRelease) {
        domElement.releasePointerCapture = origRelease;
      }
    };
  }, [getThree]);

  // Flush any lingering pointer state when entering or exiting a guided tour.
  useEffect(() => {
    const isTourActive = Boolean(activeTourStop);
    if (isTourActive !== prevTourActiveRef.current) {
      prevTourActiveRef.current = isTourActive;
      const controls = controlsRef.current;
      const domElement = getThree().gl.domElement;
      if (controls && domElement) {
        const savedPos = controls.object.position.clone();
        const savedTarget = controls.target.clone();
        controls.dispose();
        controls.connect(domElement);
        controls.object.position.copy(savedPos);
        controls.target.copy(savedTarget);
        controls.update();
      }
    }
  }, [activeTourStop, getThree]);

  const goalPosRef = useRef<THREE.Vector3 | null>(null);
  const goalTargetRef = useRef<THREE.Vector3 | null>(null);
  const isFlyingRef = useRef(false);
  const flightRef = useRef<{
    goalPos: THREE.Vector3;
    startPos: THREE.Vector3;
    startTarget: THREE.Vector3;
    elapsed: number;
    duration: number;
    lift: number;
  } | null>(null);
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
    const [bcx, cy, bcz] = selectedBuilding.center;
    const dist = Math.max(
      85,
      Math.min(230, selectedBuilding.boundingRadius * 2.55),
    );

    // On phones the details sheet covers the lower half of the screen: keep the building in the band
    // between the toolbar and the sheet (~16% above centre).
    const [cx, cz] = isPhoneViewport()
      ? shiftForPanel(bcx, bcz, [dist * 0.56, dist * 0.62, dist * 0.58], 0.16, controls?.object)
      : [bcx, bcz];
    const target = new THREE.Vector3(cx, cy, cz);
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
    const [tcx, cy, tcz] = baseCenter;
    const offset = activeTourStop.cameraOffset ?? [120, 108, 128];
    // With the compact collapsible tour peek bar on phones, nudge the stop slightly upward (~11%).
    const [cx, cz] = isPhoneViewport()
      ? shiftForPanel(tcx, tcz, offset, 0.11, controlsRef.current?.object)
      : [tcx, tcz];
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
    const [rcx, cy, rcz] = activeRoute.bounds.center;

    // On wide screens the directions panel covers the left ~400px, so frame the route in the area to its
    // right: zoom out a little and slide the look-at point toward screen-left of the route centre.
    const viewportW = typeof window !== "undefined" ? window.innerWidth : 0;
    const phone = isPhoneViewport();
    const panelFrac = !phone && viewportW > 0 ? Math.min(0.45, 424 / viewportW) : 0;
    const cam = controls?.object;
    // Phones: directions sit in a bottom peek sheet (~26-28% height), so frame the route cleanly
    // in the upper ~70% map window.
    let dist = Math.max(125, Math.min(680, activeRoute.bounds.radius * 2.35 * (1 + panelFrac * 0.7)));
    if (phone && cam instanceof THREE.PerspectiveCamera) {
      const tanV = Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
      const tanH = tanV * cam.aspect;
      const fit = (activeRoute.bounds.radius * 1.12) / Math.min(tanH, tanV * 0.65);
      dist = Math.max(150, Math.min(MAX_DISTANCE_PHONE * 0.95, fit) / Math.hypot(0.45, 0.74, 0.55));
    }
    let [cx, cz] = phone ? shiftForPanel(rcx, rcz, [dist * 0.45, dist * 0.74, dist * 0.55], 0.14, cam) : [rcx, rcz];
    if (panelFrac > 0 && cam instanceof THREE.PerspectiveCamera) {
      const viewDist = dist * Math.hypot(0.45, 0.74, 0.55);
      const visibleW = 2 * viewDist * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2)) * cam.aspect;
      const shift = visibleW * panelFrac * 0.5;
      // Screen-right for a camera looking along (-0.45, -0.74, -0.55) is (0.55, 0, -0.45) normalised.
      const rx = 0.55 / Math.hypot(0.55, 0.45);
      const rz = -0.45 / Math.hypot(0.55, 0.45);
      cx -= rx * shift;
      cz -= rz * shift;
    }
    const target = new THREE.Vector3(cx, cy, cz);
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
      bounds.minX + 100,
      bounds.maxX - 100,
    );
    const tz = THREE.MathUtils.clamp(
      controls.target.z,
      bounds.minZ + 100,
      bounds.maxZ - 100,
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
  }, [topDownNonce, bounds.minX, bounds.maxX, bounds.minZ, bounds.maxZ]);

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
        invalidate();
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
  }, [invalidate]);

  // Flight goals are refs, so the first eased frame needs an explicit wake-up.
  useEffect(() => {
    if (isFlyingRef.current) invalidate();
  }, [
    invalidate, selectedBuilding, focusNonce, activeRoute, routeFocusNonce, activeTourStop,
    tourBuilding, tourFocusNonce, customFocusTarget, resetToken, topDownNonce, terrainBounds,
  ]);

  useFrame((state, delta) => {
    const controls = controlsRef.current;
    if (!controls) {
      return;
    }
    const cam = state.camera;
    // After an idle interval delta includes the entire pause. Avoid a jump on the first keypress.
    const dt = delta > 0.2 ? 1 / 60 : Math.min(delta, 0.08);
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

        const nextTx = THREE.MathUtils.clamp(controls.target.x + dx, bounds.minX + 100, bounds.maxX - 100);
        const nextTz = THREE.MathUtils.clamp(controls.target.z + dz, bounds.minZ + 100, bounds.maxZ - 100);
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
        const nextLen = THREE.MathUtils.clamp(curLen * factor, 18, maxDistance);
        if (curLen > 0.01) {
          off.multiplyScalar(nextLen / curLen);
          cam.position.copy(controls.target).add(off);
        }
      }
    }

    if (isFlyingRef.current && goalPosRef.current && goalTargetRef.current) {
      // Timed, eased flight with a gentle arc. A new goal (identity change) starts a fresh flight whose
      // duration grows with the distance, so short hops stay snappy and long jumps feel cinematic.
      let flight = flightRef.current;
      if (!flight || flight.goalPos !== goalPosRef.current) {
        const startPos = cam.position.clone();
        const startTarget = controls.target.clone();
        const travel = startTarget.distanceTo(goalTargetRef.current);
        const swing = startPos.distanceTo(goalPosRef.current);
        flight = {
          goalPos: goalPosRef.current,
          startPos,
          startTarget,
          elapsed: 0,
          duration: THREE.MathUtils.clamp(0.55 + travel / 650 + swing / 1600, 0.6, 2.1),
          lift: travel > 140 ? Math.min(travel * 0.16, 130) : 0,
        };
        flightRef.current = flight;
      }
      flight.elapsed += dt;
      const t = Math.min(1, flight.elapsed / flight.duration);
      const e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; // easeInOutCubic
      cam.position.lerpVectors(flight.startPos, goalPosRef.current, e);
      cam.position.y += flight.lift * Math.sin(Math.PI * e);
      controls.target.lerpVectors(flight.startTarget, goalTargetRef.current, e);

      if (t >= 1) {
        cam.position.copy(goalPosRef.current);
        controls.target.copy(goalTargetRef.current);
        isFlyingRef.current = false;
        flightRef.current = null;
      }
    } else if (flightRef.current) {
      flightRef.current = null;
    }

    if (isFlyingRef.current || panFwd || panRight || rotLeft || zoomIn) {
      state.invalidate();
    }

    // Keep pan target within campus bounds and above terrain datum
    controls.target.x = THREE.MathUtils.clamp(
      controls.target.x,
      bounds.minX + 100,
      bounds.maxX - 100,
    );
    controls.target.z = THREE.MathUtils.clamp(
      controls.target.z,
      bounds.minZ + 100,
      bounds.maxZ - 100,
    );
    controls.target.y = THREE.MathUtils.clamp(controls.target.y, -5, 85);

    const minCamY = Math.max(8, controls.target.y + 4);
    if (cam.position.y < minCamY) {
      cam.position.y = minCamY;
    }

    controls.update();

    // Depth precision: a fixed 2 m near plane leaves ~4 cm of depth resolution at the 1,150 m zoom limit, so
    // window glass, painted lines and draped ground pieces a few cm off their surface flickered when zoomed
    // out. Push the near plane out with distance (2% of it, and at most a third of the camera's height above
    // 40 m so nothing on the ground is clipped), keeping the original 2 m when close.
    if (cam instanceof THREE.PerspectiveCamera) {
      const dist = cam.position.distanceTo(controls.target);
      const near = THREE.MathUtils.clamp(Math.min(dist * NEAR_PER_DIST, (cam.position.y - 40) * 0.35), MIN_NEAR, MAX_NEAR);
      if (Math.abs(near - cam.near) > cam.near * 0.08) {
        cam.near = near;
        cam.updateProjectionMatrix();
      }
    }

    // Update live compass needle orientation (0 deg = facing due North toward -Z)
    if (compassNeedleRef?.current) {
      const deg = (Math.atan2(cam.position.x - controls.target.x, cam.position.z - controls.target.z) * 180) / Math.PI;
      if (lastCompassDegRef.current === null || Math.abs(deg - lastCompassDegRef.current) >= 0.4) {
        lastCompassDegRef.current = deg;
        compassNeedleRef.current.style.transform = `rotate(${-deg.toFixed(1)}deg)`;
      }
    }
  }, -0.5); // After OrbitControls, before shadows, labels and route markers.

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.09}
      rotateSpeed={0.62}
      zoomSpeed={1.05}
      panSpeed={1.0}
      zoomToCursor={!isPhone}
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
      maxDistance={maxDistance}
      onStart={() => {
        isFlyingRef.current = false;
      }}
    />
  );
}
