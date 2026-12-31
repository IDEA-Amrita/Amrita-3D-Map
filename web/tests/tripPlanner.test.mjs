// Run with Node 22.18+ / 24+ using: node --experimental-strip-types --test web/tests/tripPlanner.test.mjs
import { existsSync } from "node:fs";
import { registerHooks } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import test from "node:test";
import assert from "node:assert/strict";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SRC_ROOT = path.resolve(__dirname, "../src");

// Resolve `@/*` path aliases and extensionless `.ts` imports natively for Node `--test`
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

const { buildAdjacency } = await import("../src/lib/pathfinding.ts");
const { findMultiStopRoute } = await import("../src/lib/multiStopRoute.ts");
const { resolveAbstractTripPlan, resolvePlaceQuery } = await import("../src/lib/tripPlanner.ts");
const { parseLocalTripPlan } = await import("../src/lib/localTripParser.ts");
const { OUTDOOR_PLACES } = await import("../src/data/places.ts");
const { default: meta } = await import("../public/data/campus_meta.json", { with: { type: "json" } });
const { default: graph } = await import("../public/data/walk_graph.json", { with: { type: "json" } });

const buildings = [...meta.buildings, ...OUTDOOR_PLACES];
const adj = buildAdjacency(graph);
const mainGate = buildings.find((b) => b.id === "hero/main-gate");
const ab1 = buildings.find((b) => b.id === "way/380925364");
const ab2 = buildings.find((b) => b.id === "way/380702789");
const ab3 = buildings.find((b) => b.id === "way/380829415");
const bank = buildings.find((b) => b.id === "way/531088187");
const anokha = buildings.find((b) => b.id === "way/380926301");

test("official Ettimadai canteen names resolve cleanly", () => {
  assert.equal(resolvePlaceQuery(buildings, "Sopanam")?.id, "way/546394562");
  assert.equal(resolvePlaceQuery(buildings, "sopanam main canteen")?.id, "way/546394562");
  assert.equal(resolvePlaceQuery(buildings, "Main Canteen")?.id, "way/546394562");
  assert.equal(resolvePlaceQuery(buildings, "Samudra")?.id, "way/1080744354");
  assert.equal(resolvePlaceQuery(buildings, "IT Canteen")?.id, "way/1080744354");
  assert.equal(resolvePlaceQuery(buildings, "Prasada")?.id, "way/380829760");
  assert.equal(resolvePlaceQuery(buildings, "MBA Canteen")?.id, "way/380829760");
});

test("eat before AB-1 exam selects Main Canteen (Sopanam) then AB-1", () => {
  const result = resolveAbstractTripPlan(
    {
      intent: "multi_stop_trip",
      stops: [
        { kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1", reason: "Quick meal before exam" },
        { kind: "place", query: "ab1", reason: "Exam venue" },
      ],
      reply: "Stopping at the closest canteen to AB-1 first, then heading to AB-1.",
    },
    { buildings, origin: mainGate, graph, adj, source: "local-parser" },
  );

  assert.equal(result.missingSlot, undefined);
  assert.ok(result.route);
  assert.equal(result.route.stops.length, 3);
  assert.equal(result.route.stops[0].id, "hero/main-gate");
  assert.equal(result.route.stops[1].id, "way/546394562");
  assert.equal(result.route.stops[1].subtitle, "Sopanam");
  assert.equal(result.route.stops[1].autoPicked, true);
  assert.equal(result.route.stops[2].id, "way/380925364");
  assert.equal(result.route.legs.length, 2);
  assert.ok(result.route.legs[0].steps.length >= 2);
  assert.ok(result.route.legs[1].steps.length >= 2);
  assert.equal(
    result.route.totalDistanceM,
    Math.round(result.route.legs[0].route.distanceM + result.route.legs[1].route.distanceM),
  );
  assert.equal(
    result.route.totalSeconds,
    Math.round(result.route.legs[0].route.estimatedSeconds + result.route.legs[1].route.estimatedSeconds),
  );
});

test("play tennis before my hostel flags missingSlot when unset and routes when saved", () => {
  const plan = {
    intent: "multi_stop_trip",
    stops: [
      { kind: "place", query: "tennis courts", reason: "Tennis" },
      { kind: "personal_slot", slot: "my_hostel", reason: "Back to hostel" },
    ],
    reply: "Heading to the Tennis Courts first, then back to your hostel.",
  };

  const missing = resolveAbstractTripPlan(plan, {
    buildings,
    origin: mainGate,
    profile: { myHostelId: null, myBlockId: null, favoriteCanteenId: null },
    graph,
    adj,
  });
  assert.equal(missing.route, null);
  assert.equal(missing.missingSlot, "my_hostel");

  const resolved = resolveAbstractTripPlan(plan, {
    buildings,
    origin: mainGate,
    profile: { myHostelId: "custom/kashyapa-bhavanam", myBlockId: null, favoriteCanteenId: null },
    graph,
    adj,
  });
  assert.equal(resolved.missingSlot, undefined);
  assert.ok(resolved.route);
  assert.equal(resolved.route.stops.length, 3);
  assert.equal(resolved.route.stops[1].id, "place/tennis-courts");
  assert.equal(resolved.route.stops[2].id, "custom/kashyapa-bhavanam");
  assert.equal(resolved.route.legs.length, 2);
});

test("3-stop ATM -> Anokha Hub -> AB-3 route chains all legs cleanly", () => {
  const route = findMultiStopRoute(graph, adj, buildings, [
    { building: mainGate },
    { building: bank, reason: "ATM / cash" },
    { building: anokha, reason: "Parcel pickup" },
    { building: ab3, reason: "Class" },
  ]);
  assert.ok(route);
  assert.equal(route.stops.length, 4);
  assert.equal(route.legs.length, 3);
  assert.deepEqual(
    route.stops.map((s) => s.order),
    [1, 2, 3, 4],
  );
  assert.ok(route.totalDistanceM > 500);
  assert.ok(route.bounds.radius > 100);
});

test("on_the_way minimizes actual walking detour across canteens", () => {
  const ab2ToAb3 = resolveAbstractTripPlan(
    {
      intent: "multi_stop_trip",
      originQuery: "ab2",
      stops: [
        { kind: "on_the_way", category: "food", subtype: "canteen", reason: "Quick bite" },
        { kind: "place", query: "ab3" },
      ],
      reply: "Stopping at a canteen on the way from AB-2 to AB-3.",
    },
    { buildings, origin: mainGate, graph, adj },
  );
  assert.ok(ab2ToAb3.route);
  assert.equal(ab2ToAb3.route.stops[0].id, ab2.id);
  assert.equal(ab2ToAb3.route.stops[1].id, "way/1080744354"); // IT Canteen (Samudra)
  assert.match(ab2ToAb3.route.stops[1].subtitle ?? "", /Samudra/i);
  assert.equal(ab2ToAb3.route.stops[2].id, ab3.id);

  const gateToAb1 = resolveAbstractTripPlan(
    {
      intent: "multi_stop_trip",
      originQuery: "main gate",
      stops: [
        { kind: "on_the_way", category: "food", subtype: "canteen" },
        { kind: "place", query: "ab1" },
      ],
      reply: "Stopping at a canteen on the way from Main Gate to AB-1.",
    },
    { buildings, origin: ab2, graph, adj },
  );
  assert.ok(gateToAb1.route);
  assert.equal(gateToAb1.route.stops[0].id, mainGate.id);
  assert.equal(gateToAb1.route.stops[1].id, "way/546394562"); // Main Canteen (Sopanam)
  assert.equal(gateToAb1.route.stops[1].subtitle, "Sopanam");
  assert.equal(gateToAb1.route.stops[2].id, ab1.id);
});

test("findMultiStopRoute collapses consecutive duplicate stops", () => {
  const route = findMultiStopRoute(graph, adj, buildings, [
    { building: mainGate },
    { building: mainGate, reason: "Start here" },
    { building: ab1, reason: "Destination" },
    { building: ab1 },
  ]);
  assert.ok(route);
  assert.equal(route.stops.length, 2);
  assert.equal(route.legs.length, 1);
  assert.equal(route.stops[0].reason, "Start here");
  assert.equal(route.stops[1].reason, "Destination");
});

test("spoken origin ASB overrides Main Gate and GPS in full resolution", () => {
  const plan = parseLocalTripPlan("im in asb right now and i need to go to ab1 and eat lunch");
  assert.ok(plan);

  const asb = buildings.find((b) => b.id === "way/380829759");
  const library = buildings.find((b) => b.id === "way/380702790");
  assert.ok(asb);
  assert.ok(library);

  for (const fallbackOrigin of [mainGate, library]) {
    const resolved = resolveAbstractTripPlan(plan, {
      buildings,
      origin: fallbackOrigin,
      graph,
      adj,
      source: "local-parser",
    });
    assert.ok(resolved.route);
    assert.equal(resolved.route.stops.length, 3);
    assert.equal(resolved.route.stops[0].id, asb.id);
    assert.equal(resolved.route.stops[1].id, ab1.id);
    assert.equal(resolved.route.stops[2].id, "way/546394562"); // Main Canteen (Sopanam)
  }
});

test("spoken single-destination route starts at Library instead of Main Gate", () => {
  const plan = parseLocalTripPlan("I'm in Library and need to go to AB-3");
  assert.ok(plan);
  const resolved = resolveAbstractTripPlan(plan, {
    buildings,
    origin: mainGate,
    graph,
    adj,
    source: "local-parser",
  });
  assert.ok(resolved.route);
  assert.equal(resolved.route.stops.length, 2);
  assert.equal(resolved.route.stops[0].id, "way/380702790"); // Central Library
  assert.equal(resolved.route.stops[1].id, ab3.id);
});

test("AB-2 to AB-3 and AB-4, before that eat at ASB resolves AB-2 -> Prasada -> AB-3 -> AB-4", () => {
  const plan = parseLocalTripPlan("i want to go from ab 2 to ab ab 3 and ab4 before that i want to eat at ASB");
  assert.ok(plan);
  const resolved = resolveAbstractTripPlan(plan, {
    buildings,
    origin: mainGate,
    graph,
    adj,
    source: "local-parser",
  });
  assert.ok(resolved.route);
  assert.deepEqual(
    resolved.route.stops.map((s) => s.id),
    [
      "way/380702789", // AB-2
      "way/380829760", // MBA Canteen (Prasada / ASB Canteen)
      "way/380829415", // AB-3
      "custom/academic-block-4", // AB-4
    ],
  );
  assert.match(resolved.route.stops[1].subtitle ?? "", /Prasada/i);
});
