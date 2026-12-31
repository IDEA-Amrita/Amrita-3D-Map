// Run with Node 22.18+ / 24+: node --experimental-strip-types --test web/tests/planTripApi.test.mjs
// No network: every upstream call goes to a mocked globalThis.fetch.
import test from "node:test";
import assert from "node:assert/strict";
import { register } from "node:module";

// The sources use Next's "@/..." alias and extensionless imports; teach Node to resolve them.
const SRC = new URL("../src/", import.meta.url).href;
register(`data:text/javascript,${encodeURIComponent(`
  export async function resolve(specifier, context, next) {
    if (specifier.startsWith("@/")) specifier = ${JSON.stringify(SRC)} + specifier.slice(2);
    try { return await next(specifier, context); } catch (error) {
      if (/^(\\.|file:)/.test(specifier) && !/\\.[cm]?[jt]sx?$/.test(specifier)) return next(specifier + ".ts", context);
      throw error;
    }
  }
`)}`);

const llm = await import("../src/lib/llmProviders.ts");
const { default: planTrip } = await import("../src/pages/api/plan-trip.ts");

const PROVIDER_KEYS = ["OPENROUTER_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "CEREBRAS_API_KEY", "OPENROUTER_MODELS"];
function setKeys(keys) {
  for (const name of PROVIDER_KEYS) delete process.env[name];
  Object.assign(process.env, keys);
}

const EAT_BEFORE_AB1 = {
  intent: "multi_stop_trip",
  stops: [
    { kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1", reason: "Quick meal before exam" },
    { kind: "place", query: "ab1", reason: "Exam venue" },
  ],
  originQuery: null,
  reply: "Grab a bite at the nearest canteen, then head to AB-1.",
};

const chatReply = plan => Response.json({ choices: [{ message: { content: JSON.stringify(plan) } }] });
const geminiReply = plan => Response.json({ candidates: [{ content: { parts: [{ text: JSON.stringify(plan) }] } }] });

function call(body, { method = "POST", ip = "10.0.0.1" } = {}) {
  const headers = {};
  const req = { method, body, headers: { "x-forwarded-for": `${ip}, 172.16.0.1` }, socket: { remoteAddress: "127.0.0.1" } };
  return new Promise(resolve => {
    const res = {
      setHeader(name, value) { headers[name.toLowerCase()] = value; },
      status(code) { this.code = code; return this; },
      end() { resolve({ code: this.code, headers }); },
      json(data) { resolve({ code: this.code, headers, data }); },
    };
    planTrip(req, res);
  });
}

test("cost guard allows only openrouter/free and :free models", () => {
  assert.equal(llm.isAllowedFreeOpenRouterModel("openrouter/free"), true);
  assert.equal(llm.isAllowedFreeOpenRouterModel("z-ai/glm-5.3:free"), true);
  assert.equal(llm.isAllowedFreeOpenRouterModel("scaledown/toolcall:free"), true);
  for (const paid of ["openai/gpt-4o", "anthropic/claude-sonnet-4", "openrouter/auto", "openrouter/free-ish",
    "x/y:free:extra", "x/y:FREEZE", " openrouter/free", "free", "", null, 42]) {
    assert.equal(llm.isAllowedFreeOpenRouterModel(paid), false, String(paid));
  }
  assert.throws(() => llm.assertFreeOpenRouterModel("openai/gpt-4o"), /paid/);
  assert.deepEqual(llm.openRouterModelList({ OPENROUTER_MODELS: "openai/gpt-4o, meta/llama:free ,openrouter/auto" }),
    ["meta/llama:free"]);
  assert.deepEqual(llm.openRouterModelList({}), ["openrouter/free", "scaledown/toolcall:free", "z-ai/glm-5.3:free"]);
});

test("a paid model in OPENROUTER_MODELS is never sent upstream", async t => {
  const upstream = t.mock.method(globalThis, "fetch", async () => chatReply(EAT_BEFORE_AB1));
  const result = await llm.planTripWithWaterfall({ query: "eat before my exam in AB-1" }, {
    env: { OPENROUTER_API_KEY: "or-key", OPENROUTER_MODELS: "openai/gpt-4o,anthropic/claude-sonnet-4" },
  });
  assert.equal(result, null);
  assert.equal(upstream.mock.callCount(), 0);
});

test("OpenRouter free success sends only free models, headers and the compact prompt", async t => {
  const upstream = t.mock.method(globalThis, "fetch", async () => chatReply(EAT_BEFORE_AB1));
  const result = await llm.planTripWithWaterfall({ query: "I want to eat before my exam in AB1" }, { env: { OPENROUTER_API_KEY: "or-key" } });
  assert.equal(result.source, "openrouter-free");
  assert.deepEqual(result.plan, EAT_BEFORE_AB1);
  const [url, options] = upstream.mock.calls[0].arguments;
  assert.equal(url, "https://openrouter.ai/api/v1/chat/completions");
  assert.equal(options.headers.Authorization, "Bearer or-key");
  assert.equal(options.headers["X-Title"], "Amrita 3D Campus Map");
  assert.ok(options.headers["HTTP-Referer"]);
  const body = JSON.parse(options.body);
  assert.equal(body.model, "openrouter/free");
  assert.match(body.messages[0].content, /Sopanam/);
  assert.match(body.messages[0].content, /Samudra/);
  assert.match(body.messages[0].content, /Prasada/);
  assert.match(body.messages[0].content, /Central Kitchen/);
  assert.ok(body.messages[0].content.length < 4800);
  assert.ok(options.signal instanceof AbortSignal);
});

test("Gemini 2.5 Flash runs first, then Flash-Lite, then Groq, then OpenRouter free", async t => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    calls.push(url);
    if (url.includes("generativelanguage")) return new Response("busy", { status: 503 });
    if (url.includes("groq.com")) return new Response("rate limited", { status: 429 });
    if (url.includes("openrouter.ai")) {
      assert.ok(llm.isAllowedFreeOpenRouterModel(JSON.parse(options.body).model));
      return chatReply(EAT_BEFORE_AB1);
    }
    throw new Error(`unexpected ${url}`);
  });
  const result = await llm.planTripWithWaterfall({ query: "eat before AB-1 exam" }, {
    env: { OPENROUTER_API_KEY: "a", GEMINI_API_KEY: "b", GROQ_API_KEY: "c" },
  });
  assert.equal(result.source, "openrouter-free");
  assert.ok(calls[0].includes("gemini-2.5-flash:"));
  assert.ok(calls[1].includes("gemini-2.5-flash-lite:"));
  assert.equal(calls.filter(u => u.includes("groq.com")).length, 3);
  assert.equal(calls.at(-1), "https://openrouter.ai/api/v1/chat/completions");
});

test("Gemini 2.5 Flash answers directly when configured alongside OpenRouter", async t => {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.ok(url.includes("gemini-2.5-flash:"));
    assert.equal(options.headers["x-goog-api-key"], "g-key");
    assert.equal(JSON.parse(options.body).generationConfig.responseMimeType, "application/json");
    return geminiReply(EAT_BEFORE_AB1);
  });
  const result = await llm.planTripWithWaterfall({ query: "eat before AB-1 exam" }, { env: { OPENROUTER_API_KEY: "a", GEMINI_API_KEY: "g-key" } });
  assert.equal(result.source, "gemini-free");
});

test("validator ignores harmless extra keys and rejects malformed plans", () => {
  const ok = llm.validateAbstractTripPlan(EAT_BEFORE_AB1);
  assert.deepEqual(ok, EAT_BEFORE_AB1);
  const withExtras = llm.validateAbstractTripPlan({
    ...EAT_BEFORE_AB1,
    confidence: 0.9,
    stops: [
      { kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1", reason: "Quick meal before exam", extraNote: "ignored" },
      { kind: "place", query: "ab1", reason: "Exam venue", lat: 10.9 },
    ],
  });
  assert.deepEqual(withExtras, EAT_BEFORE_AB1);
  const tennis = llm.validateAbstractTripPlan({
    intent: "multi_stop_trip",
    stops: [{ kind: "place", query: "tennis courts" }, { kind: "personal_slot", slot: "my_hostel" }],
    reply: "Tennis first, then your hostel.",
  });
  assert.equal(tennis.originQuery, null);
  assert.equal(tennis.stops[1].slot, "my_hostel");
  const stop = { kind: "place", query: "ab1" };
  const bad = [
    null, "plan", [], {},
    { ...EAT_BEFORE_AB1, intent: "teleport" },
    { ...EAT_BEFORE_AB1, stops: Array(6).fill(stop) },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "place", query: "" }] },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "place", query: "x".repeat(81) }] },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "category_near", category: "default" }] },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "category_near", category: "food", subtype: "pizza" }] },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "on_the_way", category: "hostel", subtype: "hostel" }] },
    { ...EAT_BEFORE_AB1, stops: [{ kind: "personal_slot", slot: "my_car" }] },
    { ...EAT_BEFORE_AB1, reply: "x".repeat(400) },
    { ...EAT_BEFORE_AB1, category: "parking" },
    { ...EAT_BEFORE_AB1, needsClarification: "yes" },
    { intent: "multi_stop_trip", stops: [], reply: "" },
  ];
  for (const plan of bad) assert.equal(llm.validateAbstractTripPlan(plan), null, JSON.stringify(plan)?.slice(0, 80));
  assert.deepEqual(llm.extractJsonObject("```json\n{\"a\":1}\n```"), { a: 1 });
  assert.equal(llm.extractJsonObject("not json {oops"), null);
});

test("malformed JSON from every provider means no plan", async t => {
  t.mock.method(globalThis, "fetch", async url => url.includes("generativelanguage")
    ? Response.json({ candidates: [{ content: { parts: [{ text: "Sure! Go to AB-1." }] } }] })
    : Response.json({ choices: [{ message: { content: "{\"intent\": \"multi_stop_trip\", \"stops\": [" } }] }));
  const result = await llm.planTripWithWaterfall({ query: "eat before AB-1 exam" }, {
    env: { OPENROUTER_API_KEY: "a", GEMINI_API_KEY: "b", CEREBRAS_API_KEY: "d" },
  });
  assert.equal(result, null);
});

test("intent cache and rate limiter helpers", () => {
  let clock = 0;
  const cache = llm.createIntentCache(2, 1000, () => clock);
  const value = { plan: EAT_BEFORE_AB1, source: "gemini-free" };
  cache.set("a", value); cache.set("b", value); cache.get("a"); cache.set("c", value);
  assert.equal(cache.get("b"), null); // least recently used was evicted
  assert.equal(cache.get("a"), value);
  clock = 1500;
  assert.equal(cache.get("a"), null); // expired
  assert.equal(llm.normalizeTripCacheKey({ query: "Eat before AB-1 exam!!" }), llm.normalizeTripCacheKey({ query: "  eat before ab 1 exam" }));

  clock = 0;
  const limiter = llm.createRateLimiter(2, 10_000, () => clock);
  assert.equal(limiter.check("ip"), 0);
  assert.equal(limiter.check("ip"), 0);
  assert.equal(limiter.check("ip"), 10);
  assert.equal(limiter.check("other"), 0);
  clock = 10_001;
  assert.equal(limiter.check("ip"), 0);
});

test("API: POST only, 503 without keys, 400 without a query", async () => {
  setKeys({});
  assert.equal((await call({ query: "eat before AB-1" }, { method: "GET" })).code, 405);
  const noKeys = await call({ query: "eat before AB-1" });
  assert.equal(noKeys.code, 503);
  assert.equal(noKeys.headers["cache-control"], "no-store");
  setKeys({ GEMINI_API_KEY: "g" });
  assert.equal((await call({}, { ip: "10.0.0.2" })).code, 400);
  assert.equal((await call({ query: "   " }, { ip: "10.0.0.2" })).code, 400);
});

test("API: returns the plan, then serves repeats from cache without calling upstream", async t => {
  setKeys({ OPENROUTER_API_KEY: "or-key" });
  const upstream = t.mock.method(globalThis, "fetch", async () => chatReply(EAT_BEFORE_AB1));
  const first = await call({ query: "Eat something before my exam in AB1", profileHints: { hasHostel: false, hasBlock: true, hasFavoriteCanteen: false } }, { ip: "10.0.0.3" });
  assert.equal(first.code, 200);
  assert.deepEqual(first.data, { plan: EAT_BEFORE_AB1, source: "openrouter-free", cached: false });
  const again = await call({ query: "eat something before my exam in ab1!", profileHints: { hasHostel: false, hasBlock: true, hasFavoriteCanteen: false } }, { ip: "10.0.0.4" });
  assert.deepEqual(again.data, { plan: EAT_BEFORE_AB1, source: "cache", cached: true });
  assert.equal(upstream.mock.callCount(), 1);
});

test("API: 502 without leaking upstream errors when every provider fails", async t => {
  setKeys({ OPENROUTER_API_KEY: "secret-or", GEMINI_API_KEY: "secret-g" });
  t.mock.method(globalThis, "fetch", async () => new Response("upstream says: invalid key secret-or", { status: 401 }));
  const failed = await call({ query: "a unique failing request" }, { ip: "10.0.0.5" });
  assert.equal(failed.code, 502);
  assert.equal(failed.data, undefined);
});

test("API: 16th request from one IP in 10 minutes gets 429 with Retry-After", async t => {
  setKeys({ GEMINI_API_KEY: "g" });
  t.mock.method(globalThis, "fetch", async () => geminiReply(EAT_BEFORE_AB1));
  for (let i = 0; i < 15; i += 1) {
    assert.equal((await call({ query: `rate limit check ${i}` }, { ip: "10.9.9.9" })).code, 200);
  }
  const limited = await call({ query: "one too many" }, { ip: "10.9.9.9" });
  assert.equal(limited.code, 429);
  assert.ok(Number(limited.headers["retry-after"]) > 0);
  assert.equal((await call({ query: "someone else" }, { ip: "10.8.8.8" })).code, 200);
  setKeys({});
});
