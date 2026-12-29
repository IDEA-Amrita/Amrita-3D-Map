import test from "node:test";
import assert from "node:assert/strict";
import realtime from "../src/pages/api/realtime.ts";

function request(authorization, method = "POST") {
  const req = { method, headers: { authorization } };
  const res = {
    setHeader() {},
    status(code) { this.code = code; return this; },
    end() { return this.code; },
    json(data) { return [this.code, data]; },
  };
  return realtime(req, res);
}

test("Gemini issues one constrained session per authorized request", async t => {
  // This test file runs in its own Node test process. No network requests.
  process.env.GEMINI_API_KEY = "test-key";
  process.env.VOICE_ACCESS_CODE = "test-code";
  const model = "models/gemini-3.1-flash-live-preview";
  const upstream = t.mock.method(globalThis, "fetch", async () =>
    Response.json({ name: "auth_tokens/mock", extra: "never forward" }));
  assert.equal(await request(undefined, "GET"), 405);
  assert.equal(await request(), 403);
  assert.equal(await request("Bearer fake-code"), 403);
  assert.equal(upstream.mock.callCount(), 0);
  assert.deepEqual(await request("Bearer test-code"), [200, { token: "auth_tokens/mock", model }]);
  const [url, options] = upstream.mock.calls[0].arguments;
  assert.equal(url, "https://generativelanguage.googleapis.com/v1beta/auth_tokens");
  assert.equal(options.headers["x-goog-api-key"], "test-key");
  const session = JSON.parse(options.body);
  assert.equal(session.uses, 1);
  assert.ok(Date.parse(session.expireTime) <= Date.now() + 120000);
  assert.ok(Date.parse(session.newSessionExpireTime) < Date.parse(session.expireTime));
  assert.equal(session.bidiGenerateContentSetup.model, model);
  assert.deepEqual(session.bidiGenerateContentSetup.tools[0].functionDeclarations.map(tool => tool.name),
    ["find_places", "start_route", "get_place_details", "focus_place", "filter_category", "start_tour"]);
  assert.equal(await request("Bearer test-code"), 429);
  delete process.env.GEMINI_API_KEY;
  assert.equal(await request("Bearer test-code"), 503);
  assert.equal(upstream.mock.callCount(), 1);
});
