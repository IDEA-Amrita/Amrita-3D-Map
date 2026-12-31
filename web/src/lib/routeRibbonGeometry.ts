import type { RootState } from "@react-three/fiber";
import * as THREE from "three";

export const ROUTE_Y_OFFSET = 0.6;
export const SAMPLE_M = 2;
export const AXIS_Z = new THREE.Vector3(0, 0, 1);
export const FLAT = { transparent: true, depthTest: false, depthWrite: false, toneMapped: false } as const;

/**
 * A screen-wide line has the depth of its centre, so the ground under its lower half would cut into it. Counting
 * the route as a few metres nearer (more the farther away it is) keeps it whole on the ground, while buildings
 * and trees standing well in front still cover it.
 */
export const PULL_FORWARD = /* glsl */ `
  #include <logdepthbuf_vertex>
  #ifdef USE_LOGARITHMIC_DEPTH_BUFFER
    vFragDepth = max(1.0, vFragDepth - (3.0 + 0.015 * gl_Position.w));
  #endif
`;

export const LINE_VERTEX = /* glsl */ `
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

export const LINE_FRAGMENT = /* glsl */ `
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

export function lineMaterial(colour: string, halfWidth: number, opacity: number, depthTest: boolean) {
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
    transparent: true, // drawn after the campus, in renderOrder
    depthWrite: false,
    depthTest,
  });
}

/** A strip of two vertices per route sample; the shader widens it to a fixed number of pixels. */
export function stripGeometry(samples: THREE.Vector3[]): THREE.BufferGeometry {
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

/** A chevron one unit tall, pointing along +x. */
export function arrowShape(): THREE.Shape {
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

/** A map pin with its tip at the origin. */
export function pinShape(): THREE.Shape {
  const shape = new THREE.Shape();
  shape.moveTo(0, 0);
  shape.bezierCurveTo(-0.15, 0.8, -1, 1.45, -1, 2.2);
  shape.absarc(0, 2.2, 1, Math.PI, 0, true);
  shape.bezierCurveTo(1, 1.45, 0.15, 0.8, 0, 0);
  return shape;
}

export function liftArrows(shader: { vertexShader: string }) {
  shader.vertexShader = shader.vertexShader.replace("#include <logdepthbuf_vertex>", PULL_FORWARD);
}

/** World metres covered by one screen pixel at `point`. */
export function metresPerPixel(state: RootState, point: THREE.Vector3): number {
  const camera = state.camera as THREE.PerspectiveCamera;
  const half = Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
  return (2 * half * camera.position.distanceTo(point)) / state.size.height;
}
