import type { AbstractTripPlan, PlanTripRequest, PlanTripResponse, TripStopSpec } from "@/types/aiTrip";
import type { BuildingCategory, FilterCategory } from "@/types/campus";

/**
 * Zero-cost multi-provider LLM waterfall for /api/plan-trip (AI roadmap, Member 2).
 *
 * The model only turns a sentence into a tiny `AbstractTripPlan` (~100 tokens). It never sees or
 * produces coordinates, distances or times: the A* solver on the client handles all geometry.
 *
 * Order: OpenRouter free -> Gemini free tier -> Groq free (optional) -> Cerebras free (optional).
 * Any 429 / 5xx / timeout / malformed reply moves on to the next provider; if all fail the caller
 * gets `null` and the browser falls back to its offline parser.
 */

export type ProviderSource = PlanTripResponse["source"];
type Env = Record<string, string | undefined>;
type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export interface WaterfallOptions {
  env?: Env;
  fetchImpl?: FetchLike;
  /** Site URL sent to OpenRouter as HTTP-Referer. */
  referer?: string;
}

export interface WaterfallResult {
  plan: AbstractTripPlan;
  source: Exclude<ProviderSource, "cache">;
}

// ---------------------------------------------------------------------------------------------
// Cost guard: only OpenRouter's free router or `:free` model variants are ever sent upstream, so
// the team's remaining paid credit balance can never be charged.
// ---------------------------------------------------------------------------------------------

export const OPENROUTER_FREE_MODELS = ["openrouter/free", "scaledown/toolcall:free", "z-ai/glm-5.3:free"] as const;

export function isAllowedFreeOpenRouterModel(id: unknown): id is string {
  if (typeof id !== "string") return false;
  const model = id.trim();
  if (model !== id || model.length > 100) return false;
  if (model === "openrouter/free") return true;
  return /^[a-z0-9][a-z0-9._-]*\/[a-z0-9][a-z0-9._-]*:free$/i.test(model);
}

/** Throws for any model that could cost money. Called right before every OpenRouter request. */
export function assertFreeOpenRouterModel(id: unknown): string {
  if (!isAllowedFreeOpenRouterModel(id)) {
    throw new Error(`Refusing paid OpenRouter model: ${String(id).slice(0, 60)}`);
  }
  return id;
}

const OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions";
const GEMINI_MODEL = "gemini-2.5-flash-lite";
const GROQ_URL = "https://api.groq.com/openai/v1/chat/completions";
const GROQ_MODELS = ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"];
const CEREBRAS_URL = "https://api.cerebras.ai/v1/chat/completions";
const CEREBRAS_MODEL = "llama3.1-8b";

const TIMEOUT_MS = { openrouter: 10_000, gemini: 8_000, groq: 6_000, cerebras: 6_000 } as const;
const MAX_OUTPUT_TOKENS = 320;

// ---------------------------------------------------------------------------------------------
// Prompt
// ---------------------------------------------------------------------------------------------

export const TRIP_SYSTEM_PROMPT = [
  "You turn a student's request about Amrita Vishwa Vidyapeetham Coimbatore (Ettimadai) campus into JSON.",
  "Reply with ONE JSON object only, no prose:",
  '{"intent":"multi_stop_trip|single_route|place_info|filter_category|tour|unknown","stops":[...],"originQuery":string|null,"category"?:"all|academic|hostel|food|sports","reply":string,"needsClarification"?:boolean}',
  "Each stop is one of:",
  '{"kind":"place","query":"<place name>","reason"?:string}',
  '{"kind":"category_near","category":"food|sports|hostel|academic|admin|landmark","subtype"?:"canteen|mess|gym|court|hostel|bank|clinic|parcel","anchor"?:"<place the stop must be near>","reason"?:string}',
  '{"kind":"on_the_way","category":"...","subtype"?:"canteen|mess|gym|court|bank|clinic|parcel","reason"?:string}',
  '{"kind":"personal_slot","slot":"my_hostel|my_block|favorite_canteen","reason"?:string}',
  "Rules: list stops in the order the student will visit them. \"X before Y\" -> [X, Y]. \"Y, but before that X\" -> [X, Y]. \"X after Y\" -> [Y, X].",
  '"eat before my exam in AB-1" -> [{"kind":"category_near","category":"food","subtype":"canteen","anchor":"ab1"},{"kind":"place","query":"ab1"}].',
  '"go to my hostel, but before that play tennis" -> [{"kind":"place","query":"tennis courts"},{"kind":"personal_slot","slot":"my_hostel"}].',
  '"stop at a canteen on the way from Main Gate to AB-2" -> originQuery "Main Gate", [{"kind":"on_the_way","category":"food","subtype":"canteen"},{"kind":"place","query":"ab2"}].',
  'If the student states where they currently are ("I\'m in ASB right now...", "currently at Library", "from Main Gate"), ALWAYS set "originQuery" to that place, overriding "Current start point".',
  '"I\'m in ASB right now and I need to go to AB-1 and eat lunch" -> originQuery "ASB", [{"kind":"place","query":"ab1"},{"kind":"category_near","category":"food","subtype":"canteen","anchor":"ab1"}].',
  "Canteens: Main Canteen = Sopanam, IT Canteen = Samudra (near AB-2), MBA Canteen = Prasada. Use the common name in queries.",
  "\"my hostel\", \"my block\", \"my favourite canteen\" are personal_slot stops. At most 5 stops.",
  "Never state distances, walking times, opening hours, menus or phone numbers. reply is one short friendly sentence about the plan.",
  'Amrita is a strictly substance-free campus. If asked for alcohol, cigarettes, vapes, drugs, weapons, or inappropriate/illegal requests, return intent "unknown", stops [], and reply "I can\'t help with that request.".',
  "If the request is unclear, set needsClarification true, keep stops empty and ask one short question in reply.",
].join("\n");

export function buildTripUserPrompt(req: PlanTripRequest): string {
  const lines = [`Request: ${req.query.trim().slice(0, 300)}`];
  if (req.originName) lines.push(`Current start point: ${req.originName.trim().slice(0, 80)}`);
  const hints = req.profileHints;
  if (hints) {
    lines.push(
      `Saved on device: hostel ${hints.hasHostel ? "yes" : "no"}, block ${hints.hasBlock ? "yes" : "no"}, favourite canteen ${hints.hasFavoriteCanteen ? "yes" : "no"}`,
    );
  }
  return lines.join("\n");
}

// ---------------------------------------------------------------------------------------------
// Validation
// ---------------------------------------------------------------------------------------------

const INTENTS = new Set<AbstractTripPlan["intent"]>([
  "multi_stop_trip", "single_route", "place_info", "filter_category", "tour", "unknown",
]);
const STOP_CATEGORIES = new Set<Exclude<BuildingCategory, "default">>([
  "academic", "hostel", "food", "sports", "admin", "landmark",
]);
const FILTERS = new Set<FilterCategory>(["all", "academic", "hostel", "food", "sports"]);
const NEAR_SUBTYPES = new Set(["canteen", "mess", "gym", "court", "hostel", "bank", "clinic", "parcel"]);
const WAY_SUBTYPES = new Set(["canteen", "mess", "gym", "court", "bank", "clinic", "parcel"]);
const SLOTS = new Set(["my_hostel", "my_block", "favorite_canteen"]);

export const MAX_STOPS = 5;
const MAX_QUERY = 80;
const MAX_REASON = 80;
const MAX_REPLY = 280;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Short trimmed string, or undefined when absent. Returns null when present but invalid. */
function optionalText(value: unknown, max: number): string | undefined | null {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "string") return null;
  const text = value.trim();
  if (text.length > max) return null;
  return text || undefined;
}

function onlyKeys(value: Record<string, unknown>, allowed: string[]): boolean {
  return Object.keys(value).every(key => allowed.includes(key));
}

function validateStop(raw: unknown): TripStopSpec | null {
  if (!isObject(raw)) return null;
  const reason = optionalText(raw.reason, MAX_REASON);
  if (reason === null) return null;
  const withReason = <T extends object>(stop: T) => (reason ? { ...stop, reason } : stop);

  switch (raw.kind) {
    case "place": {
      if (!onlyKeys(raw, ["kind", "query", "reason"])) return null;
      const query = optionalText(raw.query, MAX_QUERY);
      if (!query) return null;
      return withReason({ kind: "place" as const, query });
    }
    case "category_near": {
      if (!onlyKeys(raw, ["kind", "category", "subtype", "anchor", "reason"])) return null;
      if (!STOP_CATEGORIES.has(raw.category as never)) return null;
      if (raw.subtype !== undefined && raw.subtype !== null && !NEAR_SUBTYPES.has(raw.subtype as string)) return null;
      const anchor = optionalText(raw.anchor, MAX_QUERY);
      if (anchor === null) return null;
      const stop: Extract<TripStopSpec, { kind: "category_near" }> = {
        kind: "category_near",
        category: raw.category as Exclude<BuildingCategory, "default">,
      };
      if (typeof raw.subtype === "string") stop.subtype = raw.subtype as typeof stop.subtype;
      if (anchor) stop.anchor = anchor;
      return withReason(stop);
    }
    case "on_the_way": {
      if (!onlyKeys(raw, ["kind", "category", "subtype", "reason"])) return null;
      if (!STOP_CATEGORIES.has(raw.category as never)) return null;
      if (raw.subtype !== undefined && raw.subtype !== null && !WAY_SUBTYPES.has(raw.subtype as string)) return null;
      const stop: Extract<TripStopSpec, { kind: "on_the_way" }> = {
        kind: "on_the_way",
        category: raw.category as Exclude<BuildingCategory, "default">,
      };
      if (typeof raw.subtype === "string") stop.subtype = raw.subtype as typeof stop.subtype;
      return withReason(stop);
    }
    case "personal_slot": {
      if (!onlyKeys(raw, ["kind", "slot", "reason"])) return null;
      if (!SLOTS.has(raw.slot as string)) return null;
      return withReason({ kind: "personal_slot" as const, slot: raw.slot as "my_hostel" | "my_block" | "favorite_canteen" });
    }
    default:
      return null;
  }
}

/**
 * Strict runtime check of whatever a model returned. Unknown fields, wrong enums, oversized
 * strings or more than 5 stops reject the whole plan (the next provider gets a turn).
 */
export function validateAbstractTripPlan(raw: unknown): AbstractTripPlan | null {
  if (!isObject(raw)) return null;
  if (!onlyKeys(raw, ["intent", "stops", "originQuery", "category", "reply", "needsClarification"])) return null;
  if (!INTENTS.has(raw.intent as never)) return null;
  const stopsRaw = raw.stops ?? [];
  if (!Array.isArray(stopsRaw) || stopsRaw.length > MAX_STOPS) return null;
  const stops: TripStopSpec[] = [];
  for (const item of stopsRaw) {
    const stop = validateStop(item);
    if (!stop) return null;
    stops.push(stop);
  }
  const reply = optionalText(raw.reply, MAX_REPLY);
  if (reply === null) return null;
  const originQuery = optionalText(raw.originQuery, MAX_QUERY);
  if (originQuery === null) return null;
  if (raw.category !== undefined && raw.category !== null && !FILTERS.has(raw.category as never)) return null;
  if (raw.needsClarification !== undefined && typeof raw.needsClarification !== "boolean") return null;

  const plan: AbstractTripPlan = {
    intent: raw.intent as AbstractTripPlan["intent"],
    stops,
    originQuery: originQuery ?? null,
    reply: reply ?? "",
  };
  if (typeof raw.category === "string") plan.category = raw.category as FilterCategory;
  if (raw.needsClarification === true) plan.needsClarification = true;
  if (plan.intent === "multi_stop_trip" && stops.length === 0 && !plan.needsClarification) return null;
  return plan;
}

/** Pulls the first JSON object out of a model reply (tolerates ```json fences and stray prose). */
export function extractJsonObject(text: unknown): unknown {
  if (typeof text !== "string") return null;
  const trimmed = text.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
  const start = trimmed.indexOf("{");
  const end = trimmed.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(trimmed.slice(start, end + 1));
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------------------------
// Providers
// ---------------------------------------------------------------------------------------------

async function postJson(fetchImpl: FetchLike, url: string, headers: Record<string, string>, body: unknown, timeoutMs: number) {
  const response = await fetchImpl(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (!response.ok) return null;
  return response.json() as Promise<unknown>;
}

function chatContent(data: unknown): unknown {
  const choices = isObject(data) ? data.choices : undefined;
  const first = Array.isArray(choices) ? choices[0] : undefined;
  const message = isObject(first) ? first.message : undefined;
  return isObject(message) ? message.content : undefined;
}

async function tryChat(
  fetchImpl: FetchLike,
  url: string,
  key: string,
  model: string,
  req: PlanTripRequest,
  timeoutMs: number,
  extraHeaders: Record<string, string> = {},
): Promise<AbstractTripPlan | null> {
  try {
    const data = await postJson(fetchImpl, url, { Authorization: `Bearer ${key}`, ...extraHeaders }, {
      model,
      messages: [
        { role: "system", content: TRIP_SYSTEM_PROMPT },
        { role: "user", content: buildTripUserPrompt(req) },
      ],
      temperature: 0.1,
      max_tokens: MAX_OUTPUT_TOKENS,
      response_format: { type: "json_object" },
    }, timeoutMs);
    return validateAbstractTripPlan(extractJsonObject(chatContent(data)));
  } catch {
    return null; // timeout, network error or bad JSON body
  }
}

/** Models to try: `OPENROUTER_MODELS` (comma list) if set, else the default free list. Paid IDs are dropped. */
export function openRouterModelList(env: Env = process.env): string[] {
  const configured = env.OPENROUTER_MODELS?.split(",").map(m => m.trim()).filter(Boolean);
  return (configured?.length ? configured : [...OPENROUTER_FREE_MODELS]).filter(isAllowedFreeOpenRouterModel).slice(0, 4);
}

async function tryOpenRouter(fetchImpl: FetchLike, key: string, req: PlanTripRequest, referer: string, models: string[]) {
  for (const candidate of models) {
    let model: string;
    try {
      model = assertFreeOpenRouterModel(candidate);
    } catch {
      continue;
    }
    const plan = await tryChat(fetchImpl, OPENROUTER_URL, key, model, req, TIMEOUT_MS.openrouter, {
      "HTTP-Referer": referer,
      "X-Title": "Amrita 3D Campus Map",
    });
    if (plan) return plan;
  }
  return null;
}

async function tryGemini(fetchImpl: FetchLike, key: string, req: PlanTripRequest) {
  try {
    const data = await postJson(
      fetchImpl,
      `https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent`,
      { "x-goog-api-key": key },
      {
        systemInstruction: { parts: [{ text: TRIP_SYSTEM_PROMPT }] },
        contents: [{ role: "user", parts: [{ text: buildTripUserPrompt(req) }] }],
        generationConfig: { temperature: 0.1, maxOutputTokens: MAX_OUTPUT_TOKENS, responseMimeType: "application/json" },
      },
      TIMEOUT_MS.gemini,
    );
    const candidates = isObject(data) ? data.candidates : undefined;
    const first = Array.isArray(candidates) ? candidates[0] : undefined;
    const content = isObject(first) ? first.content : undefined;
    const parts = isObject(content) ? content.parts : undefined;
    const part = Array.isArray(parts) ? parts[0] : undefined;
    return validateAbstractTripPlan(extractJsonObject(isObject(part) ? part.text : undefined));
  } catch {
    return null;
  }
}

export function hasAnyTripProvider(env: Env = process.env): boolean {
  return Boolean(env.OPENROUTER_API_KEY || env.GEMINI_API_KEY || env.GROQ_API_KEY || env.CEREBRAS_API_KEY);
}

export async function planTripWithWaterfall(
  req: PlanTripRequest,
  { env = process.env, fetchImpl = fetch, referer = "https://amrita-3dmap.vercel.app" }: WaterfallOptions = {},
): Promise<WaterfallResult | null> {
  if (env.OPENROUTER_API_KEY) {
    const plan = await tryOpenRouter(fetchImpl, env.OPENROUTER_API_KEY, req, referer, openRouterModelList(env));
    if (plan) return { plan, source: "openrouter-free" };
  }
  if (env.GEMINI_API_KEY) {
    const plan = await tryGemini(fetchImpl, env.GEMINI_API_KEY, req);
    if (plan) return { plan, source: "gemini-free" };
  }
  if (env.GROQ_API_KEY) {
    for (const model of GROQ_MODELS) {
      const plan = await tryChat(fetchImpl, GROQ_URL, env.GROQ_API_KEY, model, req, TIMEOUT_MS.groq);
      if (plan) return { plan, source: "groq-free" };
    }
  }
  if (env.CEREBRAS_API_KEY) {
    const plan = await tryChat(fetchImpl, CEREBRAS_URL, env.CEREBRAS_API_KEY, CEREBRAS_MODEL, req, TIMEOUT_MS.cerebras);
    if (plan) return { plan, source: "cerebras-free" };
  }
  return null;
}

// ---------------------------------------------------------------------------------------------
// Intent cache and per-IP rate limiter (used by /api/plan-trip; in-memory per server instance)
// ---------------------------------------------------------------------------------------------

export function normalizeTripCacheKey(req: PlanTripRequest): string {
  const query = req.query.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const origin = (req.originName ?? "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  const h = req.profileHints;
  const hints = h ? `${+h.hasHostel}${+h.hasBlock}${+h.hasFavoriteCanteen}` : "---";
  return `${query}|${origin}|${hints}`;
}

export function createIntentCache(maxEntries = 500, ttlMs = 24 * 60 * 60 * 1000, now = () => Date.now()) {
  const entries = new Map<string, { value: WaterfallResult; expires: number }>();
  return {
    get(key: string): WaterfallResult | null {
      const entry = entries.get(key);
      if (!entry) return null;
      entries.delete(key);
      if (entry.expires <= now()) return null;
      entries.set(key, entry); // most recently used goes last
      return entry.value;
    },
    set(key: string, value: WaterfallResult) {
      entries.delete(key);
      entries.set(key, { value, expires: now() + ttlMs });
      while (entries.size > maxEntries) {
        const oldest = entries.keys().next().value;
        if (oldest === undefined) break;
        entries.delete(oldest);
      }
    },
    get size() {
      return entries.size;
    },
  };
}

export function createRateLimiter(limit = 15, windowMs = 10 * 60 * 1000, now = () => Date.now(), maxClients = 5000) {
  const hits = new Map<string, number[]>();
  return {
    /** Records a request. Returns 0 when allowed, otherwise the seconds to wait. */
    check(client: string): number {
      const t = now();
      const recent = (hits.get(client) ?? []).filter(stamp => stamp > t - windowMs);
      if (recent.length >= limit) {
        hits.set(client, recent);
        return Math.max(1, Math.ceil((recent[0] + windowMs - t) / 1000));
      }
      recent.push(t);
      hits.delete(client);
      hits.set(client, recent);
      while (hits.size > maxClients) {
        const oldest = hits.keys().next().value;
        if (oldest === undefined) break;
        hits.delete(oldest);
      }
      return 0;
    },
  };
}
