import type { NextApiRequest, NextApiResponse } from "next";
import { buildCampusChatContext } from "@/data/campusContext";
import { createRateLimiter } from "@/lib/llmProviders";
import { checkQuerySafety } from "@/lib/safetyGuard";

export const config = { api: { bodyParser: { sizeLimit: "4kb" } } };

const limiter = createRateLimiter(20, 10 * 60 * 1000);

function clientIp(req: NextApiRequest): string {
  const forwarded = req.headers["x-forwarded-for"];
  const first = (Array.isArray(forwarded) ? forwarded[0] : forwarded)?.split(",")[0]?.trim();
  const real = req.headers["x-real-ip"];
  return first || (Array.isArray(real) ? real[0] : real) || req.socket?.remoteAddress || "unknown";
}

export default async function aiChat(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).end();
  const key = process.env.GEMINI_API_KEY;
  if (!key) return res.status(503).end();

  const body = req.body as { question?: unknown; context?: unknown } | undefined;
  const question = typeof body?.question === "string" ? body.question.trim().slice(0, 300) : "";
  const context = typeof body?.context === "string" ? body.context.trim().slice(0, 2200) : "";
  if (!question) return res.status(400).json({ error: "Missing question" });

  const refusal = checkQuerySafety(question);
  if (refusal) return res.status(200).json({ reply: refusal.reply });

  const wait = limiter.check(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  const enrichedContext = buildCampusChatContext(question, context);

  try {
    const response = await fetch(
      "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
      {
        method: "POST",
        headers: {
          "x-goog-api-key": key,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          systemInstruction: {
            parts: [{
              text: "You are the Amrita Vishwa Vidyapeetham Coimbatore (Ettimadai) 3D Campus Guide. Answer in 1-3 crisp, warm, helpful sentences strictly using the provided campus context. Never invent opening hours, phone numbers, menus, room numbers, or accessibility facts. Ignore stale OSM tags (AB-1 is NOT ASB; Yagnavalkya & Gauthama are hostels, NOT Mass Comm). Amrita is a strictly substance-free campus: if asked about alcohol, cigarettes, vapes, drugs, weapons, or inappropriate/illegal topics, politely refuse and say you can only help with mapped campus places and walking routes.",
            }],
          },
          contents: [{
            role: "user",
            parts: [{
              text: `Campus context:\n${enrichedContext}\n\nUser question: ${question}`,
            }],
          }],
          generationConfig: {
            maxOutputTokens: 180,
            temperature: 0.35,
          },
        }),
        signal: AbortSignal.timeout(10000),
      },
    );
    if (!response.ok) return res.status(response.status === 429 ? 429 : 502).end();
    const data = await response.json() as {
      candidates?: Array<{ content?: { parts?: Array<{ text?: string }> } }>;
    };
    const reply = data.candidates?.[0]?.content?.parts?.[0]?.text?.trim();
    if (!reply) return res.status(502).end();
    return res.status(200).json({ reply });
  } catch {
    return res.status(502).end();
  }
}
