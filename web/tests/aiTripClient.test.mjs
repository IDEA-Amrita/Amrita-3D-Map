// Run with Node 22.18+ / 24+ using: node --experimental-strip-types --test web/tests/aiTripClient.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { looksLikeMultiStopQuery, requestAbstractTripPlan } from "../src/lib/aiTripClient.ts";

const LOCAL_PLAN = {
  intent: "multi_stop_trip",
  stops: [
    { kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1" },
    { kind: "place", query: "ab1" },
  ],
  reply: "Local fallback plan.",
};

const API_PLAN = {
  intent: "multi_stop_trip",
  stops: [
    { kind: "place", query: "tennis courts" },
    { kind: "personal_slot", slot: "my_hostel" },
  ],
  reply: "Server plan.",
};

test("looksLikeMultiStopQuery separates multi-stop / personal requests from simple lookups", () => {
  assert.ok(looksLikeMultiStopQuery("I have an exam in AB1 and want to eat before my exam"));
  assert.ok(looksLikeMultiStopQuery("Go to my hostel, but before that play tennis"));
  assert.ok(looksLikeMultiStopQuery("ATM then Anokha Hub then AB-3"));
  assert.ok(looksLikeMultiStopQuery("Stop at a canteen on the way to AB-2"));
  assert.ok(looksLikeMultiStopQuery("Take me back to my block"));
  assert.ok(looksLikeMultiStopQuery("im in asb right now and i need to go to ab1 and eat lunch"));
  assert.ok(looksLikeMultiStopQuery("I'm in Library, take me to AB-3"));

  assert.ok(!looksLikeMultiStopQuery("Central Library"));
  assert.ok(!looksLikeMultiStopQuery("I'm hungry"));
  assert.ok(!looksLikeMultiStopQuery("AB-1 to AB-3"));
  assert.ok(!looksLikeMultiStopQuery("Highlight sports"));
  assert.ok(!looksLikeMultiStopQuery("Freshers tour"));
});

test("requestAbstractTripPlan skips fetch when apiEnabled is false", async () => {
  let fetched = false;
  const result = await requestAbstractTripPlan(
    { query: "eat before AB-1" },
    {
      apiEnabled: false,
      fetchImpl: async () => {
        fetched = true;
        throw new Error("should not be called");
      },
      localParse: () => LOCAL_PLAN,
    },
  );
  assert.equal(fetched, false);
  assert.equal(result.source, "local-parser");
  assert.equal(result.fallbackUsed, false);
  assert.deepEqual(result.plan, LOCAL_PLAN);
});

test("requestAbstractTripPlan returns API response on 200 OK", async () => {
  const result = await requestAbstractTripPlan(
    { query: "play tennis before my hostel" },
    {
      apiEnabled: true,
      fetchImpl: async () =>
        Response.json({
          plan: API_PLAN,
          source: "openrouter-free",
          cached: true,
        }),
      localParse: () => LOCAL_PLAN,
    },
  );
  assert.equal(result.source, "openrouter-free");
  assert.equal(result.fallbackUsed, false);
  assert.equal(result.cached, true);
  assert.deepEqual(result.plan, API_PLAN);
});

test("requestAbstractTripPlan falls back to localParse on 429, 503, invalid JSON, network error, and timeout", async () => {
  for (const mockFetch of [
    async () => new Response("rate limited", { status: 429 }),
    async () => new Response("unavailable", { status: 503 }),
    async () => Response.json({ bogus: true }),
    async () => {
      throw new TypeError("network down");
    },
  ]) {
    const res = await requestAbstractTripPlan(
      { query: "eat before AB-1" },
      { apiEnabled: true, fetchImpl: mockFetch, localParse: () => LOCAL_PLAN },
    );
    assert.equal(res.source, "local-parser");
    assert.equal(res.fallbackUsed, true);
    assert.deepEqual(res.plan, LOCAL_PLAN);
  }

  // Timeout abort test
  const timedOut = await requestAbstractTripPlan(
    { query: "eat before AB-1" },
    {
      apiEnabled: true,
      timeoutMs: 25,
      fetchImpl: (_url, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => reject(new Error("aborted")));
        }),
      localParse: () => LOCAL_PLAN,
    },
  );
  assert.equal(timedOut.source, "local-parser");
  assert.equal(timedOut.fallbackUsed, true);
  assert.deepEqual(timedOut.plan, LOCAL_PLAN);
});
