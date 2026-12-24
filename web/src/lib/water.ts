import * as THREE from "three";
import { ambientUniforms } from "@/lib/ambient";

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

/**
 * Campus water: soft bands and long pale lines that travel south, which is downstream for the AB-1 garden stream, and
 * a lighter sheen where it is seen at a low angle.
 */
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
        float t = uAmbientTime;
        // the whole pattern is carried along +z, with a slight meander so it does not look like a conveyor belt
        vec2 p = vec2(vWaterPos.x + sin(vWaterPos.z * 0.35) * 0.7, vWaterPos.z - t * 1.6);
        // broad soft bands, then thin lines several metres long drawn out along the current
        float swell = sin(p.x * 0.9 + sin(p.y * 0.4)) * sin(p.y * 0.7 + sin(t * 0.6));
        float line = smoothstep(0.82, 1.0, sin(p.x * 2.1 + sin(p.y * 0.6) * 1.8));
        float run = smoothstep(0.0, 0.9, sin(p.y * 0.55 + sin(p.x * 0.9) * 1.3));
        diffuseColor.rgb *= 1.0 + 0.09 * swell;
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.62, 0.80, 0.90), line * run * 0.42);
        float grazing = 1.0 - clamp(normalize(cameraPosition - vWaterPos).y, 0.0, 1.0);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.45, 0.66, 0.82), grazing * grazing * 0.55);
      }`,
    );
}
