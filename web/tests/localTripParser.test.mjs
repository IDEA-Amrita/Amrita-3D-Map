// Run with Node 22.18+ / 24+ using: node --experimental-strip-types --test web/tests/localTripParser.test.mjs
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

const { CANTEEN_BRANDING, formatCanteenLabel, resolveCanteenIdByAlias } = await import("../src/lib/canteenAliases.ts");
const { parseLocalTripPlan, extractSpokenOrigin } = await import("../src/lib/localTripParser.ts");
const { DEFAULT_STUDENT_PROFILE, readStudentProfile } = await import("../src/lib/studentProfile.ts");

test("official Ettimadai canteen aliases and labels map accurately", () => {
  assert.equal(CANTEEN_BRANDING.length, 3);
  assert.equal(resolveCanteenIdByAlias("Sopanam"), "way/546394562");
  assert.equal(resolveCanteenIdByAlias("sopanam main canteen"), "way/546394562");
  assert.equal(resolveCanteenIdByAlias("Samudra"), "way/1080744354");
  assert.equal(resolveCanteenIdByAlias("it canteen"), "way/1080744354");
  assert.equal(resolveCanteenIdByAlias("Prasada"), "way/380829760");
  assert.equal(resolveCanteenIdByAlias("asb canteen"), "way/380829760");
  assert.equal(formatCanteenLabel("way/546394562", "Main Canteen"), "Main Canteen (Sopanam)");
  assert.equal(formatCanteenLabel("way/1080744354", "IT Canteen"), "IT Canteen (Samudra)");
  assert.equal(formatCanteenLabel("way/380829760", "MBA Canteen"), "MBA Canteen (Prasada)");
});

test("SSR-safe student profile returns defaults without window/localStorage", () => {
  assert.deepEqual(readStudentProfile(), DEFAULT_STUDENT_PROFILE);
});

test("eat before my exam in AB-1 produces anchored canteen -> AB-1 trip", () => {
  const plan = parseLocalTripPlan("Hey man, I have an exam in AB1 and I want to eat something before my exam");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.equal(plan.stops.length, 2);
  assert.equal(plan.stops[0].kind, "category_near");
  assert.equal(plan.stops[0].category, "food");
  assert.equal(plan.stops[0].subtype, "canteen");
  assert.equal(plan.stops[0].anchor, "ab-1");
  assert.equal(plan.stops[1].kind, "place");
  assert.equal(plan.stops[1].query, "ab-1");
});

test("hostel before-that tennis reverses order cleanly", () => {
  const plan = parseLocalTripPlan("I want to go to my hostel right now, but before that I want to play some tennis");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.deepEqual(plan.stops, [
    { kind: "place", query: "tennis courts" },
    { kind: "personal_slot", slot: "my_hostel" },
  ]);
});

test("after, chained then, and on-the-way patterns parse accurately", () => {
  const afterPlan = parseLocalTripPlan("AB-3 after Central Library");
  assert.ok(afterPlan);
  assert.equal(afterPlan.stops.length, 2);
  assert.equal(afterPlan.stops[0].kind, "place");
  assert.equal(afterPlan.stops[1].kind, "place");
  assert.match(afterPlan.stops[0].query, /library/i);
  assert.match(afterPlan.stops[1].query, /ab-?3/i);

  const chainPlan = parseLocalTripPlan("Grab cash at the ATM, pick up my parcel, then head to AB-3");
  assert.ok(chainPlan);
  assert.equal(chainPlan.stops.length, 3);
  assert.equal(chainPlan.stops[0].subtype, "bank");
  assert.equal(chainPlan.stops[1].subtype, "parcel");
  assert.equal(chainPlan.stops[2].kind, "place");
  assert.match(chainPlan.stops[2].query, /ab-?3/i);

  const wayPlan = parseLocalTripPlan("Stop at a canteen on the way from Main Gate to AB-2");
  assert.ok(wayPlan);
  assert.equal(wayPlan.originQuery, "Main Gate");
  assert.equal(wayPlan.stops[0].kind, "on_the_way");
  assert.equal(wayPlan.stops[0].subtype, "canteen");
  assert.equal(wayPlan.stops[1].kind, "place");
  assert.match(wayPlan.stops[1].query, /ab-?2/i);
});

test("plain single-destination queries return null so Layer 0 fast-path handles them", () => {
  assert.equal(parseLocalTripPlan("Central Library"), null);
  assert.equal(parseLocalTripPlan("I'm hungry"), null);
  assert.equal(parseLocalTripPlan("AB-1 to AB-3"), null);
  assert.equal(parseLocalTripPlan("Highlight sports"), null);
  assert.equal(parseLocalTripPlan("Sopanam"), null);
});

test("and then after that keeps sequential order (tennis -> eat)", () => {
  const plan = parseLocalTripPlan("I want to go play tennis and then after that I want to go eat");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.equal(plan.stops.length, 2);
  assert.deepEqual(plan.stops[0], { kind: "place", query: "tennis courts" });
  assert.deepEqual(plan.stops[1], { kind: "category_near", category: "food", subtype: "canteen" });
});

test("I want to eat before my exam in AB-1 strips filler and resolves AB-1 cleanly", () => {
  const plan = parseLocalTripPlan("I want to eat before my exam in AB-1");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.deepEqual(plan.stops, [
    { kind: "category_near", category: "food", subtype: "canteen", anchor: "AB-1" },
    { kind: "place", query: "AB-1" },
  ]);
});

test("single personal-slot query emits single_route", () => {
  const plan = parseLocalTripPlan("Take me back to my hostel");
  assert.ok(plan);
  assert.equal(plan.intent, "single_route");
  assert.deepEqual(plan.stops, [{ kind: "personal_slot", slot: "my_hostel" }]);
});

test("spoken origin + natural 'and' splits ASB -> AB-1 -> eat lunch", () => {
  const plan = parseLocalTripPlan("im in asb right now and i need to go to ab1 and eat lunch");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.equal(plan.originQuery, "asb");
  assert.deepEqual(plan.stops, [
    { kind: "place", query: "AB-1" },
    { kind: "category_near", category: "food", subtype: "canteen", anchor: "AB-1" },
  ]);
});

test("spoken origin handles single destination (Library -> AB-3)", () => {
  const plan = parseLocalTripPlan("I'm in Library and need to go to AB-3");
  assert.ok(plan);
  assert.equal(plan.intent, "single_route");
  assert.equal(plan.originQuery, "Library");
  assert.deepEqual(plan.stops, [{ kind: "place", query: "AB-3" }]);
});

test("exam context does not falsely extract spoken origin", () => {
  assert.equal(extractSpokenOrigin("I have an exam in AB1 and I want to eat before my exam"), null);
  const plan = parseLocalTripPlan("I have an exam in AB1 and I want to eat before my exam");
  assert.ok(plan);
  assert.equal(plan.originQuery, undefined);
});

test("compound place name 'bank and post office' is not split on 'and'", () => {
  assert.equal(parseLocalTripPlan("take me to bank and post office"), null);
});

test("speech stutter + inline from-to + eat-at-ASB before AB-3 and AB-4 parses cleanly", () => {
  const plan = parseLocalTripPlan("i want to go from ab 2 to ab ab 3 and ab4 before that i want to eat at ASB");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.equal(plan.originQuery, "AB-2");
  assert.deepEqual(plan.stops, [
    { kind: "category_near", category: "food", subtype: "canteen", anchor: "ASB" },
    { kind: "place", query: "AB-3" },
    { kind: "place", query: "AB-4" },
  ]);
});

test("inline from-to with multiple destinations splits cleanly", () => {
  const plan = parseLocalTripPlan("i want to go from ab 2 to ab 3 and ab4");
  assert.ok(plan);
  assert.equal(plan.intent, "multi_stop_trip");
  assert.equal(plan.originQuery, "AB-2");
  assert.deepEqual(plan.stops, [
    { kind: "place", query: "AB-3" },
    { kind: "place", query: "AB-4" },
  ]);
});
