import test from "node:test";
import assert from "node:assert/strict";
import { classifyGpuRenderer, resolveAutoTier } from "../src/lib/deviceProfile.ts";

test("classifyGpuRenderer caps software renderers to low", () => {
  for (const name of [
    "Google Inc. (Google) ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))",
    "llvmpipe (LLVM 15.0.7, 256 bits)",
    "Microsoft Basic Render Driver",
    "softpipe",
  ]) {
    const result = classifyGpuRenderer(name);
    assert.equal(result.cap, "low", `expected low for ${name}`);
    assert.equal(result.label, "Software");
  }
});

test("classifyGpuRenderer keeps hardware GPUs including Intel iGPUs at high", () => {
  assert.deepEqual(
    classifyGpuRenderer("ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11 vs_5_0 ps_5_0)"),
    { cap: "high", label: "Intel Iris" },
  );
  assert.deepEqual(
    classifyGpuRenderer("ANGLE (Intel, Intel(R) Arc(TM) Graphics Direct3D11)"),
    { cap: "high", label: "Intel Arc" },
  );
  assert.deepEqual(
    classifyGpuRenderer("ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11)"),
    { cap: "high", label: "Intel iGPU" },
  );
  assert.deepEqual(
    classifyGpuRenderer("ANGLE (NVIDIA, NVIDIA GeForce RTX 4060 Laptop GPU Direct3D11)"),
    { cap: "high", label: "RTX 4060" },
  );
  assert.deepEqual(
    classifyGpuRenderer("Apple M3"),
    { cap: "high", label: "Apple M3" },
  );
});

test("resolveAutoTier floors hardware GPUs at medium and only drops to low for low-spec or software", () => {
  assert.equal(resolveAutoTier("high", "high", 0), "high");
  assert.equal(resolveAutoTier("high", "high", 1), "medium");
  assert.equal(resolveAutoTier("high", "high", 2), "medium");
  assert.equal(resolveAutoTier("medium", "high", 1), "medium");
  assert.equal(resolveAutoTier("high", null, 2), "medium");
  assert.equal(resolveAutoTier("high", "low", 0), "low");
  assert.equal(resolveAutoTier("low", "high", 0), "low");
});
