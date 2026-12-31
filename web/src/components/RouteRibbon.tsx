"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import {
  AXIS_Z,
  FLAT,
  ROUTE_Y_OFFSET,
  SAMPLE_M,
  arrowShape,
  liftArrows,
  lineMaterial,
  metresPerPixel,
  pinShape,
  stripGeometry,
} from "@/lib/routeRibbonGeometry";
import type { RouteResult } from "@/types/campus";

/**
 * The walking route, drawn like a phone map: a blue line with a white edge and arrows flowing towards the
 * destination. Everything keeps the same size on screen at any zoom, and stretches hidden behind a building or a
 * tree show through faintly.
 */

interface RouteRibbonProps {
  route: RouteResult;
  animate: boolean;
}

const DRAW_IN_SECONDS = 1.4;

// sizes in screen pixels
const CORE_HALF_PX = 5;
const CASING_HALF_PX = 7.5;
const ARROW_PX = 7.5;
const ARROW_GAP_PX = 46;
const START_PX = 10;
const PIN_UNIT_PX = 11; // the pin is about 3.2 units tall
const MAX_ARROWS = 400;

const BLUE = "#1A73E8";
const START_COLOUR = "#A3133F"; // the dot beside "from" in the directions panel
const END_COLOUR = "#D97706"; // and beside "to"

export default function RouteRibbon({ route, animate }: RouteRibbonProps) {
  const linesRef = useRef<THREE.Group>(null);
  const arrowsRef = useRef<THREE.InstancedMesh>(null);
  const startRef = useRef<THREE.Group>(null);
  const endRef = useRef<THREE.Group>(null);
  const ringRef = useRef<THREE.Mesh>(null);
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
    for (const [x, y, z] of route.points) {
      const v = new THREE.Vector3(x, y + ROUTE_Y_OFFSET, z);
      if (points.length === 0 || points[points.length - 1].distanceTo(v) >= 0.05) {
        points.push(v);
      }
    }
    if (points.length < 2) {
      return null;
    }
    const curve = new THREE.CatmullRomCurve3(points, false, "centripetal", 0.45);
    curve.arcLengthDivisions = Math.max(400, points.length * 8);
    const length = curve.getLength();
    const count = THREE.MathUtils.clamp(Math.ceil(length / SAMPLE_M), 32, 2000);
    const samples = curve.getSpacedPoints(count);
    return {
      samples, length, middle: curve.getPointAt(0.5),
      start: samples[0], end: samples[count], geometry: stripGeometry(samples),
    };
  }, [route]);

  const look = useMemo(
    () => ({
      // drawn in this order: the see-through trace, the white edge, the blue line
      lines: [
        lineMaterial(BLUE, CORE_HALF_PX, 0.4, false),
        lineMaterial("#FFFFFF", CASING_HALF_PX, 1, true),
        lineMaterial(BLUE, CORE_HALF_PX, 1, true),
      ],
      arrow: new THREE.ShapeGeometry(arrowShape()),
      pin: new THREE.ShapeGeometry(pinShape(), 24),
      disc: new THREE.CircleGeometry(1, 32),
      ring: new THREE.RingGeometry(0.78, 1, 48),
    }),
    [],
  );

  // Restart the draw-in animation whenever a new route is built.
  useEffect(() => {
    drawStartRef.current = null;
    return () => built?.geometry.dispose();
  }, [built]);

  useEffect(
    () => () => {
      look.lines.forEach((material) => material.dispose());
      [look.arrow, look.pin, look.disc, look.ring].forEach((geometry) => geometry.dispose());
    },
    [look],
  );

  useFrame((state, delta) => {
    const lines = linesRef.current;
    const arrows = arrowsRef.current;
    if (!built || !lines || !arrows || !startRef.current || !endRef.current || !ringRef.current) {
      return;
    }
    const still = !animate;
    const elapsed = state.clock.elapsedTime;
    const camera = state.camera;

    // Draw the route in from start to destination (instant with reduced motion).
    drawStartRef.current ??= elapsed;
    const drawT = still ? 1 : Math.min(1, (elapsed - drawStartRef.current) / DRAW_IN_SECONDS);
    const drawn = 1 - Math.pow(1 - drawT, 3);
    for (const child of lines.children) {
      const mesh = child as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
      mesh.material.uniforms.uResolution.value.set(state.size.width, state.size.height);
      mesh.geometry.setDrawRange(0, Math.floor((mesh.geometry.index!.count / 6) * drawn) * 6);
    }

    // Arrows: the gap follows the zoom in doubling steps, so they do not crawl while zooming.
    const { object, turn, view, at, ahead } = scratch;
    camera.getWorldDirection(view);
    const { middle, samples } = built;
    const reach = view.y < -0.05 ? (middle.y - camera.position.y) / view.y : camera.position.distanceTo(middle);
    const looking = view.multiplyScalar(reach).add(camera.position);
    const gap = 2 ** Math.round(Math.log2(Math.max(1, metresPerPixel(state, looking) * ARROW_GAP_PX)));
    phaseRef.current = still ? 0.5 : (phaseRef.current + Math.min(delta, 0.1) * 0.8) % 1;
    const total = Math.min(MAX_ARROWS, Math.floor(built.length / gap));
    let shown = 0;
    for (let i = 0; i < total; i++) {
      const along = ((i + phaseRef.current) * gap) / built.length;
      if (along > drawn) {
        break;
      }
      // Reuse the evenly spaced ribbon vertices instead of resampling the spline per arrow.
      const index = along * (samples.length - 1);
      const segment = Math.min(samples.length - 2, Math.floor(index));
      const a = samples[segment], b = samples[segment + 1];
      at.lerpVectors(a, b, index - segment);
      if (view.copy(at).applyMatrix4(camera.matrixWorldInverse).z > -3) {
        continue;
      }
      const scale = metresPerPixel(state, at) * ARROW_PX;
      // face the camera, turned to the way the route runs on screen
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

    startRef.current.quaternion.copy(camera.quaternion);
    startRef.current.scale.setScalar(metresPerPixel(state, built.start) * START_PX);

    const unit = metresPerPixel(state, built.end) * PIN_UNIT_PX;
    endRef.current.visible = drawT >= 1;
    endRef.current.quaternion.copy(camera.quaternion);
    endRef.current.scale.setScalar(unit);

    const pulse = still ? 0.4 : (elapsed * 0.7) % 1;
    ringRef.current.visible = drawT >= 1;
    ringRef.current.scale.setScalar(unit * (1 + pulse * 2));
    (ringRef.current.material as THREE.MeshBasicMaterial).opacity = 0.85 * (1 - pulse);
  });

  if (!built) {
    return null;
  }

  return (
    <group name="WALK_ROUTE_RIBBON">
      <group ref={linesRef}>
        {look.lines.map((material, i) => (
          <mesh key={i} geometry={built.geometry} material={material} renderOrder={10 + i} frustumCulled={false} />
        ))}
      </group>

      <instancedMesh ref={arrowsRef} args={[look.arrow, undefined, MAX_ARROWS]} renderOrder={13} frustumCulled={false}>
        <meshBasicMaterial color="#FFFFFF" transparent depthWrite={false} toneMapped={false} onBeforeCompile={liftArrows} />
      </instancedMesh>

      {/* Start: a ringed dot */}
      <group ref={startRef} position={built.start}>
        <mesh geometry={look.disc} renderOrder={14} scale={1.05}>
          <meshBasicMaterial color="#FFFFFF" {...FLAT} />
        </mesh>
        <mesh geometry={look.disc} renderOrder={15} scale={0.66}>
          <meshBasicMaterial color={START_COLOUR} {...FLAT} />
        </mesh>
      </group>

      {/* Destination: a pulsing ring on the ground and a pin standing on it */}
      <mesh ref={ringRef} geometry={look.ring} position={built.end} rotation={[-Math.PI / 2, 0, 0]} renderOrder={16}>
        <meshBasicMaterial color={END_COLOUR} {...FLAT} />
      </mesh>
      <group ref={endRef} position={built.end}>
        <mesh geometry={look.pin} renderOrder={17} scale={1.22} position={[0, -0.36, 0]}>
          <meshBasicMaterial color="#FFFFFF" {...FLAT} />
        </mesh>
        <mesh geometry={look.pin} renderOrder={18}>
          <meshBasicMaterial color={END_COLOUR} {...FLAT} />
        </mesh>
        <mesh geometry={look.disc} renderOrder={19} scale={0.38} position={[0, 2.2, 0]}>
          <meshBasicMaterial color="#FFFFFF" {...FLAT} />
        </mesh>
      </group>
    </group>
  );
}
