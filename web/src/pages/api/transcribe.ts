import { checkQuerySafety } from "@/lib/safetyGuard";
import type { NextApiRequest, NextApiResponse } from "next";
import { TRANSCRIPTION_HINTS } from "@/data/campusContext";
import { createRateLimiter } from "@/lib/llmProviders";

/**
 * POST /api/transcribe  { audioBase64, mimeType }  ->  { transcript }
 *
 * Server-side speech transcription via Gemini 2.5 Flash so iOS Safari multi-turn voice input
 * never hits WebKit's broken 2nd-turn webkitSpeechRecognition singleton bug.
 */
export const config = { api: { bodyParser: { sizeLimit: "2mb" } } };

const TRANSCRIBE_MODEL = "gemini-2.5-flash";
const MAX_BASE64_LEN = 2_100_000; // ~1.5 MB raw audio
const UPSTREAM_TIMEOUT_MS = 10_000;
const ALLOWED_MIME_TYPES = new Set([
  "audio/mp4",
  "audio/webm",
  "audio/ogg",
  "audio/wav",
  "audio/mpeg",
  "audio/aac",
  "audio/x-m4a",
  "audio/m4a",
]);

const limiter = createRateLimiter(30, 10 * 60 * 1000);

function clientIp(req: NextApiRequest): string {
  const forwarded = req.headers["x-forwarded-for"];
  const first = (Array.isArray(forwarded) ? forwarded[0] : forwarded)?.split(",")[0]?.trim();
  const real = req.headers["x-real-ip"];
  return first || (Array.isArray(real) ? real[0] : real) || req.socket?.remoteAddress || "unknown";
}

function normalizeMimeType(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const base = raw.split(";")[0]?.trim().toLowerCase() ?? "";
  if (!ALLOWED_MIME_TYPES.has(base)) return null;
  return base === "audio/x-m4a" || base === "audio/m4a" ? "audio/mp4" : base;
}

export default async function transcribeHandler(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).end();
  }

  const key = process.env.GEMINI_API_KEY;
  if (!key) {
    return res.status(503).end();
  }

  const body =
    typeof req.body === "object" && req.body !== null
      ? (req.body as Record<string, unknown>)
      : null;
  const mimeType = normalizeMimeType(body?.mimeType);
  const rawAudio = typeof body?.audioBase64 === "string" ? body.audioBase64.trim() : "";

  if (!mimeType || !rawAudio || rawAudio.length > MAX_BASE64_LEN) {
    return res.status(400).json({ error: "Invalid audio payload" });
  }

  const wait = limiter.check(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  try {
    const upstream = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${TRANSCRIBE_MODEL}:generateContent`,
      {
        method: "POST",
        headers: {
          "x-goog-api-key": key,
          "Content-Type": "application/json",
        },
        signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
        body: JSON.stringify({
          contents: [
            {
              role: "user",
              parts: [
                {
                  text:
                    "Transcribe the user's spoken request about Amrita Vishwa Vidyapeetham Coimbatore campus " +
                    "verbatim in plain English text only (no quotes, no markdown, no commentary). " +
                    "Normalize campus block names if clearly spoken (e.g. AB-1, AB-2, AB-3, AB-4, ASB). " +
                    `Campus vocabulary hints: ${TRANSCRIPTION_HINTS}. ` +
                    "If there is only silence or unintelligible noise, return an empty string.",
                },
                {
                  inlineData: {
                    mimeType,
                    data: rawAudio,
                  },
                },
              ],
            },
          ],
          generationConfig: {
            temperature: 0,
            maxOutputTokens: 120,
          },
        }),
      },
    );

    if (!upstream.ok) {
      return res.status(upstream.status === 429 ? 429 : 502).end();
    }

    const data = (await upstream.json()) as {
      candidates?: Array<{ finishReason?: string; content?: { parts?: Array<{ text?: string }> } }>;
    };
    const candidate = data.candidates?.[0];
    const transcript = (candidate?.content?.parts ?? []).map(part => part.text ?? "").join(" ")
      .replace(/^["'“”]+|["'“”]+$/g, "")
      .replace(/\s+/g, " ")
      .trim();
    // Never return untrusted model prose or a truncated, apparently safe prefix.
    const refusal = checkQuerySafety(transcript);
    if ((candidate?.finishReason && candidate.finishReason !== "STOP") || (transcript && refusal)) {
      return res.status(200).json({ transcript: "", blocked: true, support: refusal?.category === "support" || undefined });
    }
    return res.status(200).json({ transcript });
  } catch {
    return res.status(502).end();
  }
}
