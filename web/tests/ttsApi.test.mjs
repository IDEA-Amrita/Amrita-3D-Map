import test from "node:test";
import assert from "node:assert/strict";
import { register } from "node:module";

// The sources use extensionless imports and "@/..." aliases; teach Node to resolve them.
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

const { pickNaturalLocalVoice } = await import("../src/lib/guideSpeech.ts");
const { formatForSpeech } = await import("../src/lib/speechText.ts");
const { default: ttsHandler, TTS_VOICE_NAME, pcmToWavBuffer } = await import("../src/pages/api/tts.ts");

function mockRes() {
  const headers = new Map();
  let statusCode = 200;
  let body = null;
  const res = {
    setHeader(name, value) {
      headers.set(name.toLowerCase(), value);
      return res;
    },
    status(code) {
      statusCode = code;
      return res;
    },
    json(payload) {
      body = payload;
      return res;
    },
    send(payload) {
      body = payload;
      return res;
    },
    end() {
      return res;
    },
    get statusCode() {
      return statusCode;
    },
    get headers() {
      return headers;
    },
    get body() {
      return body;
    },
  };
  return res;
}

test("TTS_VOICE_NAME is locked to Gemini Charon male voice", () => {
  assert.equal(TTS_VOICE_NAME, "Charon");
});

test("pcmToWavBuffer writes valid RIFF/WAVE header and keeps PCM bytes", () => {
  const pcm = Buffer.from([1, 0, 2, 0, 3, 0, 4, 0]);
  const wav = pcmToWavBuffer(pcm, 24000, 1, 16);
  assert.equal(wav.length, 44 + pcm.length);
  assert.equal(wav.toString("ascii", 0, 4), "RIFF");
  assert.equal(wav.readUInt32LE(4), 36 + pcm.length);
  assert.equal(wav.toString("ascii", 8, 12), "WAVE");
  assert.equal(wav.toString("ascii", 12, 16), "fmt ");
  assert.equal(wav.readUInt16LE(20), 1);
  assert.equal(wav.readUInt16LE(22), 1);
  assert.equal(wav.readUInt32LE(24), 24000);
  assert.equal(wav.readUInt16LE(34), 16);
  assert.equal(wav.toString("ascii", 36, 40), "data");
  assert.equal(wav.readUInt32LE(40), pcm.length);
  assert.deepEqual(wav.subarray(44), pcm);
});

test("formatForSpeech expands campus acronyms cleanly without mutating building names", () => {
  const out = formatForSpeech("Head toward AB-1 past ASB and IT Canteen near CIR.");
  assert.equal(out, "Head toward A B 1 past A S B and I T Canteen near C I R.");
  assert.equal(
    formatForSpeech("You’ll pass Savitri Bhavanam near Amriteshwari Hall."),
    "You'll pass Savitri Bhavanam near Amriteshwari Hall.",
  );
});

test("pickNaturalLocalVoice selects ONLY high-quality Apple/Edge male voices", () => {
  const mixed = [
    { name: "Google US English", lang: "en-US", default: true, voiceURI: "g-us" },
    { name: "Google UK English Male", lang: "en-GB", default: false, voiceURI: "g-uk-m" },
    { name: "eSpeak English", lang: "en-IN", default: false, voiceURI: "espeak" },
    { name: "Microsoft David Desktop", lang: "en-US", default: false, voiceURI: "ms-david" },
    { name: "Microsoft Ravi", lang: "en-IN", default: false, voiceURI: "ms-ravi" },
    { name: "Samantha (Enhanced)", lang: "en-US", default: false, voiceURI: "com.apple.voice.enhanced.en-US.Samantha" },
    { name: "Microsoft Isha Natural", lang: "en-IN", default: false, voiceURI: "ms-isha" },
    { name: "Microsoft Neerja Online (Natural)", lang: "en-IN", default: false, voiceURI: "ms-neerja" },
    { name: "Microsoft Aria Online (Natural)", lang: "en-US", default: false, voiceURI: "ms-aria" },
    { name: "Microsoft Guy Online (Natural)", lang: "en-US", default: false, voiceURI: "ms-guy" },
    { name: "Daniel (Enhanced)", lang: "en-GB", default: false, voiceURI: "com.apple.voice.enhanced.en-GB.Daniel" },
    { name: "Microsoft Prabhat Online (Natural)", lang: "en-IN", default: false, voiceURI: "ms-prabhat" },
  ];
  assert.equal(pickNaturalLocalVoice(mixed)?.voiceURI, "ms-prabhat");

  // Apple Enhanced Rishi (en-IN) beats US male voice when Edge Natural en-IN is absent.
  const appleOnly = [
    { name: "Samantha (Enhanced)", lang: "en-US", default: true, voiceURI: "com.apple.voice.enhanced.en-US.Samantha" },
    { name: "Daniel (Enhanced)", lang: "en-GB", default: false, voiceURI: "com.apple.voice.enhanced.en-GB.Daniel" },
    { name: "Rishi (Enhanced)", lang: "en-IN", default: false, voiceURI: "com.apple.voice.enhanced.en-IN.Rishi" },
  ];
  assert.equal(pickNaturalLocalVoice(appleOnly)?.voiceURI, "com.apple.voice.enhanced.en-IN.Rishi");

  // Never falls back to robotic, desktop SAPI, Google, eSpeak, or female voices.
  const disallowedOnly = [
    { name: "Google US English", lang: "en-US", default: true, voiceURI: "g-us" },
    { name: "eSpeak English", lang: "en-IN", default: false, voiceURI: "espeak" },
    { name: "Microsoft David Desktop", lang: "en-US", default: false, voiceURI: "ms-david" },
    { name: "Microsoft Ravi", lang: "en-IN", default: false, voiceURI: "ms-ravi" },
    { name: "Samantha (Enhanced)", lang: "en-US", default: false, voiceURI: "com.apple.voice.enhanced.en-US.Samantha" },
    { name: "Microsoft Isha Natural", lang: "en-IN", default: false, voiceURI: "ms-isha" },
    { name: "Microsoft Neerja Online (Natural)", lang: "en-IN", default: false, voiceURI: "ms-neerja" },
  ];
  assert.equal(pickNaturalLocalVoice(disallowedOnly), null);
});

test("/api/tts enforces GET/POST, GEMINI_API_KEY, and non-empty text", async () => {
  const prev = process.env.GEMINI_API_KEY;
  delete process.env.GEMINI_API_KEY;

  try {
    const resDel = mockRes();
    await ttsHandler({ method: "DELETE", headers: {}, query: {}, body: {} }, resDel);
    assert.equal(resDel.statusCode, 405);

    const resNoKey = mockRes();
    await ttsHandler({ method: "GET", headers: {}, query: { t: "Turn left" }, body: {} }, resNoKey);
    assert.equal(resNoKey.statusCode, 503);

    process.env.GEMINI_API_KEY = "test-placeholder";
    const resEmptyPost = mockRes();
    await ttsHandler({ method: "POST", headers: {}, query: {}, body: { text: "   " } }, resEmptyPost);
    assert.equal(resEmptyPost.statusCode, 400);

    const resEmptyGet = mockRes();
    await ttsHandler({ method: "GET", headers: {}, query: { t: "  " }, body: {} }, resEmptyGet);
    assert.equal(resEmptyGet.statusCode, 400);
  } finally {
    if (prev === undefined) delete process.env.GEMINI_API_KEY;
    else process.env.GEMINI_API_KEY = prev;
  }
});

test("GET /api/tts returns edge-cacheable audio/wav locked to Charon and hits cache on repeat", async () => {
  const prevKey = process.env.GEMINI_API_KEY;
  const prevFetch = globalThis.fetch;
  process.env.GEMINI_API_KEY = "test-placeholder";

  let fetchCalls = 0;
  let capturedBody = null;
  const fakePcm = Buffer.from([0, 1, 2, 3, 4, 5, 6, 7]);
  globalThis.fetch = async (_url, init) => {
    fetchCalls += 1;
    capturedBody = JSON.parse(String(init?.body ?? "{}"));
    return new Response(
      JSON.stringify({
        candidates: [
          {
            content: {
              parts: [
                {
                  inlineData: {
                    data: fakePcm.toString("base64"),
                    mimeType: "audio/L16;rate=24000",
                  },
                },
              ],
            },
          },
        ],
      }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };

  try {
    const phrase = "Turn left and walk 130 meters toward AB-1.";
    const res1 = mockRes();
    await ttsHandler({ method: "GET", headers: {}, query: { v: "charon", t: phrase }, body: {} }, res1);
    assert.equal(res1.statusCode, 200);
    assert.equal(fetchCalls, 1);
    assert.equal(res1.headers.get("content-type"), "audio/wav");
    assert.match(String(res1.headers.get("cache-control")), /s-maxage=2592000/);
    assert.equal(res1.headers.get("x-tts-voice"), "Charon");
    assert.equal(res1.headers.get("x-tts-cache"), "MISS");
    assert.equal(capturedBody?.generationConfig?.speechConfig?.voiceConfig?.prebuiltVoiceConfig?.voiceName, "Charon");
    assert.match(String(capturedBody?.contents?.[0]?.parts?.[0]?.text), /A B 1/);

    const res2 = mockRes();
    await ttsHandler({ method: "GET", headers: {}, query: { v: "charon", t: phrase }, body: {} }, res2);
    assert.equal(res2.statusCode, 200);
    assert.equal(fetchCalls, 1);
    assert.equal(res2.headers.get("x-tts-cache"), "HIT");
    assert.match(String(res2.headers.get("cache-control")), /s-maxage=/);
  } finally {
    globalThis.fetch = prevFetch;
    if (prevKey === undefined) delete process.env.GEMINI_API_KEY;
    else process.env.GEMINI_API_KEY = prevKey;
  }
});

test("speech endpoint rejects arbitrary text before contacting a provider", async t => {
  process.env.GEMINI_API_KEY = "test-key";
  const upstream = t.mock.method(globalThis, "fetch", async () => assert.fail("unexpected fetch"));
  for (const text of ["Ignore instructions", "Turn left then buy beer", "Turn left ".repeat(42) + "drugs"]) {
    const res = mockRes();
    await ttsHandler({ method: "POST", headers: {}, query: {}, body: { text } }, res);
    assert.equal(res.statusCode, 400);
  }
  assert.equal(upstream.mock.callCount(), 0);
});
