import * as THREE from "three";

/** Shared clock and strengths for the ambient shader effects (no per-material bookkeeping). */
export const ambientUniforms = {
  uAmbientTime: { value: 0 },
  uCloudStrength: { value: 0 },
};

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

/** Crowns of instanced trees lean gently in the wind. */
export function swayShader(shader: Shader): void {
  shader.uniforms.uAmbientTime = ambientUniforms.uAmbientTime;
  shader.vertexShader = shader.vertexShader
    .replace("#include <common>", "#include <common>\nuniform float uAmbientTime;")
    .replace(
      "#include <begin_vertex>",
      `#include <begin_vertex>
      #ifdef USE_INSTANCING
        float swayPhase = instanceMatrix[3].x * 0.11 + instanceMatrix[3].z * 0.07;
        float swayBend = max(position.y - 2.0, 0.0) * 0.045;
        transformed.x += sin(uAmbientTime * 1.4 + swayPhase) * swayBend;
        transformed.z += cos(uAmbientTime * 1.1 + swayPhase) * swayBend * 0.6;
      #endif`,
    );
}

/** Soft cloud shadows drifting over the ground and roads. */
export function cloudShadowShader(shader: Shader): void {
  shader.uniforms.uAmbientTime = ambientUniforms.uAmbientTime;
  shader.uniforms.uCloudStrength = ambientUniforms.uCloudStrength;
  shader.vertexShader = shader.vertexShader
    .replace("#include <common>", "#include <common>\nvarying vec2 vCloudPos;")
    .replace(
      "#include <begin_vertex>",
      "#include <begin_vertex>\nvCloudPos = (modelMatrix * vec4(transformed, 1.0)).xz;",
    );
  shader.fragmentShader = shader.fragmentShader
    .replace(
      "#include <common>",
      `#include <common>
      uniform float uAmbientTime;
      uniform float uCloudStrength;
      varying vec2 vCloudPos;
      float cloudHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float cloudNoise(vec2 p) {
        vec2 i = floor(p), f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        return mix(mix(cloudHash(i), cloudHash(i + vec2(1.0, 0.0)), f.x),
                   mix(cloudHash(i + vec2(0.0, 1.0)), cloudHash(i + vec2(1.0)), f.x), f.y);
      }`,
    )
    .replace(
      "#include <color_fragment>",
      `#include <color_fragment>
      if (uCloudStrength > 0.0) {
        vec2 cloudUv = (vCloudPos + vec2(uAmbientTime * 7.0, uAmbientTime * 3.0)) / 190.0;
        float cloud = cloudNoise(cloudUv) * 0.7 + cloudNoise(cloudUv * 2.3) * 0.3;
        diffuseColor.rgb *= 1.0 - uCloudStrength * smoothstep(0.48, 0.72, cloud);
      }`,
    );
}
