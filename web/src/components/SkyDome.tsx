"use client";

import { useEffect, useMemo } from "react";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { ambientUniforms } from "@/lib/ambient";
import { supportsHalfFloatTargets } from "@/lib/deviceProfile";

interface SkyDomeProps {
  horizonColor: string;
  topColor: string;
  groundColor: string;
  sunPosition: [number, number, number];
  nightFactor: number;
  goldenFactor: number;
  exposure: number;
  /** How strongly the sky lights the campus and shows in its glass and water. */
  environmentIntensity: number;
  /** Light sky shader & skip PMREM environment reflections on low-power devices. */
  simple?: boolean;
}

const SKY_VERTEX_SHADER = /* glsl */ `
  varying vec3 vWorldPos;
  void main() {
    vWorldPos = (modelMatrix * vec4(position, 1.0)).xyz;
    gl_Position = projectionMatrix * viewMatrix * vec4(vWorldPos, 1.0);
  }
`;

const SKY_FRAGMENT_SHADER = /* glsl */ `
  uniform vec3 uHorizon;
  uniform vec3 uTop;
  uniform vec3 uGround;
  uniform vec3 uSun;
  uniform float uNight;
  uniform float uGolden;
  uniform float uDim;
  uniform float uAmbientTime;
  /** 1 when drawing the lighting probe: no sun disc or stars, and earth below the horizon. */
  uniform float uProbe;
  uniform float uSimple;
  varying vec3 vWorldPos;

  float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0)), f.x), f.y);
  }
  float fbm(vec2 p) {
    float sum = 0.0, weight = 0.5;
    for (int i = 0; i < 5; i++) {
      sum += weight * noise(p);
      p = mat2(1.6, 1.2, -1.2, 1.6) * p;
      weight *= 0.5;
    }
    return sum / 0.97;
  }

  void main() {
    vec3 dir = normalize(vWorldPos - cameraPosition);
    vec3 sun = normalize(uSun);
    float h = max(dir.y, 0.0);
    float day = 1.0 - uNight;
    float toSun = max(dot(dir, sun), 0.0);

    vec3 col = mix(uHorizon, uTop, pow(smoothstep(0.0, 0.62, h), 0.6));

    // golden hour: fire near the sun, rose and violet opposite
    float facing = dot(normalize(dir.xz + 1e-5), normalize(sun.xz + 1e-5));
    float low = exp(-h * 5.0);
    col = mix(col, vec3(1.0, 0.40, 0.10), uGolden * low * smoothstep(-0.3, 1.0, facing) * 0.8);
    col = mix(col, vec3(0.52, 0.30, 0.46), uGolden * exp(-h * 3.0) * smoothstep(0.4, -0.9, facing) * 0.55);

    col += mix(vec3(1.0, 0.82, 0.55), vec3(1.0, 0.45, 0.14), uGolden) * (pow(toSun, 7.0) * 0.22 + pow(toSun, 70.0) * 0.55) * day;

    float cloud = 0.0;
    float fade = smoothstep(0.0, 0.10, dir.y);
    if (uSimple < 0.5) {
      // --- clouds, seen on a flat layer overhead so they shrink towards the horizon
      vec2 uv = dir.xz / (h + 0.11);
      vec2 wind = vec2(uAmbientTime * 0.006, uAmbientTime * 0.0025);
      vec2 sunStep = normalize(sun.xz + 1e-5) * 0.16;
      float base = fbm(uv * 0.95 + wind + 3.0);
      cloud = smoothstep(0.50, 0.74, base);
      // thicker cloud towards the sun means this spot is in the cloud's own shade
      float shade = clamp(0.62 + (base - fbm((uv + sunStep) * 0.95 + wind + 3.0)) * 4.2, 0.0, 1.0);
      vec3 lit = mix(vec3(1.06, 1.03, 0.99), vec3(1.12, 0.62, 0.34), uGolden);
      vec3 under = mix(mix(uTop, vec3(0.80, 0.84, 0.90), 0.55), vec3(0.34, 0.22, 0.33), uGolden);
      vec3 cloudColor = mix(under, lit, shade);
      cloudColor += vec3(1.0, 0.75, 0.45) * pow(toSun, 14.0) * (1.0 - cloud) * 0.7; // silver lining
      cloudColor = mix(cloudColor, uHorizon * 1.35 + 0.012, uNight);
      // high thin streaks
      float cirrus = smoothstep(0.52, 0.88, fbm(mat2(0.8, -0.6, 0.6, 0.8) * uv * vec2(0.55, 2.6) + wind * 2.0));
      col = mix(col, mix(vec3(1.0), vec3(1.0, 0.70, 0.55), uGolden), cirrus * 0.30 * day * fade);
      col = mix(col, cloudColor, cloud * fade * mix(0.92, 0.5, uNight));
    }

    // --- night sky, behind the clouds
    if (uNight > 0.0 && uProbe < 0.5) {
      vec2 grid = dir.xz / (abs(dir.y) + 0.35) * 190.0;
      vec2 cell = floor(grid);
      float seed = hash(cell);
      vec2 jitter = vec2(hash(cell + 7.1), hash(cell + 3.7)) - 0.5;
      float point = smoothstep(0.30, 0.0, length(fract(grid) - 0.5 - jitter * 0.6));
      float twinkle = 0.75 + 0.25 * sin(uAmbientTime * 2.2 + seed * 40.0);
      col += vec3(0.85, 0.90, 1.0) * point * step(0.955, seed) * (seed - 0.955) * 26.0 * twinkle * uNight * fade;
      float band = exp(-pow(dot(dir, normalize(vec3(0.6, 0.35, -0.72))), 2.0) * 22.0);
      col += vec3(0.035, 0.045, 0.075) * band * (0.4 + fbm(grid * 0.035)) * uNight * fade;
      float moonDisc = smoothstep(0.99962, 0.99974, toSun);
      col += vec3(0.95, 0.97, 1.0) * moonDisc * (0.75 + 0.5 * noise(dir.xy * 240.0)) * 1.15 * uNight;
      col += vec3(0.20, 0.27, 0.42) * pow(toSun, 220.0) * uNight;
    }

    if (uProbe < 0.5) {
      col += vec3(1.0, 0.86, 0.62) * smoothstep(0.99955, 0.99978, toSun) * 5.0 * day * (1.0 - cloud * fade * 0.85);
    }
    // haze lying along the horizon
    col = mix(col, uHorizon * 1.04, exp(-h * 22.0) * 0.75);
    col = mix(col, uGround, uProbe * smoothstep(0.0, -0.12, dir.y));

    gl_FragColor = vec4(col * uDim, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

function makeSkyMaterial(probe: boolean): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      uHorizon: { value: new THREE.Color() },
      uTop: { value: new THREE.Color() },
      uGround: { value: new THREE.Color() },
      uSun: { value: new THREE.Vector3(0.4, 0.8, 0.3) },
      uNight: { value: 0 },
      uGolden: { value: 0 },
      uDim: { value: 1 },
      uAmbientTime: ambientUniforms.uAmbientTime,
      uProbe: { value: probe ? 1 : 0 },
      uSimple: { value: 0 },
    },
    vertexShader: SKY_VERTEX_SHADER,
    fragmentShader: SKY_FRAGMENT_SHADER,
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
  });
}

export default function SkyDome({
  horizonColor, topColor, groundColor, sunPosition, nightFactor, goldenFactor, exposure, environmentIntensity, simple = false,
}: SkyDomeProps) {
  const gl = useThree((state) => state.gl);
  const get = useThree((state) => state.get);
  const dome = useMemo(() => makeSkyMaterial(false), []);
  const probe = useMemo(() => {
    if (!supportsHalfFloatTargets(gl)) return null;
    const pmrem = new THREE.PMREMGenerator(gl);
    const world = new THREE.Scene();
    const material = makeSkyMaterial(true);
    const sphere = new THREE.SphereGeometry(50, 32, 16);
    world.add(new THREE.Mesh(sphere, material));
    return { pmrem, world, material, sphere };
  }, [gl]);

  useEffect(() => () => dome.dispose(), [dome]);
  useEffect(
    () => () => {
      if (!probe) return;
      probe.pmrem.dispose();
      probe.material.dispose();
      probe.sphere.dispose();
    },
    [probe],
  );

  useEffect(() => {
    for (const material of [dome, probe?.material]) {
      if (!material) continue;
      const u = material.uniforms;
      u.uHorizon.value.set(horizonColor);
      u.uTop.value.set(topColor);
      u.uGround.value.set(groundColor);
      u.uSun.value.set(...sunPosition);
      u.uNight.value = nightFactor;
      u.uGolden.value = goldenFactor;
      // the sky keeps its own colours whatever exposure the buildings are shown at
      u.uDim.value = material === dome ? 1.06 / exposure : 1;
      u.uSimple.value = simple ? 1 : 0;
    }
  }, [dome, probe, horizonColor, topColor, groundColor, sunPosition, nightFactor, goldenFactor, exposure, simple]);

  // relight the campus from the sky whenever the time of day changes (skipped on low tier to avoid PMREM cost)
  useEffect(() => {
    get().invalidate();
    if (!probe) return;
    const scene = get().scene;
    if (simple) {
      scene.environment = null;
      return;
    }
    const target = probe.pmrem.fromScene(probe.world, 0.02);
    scene.environment = target.texture;
    return () => {
      scene.environment = null;
      target.dispose();
    };
  }, [get, probe, horizonColor, topColor, groundColor, sunPosition, nightFactor, goldenFactor, simple]);

  useEffect(() => {
    const scene = get().scene;
    scene.environmentIntensity = environmentIntensity;
  }, [get, environmentIntensity]);

  return (
    <mesh renderOrder={-10} frustumCulled={false} material={dome}>
      <sphereGeometry args={[2900, 32, 20]} />
    </mesh>
  );
}
