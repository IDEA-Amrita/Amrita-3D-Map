// Run with Node 22.18+ / 24+ using: node --test tests/storage.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import {
  isBoolean,
  isFiniteNumber,
  isOneOf,
  isStringArray,
  readStored,
  writeStored,
} from "../src/lib/storage.ts";

test("storage validators guard against corrupt or stale localStorage values", () => {
  const store = new Map();
  const prevWindow = globalThis.window;
  globalThis.window = {
    localStorage: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, v),
    },
    addEventListener: () => {},
    removeEventListener: () => {},
  };

  try {
    const isPreset = isOneOf(["sunrise", "midday", "golden", "night", "live", "custom"]);
    store.set("amrita3d.testPreset", JSON.stringify("invalid-preset"));
    assert.equal(readStored("testPreset", "golden", isPreset), "golden");

    store.set("amrita3d.testPresetOk", JSON.stringify("night"));
    assert.equal(readStored("testPresetOk", "golden", isPreset), "night");

    store.set("amrita3d.testBool", JSON.stringify("yes"));
    assert.equal(readStored("testBool", true, isBoolean), true);

    store.set("amrita3d.testNum", JSON.stringify(NaN));
    assert.equal(readStored("testNum", 42, isFiniteNumber), 42);

    store.set("amrita3d.testArr", JSON.stringify(["a", 123]));
    assert.deepEqual(readStored("testArr", [], isStringArray), []);

    writeStored("testArr", ["ab-1", "ab-2"]);
    assert.deepEqual(readStored("testArr", [], isStringArray), ["ab-1", "ab-2"]);
  } finally {
    globalThis.window = prevWindow;
  }
});
