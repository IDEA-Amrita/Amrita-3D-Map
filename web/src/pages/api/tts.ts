import { isWalkingCue } from "../../lib/safetyGuard";
import type { NextApiRequest, NextApiResponse } from "next";
import { formatForSpeech } from "../../lib/speechText";

/**
 * GET /api/tts?v=charon&t=<text>  ->  audio/wav  (Vercel CDN edge-cached)
 * POST /api/tts  { text }         ->  audio/wav
 *
 * Uses one consistent, warm, natural male Gemini TTS voice ("Charon") for spoken campus directions.
 * Strong CDN caching on GET ensures each phrase is synthesized once and served globally with zero rate limits.
 */

export const TTS_VOICE_NAME = "Charon";
export const TTS_MODEL = "gemini-2.5-flash-preview-tts";

const MAX_CACHE_ENTRIES = 200;
const RATE_LIMIT_MAX = 60;
const RATE_LIMIT_WINDOW_MS = 10 * 60 * 1000;
const UPSTREAM_TIMEOUT_MS = 12000;
const RETRY_DELAY_MS = 450;

interface CachedAudio {
  data: Buffer;
  contentType: string;
}

const audioCache = new Map<string, CachedAudio>();
const rateBuckets = new Map<string, number[]>();

/** Prepend a standard 44-byte RIFF/WAVE header onto raw little-endian linear PCM. */
export function pcmToWavBuffer(
  pcm: Buffer,
  sampleRate = 24000,
  channels = 1,
  bitsPerSample = 16,
): Buffer {
  const header = Buffer.alloc(44);
  const byteRate = sampleRate * channels * (bitsPerSample / 8);
  const blockAlign = channels * (bitsPerSample / 8);

  header.write("RIFF", 0);
  header.writeUInt32LE(36 + pcm.length, 4);
  header.write("WAVE", 8);
  header.write("fmt ", 12);
  header.writeUInt32LE(16, 16); // PCM fmt chunk size
  header.writeUInt16LE(1, 20); // PCM format = 1
  header.writeUInt16LE(channels, 22);
  header.writeUInt32LE(sampleRate, 24);
  header.writeUInt32LE(byteRate, 28);
  header.writeUInt16LE(blockAlign, 32);
  header.writeUInt16LE(bitsPerSample, 34);
  header.write("data", 36);
  header.writeUInt32LE(pcm.length, 40);

  return Buffer.concat([header, pcm]);
}

function clientIp(req: NextApiRequest): string {
  const forwarded = req.headers["x-forwarded-for"];
  const first = (Array.isArray(forwarded) ? forwarded[0] : forwarded)?.split(",")[0]?.trim();
  const real = req.headers["x-real-ip"];
  return first || (Array.isArray(real) ? real[0] : real) || req.socket?.remoteAddress || "unknown";
}

function checkRateLimit(ip: string, now = Date.now()): number {
  const cutoff = now - RATE_LIMIT_WINDOW_MS;
  const recent = (rateBuckets.get(ip) ?? []).filter((t) => t > cutoff);
  if (recent.length >= RATE_LIMIT_MAX) {
    rateBuckets.set(ip, recent);
    return Math.max(1, Math.ceil((recent[0] + RATE_LIMIT_WINDOW_MS - now) / 1000));
  }
  recent.push(now);
  rateBuckets.set(ip, recent);
  return 0;
}

function cacheGet(key: string): CachedAudio | undefined {
  const hit = audioCache.get(key);
  if (!hit) return undefined;
  audioCache.delete(key);
  audioCache.set(key, hit);
  return hit;
}

function cacheSet(key: string, value: CachedAudio): void {
  if (audioCache.has(key)) audioCache.delete(key);
  audioCache.set(key, value);
  if (audioCache.size > MAX_CACHE_ENTRIES) {
    const oldest = audioCache.keys().next().value;
    if (oldest !== undefined) audioCache.delete(oldest);
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function extractText(req: NextApiRequest): string {
  let raw: unknown;
  if (req.method === "GET") {
    const q = req.query?.t;
    raw = Array.isArray(q) ? q[0] : q;
  } else {
    raw =
      typeof req.body === "object" && req.body !== null
        ? (req.body as Record<string, unknown>).text
        : undefined;
  }
  return typeof raw === "string" ? raw.trim() : "";
}

function setCacheHeaders(res: NextApiResponse, isGet: boolean, hit: boolean): void {
  res.setHeader(
    "Cache-Control",
    isGet
      ? "public, max-age=86400, s-maxage=2592000, stale-while-revalidate=86400"
      : "public, max-age=86400",
  );
  res.setHeader("X-TTS-Voice", TTS_VOICE_NAME);
  res.setHeader("X-TTS-Cache", hit ? "HIT" : "MISS");
}

async function callGeminiTts(key: string, spoken: string, timeoutMs: number): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${TTS_MODEL}:generateContent?key=${encodeURIComponent(key)}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          contents: [
            {
              parts: [
                {
                  text: `Read the following campus walking direction aloud in a warm, calm, natural male voice at a steady conversational pace. Speak only the direction text verbatim:\n\n${spoken}`,
                },
              ],
            },
          ],
          generationConfig: {
            responseModalities: ["AUDIO"],
            speechConfig: {
              voiceConfig: {
                prebuiltVoiceConfig: {
                  voiceName: TTS_VOICE_NAME,
                },
              },
            },
          },
        }),
      },
    );
  } finally {
    clearTimeout(timer);
  }
}

export default async function ttsHandler(req: NextApiRequest, res: NextApiResponse) {
  const isGet = req.method === "GET";
  if (!isGet && req.method !== "POST") {
    res.setHeader("Allow", "GET, POST");
    return res.status(405).end();
  }

  const key = process.env.GEMINI_API_KEY;
  if (!key) {
    return res.status(503).end();
  }

  const text = extractText(req);
  if (!text) {
    return res.status(400).json({ error: "Missing text" });
  }

  if (!isWalkingCue(text)) return res.status(400).json({ error: "Expected a campus walking direction" });

  const cacheKey = `${TTS_VOICE_NAME.toLowerCase()}:${text.toLowerCase()}`;
  const hit = cacheGet(cacheKey);
  if (hit) {
    res.setHeader("Content-Type", hit.contentType);
    setCacheHeaders(res, isGet, true);
    return res.status(200).send(hit.data);
  }

  const wait = checkRateLimit(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  const spoken = formatForSpeech(text);
  const startedAt = Date.now();
  let upstream: Response | null = null;

  for (let attempt = 0; attempt < 2; attempt++) {
    const remaining = UPSTREAM_TIMEOUT_MS - (Date.now() - startedAt);
    if (remaining <= 500) break;
    try {
      upstream = await callGeminiTts(key, spoken, remaining);
      if (upstream.ok) break;
      const retryable = upstream.status === 429 || upstream.status >= 500;
      if (!retryable || attempt === 1) break;
    } catch {
      if (attempt === 1) {
        return res.status(502).end();
      }
    }
    const left = UPSTREAM_TIMEOUT_MS - (Date.now() - startedAt);
    if (left <= RETRY_DELAY_MS + 500) break;
    await sleep(RETRY_DELAY_MS);
  }

  if (!upstream || !upstream.ok) {
    return res.status(upstream?.status === 429 ? 429 : 502).end();
  }

  try {
    const payload = (await upstream.json()) as {
      candidates?: Array<{
        content?: {
          parts?: Array<{
            inlineData?: { data?: string; mimeType?: string };
          }>;
        };
      }>;
    };

    const inline = payload.candidates?.[0]?.content?.parts?.find((p) => p.inlineData?.data)?.inlineData;
    if (!inline?.data) {
      return res.status(502).end();
    }

    const rawAudio = Buffer.from(inline.data, "base64");
    const mime = inline.mimeType ?? "audio/L16;rate=24000";
    let audio: CachedAudio;

    if (/^audio\/(?:wav|mpeg|mp3|ogg)/i.test(mime)) {
      audio = { data: rawAudio, contentType: mime.split(";")[0] };
    } else {
      const rateMatch = mime.match(/rate=(\d+)/i);
      const sampleRate = rateMatch ? Math.max(8000, Math.min(48000, Number(rateMatch[1]))) : 24000;
      audio = { data: pcmToWavBuffer(rawAudio, sampleRate, 1, 16), contentType: "audio/wav" };
    }

    cacheSet(cacheKey, audio);
    res.setHeader("Content-Type", audio.contentType);
    setCacheHeaders(res, isGet, false);
    return res.status(200).send(audio.data);
  } catch {
    return res.status(502).end();
  }
}
