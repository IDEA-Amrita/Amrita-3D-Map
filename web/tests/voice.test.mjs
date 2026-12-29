// Run with Node 24+ using node --test tests/voice.test.mjs
import { walkingDistance } from "../src/lib/geo.ts";
import test from "node:test";
import assert from "node:assert/strict";
import { confirmsWalk, createMapTools, liveCue } from "../src/lib/voice.ts";
import { destinationQuery, searchBuildings, wantsFood } from "../src/lib/search.ts";
import meta from "../public/data/campus_meta.json" with { type: "json" };

test("spoken campus aliases resolve against the published map", () => {
  const places = meta.buildings.filter(b => b.isNamed);
  for (const [input, name] of [
    ["Take me to AB three.", "Academic Block 3 (AB-3)"],
    ["How do I get to A B two?", "Academic Block 2"],
    ["Guide me to the library please", "Central Library"],
    ["Directions to the main canteen", "Main Canteen"],
    ["tak me to the libary please", "Central Library"],
    ["main canteem", "Main Canteen"],
  ]) {
    assert.equal(searchBuildings(places, destinationQuery(input), "all")[0]?.name, name);
  }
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

test("Gemini Live tool accepts only destinations from the last search", () => {
  const place = { id: "a", name: "Main Canteen", metres: 479, minutes: 6 };
  const call = createMapTools("Main Gate preview", q => q === "canteen" ? [place] : []);
  assert.ok(call("start_route", { id: "a" }).error);
  assert.deepEqual(call("find_places", { query: "canteen" }).choices, [place]);
  assert.ok(call("start_route", { id: "invalid" }).error);
  assert.equal(call("start_route", { id: "a" }).destination, "a");
  call("find_places", { query: "unknown" });
  assert.ok(call("start_route", { id: "a" }).error);
});

test("walking directions spell out distances while preserving map rounding", () => {
  assert.equal(walkingDistance(349.986), "350 meters");
  assert.equal(walkingDistance(1), "1 meter");
  assert.equal(walkingDistance(1000), "1 kilometer");
  assert.equal(walkingDistance(1530), "1.5 kilometers");
});
