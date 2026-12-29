import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/**
 * Coconut and royal palms for instancing. Every frond is one continuous ribbon that starts at the top of the
 * trunk, so nothing can float. The trunk carries its own colours; the fronds are tinted per tree.
 */

export interface PalmGeometry {
  trunk: THREE.BufferGeometry;
  crown: THREE.BufferGeometry;
}

type Vec = [number, number, number];

/** A frond: how far it reaches, how it rises then droops, half width, and a colour tint. */
interface Frond {
  angle: number;
  length: number;
  rise: number;
  droop: number;
  width: number;
  tint: Vec;
}

function fromTriangles(positions: number[], colors: number[]): THREE.BufferGeometry {
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geom.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geom.computeVertexNormals();
  return geom;
}

function buildCrown(at: Vec, fronds: Frond[], stations: number): THREE.BufferGeometry {
  const positions: number[] = [];
  const colors: number[] = [];
  for (const f of fronds) {
    const dir: Vec = [Math.sin(f.angle), 0, Math.cos(f.angle)];
    const side: Vec = [Math.cos(f.angle), 0, -Math.sin(f.angle)];
    const rows = Array.from({ length: stations + 1 }, (_, i) => {
      const t = i / stations;
      const reach = f.length * t;
      const lift = f.rise * t - f.droop * t * t;
      // leaflets: wide and narrow by turns gives a ragged edge; the tip closes to a point
      const jag = i % 2 === 0 ? 0.62 : 1;
      const half = i === stations ? 0 : f.width * Math.sin(Math.PI * (0.1 + 0.8 * t)) * jag;
      const mid: Vec = [at[0] + dir[0] * reach, at[1] + lift, at[2] + dir[2] * reach];
      const edge = (s: number): Vec => [mid[0] + side[0] * half * s, mid[1] - half * 0.55, mid[2] + side[2] * half * s];
      const light = 0.72 + 0.5 * t;
      return { mid, left: edge(-1), right: edge(1), light };
    });
    for (let i = 0; i < stations; i++) {
      const a = rows[i];
      const b = rows[i + 1];
      const near = (p: Vec) => [p, a.light] as const;
      const far = (p: Vec) => [p, b.light] as const;
      // wound so the top of the frond is the front face
      const triangles = [
        near(a.mid), near(a.left), far(b.left),
        near(a.mid), far(b.left), far(b.mid),
        near(a.mid), far(b.right), near(a.right),
        near(a.mid), far(b.mid), far(b.right),
      ];
      for (const [p, light] of triangles) {
        positions.push(...p);
        colors.push(f.tint[0] * light, f.tint[1] * light, f.tint[2] * light);
      }
    }
  }
  return fromTriangles(positions, colors);
}

/** A tube through `spine`, with the radius and colour chosen by how far up it is (0 to 1). */
function buildStem(
  spine: Vec[],
  sides: number,
  rings: number,
  radius: (t: number) => number,
  colour: (ring: number, t: number) => string,
): THREE.BufferGeometry {
  const curve = new THREE.CatmullRomCurve3(spine.map((p) => new THREE.Vector3(...p)));
  const positions: number[] = [];
  const colors: number[] = [];
  const tint = new THREE.Color();
  const loop = (t: number) => {
    const centre = curve.getPoint(t);
    const r = radius(t);
    return Array.from({ length: sides }, (_, k) => {
      const a = (Math.PI * 2 * k) / sides;
      return [centre.x + Math.cos(a) * r, centre.y, centre.z + Math.sin(a) * r] as Vec;
    });
  };
  for (let i = 0; i < rings; i++) {
    const low = loop(i / rings);
    const high = loop((i + 1) / rings);
    tint.set(colour(i, i / rings));
    for (let k = 0; k < sides; k++) {
      const j = (k + 1) % sides;
      for (const p of [low[k], high[j], low[j], low[k], high[k], high[j]]) {
        positions.push(...p);
        colors.push(tint.r, tint.g, tint.b);
      }
    }
  }
  return fromTriangles(positions, colors);
}

function coconuts(at: Vec): THREE.BufferGeometry[] {
  const tint = new THREE.Color();
  return Array.from({ length: 5 }, (_, i) => {
    const a = (Math.PI * 2 * i) / 5 + 0.4;
    const ball = new THREE.IcosahedronGeometry(0.24, 0);
    ball.translate(at[0] + Math.cos(a) * 0.27, at[1] - 0.3 - (i % 2) * 0.16, at[2] + Math.sin(a) * 0.27);
    ball.deleteAttribute("uv");
    tint.set(i % 2 ? "#7E8B2C" : "#A0872F");
    const count = ball.getAttribute("position").count;
    const colors = new Float32Array(count * 3);
    for (let v = 0; v < count; v++) colors.set([tint.r, tint.g, tint.b], v * 3);
    ball.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    return ball;
  });
}

const GREEN: Vec = [1, 1, 1];
const YOUNG: Vec = [1.18, 1.2, 0.85];
const OLD: Vec = [1.22, 0.98, 0.55];

function ringOfFronds(count: number, offset: number, shape: Omit<Frond, "angle">): Frond[] {
  return Array.from({ length: count }, (_, i) => ({
    ...shape,
    angle: offset + (Math.PI * 2 * i) / count + (i % 2) * 0.16,
    length: shape.length * (i % 2 ? 0.9 : 1.05),
  }));
}

export type PalmDetail = "full" | "medium" | "far";

/** Leaning coconut palm, about 8 m, with coconuts under the crown on close/medium detail. */
export function buildCoconutPalm(detail: PalmDetail | boolean): PalmGeometry {
  const mode: PalmDetail = typeof detail === "boolean" ? (detail ? "full" : "medium") : detail;
  const full = mode === "full";
  const far = mode === "far";
  const top: Vec = [0.75, 7.9, 0];
  const stem = buildStem(
    [[0, 0, 0], [0.06, 2.6, 0], [0.3, 5.4, 0], top],
    full ? 7 : far ? 3 : 5,
    full ? 11 : far ? 2 : 8,
    (t) => (t < 0.08 ? 0.36 - t * 1.1 : 0.27 - 0.11 * t),
    (ring) => (ring % 2 ? "#8A6E4E" : "#A2855F"),
  );
  const nuts = far ? [] : coconuts(top);
  const trunk = mergeGeometries([stem, ...nuts], false);
  [stem, ...nuts].forEach((g) => g.dispose());
  const fronds = far
    ? ringOfFronds(4, 0.4, { length: 3.7, rise: 2.3, droop: 2.9, width: 0.92, tint: GREEN })
    : [
        ...ringOfFronds(full ? 4 : 3, 0.3, { length: 2.7, rise: 3.0, droop: 1.5, width: 0.55, tint: YOUNG }),
        ...ringOfFronds(full ? 6 : 4, 0.9, { length: 3.9, rise: 2.3, droop: 3.0, width: 0.75, tint: GREEN }),
        ...ringOfFronds(full ? 4 : 3, 0.1, { length: 3.3, rise: 0.6, droop: 2.9, width: 0.62, tint: OLD }),
      ];
  return { trunk, crown: buildCrown(top, fronds, full ? 9 : far ? 2 : 6) };
}

/** Straight royal palm with a smooth pale trunk and a green crownshaft, as lines the AB-1 avenue. */
export function buildRoyalPalm(detail: PalmDetail | boolean): PalmGeometry {
  const mode: PalmDetail = typeof detail === "boolean" ? (detail ? "full" : "medium") : detail;
  const full = mode === "full";
  const far = mode === "far";
  const neck: Vec = [0, 7.8, 0];
  const top: Vec = [0, 9.3, 0];
  const sides = full ? 8 : far ? 3 : 6;
  const stem = buildStem(
    [[0, 0, 0], [0, 3.9, 0], neck],
    sides,
    full ? 9 : far ? 2 : 6,
    (t) => 0.3 + 0.1 * Math.sin(Math.PI * Math.min(1, t * 1.5)) - 0.08 * t,
    (ring) => (ring % 2 ? "#B7B2A8" : "#C4BFB4"),
  );
  const shaft = buildStem([neck, [0, 8.6, 0], top], sides, far ? 1 : 3, (t) => 0.25 - 0.13 * t, () => "#6E9E3C");
  const trunk = mergeGeometries([stem, shaft], false);
  stem.dispose();
  shaft.dispose();
  const fronds = far
    ? ringOfFronds(4, 0.2, { length: 3.7, rise: 2.2, droop: 3.0, width: 0.95, tint: GREEN })
    : [
        ...ringOfFronds(full ? 4 : 3, 0.5, { length: 2.9, rise: 2.8, droop: 1.4, width: 0.6, tint: YOUNG }),
        ...ringOfFronds(full ? 8 : 6, 0.0, { length: 3.8, rise: 2.0, droop: 3.3, width: 0.8, tint: GREEN }),
      ];
  return { trunk, crown: buildCrown(top, fronds, full ? 9 : far ? 2 : 6) };
}
