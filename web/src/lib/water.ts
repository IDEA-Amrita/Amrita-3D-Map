import * as THREE from "three";
import { ambientUniforms } from "@/lib/ambient";

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

/** Garden water: slow ripples, thin glints and a lighter sheen where it is seen at a low angle. */
export function waterShader(shader: Shader): void {
  shader.uniforms.uAmbientTime = ambientUniforms.uAmbientTime;
  shader.vertexShader = shader.vertexShader
    .replace("#include <common>", "#include <common>\nvarying vec3 vWaterPos;")
    .replace(
      "#include <begin_vertex>",
      "#include <begin_vertex>\nvWaterPos = (modelMatrix * vec4(transformed, 1.0)).xyz;",
    );
  shader.fragmentShader = shader.fragmentShader
    .replace("#include <common>", "#include <common>\nvarying vec3 vWaterPos;\nuniform float uAmbientTime;")
    .replace(
      "#include <color_fragment>",
      `#include <color_fragment>
      {
        vec2 p = vWaterPos.xz;
        float t = uAmbientTime;
        float swell = sin(p.x * 1.7 + t * 1.1) * sin(p.y * 1.3 - t * 0.8);
        float chop = sin((p.x + p.y) * 3.1 - t * 1.9) * sin((p.x - p.y) * 2.3 + t * 1.4);
        diffuseColor.rgb *= 1.0 + 0.14 * swell + 0.08 * chop;
        float glint = smoothstep(0.72, 0.98, swell * 0.55 + chop * 0.6);
        float grazing = 1.0 - clamp(normalize(cameraPosition - vWaterPos).y, 0.0, 1.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.45, 0.66, 0.82), grazing * grazing * 0.55);
        diffuseColor.rgb += vec3(0.55, 0.66, 0.70) * glint * 0.45;
      }`,
    );
}
