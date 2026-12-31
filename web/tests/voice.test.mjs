// Run with Node 22.18+ / 24+ using node --test tests/voice.test.mjs
import { walkingDistance } from "../src/lib/geo.ts";
import test from "node:test";
import assert from "node:assert/strict";
import { confirmsWalk, createMapTools, liveCue } from "../src/lib/voice.ts";
import { getCategoryPlaces } from "../src/lib/categories.ts";
import { destinationQuery, searchBuildings, wantsFood } from "../src/lib/search.ts";
import meta from "../public/data/campus_meta.json" with { type: "json" };

const OUTDOOR_SPORTS = [
  { id: "place/main-ground", meshName: "PLACE_main_ground", name: "Main Sports Ground", isNamed: true, category: "sports", tags: ["ground"], departments: [], floors: 0, heightM: 0, center: [310.6, -2.6, -10.7], boundingRadius: 105 },
  { id: "place/tennis-courts", meshName: "PLACE_tennis_courts", name: "Tennis Courts", isNamed: true, category: "sports", tags: ["tennis"], departments: [], floors: 0, heightM: 0, center: [124.4, -4.5, 349.3], boundingRadius: 30 },
  { id: "place/swimming-pool", meshName: "PLACE_swimming_pool", name: "Swimming Pool", isNamed: true, category: "sports", tags: ["pool"], departments: [], floors: 0, heightM: 0, center: [-215.0, 13.6, -365.0], boundingRadius: 40 },
  { id: "place/yagnavalkya-courts", meshName: "PLACE_yagnavalkya_courts", name: "Yagnavalkya Courts", isNamed: true, category: "sports", tags: ["basketball"], departments: [], floors: 0, heightM: 0, center: [393.5, 0.1, 191.5], boundingRadius: 45 },
];

test("spoken campus aliases resolve against the published map", () => {
  const places = meta.buildings.filter(b => b.isNamed);
  for (const [input, name] of [
    ["Take me to AB three.", "Academic Block 3 (AB-3)"],
    ["How do I get to A B two?", "Academic Block 2"],
    ["Guide me to the library please", "Central Library"],
    ["Directions to the main canteen", "Main Canteen"],
    ["tak me to the libary please", "Central Library"],
    ["main canteem", "Main Canteen"],
    ["parcel delivery", "Anokha Hub"],
    ["campus clinic", "Amenity Complex, General Store & Amrita Clinic"],
  ]) {
    assert.equal(searchBuildings(places, destinationQuery(input), "all")[0]?.name, name);
  }
});

test("category places deduplicate wings and include outdoor sports venues", () => {
  const all = [...meta.buildings, ...OUTDOOR_SPORTS];
  const sports = getCategoryPlaces(all, "sports");
  assert.equal(sports.length, 7);
  for (const outdoor of OUTDOOR_SPORTS) {
    assert.ok(sports.some(p => p.id === outdoor.id), `Missing ${outdoor.name}`);
  }
  const academic = getCategoryPlaces(all, "academic");
  const food = getCategoryPlaces(all, "food");
  const hostels = getCategoryPlaces(all, "hostel");
  assert.ok(academic.length >= 10);
  assert.ok(food.length >= 6);
  assert.ok(hostels.length >= 10);
  assert.equal(getCategoryPlaces(all, "all").length, 0);
});

test("live guidance previews nearby turns and reports arrival", () => {
  const first = { kind: "start", distanceM: 60, text: "Head east" };
  const turn = { kind: "left", text: "Turn left" };
  assert.equal(liveCue([first, turn], 120), first.text);
  assert.equal(liveCue([{ ...first, distanceM: 22 }, turn], 82), "In 22 meters, turn left");
  assert.match(liveCue([first], 8), /near the mapped destination/);
});

test("food requests and confirmations remain distinct from named destinations and refusals", () => {
  assert.ok(wantsFood("Bro, I'm hungry"));
  assert.ok(wantsFood("im hungru"));
  assert.ok(wantsFood("i’m hungery"));
  assert.ok(wantsFood("where is the closset canteem"));
  assert.ok(!wantsFood("i’m not hungru"));
  assert.ok(!wantsFood("MBA canteem"));
  assert.ok(!wantsFood("libary"));
  assert.ok(wantsFood("Take me to the nearest canteen"));
  assert.ok(!wantsFood("Take me to MBA Canteen"));
  assert.ok(confirmsWalk("Yeah, let’s go!"));
  assert.ok(!confirmsWalk("Yeah but not now"));
  assert.ok(!confirmsWalk("No, stop"));
});

test("Gemini Live tools accept only validated destinations, categories, and tours", () => {
  const place = { id: "a", name: "Main Canteen", metres: 479, minutes: 6 };
  let focused = null;
  let filtered = null;
  let toured = null;
  const call = createMapTools("Main Gate preview", q => q === "canteen" ? [place] : [], {
    getDetails: id => id === "a" ? { name: "Main Canteen", floors: 1 } : null,
    focusPlace: id => { focused = id; },
    filterCategory: cat => { filtered = cat; },
    startTour: id => { toured = id; },
  });
  assert.ok(call("start_route", { id: "a" }).error);
  assert.ok(call("focus_place", { id: "a" }).error);
  assert.ok(call("get_place_details", { id: "a" }).error);
  assert.deepEqual(call("find_places", { query: "canteen" }).choices, [place]);
  assert.ok(call("start_route", { id: "invalid" }).error);
  assert.equal(call("start_route", { id: "a" }).destination, "a");
  assert.deepEqual(call("get_place_details", { id: "a" }), { id: "a", name: "Main Canteen", floors: 1 });
  assert.deepEqual(call("focus_place", { id: "a" }), { ok: true, focus: "a" });
  assert.equal(focused, "a");
  assert.ok(call("filter_category", { category: "invalid" }).error);
  assert.deepEqual(call("filter_category", { category: "sports" }), { ok: true, category: "sports" });
  assert.equal(filtered, "sports");
  assert.ok(call("start_tour", { tour_id: "bogus" }).error);
  assert.deepEqual(call("start_tour", { tour_id: "freshers" }), { ok: true, tourId: "freshers" });
  assert.equal(toured, "freshers");
  call("find_places", { query: "unknown" });
  assert.ok(call("start_route", { id: "a" }).error);
});

test("walking directions spell out distances while preserving map rounding", () => {
  assert.equal(walkingDistance(349.986), "350 meters");
  assert.equal(walkingDistance(1), "1 meter");
  assert.equal(walkingDistance(1000), "1 kilometer");
  assert.equal(walkingDistance(1530), "1.5 kilometers");
});

test("stale OSM tags are stripped and official canteen aliases resolve cleanly", () => {
  const places = meta.buildings.filter(b => b.isNamed);
  const asbHits = searchBuildings(places, "Amrita School of Business", "all");
  assert.equal(asbHits[0]?.id, "way/380829759");
  assert.ok(!asbHits.some(b => b.id === "way/380925364"), "AB-1 must not match Amrita School of Business");

  const massCommHits = searchBuildings(places, "Department of Mass Communication", "all");
  assert.ok(!massCommHits.some(b => b.id === "way/380925366"), "Yagnavalkya must not match Mass Communication");
  assert.ok(!massCommHits.some(b => b.id === "way/380829420"), "Gauthama must not match Mass Communication");

  assert.equal(searchBuildings(places, "Sopanam", "all")[0]?.id, "way/546394562");
  assert.equal(searchBuildings(places, "Samudra", "all")[0]?.id, "way/1080744354");
  assert.equal(searchBuildings(places, "Prasada", "all")[0]?.id, "way/380829760");
  assert.equal(searchBuildings(places, "Arogya Sadhanam", "all")[0]?.id, "way/380829426");
});
