/**
 * Surface texture computed in the browser. The campus model has flat colours and no UVs, so patterns are laid in
 * world space and chosen by each face's colour and slope: tiles on the red sloped roofs, plaster and rain streaks on
 * walls, brick courses on brick, grain on asphalt, grids on solar panels. Every pattern fades out before it is small
 * enough on screen to shimmer.
 */

import * as THREE from "three";

export type SurfaceKind = "built" | "road" | "glass";

const surfaceUniforms = {
  uSurfaceDetail: { value: 1 },
};

export function setSurfaceDetailEnabled(enabled: boolean): void {
  surfaceUniforms.uSurfaceDetail.value = enabled ? 1 : 0;
}

type Shader = Parameters<THREE.Material["onBeforeCompile"]>[0];

const HELPERS = /* glsl */ `
  varying vec3 vSurfPos;
  varying vec3 vSurfNormal;
  float surfHash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
  }
  float surfNoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(surfHash(i), surfHash(i + vec2(1.0, 0.0)), f.x),
               mix(surfHash(i + vec2(0.0, 1.0)), surfHash(i + vec2(1.0)), f.x), f.y);
  }
  /** A groove every whole number of x, about w wide. */
  float surfLine(float x, float w) { return smoothstep(w, 0.0, abs(fract(x - 0.5) - 0.5)); }
`;

/** Metres per pixel, the face's direction, and coordinates running along and up it. */
const FRAME = /* glsl */ `
  vec3 sp = vSurfPos;
  // the model's own normal: screen derivatives are too noisy far from the origin and speckle the patterns
  vec3 sn = normalize(vSurfNormal);
  float px = max(length(fwidth(sp)), 1e-4);
  float fine = 1.0 - smoothstep(0.05, 0.22, px);
  float mid = 1.0 - smoothstep(0.22, 0.75, px);
  float up = abs(sn.y);
  float flatLen = max(length(sn.xz), 1e-3);
  float along = dot(sp.xz, vec2(-sn.z, sn.x) / flatLen);
  float surfRough = -1.0;
`;

const BUILT = /* glsl */ `
  {
    vec3 c = diffuseColor.rgb;
    float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
    bool red = c.r > 0.12 && c.r > c.g * 1.75;
    bool panel = lum < 0.09 && c.b > c.r * 1.25 && up > 0.75;
    float shade = 1.0;
    if (panel) {
      // solar panels: cells, frames and a glassy face
      float frame = mid > 0.01 ? max(surfLine(sp.x / 1.05, 0.04), surfLine(sp.z / 1.7, 0.03)) : 0.0;
      float cells = fine > 0.01 ? max(surfLine(sp.x / 0.175, 0.07), surfLine(sp.z / 0.17, 0.07)) : 0.0;
      diffuseColor.rgb = mix(c * (1.0 - 0.25 * cells * fine), vec3(0.32, 0.35, 0.40), frame * mid);
      surfRough = mix(0.16, 0.5, frame * mid);
    } else if (red && up > 0.30 && up < 0.97) {
      // clay tiles in staggered courses down the slope
      if (mid > 0.01) {
        float row = sp.y / flatLen / 0.42;
        float col = along / 0.30 + 0.5 * mod(floor(row), 2.0);
        float tile = surfHash(vec2(floor(row), floor(col)));
        float lap = smoothstep(0.55, 1.0, fract(row));
        float barrel = abs(fract(col) - 0.5) * 2.0;
        shade *= mix(0.88, (1.03 - 0.46 * lap - 0.24 * barrel * barrel) * (0.82 + 0.36 * tile), mid);
        shade *= 0.86 + 0.22 * surfNoise(vec2(along, row * 0.4) * 0.45);
      } else {
        shade *= 0.88;
      }
    } else if (up < 0.35) {
      if (red && fine > 0.01) {
        // brickwork
        float course = sp.y / 0.22;
        float brick = along / 0.48 + 0.5 * mod(floor(course), 2.0);
        float joint = max(surfLine(course, 0.11), surfLine(brick, 0.05));
        shade *= mix(1.0, 0.86 + 0.28 * surfHash(vec2(floor(course), floor(brick))), fine);
        diffuseColor.rgb = mix(c, c * 0.5 + 0.22, joint * fine * 0.65);
      }
      // plaster grain, patchy weathering and rain streaks
      if (fine > 0.01) {
        shade *= 1.0 + (surfNoise(vec2(along, sp.y) * 7.0) - 0.5) * 0.16 * fine;
      }
      shade *= 0.93 + 0.13 * surfNoise(vec2(along, sp.y) * 0.23);
      float streak = smoothstep(0.52, 0.85, surfNoise(vec2(along * 1.9, sp.y * 0.13))) * smoothstep(0.25, 0.6, lum);
      shade *= 1.0 - 0.13 * streak * (0.4 + 0.6 * mid);
    } else if (c.g > c.r * 1.25 && c.g > c.b * 1.25) {
      // lawns: tufts and blades
      if (mid > 0.01) {
        shade *= 1.0 + (surfNoise(sp.xz / 1.3) - 0.5) * 0.30 * mid + (fine > 0.01 ? (surfNoise(sp.xz * 5.0) - 0.5) * 0.45 * fine : 0.0);
      }
    } else {
      // roofs, decks and yards: stains, grit and expansion joints (only on grey and cream, not on courts or earth)
      float paved = step(0.2, lum) * step(max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b)), 0.2 * c.r + 0.02);
      shade *= 0.88 + 0.22 * surfNoise(sp.xz / 4.3);
      if (mid > 0.01) {
        shade += (surfNoise(sp.xz / 0.9) - 0.5) * 0.10 * mid;
        shade *= 1.0 - 0.16 * max(surfLine(sp.x / 3.2, 0.014), surfLine(sp.z / 3.2, 0.014)) * mid * paved;
      }
      if (fine > 0.01) {
        shade *= 1.0 + (surfNoise(sp.xz * 8.0) - 0.5) * 0.18 * fine;
      }
    }
    diffuseColor.rgb *= shade;
  }
`;

const ROAD = /* glsl */ `
  {
    float lum = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
    float shade = 0.90 + 0.20 * surfNoise(sp.xz / 5.0);
    if (fine > 0.01) {
      shade *= 1.0 + (surfNoise(sp.xz * 9.0) - 0.5) * 0.42 * fine * step(lum, 0.2);
    }
    if (mid > 0.01) {
      shade *= 1.0 + (surfNoise(sp.xz / 0.7) - 0.5) * 0.16 * mid;
    }
    diffuseColor.rgb *= shade;
  }
`;

/** Window glass: reflects the sky, with rooms of slightly different tints. */
const GLASS = /* glsl */ `
  float room = surfHash(floor(vec2(along / 2.7, sp.y / 3.1)) + floor(sn.xz * 3.0 + 0.5));
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.10, 0.17, 0.25), 0.25 + 0.55 * room);
  surfRough = 0.05 + 0.12 * surfHash(vec2(room, 3.0));
`;

const BODY: Record<SurfaceKind, string> = { built: BUILT, road: ROAD, glass: GLASS };

function inject(shader: Shader, kind: SurfaceKind): void {
  shader.uniforms.uSurfaceDetail = surfaceUniforms.uSurfaceDetail;
  shader.vertexShader = shader.vertexShader
    .replace("#include <common>", "#include <common>\nvarying vec3 vSurfPos;\nvarying vec3 vSurfNormal;")
    .replace(
      "#include <begin_vertex>",
      `#include <begin_vertex>
      vSurfPos = (modelMatrix * vec4(transformed, 1.0)).xyz;
      vSurfNormal = mat3(modelMatrix) * objectNormal;`,
    );
  shader.fragmentShader = shader.fragmentShader
    .replace("#include <common>", `#include <common>\nuniform float uSurfaceDetail;\n${HELPERS}`)
    .replace(
      "#include <color_fragment>",
      `#include <color_fragment>\nfloat surfRough = -1.0;\nfloat room = 0.5;\nif (uSurfaceDetail > 0.5) {\n${FRAME.replace("float surfRough = -1.0;", "")}\n${BODY[kind].replace("float room =", "room =")}\n}`,
    )
    .replace(
      "#include <roughnessmap_fragment>",
      "#include <roughnessmap_fragment>\nif (surfRough >= 0.0) roughnessFactor = surfRough;",
    );
  if (kind === "glass") {
    shader.fragmentShader = shader.fragmentShader
      // some rooms are lit, some dim, some dark
      .replace(
        "#include <emissivemap_fragment>",
        "#include <emissivemap_fragment>\ntotalEmissiveRadiance *= room < 0.22 ? 0.06 : 0.35 + 1.15 * room;",
      )
      .replace(
        "#include <lights_fragment_maps>",
        `#include <lights_fragment_maps>
        #ifdef USE_ENVMAP
          radiance *= 2.6;
        #endif`,
      );
  }
}

/** Adds a surface texture on top of whatever the material's shader already does. Safe to call twice. */
export function addSurfaceDetail(material: THREE.Material, kind: SurfaceKind): void {
  if (material.userData.surface) return;
  material.userData.surface = kind;
  const before = material.onBeforeCompile;
  const key = Object.prototype.hasOwnProperty.call(material, "customProgramCacheKey")
    ? material.customProgramCacheKey()
    : "";
  material.onBeforeCompile = (shader, renderer) => {
    before.call(material, shader, renderer);
    inject(shader, kind);
  };
  material.customProgramCacheKey = () => `${key}|surface-${kind}`;
  if (kind === "glass" && material instanceof THREE.MeshStandardMaterial) {
    material.metalness = 0.55;
  }
  material.needsUpdate = true;
}

/** Leave the cached source meshes behind multi-draw batches untouched. */
export function detailSurfaces(model: THREE.Object3D): void {
  model.traverseVisible((object) => {
    const mesh = object as THREE.Mesh;
    if (!mesh.isMesh || /^(TERRAIN_|WATER_|TREES_)/.test(mesh.name)) return;
    for (const material of [mesh.material].flat()) {
      if (!(material instanceof THREE.MeshStandardMaterial) || material.transparent) continue;
      const kind: SurfaceKind = mesh.name.startsWith("STATIC_WindowGlass")
        ? "glass"
        : material.name === "MAT_RoadNetwork"
          ? "road"
          : "built";
      addSurfaceDetail(material, kind);
    }
  });
}
