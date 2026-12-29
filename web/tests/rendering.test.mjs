import assert from "node:assert/strict";
import { test } from "node:test";
import * as THREE from "three";
import { detailSurfaces } from "../src/lib/surfaces.ts";
import { batchStaticMeshes } from "../src/lib/batchStaticMeshes.ts";
import { adjustMotion, setMotion } from "../src/lib/deviceProfile.ts";
import { createMotionSampler } from "../src/lib/motionSampler.ts";

const frames = (sample, count, fps) => Array.from({ length: count }, () => sample(1 / fps));

test("idle gaps and short interactions do not count as sustained slow motion", () => {
  const sample = createMotionSampler();
  for (const gap of [0, 0.6, 60]) {
    assert.ok(frames(sample, 4, 8).every((change) => change === 0));
    assert.equal(sample(gap), 0);
  }
  assert.ok(frames(sample, 180, 30).every((change) => change === 0));
});

test("a sustained slowdown lowers quality within a second and recovery takes longer", () => {
  const sample = createMotionSampler();
  assert.deepEqual(frames(sample, 20, 20).filter(Boolean), [-1]);
  assert.ok(frames(sample, 300, 60).every((change) => change === 0));
  assert.deepEqual(frames(sample, 300, 60).filter(Boolean), [1]);
});

test("only resolution changes mid-drag and the settled tier stays within device limits", () => {
  const initial = { moving: false, penalty: 0, settledPenalty: 0 };
  const drag = setMotion(initial, true);
  const slow = adjustMotion(drag, -1, 1);
  assert.deepEqual(slow, { moving: true, penalty: 1, settledPenalty: 0 });
  assert.equal(adjustMotion(slow, -1, 1), slow);
  const stopped = setMotion(slow, false);
  assert.equal(stopped.settledPenalty, 1);
  const fast = adjustMotion(setMotion(stopped, true), 1, 1);
  assert.equal(fast.settledPenalty, 1);
  assert.equal(adjustMotion(fast, 1, 1), fast);
  assert.deepEqual(setMotion(fast, false), initial);
});

test("batch only compatible static objects and restore the cached scene on cleanup", () => {
  const scene = new THREE.Group();
  const material = new THREE.MeshStandardMaterial();
  const geometry = new THREE.BoxGeometry();
  const add = (name, mat = material) => {
    const mesh = new THREE.Mesh(geometry, mat);
    mesh.name = name;
    scene.add(mesh);
    return mesh;
  };
  const ground = [add("GROUND_1"), add("GROUND_2"), add("GROUND_3")];
  const building = add("BLDG_main");
  const water = add("WATER_pool");
  const other = add("GROUND_other", material.clone());
  const shifted = add("GROUND_transformed");
  shifted.position.x = 5;
  const hidden = add("GROUND_hidden", material.clone());
  hidden.visible = false;
  const originals = [...scene.children];

  for (let pass = 0; pass < 2; pass++) {
    const restore = batchStaticMeshes(scene);
    const batches = scene.children.filter((mesh) => mesh.isBatchedMesh);
    assert.equal(batches.length, 1);
    assert.equal(batches[0].instanceCount, 3);
    detailSurfaces(scene);
    assert.equal(hidden.material.userData.surface, undefined);
    assert.ok(ground.every((mesh) => !mesh.visible));
    assert.ok([building, water, other, shifted].every((mesh) => mesh.visible));
    restore();
    assert.deepEqual(scene.children, originals);
    assert.equal(hidden.visible, false);
    assert.ok(ground.every((mesh) => mesh.visible && mesh.material === material));
  }
  geometry.dispose();
  material.dispose();
  other.material.dispose();
  hidden.material.dispose();
});
