import test from "node:test";
import assert from "node:assert/strict";
import { pickNaturalLocalVoice } from "../src/lib/guideSpeech.ts";
import ttsHandler, { pcmToWavBuffer } from "../src/pages/api/tts.ts";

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

test("pickNaturalLocalVoice excludes robotic Google Translate / eSpeak voices", () => {
  const voices = [
    { name: "Google US English", lang: "en-US", default: true, voiceURI: "g-us" },
    { name: "Google UK English Female", lang: "en-GB", default: false, voiceURI: "g-uk" },
    { name: "eSpeak English", lang: "en-IN", default: false, voiceURI: "espeak" },
    { name: "Samantha (Enhanced)", lang: "en-US", default: false, voiceURI: "sam-enh" },
    { name: "Microsoft Isha Natural", lang: "en-IN", default: false, voiceURI: "ms-isha" },
  ];
  const picked = pickNaturalLocalVoice(voices);
  assert.ok(picked);
  assert.equal(picked.voiceURI, "ms-isha");

  const onlyRobotic = [
    { name: "Google US English", lang: "en-US", default: true, voiceURI: "g-us" },
  ];
  assert.equal(pickNaturalLocalVoice(onlyRobotic)?.voiceURI, "g-us");
  assert.equal(pickNaturalLocalVoice([{ name: "Hindi", lang: "hi-IN", default: true, voiceURI: "hi" }]), null);
});

test("/api/tts enforces POST, GEMINI_API_KEY, and non-empty text", async () => {
  const prev = process.env.GEMINI_API_KEY;
  delete process.env.GEMINI_API_KEY;

  const resGet = mockRes();
  await ttsHandler({ method: "GET", headers: {}, body: {} }, resGet);
  assert.equal(resGet.statusCode, 405);

  const resNoKey = mockRes();
  await ttsHandler({ method: "POST", headers: {}, body: { text: "Turn left" } }, resNoKey);
  assert.equal(resNoKey.statusCode, 503);

  process.env.GEMINI_API_KEY = "test-placeholder";
  const resEmpty = mockRes();
  await ttsHandler({ method: "POST", headers: {}, body: { text: "   " } }, resEmpty);
  assert.equal(resEmpty.statusCode, 400);

  if (prev === undefined) delete process.env.GEMINI_API_KEY;
  else process.env.GEMINI_API_KEY = prev;
});
