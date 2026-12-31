import type { AbstractTripPlan, PlanTripRequest, PlanTripResponse } from "@/types/aiTrip";

const MULTI_STOP_PATTERN =
  /\b(?:before(?:\s+that|\s+going|\s+my|\s+class|\s+exam)?|after(?:\s+that)?|then|first\b.*\bthen|on\s+the\s+way|stop\s+(?:at|by)|along\s+the\s+way|from\s+.+\s+to\s+.+\s+and\s+|(?:i(?:'m|\s+am)|im|currently|starting)\s+(?:currently\s+)?(?:in|at|near|by|outside|inside|from)\s+|(?:go|head|walk|navigate)\s+to\s+.+\s+and\s+(?:eat|grab|get|lunch|dinner|breakfast|snack|coffee|tea|chai|juice|play|print|withdraw|pick\s+up|visit|stop|go|head|walk)|my\s+(?:hostel|room|bhavan|bhavanam|dorm|block|dept|department|fav(?:ou?rite)?\s+canteen|usual\s+canteen))\b/i;

/**
 * Lightweight gate so simple single lookups stay instant in Layer 0 (`campusAssistant.ts`)
 * and only natural multi-stop / personal-slot requests invoke `/api/plan-trip`.
 */
export function looksLikeMultiStopQuery(text: string): boolean {
  const trimmed = text.trim();
  if (trimmed.length < 4) {
    return false;
  }
  return MULTI_STOP_PATTERN.test(trimmed);
}

export interface RequestTripPlanOptions {
  apiEnabled: boolean;
  endpoint?: string;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
  localParse: (query: string) => AbstractTripPlan | null;
}

export interface RequestTripPlanResult {
  plan: AbstractTripPlan | null;
  source: PlanTripResponse["source"] | "local-parser";
  fallbackUsed: boolean;
  cached?: boolean;
}

function isValidPlanShape(value: unknown): value is AbstractTripPlan {
  if (!value || typeof value !== "object") {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.intent === "string" &&
    Array.isArray(candidate.stops) &&
    typeof candidate.reply === "string"
  );
}

/**
 * Request an AbstractTripPlan from `/api/plan-trip` when enabled, with automatic silent fallback
 * to the deterministic local parser on timeout, 429, 502, 503, network errors, or invalid JSON.
 */
export async function requestAbstractTripPlan(
  req: PlanTripRequest,
  opts: RequestTripPlanOptions,
): Promise<RequestTripPlanResult> {
  const runLocalFallback = (): RequestTripPlanResult => ({
    plan: opts.localParse(req.query),
    source: "local-parser",
    fallbackUsed: true,
  });

  if (!opts.apiEnabled) {
    return {
      plan: opts.localParse(req.query),
      source: "local-parser",
      fallbackUsed: false,
    };
  }

  const endpoint = opts.endpoint ?? "/api/plan-trip";
  const timeoutMs = opts.timeoutMs ?? 12000;
  const fetchFn = opts.fetchImpl ?? globalThis.fetch;
  if (typeof fetchFn !== "function") {
    return runLocalFallback();
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetchFn(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal: controller.signal,
    });
    if (!response.ok) {
      return runLocalFallback();
    }
    const data = (await response.json()) as Partial<PlanTripResponse>;
    if (!isValidPlanShape(data?.plan) || typeof data?.source !== "string") {
      return runLocalFallback();
    }
    return {
      plan: data.plan,
      source: data.source,
      fallbackUsed: false,
      cached: Boolean(data.cached),
    };
  } catch {
    return runLocalFallback();
  } finally {
    clearTimeout(timer);
  }
}
