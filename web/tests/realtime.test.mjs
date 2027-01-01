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

test("no access code can mint a direct model session", async t => {
  process.env.GEMINI_API_KEY = "test-key";
  process.env.VOICE_ACCESS_CODE = "test-code";
  const upstream = t.mock.method(globalThis, "fetch", async () => assert.fail("unexpected model call"));
  assert.equal(await request(undefined, "GET"), 405);
  assert.equal(await request(), 410);
  assert.equal(await request("Bearer test-code"), 410);
  assert.equal(upstream.mock.callCount(), 0);
});
