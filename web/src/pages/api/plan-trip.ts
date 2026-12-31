import type { NextApiRequest, NextApiResponse } from "next";
import type { PlanTripRequest, PlanTripResponse } from "@/types/aiTrip";
import {
  createIntentCache,
  createRateLimiter,
  hasAnyTripProvider,
  normalizeTripCacheKey,
  planTripWithWaterfall,
} from "@/lib/llmProviders";
import { checkQuerySafety } from "@/lib/safetyGuard";

/**
 * POST /api/plan-trip  { query, originName?, profileHints? }  ->  { plan, source, cached }
 *
 * Turns a free-text campus request into an AbstractTripPlan using only free LLM tiers
 * (see llmProviders.ts). 503 when no provider key is configured and 502 when every provider
 * fails, so the client falls back to its offline parser. Upstream errors and keys never leak.
 */

export const config = { api: { bodyParser: { sizeLimit: "4kb" } } };

const cache = createIntentCache(500, 24 * 60 * 60 * 1000);
const limiter = createRateLimiter(15, 10 * 60 * 1000);

function clientIp(req: NextApiRequest): string {
  const forwarded = req.headers["x-forwarded-for"];
  const first = (Array.isArray(forwarded) ? forwarded[0] : forwarded)?.split(",")[0]?.trim();
  const real = req.headers["x-real-ip"];
  return first || (Array.isArray(real) ? real[0] : real) || req.socket?.remoteAddress || "unknown";
}

function readRequest(body: unknown): PlanTripRequest | null {
  if (typeof body !== "object" || body === null) return null;
  const raw = body as Record<string, unknown>;
  const query = typeof raw.query === "string" ? raw.query.trim().slice(0, 300) : "";
  if (!query) return null;
  const request: PlanTripRequest = { query };
  if (typeof raw.originName === "string" && raw.originName.trim()) {
    request.originName = raw.originName.trim().slice(0, 80);
  }
  const hints = raw.profileHints as Record<string, unknown> | undefined;
  if (hints && typeof hints === "object") {
    request.profileHints = {
      hasHostel: hints.hasHostel === true,
      hasBlock: hints.hasBlock === true,
      hasFavoriteCanteen: hints.hasFavoriteCanteen === true,
    };
  }
  return request;
}

export default async function planTrip(req: NextApiRequest, res: NextApiResponse) {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).end();
  }
  if (!hasAnyTripProvider()) return res.status(503).end();

  const request = readRequest(req.body);
  if (!request) return res.status(400).json({ error: "Missing query" });

  const refusal = checkQuerySafety(request.query);
  if (refusal) {
    const body: PlanTripResponse = {
      plan: { intent: "unknown", stops: [], originQuery: null, reply: refusal.reply },
      source: "guard",
      cached: false,
    };
    return res.status(200).json(body);
  }

  const wait = limiter.check(clientIp(req));
  if (wait > 0) {
    res.setHeader("Retry-After", String(wait));
    return res.status(429).end();
  }

  const key = normalizeTripCacheKey(request);
  const hit = cache.get(key);
  if (hit) {
    const body: PlanTripResponse = { plan: hit.plan, source: "cache", cached: true };
    return res.status(200).json(body);
  }

  try {
    const result = await planTripWithWaterfall(request);
    if (!result) return res.status(502).end();
    cache.set(key, result);
    const body: PlanTripResponse = { plan: result.plan, source: result.source, cached: false };
    return res.status(200).json(body);
  } catch {
    return res.status(502).end();
  }
}
