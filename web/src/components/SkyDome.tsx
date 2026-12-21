"use client";

import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

interface SkyDomeProps {
  horizonColor: string;
  topColor: string;
  sunPosition: [number, number, number];
  nightFactor: number;
}

const SKY_VERTEX_SHADER = /* glsl */ `
  varying vec3 vWorldDir;
  void main() {
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vWorldDir = position;
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const SKY_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uHorizon;
  uniform vec3 uTop;
  uniform vec3 uSun;
  uniform float uNight;
  varying vec3 vWorldDir;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0)), f.x), f.y);
  }
  void main() {
    vec3 dir = normalize(vWorldDir);
    float h = clamp(dir.y * 1.45, 0.0, 1.0);
    vec3 col = mix(uHorizon, uTop, pow(h, 0.62));
    float day = 1.0 - uNight;
    // glow around the sun
    float toSun = max(dot(dir, normalize(uSun)), 0.0);
    col += vec3(1.0, 0.62, 0.30) * (pow(toSun, 8.0) * 0.28 + pow(toSun, 90.0) * 0.6) * day;
    // drifting banks of cloud, flattened towards the horizon
    vec2 uv = dir.xz / (max(dir.y, 0.0) + 0.16) * 1.35;
    float cover = noise(uv) * 0.55 + noise(uv * 2.3) * 0.28 + noise(uv * 5.1) * 0.17;
    float cloud = smoothstep(0.50, 0.76, cover) * smoothstep(0.0, 0.12, dir.y);
    col = mix(col, vec3(1.0, 0.95, 0.90), cloud * 0.8 * day);
    // a few stars at night
    float star = step(0.9965, hash(floor(dir.xz / (abs(dir.y) + 0.3) * 260.0)));
    col += star * uNight * smoothstep(0.05, 0.3, dir.y) * 0.7;
    gl_FragColor = vec4(col, 1.0);
    #include <colorspace_fragment>
  }
`;

export default function SkyDome({ horizonColor, topColor, sunPosition, nightFactor }: SkyDomeProps) {
  const matRef = useRef<THREE.ShaderMaterial | null>(null);

  const uniforms = useMemo(
    () => ({
      uHorizon: { value: new THREE.Color("#CDE4F9") },
      uTop: { value: new THREE.Color("#6DA8E3") },
      uSun: { value: new THREE.Vector3(0.4, 0.8, 0.3) },
      uNight: { value: 0 },
    }),
    [],
  );

  useEffect(() => {
    if (!matRef.current) {
      return;
    }
    matRef.current.uniforms.uHorizon.value.set(horizonColor);
    matRef.current.uniforms.uTop.value.set(topColor);
    matRef.current.uniforms.uSun.value.set(...sunPosition);
    matRef.current.uniforms.uNight.value = nightFactor;
  }, [horizonColor, topColor, sunPosition, nightFactor]);

  return (
    <mesh renderOrder={-10} frustumCulled={false}>
      <sphereGeometry args={[2900, 24, 16]} />
      <shaderMaterial
        ref={matRef}
        uniforms={uniforms}
        vertexShader={SKY_VERTEX_SHADER}
        fragmentShader={SKY_FRAGMENT_SHADER}
        side={THREE.BackSide}
        depthWrite={false}
        fog={false}
      />
    </mesh>
  );
}
