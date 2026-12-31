"use client";

import { useEffect, useMemo } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { supportsHalfFloatTargets } from "@/lib/deviceProfile";

/**
 * The finishing passes for strong devices: ambient occlusion (soft shade in corners and under eaves), a glow round
 * lamps, lit windows and the sun, and a light colour grade. While mounted it takes over drawing the frame.
 */

const BLOOM_LEVELS = 3;

const VERTEX = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

/** The renderer uses a logarithmic depth buffer, so turn depth back into metres from the camera. */
const DEPTH = /* glsl */ `
  uniform sampler2D tDepth;
  uniform float uLogFar;
  float metres(vec2 uv) { return exp2(texture2D(tDepth, uv).x * uLogFar) - 1.0; }
`;

const OCCLUSION = /* glsl */ `
  ${DEPTH}
  uniform vec2 uProj;
  uniform vec2 uTexel;
  uniform float uAspect;
  varying vec2 vUv;
  vec3 at(vec2 uv) {
    float w = metres(uv);
    return vec3((uv * 2.0 - 1.0) / uProj * w, -w);
  }
  void main() {
    if (texture2D(tDepth, vUv).x > 0.9999) { gl_FragColor = vec4(1.0); return; }
    vec3 p = at(vUv);
    vec3 l = p - at(vUv - vec2(uTexel.x, 0.0)), r = at(vUv + vec2(uTexel.x, 0.0)) - p;
    vec3 d = p - at(vUv - vec2(0.0, uTexel.y)), u = at(vUv + vec2(0.0, uTexel.y)) - p;
    vec3 cr = cross(abs(l.z) < abs(r.z) ? l : r, abs(d.z) < abs(u.z) ? d : u);
    float crLen = length(cr);
    if (crLen < 1e-6) { gl_FragColor = vec4(1.0); return; }
    vec3 n = cr / crLen;
    float dist = -p.z;
    // wider from further off, so it still reads in the campus overview
    float radius = clamp(dist * 0.022, 1.1, 9.0);
    float reach = radius * uProj.y / dist * 0.5;
    float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) * 6.2831853;
    float shut = 0.0;
    for (int i = 0; i < 8; i++) {
      float angle = turn + float(i) * 2.3999632;
      vec2 offset = vec2(cos(angle) / uAspect, sin(angle)) * sqrt((float(i) + 0.5) / 8.0) * reach;
      vec3 v = at(vUv + offset) - p;
      float len = length(v) + 1e-4;
      shut += max(dot(n, v / len) - 0.22, 0.0) * (1.0 - smoothstep(radius * 0.8, radius * 2.2, len));
    }
    // Fade false self-occlusion stripes on grazing-angle flat ground (prevents iOS Metal scanlines).
    float grazing = smoothstep(0.08, 0.28, abs(n.z));
    float open = 1.0 - clamp(shut / 8.0 * 2.6 * grazing, 0.0, 0.72);
    gl_FragColor = vec4(mix(open, 1.0, smoothstep(700.0, 1600.0, dist)));
  }
`;

const BRIGHT = /* glsl */ `
  uniform sampler2D tColor;
  uniform vec2 uTexel;
  uniform float uThreshold;
  varying vec2 vUv;
  void main() {
    vec3 sum = vec3(0.0);
    for (int i = 0; i < 4; i++) {
      vec2 o = vec2(i == 0 || i == 2 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0) * uTexel;
      vec3 c = min(texture2D(tColor, vUv + o).rgb, vec3(8.0));
      float peak = max(c.r, max(c.g, c.b));
      sum += c * max(peak - uThreshold, 0.0) / max(peak, 1e-4);
    }
    gl_FragColor = vec4(sum * 0.25, 1.0);
  }
`;

const DOWN = /* glsl */ `
  uniform sampler2D tColor;
  uniform vec2 uTexel;
  varying vec2 vUv;
  void main() {
    vec3 sum = texture2D(tColor, vUv).rgb * 4.0;
    for (int i = 0; i < 4; i++) {
      vec2 o = vec2(i == 0 || i == 2 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0) * uTexel;
      sum += texture2D(tColor, vUv + o).rgb;
    }
    gl_FragColor = vec4(sum / 8.0, 1.0);
  }
`;

// Keep the same tone mapping and colour during motion, without the occlusion and bloom passes.
const GRADE = /* glsl */ `
    gl_FragColor = vec4(color, 1.0);
    #include <tonemapping_fragment>
    vec3 c = gl_FragColor.rgb;
    float grey = dot(c, vec3(0.2126, 0.7152, 0.0722));
    c = mix(vec3(grey), c, 1.10);
    c = mix(c, c * c * (3.0 - 2.0 * c), 0.16); // a touch of contrast
    vec2 off = (vUv - 0.5) * vec2(1.15, 1.0);
    c *= 1.0 - 0.20 * smoothstep(0.16, 0.62, dot(off, off));
    gl_FragColor.rgb = clamp(c, 0.0, 1.0);
    #include <colorspace_fragment>
`;

const FXAA = /* glsl */ `
  float fxaaLuma(vec3 rgb) {
    vec3 mapped = rgb / (vec3(1.0) + max(rgb, vec3(0.0)));
    return dot(mapped, vec3(0.299, 0.587, 0.114));
  }
  vec3 sampleFxaa(sampler2D tex, vec2 uv, vec2 texel) {
    vec3 rgbM  = texture2D(tex, uv).rgb;
    vec3 rgbNW = texture2D(tex, uv + vec2(-1.0, -1.0) * texel).rgb;
    vec3 rgbNE = texture2D(tex, uv + vec2( 1.0, -1.0) * texel).rgb;
    vec3 rgbSW = texture2D(tex, uv + vec2(-1.0,  1.0) * texel).rgb;
    vec3 rgbSE = texture2D(tex, uv + vec2( 1.0,  1.0) * texel).rgb;
    float lumaM  = fxaaLuma(rgbM);
    float lumaNW = fxaaLuma(rgbNW);
    float lumaNE = fxaaLuma(rgbNE);
    float lumaSW = fxaaLuma(rgbSW);
    float lumaSE = fxaaLuma(rgbSE);
    float lumaMin = min(lumaM, min(min(lumaNW, lumaNE), min(lumaSW, lumaSE)));
    float lumaMax = max(lumaM, max(max(lumaNW, lumaNE), max(lumaSW, lumaSE)));
    float range = lumaMax - lumaMin;
    if (range < max(0.0312, lumaMax * 0.125)) return rgbM;
    vec2 dir = vec2(
      -((lumaNW + lumaNE) - (lumaSW + lumaSE)),
       ((lumaNW + lumaSW) - (lumaNE + lumaSE))
    );
    float dirReduce = max((lumaNW + lumaNE + lumaSW + lumaSE) * 0.03125, 0.0078125);
    float rcpDirMin = 1.0 / (min(abs(dir.x), abs(dir.y)) + dirReduce);
    dir = clamp(dir * rcpDirMin, vec2(-8.0), vec2(8.0)) * texel;
    vec3 rgbA = 0.5 * (
      texture2D(tex, uv + dir * (1.0 / 3.0 - 0.5)).rgb +
      texture2D(tex, uv + dir * (2.0 / 3.0 - 0.5)).rgb
    );
    vec3 rgbB = rgbA * 0.5 + 0.25 * (
      texture2D(tex, uv + dir * -0.5).rgb +
      texture2D(tex, uv + dir *  0.5).rgb
    );
    float lumaB = fxaaLuma(rgbB);
    return (lumaB < lumaMin || lumaB > lumaMax) ? rgbA : rgbB;
  }
`;

const MOTION = /* glsl */ `
  uniform sampler2D tColor;
  uniform vec2 uTexel;
  varying vec2 vUv;
  ${FXAA}
  void main() {
    vec3 color = sampleFxaa(tColor, vUv, uTexel);
    ${GRADE}
  }
`;

const COMPOSITE = /* glsl */ `
  ${DEPTH}
  ${FXAA}
  uniform sampler2D tColor;
  uniform sampler2D tOcclusion;
  uniform sampler2D tBloom0;
  uniform sampler2D tBloom1;
  uniform sampler2D tBloom2;
  uniform vec2 uTexel;
  uniform vec2 uColorTexel;
  uniform float uBloom;
  varying vec2 vUv;
  void main() {
    vec3 color = sampleFxaa(tColor, vUv, uColorTexel);
    // smooth the occlusion without letting it bleed across edges (5-tap bilateral cross)
    float w = metres(vUv);
    float invScale = 1.0 / max(w * 0.01, 0.3);
    float sum = texture2D(tOcclusion, vUv).r;
    float total = 1.0;
    for (int i = 0; i < 4; i++) {
      vec2 stepUv = vec2(i == 0 || i == 2 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0) * uTexel;
      vec2 uv = vUv + stepUv;
      float fit = 1.0 / (0.02 + abs(metres(uv) - w) * invScale);
      sum += texture2D(tOcclusion, uv).r * fit;
      total += fit;
    }
    float open = sum / total;
    float lum = dot(color, vec3(0.2126, 0.7152, 0.0722));
    open = mix(open, 1.0, smoothstep(0.7, 1.6, lum)); // lamps and lit windows are not shaded
    color *= mix(vec3(0.20, 0.24, 0.34), vec3(1.0), open);

    color += (texture2D(tBloom0, vUv).rgb * 0.65 + texture2D(tBloom1, vUv).rgb * 0.9
      + texture2D(tBloom2, vUv).rgb * 1.15) * uBloom;

    ${GRADE}
  }
`;

function pass(fragmentShader: string, uniforms: Record<string, THREE.IUniform>): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({ vertexShader: VERTEX, fragmentShader, uniforms, depthTest: false, depthWrite: false });
}

function makePipeline(isWebGL2: boolean) {
  const colorOptions = { type: THREE.HalfFloatType, depthBuffer: false } as const;
  // A separate motion target avoids resizing the full pipeline on every drag.
  const motionTarget = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
  const motion = pass(MOTION, {
    tColor: { value: motionTarget.texture },
    uTexel: { value: new THREE.Vector2() },
  });
  // Avoid MSAA renderbuffer + DepthTexture: ANGLE D3D11 depth resolve via blitFramebuffer stalls laptop GPUs.
  const sceneTarget = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
  sceneTarget.depthTexture = new THREE.DepthTexture(
    1,
    1,
    isWebGL2 ? THREE.FloatType : THREE.UnsignedIntType,
  );
  const occlusionTarget = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false });
  const bloomTargets = Array.from({ length: BLOOM_LEVELS }, () => new THREE.WebGLRenderTarget(1, 1, colorOptions));

  const depth = { tDepth: { value: sceneTarget.depthTexture }, uLogFar: { value: 1 } };
  const occlusion = pass(OCCLUSION, {
    ...depth, uProj: { value: new THREE.Vector2() }, uTexel: { value: new THREE.Vector2() }, uAspect: { value: 1 },
  });
  const bright = pass(BRIGHT, {
    tColor: { value: sceneTarget.texture }, uTexel: { value: new THREE.Vector2() }, uThreshold: { value: 1 },
  });
  const down = pass(DOWN, { tColor: { value: null }, uTexel: { value: new THREE.Vector2() } });
  const composite = pass(COMPOSITE, {
    ...depth,
    tColor: { value: sceneTarget.texture },
    tOcclusion: { value: occlusionTarget.texture },
    tBloom0: { value: bloomTargets[0].texture },
    tBloom1: { value: bloomTargets[1].texture },
    tBloom2: { value: bloomTargets[2].texture },
    uTexel: { value: new THREE.Vector2() },
    uColorTexel: { value: new THREE.Vector2() },
    uBloom: { value: 0.2 },
  });

  const geometry = new THREE.PlaneGeometry(2, 2);
  const quad = new THREE.Mesh(geometry, composite);
  quad.frustumCulled = false;
  const stage = new THREE.Scene();
  stage.add(quad);
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const size = new THREE.Vector2();
  let width = 0;
  let height = 0;
  let motionWidth = 0;
  let motionHeight = 0;

  return {
    render(gl: THREE.WebGLRenderer, scene: THREE.Scene, view: THREE.PerspectiveCamera, nightFactor: number, lightweight: boolean) {
      gl.getDrawingBufferSize(size);
      if (lightweight) {
        if (size.x !== motionWidth || size.y !== motionHeight) {
          motionWidth = size.x;
          motionHeight = size.y;
          motionTarget.setSize(motionWidth, motionHeight);
        }
        motion.uniforms.uTexel.value.set(1 / motionWidth, 1 / motionHeight);
        gl.setRenderTarget(motionTarget);
        gl.render(scene, view);
        quad.material = motion;
        gl.setRenderTarget(null);
        gl.render(stage, camera);
        return;
      }
      if (size.x !== width || size.y !== height) {
        width = size.x;
        height = size.y;
        sceneTarget.setSize(width, height);
        occlusionTarget.setSize(Math.ceil(width / 2), Math.ceil(height / 2));
        bloomTargets.forEach((t, i) => t.setSize(Math.ceil(width / 2 ** (i + 2)), Math.ceil(height / 2 ** (i + 2))));
      }
      const draw = (material: THREE.ShaderMaterial, target: THREE.WebGLRenderTarget | null) => {
        quad.material = material;
        gl.setRenderTarget(target);
        gl.render(stage, camera);
      };

      gl.setRenderTarget(sceneTarget);
      gl.render(scene, view);

      depth.uLogFar.value = Math.log2(view.far + 1);
      occlusion.uniforms.uProj.value.set(view.projectionMatrix.elements[0], view.projectionMatrix.elements[5]);
      occlusion.uniforms.uTexel.value.set(1 / width, 1 / height);
      occlusion.uniforms.uAspect.value = width / height;
      draw(occlusion, occlusionTarget);

      bright.uniforms.uTexel.value.set(1 / width, 1 / height);
      bright.uniforms.uThreshold.value = THREE.MathUtils.lerp(1.25, 0.55, nightFactor);
      draw(bright, bloomTargets[0]);
      for (let i = 1; i < BLOOM_LEVELS; i++) {
        const from = bloomTargets[i - 1];
        down.uniforms.tColor.value = from.texture;
        down.uniforms.uTexel.value.set(1 / from.width, 1 / from.height);
        draw(down, bloomTargets[i]);
      }

      composite.uniforms.uTexel.value.set(1 / occlusionTarget.width, 1 / occlusionTarget.height);
      composite.uniforms.uColorTexel.value.set(1 / width, 1 / height);
      composite.uniforms.uBloom.value = THREE.MathUtils.lerp(0.14, 0.55, nightFactor);
      draw(composite, null);
    },
    dispose() {
      sceneTarget.depthTexture?.dispose();
      [sceneTarget, motionTarget, occlusionTarget, ...bloomTargets].forEach((t) => t.dispose());
      [occlusion, bright, down, composite, motion].forEach((m) => m.dispose());
      geometry.dispose();
    },
  };
}

interface PostEffectsProps {
  nightFactor: number;
  lightweight: boolean;
}

export default function PostEffects(props: PostEffectsProps) {
  const supported = useThree(({ gl }) => supportsHalfFloatTargets(gl));
  return supported ? <EffectsRenderer {...props} /> : null;
}

function EffectsRenderer({ nightFactor, lightweight }: PostEffectsProps) {
  const isWebGL2 = useThree(({ gl }) => gl.capabilities.isWebGL2);
  const pipeline = useMemo(() => makePipeline(isWebGL2), [isWebGL2]);
  useEffect(() => () => pipeline.dispose(), [pipeline]);
  // a priority above zero tells the canvas that drawing the frame is now our job
  useFrame((state) => {
    pipeline.render(state.gl, state.scene, state.camera as THREE.PerspectiveCamera, nightFactor, lightweight);
  }, 1);
  return null;
}
