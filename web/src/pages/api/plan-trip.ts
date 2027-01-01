import type { NextApiRequest, NextApiResponse } from "next";
import type { PlanTripResponse } from "@/types/aiTrip";
import { createRateLimiter } from "@/lib/llmProviders";
import { parseLocalTripPlan } from "@/lib/localTripParser";
import { checkQuerySafety } from "@/lib/safetyGuard";

export const config = { api: { bodyParser: { sizeLimit: "4kb" } } };

const limiter = createRateLimiter(15, 10 * 60 * 1000);

function clientIp(req: NextApiRequest): string {
  const forwarded = req.headers["x-forwarded-for"];
  const first = (Array.isArray(forwarded) ? forwarded[0] : forwarded)?.split(",")[0]?.trim();
  const real = req.headers["x-real-ip"];
  return first || (Array.isArray(real) ? real[0] : real) || req.socket?.remoteAddress || "unknown";
}

export default async function planTrip(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).end();
  }

  const query = req.body?.query;
  if (typeof query !== "string" || !query.trim()) {
    return res.status(400).json({ error: "Missing query" });
  }

  const wait = limiter.check(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  // Compatibility for older clients. Ignore free-text origin and profile fields.
  const refusal = checkQuerySafety(query);
  const plan = refusal ? null : parseLocalTripPlan(query);
  const body: PlanTripResponse = {
    plan: plan ?? {
      intent: "unknown", stops: [], originQuery: null,
      reply: refusal?.reply ?? "Please specify the campus stops in order.",
    },
    source: plan ? "local-parser" : "guard",
    cached: false,
  };
  return res.status(200).json(body);
}
