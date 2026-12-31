import * as THREE from "three";
import { cloudShadowShader } from "@/lib/ambient";
import type { InspectableFeature, TreesData } from "@/types/campus";

/**
 * Ground richness computed in the browser, so it adds nothing to the download:
 * soft contact shadows around every building and under every tree, plus mottled grass, dry earth and forest.
 */

const blank = new THREE.DataTexture(new Uint8Array(4), 1, 1);
blank.needsUpdate = true;

const groundUniforms = {
  uContact: { value: blank as THREE.Texture },
  /** minX, minZ, width, depth of the area the contact texture covers */
  uContactArea: { value: new THREE.Vector4(0, 0, 1, 1) },
  uGroundDetail: { value: 1 },
};

export function setGroundDetailEnabled(enabled: boolean): void {
  groundUniforms.uGroundDetail.value = enabled ? 1 : 0;
}

/** Paint the contact-shadow map. Returns it so the caller can dispose it. */
export function paintContactShadows(
  inspectables: InspectableFeature[],
  treesData: TreesData | null,
  size: number,
): THREE.Texture | null {
  const rings = inspectables
    .filter((item) => item.kind === "building" && item.heightM >= 3 && (item.footprintXZ?.length ?? 0) > 2)
    .map((item) => item.footprintXZ as Array<[number, number]>);
  if (rings.length === 0) {
    return null;
  }
  let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
  const grow = (x: number, z: number) => {
    minX = Math.min(minX, x);
    maxX = Math.max(maxX, x);
    minZ = Math.min(minZ, z);
    maxZ = Math.max(maxZ, z);
  };
  rings.forEach((ring) => ring.forEach(([x, z]) => grow(x, z)));
  (treesData?.trees ?? []).forEach((t) => grow(t[0], t[2]));
  minX -= 20;
  minZ -= 20;
  maxX += 20;
  maxZ += 20;

  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    return null;
  }
  const sx = size / (maxX - minX);
  const sz = size / (maxZ - minZ);
  const px = (x: number) => (x - minX) * sx;
  const pz = (z: number) => (z - minZ) * sz;

  // one soft dot, stamped under every tree
  const dot = document.createElement("canvas");
  dot.width = dot.height = 64;
  const dotCtx = dot.getContext("2d");
  if (dotCtx) {
    const fade = dotCtx.createRadialGradient(32, 32, 2, 32, 32, 32);
    fade.addColorStop(0, "rgba(0,0,0,0.62)");
    fade.addColorStop(0.55, "rgba(0,0,0,0.36)");
    fade.addColorStop(1, "rgba(0,0,0,0)");
    dotCtx.fillStyle = fade;
    dotCtx.fillRect(0, 0, 64, 64);
    for (const tree of treesData?.trees ?? []) {
      const radius = [2.6, 4.2, 1.5][tree[5]] * tree[3];
      ctx.drawImage(dot, px(tree[0] - radius), pz(tree[2] - radius), 2 * radius * sx, 2 * radius * sz);
    }
  }

  // Wall bases: the outline only (so courtyards stay lit), drawn off-canvas and seen through its blurred
  // shadow, which every browser supports.
  const away = size * 2;
  ctx.shadowOffsetX = away;
  ctx.strokeStyle = "#000";
  ctx.lineJoin = "round";
  for (const [widthM, blurM, alpha] of [[9, 11, 0.55], [3, 3, 0.6]]) {
    ctx.lineWidth = widthM * sx;
    ctx.shadowBlur = blurM * sx;
    ctx.shadowColor = `rgba(0,0,0,${alpha})`;
    for (const ring of rings) {
      ctx.beginPath();
      ring.forEach(([x, z], i) => (i === 0 ? ctx.moveTo(px(x) - away, pz(z)) : ctx.lineTo(px(x) - away, pz(z))));
      ctx.closePath();
      ctx.stroke();
    }
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.flipY = false;
  texture.anisotropy = 8;
  groundUniforms.uContact.value = texture;
  groundUniforms.uContactArea.value.set(minX, minZ, maxX - minX, maxZ - minZ);
  return texture;
}

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

function addGround(shader: Shader, mottle: boolean): void {
  cloudShadowShader(shader);
  shader.uniforms.uContact = groundUniforms.uContact;
  shader.uniforms.uContactArea = groundUniforms.uContactArea;
  shader.uniforms.uGroundDetail = groundUniforms.uGroundDetail;
  shader.vertexShader = shader.vertexShader
    .replace("#include <common>", "#include <common>\nvarying vec3 vGroundPos;")
    .replace(
      "#include <begin_vertex>",
      "#include <begin_vertex>\nvGroundPos = (modelMatrix * vec4(transformed, 1.0)).xyz;",
    );
  const grass = mottle
    ? `
      {
        vec2 p = vGroundPos.xz;
        float pPixel = length(fwidth(p));
        vec3 hillGradX = dFdx(vGroundPos);
        vec3 hillGradY = dFdy(vGroundPos);
        if (uGroundDetail > 0.5) {
        float green = smoothstep(0.0, 0.035, diffuseColor.g - diffuseColor.r);
        float broad = cloudNoise(p / 92.0) * 0.65 + cloudNoise(p / 31.0) * 0.35;
        float patchy = cloudNoise(p / 23.0 + 41.0) * 0.7 + cloudNoise(p / 7.0) * 0.3;
        float grain = cloudNoise(p / 2.1) - 0.5;
        float near = 1.0 - smoothstep(0.35, 1.4, pPixel);
        vec3 meadow = mix(diffuseColor.rgb, vec3(0.175, 0.265, 0.060), 0.45);
        meadow = mix(meadow, vec3(0.330, 0.290, 0.085), smoothstep(0.48, 0.72, broad));
        meadow = mix(meadow, vec3(0.360, 0.215, 0.100), smoothstep(0.62, 0.78, patchy) * 0.85);
        meadow = mix(meadow, vec3(0.075, 0.150, 0.035), smoothstep(0.52, 0.30, broad) * 0.55);
        if (near > 0.01) {
          meadow *= 1.0 + (cloudNoise(p / 9.0) - 0.5) * 0.28 + grain * 0.30 * near;
        }
        // tufts and blades once the camera is close enough to tell them apart
        float tuft = 1.0 - smoothstep(0.12, 0.6, pPixel);
        if (tuft > 0.01) {
          meadow *= 1.0 + ((cloudNoise(p * 1.4 + 9.0) - 0.5) * 0.42 + (cloudNoise(p * 4.6) - 0.5) * 0.50) * tuft;
        }
        float hill = smoothstep(34.0, 90.0, vGroundPos.y);
        if (hill > 0.01) {
          vec3 forest = mix(vec3(0.018, 0.055, 0.022), vec3(0.050, 0.100, 0.035), cloudNoise(p / 47.0));
          forest *= 1.0 + (cloudNoise(p / 13.0) - 0.5) * 0.5;
          // canopy clumps, spurs and gullies, and rock where the slope is too steep for trees
          float nearForest = 1.0 - smoothstep(1.5, 6.0, pPixel);
          if (nearForest > 0.01) {
            float clump = cloudNoise(p / 7.0) * 0.6 + cloudNoise(p / 3.2 + 17.0) * 0.4;
            forest *= mix(1.0, 0.35 + 1.45 * clump, nearForest);
          }
          float gully = 1.0 - abs(cloudNoise(p / 61.0 + 7.0) * 2.0 - 1.0);
          forest *= 1.18 - 0.55 * gully * gully;
          if (vGroundPos.y > 70.0) {
            float steep = 1.0 - abs(normalize(cross(hillGradX, hillGradY)).y);
            float crag = smoothstep(0.20, 0.42, steep + (cloudNoise(p / 29.0) - 0.5) * 0.30);
            vec3 rock = vec3(0.150, 0.125, 0.105) * (0.65 + 0.70 * cloudNoise(vec2(p.x + p.y, vGroundPos.y * 4.0) / 11.0));
            forest = mix(forest, rock, crag * smoothstep(70.0, 150.0, vGroundPos.y));
          }
          diffuseColor.rgb = mix(mix(diffuseColor.rgb, meadow, green), forest, hill);
        } else {
          diffuseColor.rgb = mix(diffuseColor.rgb, meadow, green);
        }
        }
      }`
    : "";
  shader.fragmentShader = shader.fragmentShader
    .replace(
      "#include <common>",
      "#include <common>\nvarying vec3 vGroundPos;\nuniform sampler2D uContact;\nuniform vec4 uContactArea;\nuniform float uGroundDetail;",
    )
    .replace(
      "#include <color_fragment>",
      `#include <color_fragment>${grass}
      {
        vec2 uv = (vGroundPos.xz - uContactArea.xy) / uContactArea.zw;
        float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0);
        float shade = texture2D(uContact, uv).a * inside;
        diffuseColor.rgb *= mix(vec3(1.0), vec3(0.34, 0.39, 0.50), shade);
      }`,
    );
}

/** Terrain: mottled grass, earth and forest, with contact shadows. */
export const terrainShader = (shader: Shader): void => addGround(shader, true);
/** Roads, paths and yards: contact shadows only. */
export const pavingShader = (shader: Shader): void => addGround(shader, false);
