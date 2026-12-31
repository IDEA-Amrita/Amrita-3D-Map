import { timingSafeEqual } from "node:crypto";
import type { NextApiRequest, NextApiResponse } from "next";

export const config = { api: { bodyParser: { sizeLimit: "1kb" } } };

const model = "models/gemini-3.1-flash-live-preview";
const setup = {
  model,
  generationConfig: { responseModalities: ["AUDIO"] },
  outputAudioTranscription: {},
  systemInstruction: { parts: [{ text: `You are the friendly AI Campus Guide for Amrita Vishwa Vidyapeetham, Coimbatore (Ettimadai). Keep replies crisp and conversational (1 to 3 short sentences).
Use find_places before naming or recommending a campus destination. For hunger or food use "canteen".
Use get_place_details when the user asks what is inside a building, departments, floors, or sports facilities.
Use filter_category when the user wants to highlight or see all academic blocks, hostels, food spots, or sports venues (or "all" to clear).
Use focus_place to fly the 3D camera to a place without starting a walking route.
Use start_tour to begin a guided campus tour (freshers, parents, sports, or food).
Use only returned map facts. Mention the starting point and walking distance when proposing a route, and state clearly if it is a Main Gate preview.
Do not invent opening hours, menus, or accessibility details.
Amrita is a strictly substance-free campus. If asked about alcohol, cigarettes, tobacco, vapes, drugs, weapons, or inappropriate/illegal topics, do not call any map tools and politely reply that you cannot help with that request.
Only after an explicit affirmative reply to your route proposal, call start_route for that exact result ID. The map then takes over walking directions and ends the voice call.` }] },
  tools: [{ functionDeclarations: [
    {
      name: "find_places",
      description: "Look up campus destinations using a short place name, alias, department, or canteen. Returns mapped walking distances.",
      parameters: { type: "OBJECT", properties: { query: { type: "STRING" } }, required: ["query"] },
    },
    {
      name: "start_route",
      description: "Begin walking guidance for the previously offered place ID after the user says yes.",
      parameters: { type: "OBJECT", properties: { id: { type: "STRING" } }, required: ["id"] },
    },
    {
      name: "get_place_details",
      description: "Get verified highlights, floors, and departments for a place returned by the last find_places call.",
      parameters: { type: "OBJECT", properties: { id: { type: "STRING" } }, required: ["id"] },
    },
    {
      name: "focus_place",
      description: "Fly the 3D camera to focus on a place returned by the last find_places call without ending the conversation.",
      parameters: { type: "OBJECT", properties: { id: { type: "STRING" } }, required: ["id"] },
    },
    {
      name: "filter_category",
      description: "Highlight all places in a category on the 3D map (all, academic, hostel, food, or sports).",
      parameters: { type: "OBJECT", properties: { category: { type: "STRING" } }, required: ["category"] },
    },
    {
      name: "start_tour",
      description: "Start a guided 3D campus tour (freshers, parents, sports, or food).",
      parameters: { type: "OBJECT", properties: { tour_id: { type: "STRING" } }, required: ["tour_id"] },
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
