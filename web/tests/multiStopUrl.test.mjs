// Run with Node 22.18+ / 24+ using: node --experimental-strip-types --test web/tests/multiStopUrl.test.mjs
import { existsSync } from "node:fs";
import { registerHooks } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import test from "node:test";
import assert from "node:assert/strict";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SRC_ROOT = path.resolve(__dirname, "../src");

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (specifier.startsWith("@/")) {
      const base = path.join(SRC_ROOT, specifier.slice(2));
      for (const cand of [`${base}.ts`, `${base}.tsx`, path.join(base, "index.ts")]) {
        if (existsSync(cand)) {
          return nextResolve(pathToFileURL(cand).href, context);
        }
      }
    }
    if (specifier.startsWith("./") || specifier.startsWith("../")) {
      const parentUrl = context.parentURL;
      if (parentUrl && parentUrl.startsWith("file://")) {
        const parentDir = path.dirname(fileURLToPath(parentUrl));
        const base = path.resolve(parentDir, specifier);
        if (!path.extname(base)) {
          for (const cand of [`${base}.ts`, `${base}.tsx`, path.join(base, "index.ts")]) {
            if (existsSync(cand)) {
              return nextResolve(pathToFileURL(cand).href, context);
            }
          }
        }
      }
    }
    return nextResolve(specifier, context);
  },
});

const { buildSlugIndex } = await import("../src/lib/urlState.ts");
const { buildLegTransitionCue, decodeMultiStopSearch, encodeMultiStopSearch } = await import("../src/lib/multiStopUrlState.ts");
const { OUTDOOR_PLACES } = await import("../src/data/places.ts");
const { default: meta } = await import("../public/data/campus_meta.json", { with: { type: "json" } });

const buildings = [...meta.buildings, ...OUTDOOR_PLACES];
const index = buildSlugIndex(buildings);

test("encode/decode round-trips 2-stop, 3-stop, and 4-stop trips", () => {
  assert.equal(encodeMultiStopSearch(["hero/main-gate"], index), "");

  const two = encodeMultiStopSearch(["hero/main-gate", "way/380925364"], index);
  assert.equal(two, "?from=main-gate&to=ab-1");
  assert.deepEqual(
    decodeMultiStopSearch(two, buildings, index)?.map((b) => b.id),
    ["hero/main-gate", "way/380925364"],
  );

  const three = encodeMultiStopSearch(["hero/main-gate", "way/546394562", "way/380925364"], index);
  assert.match(three, /from=main-gate/);
  assert.match(three, /via=main-canteen/);
  assert.match(three, /to=ab-1/);
  assert.deepEqual(
    decodeMultiStopSearch(three, buildings, index)?.map((b) => b.id),
    ["hero/main-gate", "way/546394562", "way/380925364"],
  );

  const four = encodeMultiStopSearch(
    ["hero/main-gate", "way/531088187", "way/380926301", "way/380829415"],
    index,
    true,
  );
  assert.match(four, /^(\?)debug=1&/);
  assert.deepEqual(
    decodeMultiStopSearch(four, buildings, index)?.map((b) => b.id),
    ["hero/main-gate", "way/531088187", "way/380926301", "way/380829415"],
  );
});

test("decodeMultiStopSearch ignores invalid via slugs and rejects invalid endpoints", () => {
  assert.equal(decodeMultiStopSearch("?from=main-gate", buildings, index), null);
  assert.equal(decodeMultiStopSearch("?from=nope&to=ab-1", buildings, index), null);
  assert.equal(decodeMultiStopSearch("?from=ab-1&to=ab-1", buildings, index), null);

  const partial = decodeMultiStopSearch(
    "?from=main-gate&via=ghost-building,,main-canteen&to=ab-1",
    buildings,
    index,
  );
  assert.deepEqual(
    partial?.map((b) => b.id),
    ["hero/main-gate", "way/546394562", "way/380925364"],
  );
});

test("buildLegTransitionCue speaks natural intermediate, singular-minute, and final cues", () => {
  const gate = { order: 1, id: "hero/main-gate", name: "Main Gate", category: "landmark", center: [0, 0, 0] };
  const canteen = { order: 2, id: "way/546394562", name: "Main Canteen", subtitle: "Sopanam", category: "food", center: [0, 0, 0] };
  const ab1 = { order: 3, id: "way/380925364", name: "Academic Block 1", category: "academic", center: [0, 0, 0] };

  const leg1 = { index: 0, from: gate, to: canteen, route: { estimatedSeconds: 410 }, steps: [] };
  const leg2 = { index: 1, from: canteen, to: ab1, route: { estimatedSeconds: 240 }, steps: [] };
  const shortLeg = { index: 1, from: canteen, to: ab1, route: { estimatedSeconds: 50 }, steps: [] };

  assert.equal(
    buildLegTransitionCue(leg1, leg2),
    "You’ve reached Main Canteen, Sopanam. Next stop: Academic Block 1, about a 4-minute walk.",
  );
  assert.equal(
    buildLegTransitionCue(leg1, shortLeg),
    "You’ve reached Main Canteen, Sopanam. Next stop: Academic Block 1, about a 1-minute walk.",
  );
  assert.equal(
    buildLegTransitionCue(leg2, null),
    "You’ve reached your final destination, Academic Block 1.",
  );
});
