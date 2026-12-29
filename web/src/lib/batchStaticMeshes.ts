import * as THREE from "three";

// Only decorations with identical shading and picking behaviour may share a draw.
// Keep the individual building meshes, bridges and window groups interactive.
const STATIC_GROUP = /^(GROUND_|WATER_|STATIC_Build_|STATIC_HeroAccents)/;
const IDENTITY = new THREE.Matrix4();

/** Called before the viewer assigns its per-group shaders to the imported campus. */
export function batchStaticMeshes(scene: THREE.Group): () => void {
  const groups = new Map<string, THREE.Mesh<THREE.BufferGeometry, THREE.Material>[]>();
  for (const mesh of scene.children) {
    if (!(mesh instanceof THREE.Mesh) || !mesh.visible || mesh.children.length) continue;
    const prefix = STATIC_GROUP.exec(mesh.name)?.[0];
    if (!prefix || Array.isArray(mesh.material) || mesh.material.transparent) continue;

    // The ground and water shaders use world-space coordinates. Only combine the
    // exported, untransformed opaque meshes with matching vertex layouts.
    mesh.updateMatrix();
    if (!mesh.matrix.equals(IDENTITY) || !mesh.geometry.index) continue;
    const geometry: THREE.BufferGeometry = mesh.geometry;
    const attributes = Object.entries(geometry.attributes)
      .map(([name, a]) => `${name}:${a.itemSize}:${a.normalized}:${a.array.constructor.name}`)
      .sort();
    const key = `${prefix}:${mesh.material.uuid}:${attributes.join(",")}`;
    const list = groups.get(key) ?? [];
    list.push(mesh);
    groups.set(key, list);
  }

  const batches: THREE.BatchedMesh[] = [];
  for (const meshes of groups.values()) {
    if (meshes.length < 3) continue;
    const vertices = meshes.reduce((n, mesh) => n + mesh.geometry.attributes.position.count, 0);
    const indices = meshes.reduce((n, mesh) => n + mesh.geometry.index!.count, 0);
    const batch = new THREE.BatchedMesh(meshes.length, vertices, indices, meshes[0].material);
    batch.name = meshes[0].name + "_Batch";
    batch.sortObjects = false;
    // Keep per-object frustum culling and the original meshes for pointer intersections.
    batch.raycast = () => {};
    for (const mesh of meshes) {
      batch.addInstance(batch.addGeometry(mesh.geometry));
      mesh.visible = false;
    }
    scene.add(batch);
    batches.push(batch);
  }

  return () => {
    for (const meshes of groups.values()) {
      for (const mesh of meshes) mesh.visible = true;
    }
    for (const batch of batches) {
      scene.remove(batch);
      batch.dispose();
    }
  };
}
