import * as THREE from "three";

const GRID_N = 16;
const MIN_TRIS_FOR_GRID = 1200;

const _sphere = new THREE.Sphere();
const _sphereHit = new THREE.Vector3();
const _invMatrix = new THREE.Matrix4();
const _localRay = new THREE.Ray();
const _vA = new THREE.Vector3();
const _vB = new THREE.Vector3();
const _vC = new THREE.Vector3();
const _hitLocal = new THREE.Vector3();
const _hitWorld = new THREE.Vector3();
const _triNormal = new THREE.Vector3();

function readTriIndices(
  index: THREE.BufferAttribute | null,
  triIdx: number,
): [number, number, number] {
  const j = triIdx * 3;
  if (index) {
    return [index.getX(j), index.getX(j + 1), index.getX(j + 2)];
  }
  return [j, j + 1, j + 2];
}

/**
 * Build a 16x16 XZ spatial grid accelerator for large meshes so pointermove raycasts
 * test only the cells pierced by the ray instead of tens of thousands of triangles.
 */
export function buildGridRaycast(mesh: THREE.Mesh): THREE.Mesh["raycast"] {
  const geom = mesh.geometry;
  const pos = geom.getAttribute("position");
  if (!pos) {
    return THREE.Mesh.prototype.raycast;
  }
  const index = geom.getIndex();
  const vertCount = index ? index.count : pos.count;
  const triCount = Math.floor(vertCount / 3);
  if (triCount < MIN_TRIS_FOR_GRID) {
    return THREE.Mesh.prototype.raycast;
  }

  if (!geom.boundingBox) geom.computeBoundingBox();
  if (!geom.boundingSphere) geom.computeBoundingSphere();
  const box = geom.boundingBox!;
  const sphere = geom.boundingSphere!;

  const eps = 1e-3;
  const minX = box.min.x - eps;
  const minZ = box.min.z - eps;
  const spanX = Math.max(1e-3, box.max.x + eps - minX);
  const spanZ = Math.max(1e-3, box.max.z + eps - minZ);
  const cellW = spanX / GRID_N;
  const cellD = spanZ / GRID_N;

  // Map triangle index -> materialIndex for multi-material meshes (e.g. TERRAIN_Campus)
  let triMatIdx: Uint16Array | null = null;
  if (Array.isArray(mesh.material) && geom.groups.length > 0) {
    triMatIdx = new Uint16Array(triCount);
    for (const grp of geom.groups) {
      const tStart = Math.floor(grp.start / 3);
      const tEnd = Math.min(triCount, Math.ceil((grp.start + grp.count) / 3));
      const mIdx = grp.materialIndex ?? 0;
      for (let t = tStart; t < tEnd; t++) {
        triMatIdx[t] = mIdx;
      }
    }
  }

  const buckets: number[][] = Array.from({ length: GRID_N * GRID_N }, () => []);
  for (let t = 0; t < triCount; t++) {
    const [a, b, c] = readTriIndices(index, t);
    const ax = pos.getX(a), az = pos.getZ(a);
    const bx = pos.getX(b), bz = pos.getZ(b);
    const cx = pos.getX(c), cz = pos.getZ(c);
    const gx0 = Math.max(0, Math.min(GRID_N - 1, Math.floor((Math.min(ax, bx, cx) - minX) / cellW)));
    const gx1 = Math.max(0, Math.min(GRID_N - 1, Math.floor((Math.max(ax, bx, cx) - minX) / cellW)));
    const gz0 = Math.max(0, Math.min(GRID_N - 1, Math.floor((Math.min(az, bz, cz) - minZ) / cellD)));
    const gz1 = Math.max(0, Math.min(GRID_N - 1, Math.floor((Math.max(az, bz, cz) - minZ) / cellD)));
    for (let gz = gz0; gz <= gz1; gz++) {
      const row = gz * GRID_N;
      for (let gx = gx0; gx <= gx1; gx++) {
        buckets[row + gx].push(t);
      }
    }
  }

  const cellStart = new Uint32Array(GRID_N * GRID_N + 1);
  let totalEntries = 0;
  for (let i = 0; i < buckets.length; i++) {
    cellStart[i] = totalEntries;
    totalEntries += buckets[i].length;
  }
  cellStart[buckets.length] = totalEntries;
  const cellTris = new Uint32Array(totalEntries);
  for (let i = 0; i < buckets.length; i++) {
    cellTris.set(buckets[i], cellStart[i]);
  }

  const testedStamp = new Uint32Array(triCount);
  let stamp = 0;

  return function gridRaycast(
    this: THREE.Mesh,
    raycaster: THREE.Raycaster,
    intersects: THREE.Intersection[],
  ) {
    const material = this.material;
    if (!material) return;

    const matrixWorld = this.matrixWorld;
    _sphere.copy(sphere).applyMatrix4(matrixWorld);
    _localRay.copy(raycaster.ray).recast(raycaster.near);
    if (!_sphere.containsPoint(_localRay.origin)) {
      if (_localRay.intersectSphere(_sphere, _sphereHit) === null) return;
      if (_localRay.origin.distanceToSquared(_sphereHit) > (raycaster.far - raycaster.near) ** 2) return;
    }

    _invMatrix.copy(matrixWorld).invert();
    _localRay.copy(raycaster.ray).applyMatrix4(_invMatrix);

    // Slab intersection to get the exact local [tmin, tmax] segment inside boundingBox
    const ox = _localRay.origin.x, oy = _localRay.origin.y, oz = _localRay.origin.z;
    const dx = _localRay.direction.x, dy = _localRay.direction.y, dz = _localRay.direction.z;
    let tmin = 0;
    let tmax = Infinity;

    for (let axis = 0; axis < 3; axis++) {
      const o = axis === 0 ? ox : axis === 1 ? oy : oz;
      const d = axis === 0 ? dx : axis === 1 ? dy : dz;
      const bmin = axis === 0 ? box.min.x : axis === 1 ? box.min.y : box.min.z;
      const bmax = axis === 0 ? box.max.x : axis === 1 ? box.max.y : box.max.z;
      if (Math.abs(d) < 1e-10) {
        if (o < bmin || o > bmax) return;
      } else {
        const inv = 1 / d;
        let t0 = (bmin - o) * inv;
        let t1 = (bmax - o) * inv;
        if (t0 > t1) {
          const tmp = t0;
          t0 = t1;
          t1 = tmp;
        }
        tmin = Math.max(tmin, t0);
        tmax = Math.min(tmax, t1);
        if (tmax < tmin) return;
      }
    }

    // Step across the XZ grid cells pierced between tmin and tmax (2D DDA)
    const sx = ox + dx * tmin;
    const sz = oz + dz * tmin;
    const ex = ox + dx * tmax;
    const ez = oz + dz * tmax;

    let gx = Math.max(0, Math.min(GRID_N - 1, Math.floor((sx - minX) / cellW)));
    let gz = Math.max(0, Math.min(GRID_N - 1, Math.floor((sz - minZ) / cellD)));
    const endGx = Math.max(0, Math.min(GRID_N - 1, Math.floor((ex - minX) / cellW)));
    const endGz = Math.max(0, Math.min(GRID_N - 1, Math.floor((ez - minZ) / cellD)));

    const stepX = dx > 0 ? 1 : -1;
    const stepZ = dz > 0 ? 1 : -1;
    const tDeltaX = Math.abs(dx) > 1e-10 ? Math.abs(cellW / dx) : Infinity;
    const tDeltaZ = Math.abs(dz) > 1e-10 ? Math.abs(cellD / dz) : Infinity;
    let tMaxX =
      tDeltaX === Infinity
        ? Infinity
        : ((minX + (gx + (stepX > 0 ? 1 : 0)) * cellW - sx) / dx) + tmin;
    let tMaxZ =
      tDeltaZ === Infinity
        ? Infinity
        : ((minZ + (gz + (stepZ > 0 ? 1 : 0)) * cellD - sz) / dz) + tmin;

    stamp = (stamp + 1) >>> 0;
    if (stamp === 0) {
      testedStamp.fill(0);
      stamp = 1;
    }

    const isArrayMat = Array.isArray(material);
    const maxSteps = GRID_N * 2 + 2;

    for (let step = 0; step < maxSteps; step++) {
      const cellIdx = gz * GRID_N + gx;
      const start = cellStart[cellIdx];
      const end = cellStart[cellIdx + 1];

      for (let k = start; k < end; k++) {
        const triIdx = cellTris[k];
        if (testedStamp[triIdx] === stamp) continue;
        testedStamp[triIdx] = stamp;

        const mIdx = triMatIdx ? triMatIdx[triIdx] : 0;
        const mat = isArrayMat ? material[mIdx] : material;
        if (!mat || !mat.visible) continue;

        const [a, b, c] = readTriIndices(index, triIdx);
        _vA.fromBufferAttribute(pos, a);
        _vB.fromBufferAttribute(pos, b);
        _vC.fromBufferAttribute(pos, c);

        let hit: THREE.Vector3 | null = null;
        if (mat.side === THREE.BackSide) {
          hit = _localRay.intersectTriangle(_vA, _vC, _vB, true, _hitLocal);
        } else {
          hit = _localRay.intersectTriangle(_vA, _vB, _vC, mat.side !== THREE.DoubleSide, _hitLocal);
        }
        if (!hit) continue;

        _hitWorld.copy(_hitLocal).applyMatrix4(matrixWorld);
        const distance = raycaster.ray.origin.distanceTo(_hitWorld);
        if (distance < raycaster.near || distance > raycaster.far) continue;

        THREE.Triangle.getNormal(_vA, _vB, _vC, _triNormal);
        intersects.push({
          distance,
          point: _hitWorld.clone(),
          face: {
            a,
            b,
            c,
            normal: _triNormal.clone(),
            materialIndex: mIdx,
          },
          faceIndex: triIdx,
          object: this,
        });
      }

      if (gx === endGx && gz === endGz) break;
      if (tMaxX < tMaxZ) {
        tMaxX += tDeltaX;
        gx += stepX;
        if (gx < 0 || gx >= GRID_N) break;
      } else {
        tMaxZ += tDeltaZ;
        gz += stepZ;
        if (gz < 0 || gz >= GRID_N) break;
      }
    }
  };
}
