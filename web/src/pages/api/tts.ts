import type { NextApiRequest, NextApiResponse } from "next";

/**
 * POST /api/tts  { text }  ->  audio/wav
 *
 * Uses a single warm, natural Gemini TTS voice ("Aoede") for spoken campus directions
 * and caches audio in memory so repeated turns play instantaneously with zero robotic TTS.
 * Falls back cleanly via 503/502 when no GEMINI_API_KEY is configured or upstream fails.
 */

export const TTS_VOICE_NAME = "Aoede";
export const TTS_MODEL = "gemini-2.5-flash-preview-tts";

const MAX_TEXT_LEN = 360;
const MAX_CACHE_ENTRIES = 80;
const RATE_LIMIT_MAX = 40;
const RATE_LIMIT_WINDOW_MS = 10 * 60 * 1000;
const UPSTREAM_TIMEOUT_MS = 8000;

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

export default async function ttsHandler(req: NextApiRequest, res: NextApiResponse) {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).end();
  }

  const key = process.env.GEMINI_API_KEY;
  if (!key) {
    return res.status(503).end();
  }

  const rawText =
    typeof req.body === "object" && req.body !== null
      ? (req.body as Record<string, unknown>).text
      : undefined;
  const text = typeof rawText === "string" ? rawText.replace(/\s+/g, " ").trim().slice(0, MAX_TEXT_LEN) : "";
  if (!text) {
    return res.status(400).json({ error: "Missing text" });
  }

  const cacheKey = text.toLowerCase();
  const hit = cacheGet(cacheKey);
  if (hit) {
    res.setHeader("Content-Type", hit.contentType);
    res.setHeader("Cache-Control", "public, max-age=86400");
    res.setHeader("X-TTS-Cache", "HIT");
    return res.status(200).send(hit.data);
  }

  const wait = checkRateLimit(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), UPSTREAM_TIMEOUT_MS);

  try {
    const upstream = await fetch(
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
                  text: `Speak warmly, naturally, and concisely like a friendly campus walking guide: ${text}`,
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

    if (!upstream.ok) {
      return res.status(502).end();
    }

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
    res.setHeader("Cache-Control", "public, max-age=86400");
    res.setHeader("X-TTS-Cache", "MISS");
    return res.status(200).send(audio.data);
  } catch {
    return res.status(502).end();
  } finally {
    clearTimeout(timer);
  }
}
