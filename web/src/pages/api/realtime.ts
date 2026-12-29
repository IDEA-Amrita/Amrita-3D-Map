import { timingSafeEqual } from "node:crypto";
import type { NextApiRequest, NextApiResponse } from "next";

export const config = { api: { bodyParser: { sizeLimit: "1kb" } } };

const model = "models/gemini-3.1-flash-live-preview";
const setup = {
  model,
  generationConfig: { responseModalities: ["AUDIO"] },
  outputAudioTranscription: {},
  systemInstruction: { parts: [{ text: `You are the AI walking guide for Amrita Coimbatore. Reply in one or two short sentences.
Use find_places before recommending a destination. For hunger or food use "canteen".
Use only returned map facts. Mention the starting point and walking distance, then ask if the user wants to go.
For Main Gate previews state that it is a preview. Do not assume current location, opening hours, menu, or accessibility.
If there are no results ask for a different name. Do not invent directions.
Only after an explicit affirmative reply to your proposal call start_route for that exact result.
The map takes over walking directions and closes the conversation when guidance begins.` }] },
  tools: [{ functionDeclarations: [
    {
      name: "find_places",
      description: "Look up campus destinations using a short place name, alias or canteen. Returns mapped walking distances.",
      parameters: { type: "OBJECT", properties: { query: { type: "STRING" } }, required: ["query"] },
    },
    {
      name: "start_route",
      description: "Begin guidance for the previously offered place ID after the user says yes.",
      parameters: { type: "OBJECT", properties: { id: { type: "STRING" } }, required: ["id"] },
    },
  ] }],
};

// Limit accidental reconnects in the private pilot. Public deployments need shared rate limits.
let nextRequest = 0;

export default async function realtime(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).end();
  const { GEMINI_API_KEY: key, VOICE_ACCESS_CODE: code } = process.env;
  if (!key || !code) return res.status(503).end();
  const auth = Buffer.from(req.headers.authorization ?? "");
  const expected = Buffer.from("Bearer " + code);
  if (auth.length !== expected.length || !timingSafeEqual(auth, expected)) return res.status(403).end();

  const now = Date.now();
  if (now < nextRequest) return res.status(429).end();
  nextRequest = now + 5000;
  try {
    // Lock the entire setup on the server. Only the short-lived token goes to the client.
    const result = await fetch("https://generativelanguage.googleapis.com/v1beta/auth_tokens", {
      method: "POST",
      headers: { "x-goog-api-key": key, "Content-Type": "application/json" },
      body: JSON.stringify({
        uses: 1,
        newSessionExpireTime: new Date(now + 60000).toISOString(),
        expireTime: new Date(now + 120000).toISOString(),
        bidiGenerateContentSetup: setup,
      }),
      signal: AbortSignal.timeout(15000),
    });
    if (!result.ok) return res.status(result.status === 429 ? 429 : 502).end();
    const { name } = await result.json();
    if (typeof name !== "string" || !name.startsWith("auth_tokens/")) return res.status(502).end();
    return res.status(200).json({ token: name, model });
  } catch {
    return res.status(502).end();
  }
}
