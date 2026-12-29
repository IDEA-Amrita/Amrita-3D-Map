# Amrita 3D Campus Map — 6-Member AI Multi-Stop Guide Roadmap

This README is a complete, agent-ready execution playbook for splitting our **Multi-Stop AI Campus Guide** (free multi-provider LLM routing + `"eat before my exam in AB-1"` + `"play tennis before my hostel"` + 3D multi-stop ribbons + student profile memory) across **6 team members with zero merge conflicts**.

Each member can copy-paste their section's **Agent Prompt** straight into their AI coding agent (Antigravity, Claude Code, Cursor, Codex, etc.), work whenever they have time, and open their own PR. Once all 6 PRs are merged, one person runs the **Final 1-Prompt Integration** at the bottom to connect everything together.

---

## 1. How to Work Together (Recommended Order — Best Workflow)

Use the **Contract-First Parallel Pattern** so nobody blocks anyone and zero two members edit the same file:

```mermaid
flowchart LR
  S0["Step 0 (5 min)\n1 person merges\nweb/src/types/aiTrip.ts"]
  M1["Member 1\nMulti-Stop Solver"]
  M2["Member 2\nFree LLM API Router"]
  M3["Member 3\n3D Multi-Stop Ribbon"]
  M4["Member 4\nDirections Card & URL"]
  M5["Member 5\nProfile, Parser & Aliases"]
  M6["Member 6\nChat UI Cards & Client"]
  INT["Final Step (1 prompt)\nWire all 6 PRs into\nshared shell files"]

  S0 --> M1 & M2 & M3 & M4 & M5 & M6
  M1 & M2 & M3 & M4 & M5 & M6 --> INT
```

| Order | Who | What | File Overlap |
|---|---|---|---|
| **Step 0** (5 min) | Any 1 person (optional prerequisite) | Commit `web/src/types/aiTrip.ts` (exact code below) to `main` | Creates 1 new file |
| **Step 1** (Parallel — any order, any time) | **Members 1–6** | Each creates their own branch from `main` and builds **only their own brand-new files** | **0 shared files** |
| **Step 2** (Final) | Any 1 person | After all 6 PRs merge into `main`, paste the **Master Integration Prompt** (Section 7) into your agent | Wires the 6 modules into shared files (`CampusMapShell.tsx`, `CampusCanvas.tsx`, `DirectionsPanel.tsx`, `VoiceSearch.tsx`, `search.ts`, `next.config.ts`) |

> **Can someone start before Step 0 is merged?**
> **Yes.** The complete `web/src/types/aiTrip.ts` code is embedded in Section 4 below, and every member's agent prompt tells the agent to create it locally if it isn't on `main` yet (identical byte-for-byte, so Git won't conflict).

### Rules Every Member Must Follow
1. **Always pull latest `main` first:** `git fetch origin && git checkout -b <your-branch> origin/main`
2. **Only edit/create the files listed in your track.** Do **NOT** touch `CampusMapShell.tsx`, `CampusCanvas.tsx`, `DirectionsPanel.tsx`, `VoiceSearch.tsx`, `search.ts`, or `next.config.ts` — the final integration prompt wires all of those cleanly in one pass.
3. **Zero paid API keys or hardcoded secrets.** Never commit `.env.local` or any key.
4. **Verify before opening your PR:**
   - `node --experimental-strip-types --test web/tests/<your-test>.test.mjs` (or all tests)
   - `npm --prefix web run lint` (0 errors)
   - `npm --prefix web run build` (exit 0)
5. **Do not touch `campus.glb` or `pipeline/`** — this entire roadmap is `web/` only.

---

## 2. Ground Truth: Official Canteen Names & Key Campus IDs

People usually search for **"Main Canteen"**, **"IT Canteen"**, and **"MBA Canteen"**, so keep those as the **primary display names**, and attach their official Ettimadai names as subtitles & search/AI aliases:

| Common Name (Primary Display) | Official Name (Subtitle & Alias) | Exact ID in `campus_meta.json` | Required Aliases |
|---|---|---|---|
| **Main Canteen** | **Sopanam** | `way/546394562` | `sopanam`, `sopanam canteen`, `sopanam main canteen`, `main canteen`, `mc` |
| **IT Canteen** | **Samudra** | `way/1080744354` | `samudra`, `samudra canteen`, `it canteen`, `ab2 canteen` |
| **MBA Canteen** | **Prasada** | `way/380829760` | `prasada`, `prasada canteen`, `mba canteen`, `asb canteen` |

Other verified IDs (from `origin/main` after PR #101):

| Place | Exact ID | Category |
|---|---|---|
| Main Gate | `hero/main-gate` | `landmark` |
| Academic Block 1 - School of Engineering (AB-1) | `way/380925364` | `academic` |
| Academic Block 2 (AB-2) | `way/380702789` | `academic` |
| Academic Block 3 (AB-3) | `way/380829415` | `academic` |
| Academic Block 4 (AB-4) | `custom/academic-block-4` | `academic` |
| Central Library | `way/380702790` | `landmark` |
| Anokha Hub (Parcel / Delivery) | `way/380926301` | `landmark` |
| Amenity Complex, General Store & Amrita Clinic | `way/380702842` | `admin` |
| Office Building, Dhanlaxmi Bank & Post Office | `way/531088187` | `admin` |
| Agasthya & Gauthama Bhavanam Mess | `way/380829422` | `food` |
| Main Sports Ground | `place/main-ground` | `sports` (outdoor) |
| Tennis Courts | `place/tennis-courts` | `sports` (outdoor) |
| Swimming Pool | `place/swimming-pool` | `sports` (outdoor) |
| Yagnavalkya Courts | `place/yagnavalkya-courts` | `sports` (outdoor) |
| Adithi Bhavanam | `way/1256941484` | `hostel` |
| Agasthya Bhavanam | `way/380829421` | `hostel` |
| Bhrigu Bhavanam | `custom/bhrigu-bhavanam` | `hostel` |
| Gargi Bhavanam | `way/380702791` | `hostel` |
| Gauthama Bhavanam | `way/380829420` | `hostel` |
| Kapila Bhavanam | `way/380829429` | `hostel` |
| Kashyapa Bhavanam | `custom/kashyapa-bhavanam` | `hostel` |
| Kashyapa Bhavan Annexe | `custom/kashyapa-annexe` | `hostel` |
| Mythreyi Bhavanam | `way/380702807` | `hostel` |
| Nachiketas Bhavanam | `way/380925368` | `hostel` |
| Vasishta Bhavanam | `way/380829425` | `hostel` |
| Yagnavalkya Bhavanam | `way/380925366` | `hostel` |

---

## 3. Free Multi-Provider LLM Architecture (\$0 Burn Guarantee)

The team has:
- An **OpenRouter API key** with **≥\$10 lifetime credits deposited** (~**\$4 remaining**) → permanently unlocked **1,000 free requests/day** (20 RPM, resets 00:00 UTC) on `:free` / `openrouter/free` models.
- A **Gemini API key** (`GEMINI_API_KEY`) → free tier Flash-Lite capacity (~500–1,000 req/day, ~15 RPM).
- Optional future **Groq** / **Cerebras** free keys.

**Non-negotiable cost guard:** Member 2 must **strictly reject any OpenRouter model ID that is not `"openrouter/free"` or ending in `":free"`**, so the remaining \$4 credit balance is **never** spent.

### 4-Layer Free Failover Waterfall
| Layer | Provider / Mechanism | Free Quota | Latency |
|---|---|---|---|
| **Layer 0** | Local instant fast-path (`campusAssistant.ts`) — single lookups, simple `A to B`, highlights, tours, Q&A | Unlimited | < 2 ms |
| **Layer 1** | **OpenRouter Free** (`openrouter/free` → `scaledown/toolcall:free` → `z-ai/glm-5.3:free`) | **1,000 req/day** (20 RPM) | ~0.8–2 s |
| **Layer 2** | **Gemini API Free Tier** (your `GEMINI_API_KEY`, Flash-Lite free model) | **500–1,000 req/day** (15 RPM) | ~0.5–1.2 s |
| **Layer 3** | Optional **Groq Free** (`openai/gpt-oss-20b` / `qwen/qwen3.8-27b`) & **Cerebras Free** (`1M tokens/day`) | **1,000+ req/day** each | ~0.2–0.5 s |
| **Layer 4** | On-device deterministic multi-stop heuristic parser (`localTripParser.ts`) | Unlimited | < 2 ms |

**Key design rule:** The LLM **never** computes coordinates, distances, or walking paths. It only outputs a tiny structured `AbstractTripPlan` JSON (~100 tokens). Our deterministic A* solver (`walk_graph.json`) handles all geometry and nearest-place math.

---

## 4. Step 0 — Shared TypeScript Contract (`web/src/types/aiTrip.ts`)

Have 1 person commit this exact file to `main` first (or let each member's agent create it identically if it doesn't exist yet):

```ts
import type { DirectionStep } from "@/lib/directions";
import type { BuildingCategory, FilterCategory, RouteResult } from "./campus";

/** One abstract stop produced by an LLM or offline parser before spatial resolution. */
export type TripStopSpec =
  | {
      kind: "place";
      query: string;
      reason?: string;
    }
  | {
      kind: "category_near";
      category: Exclude<BuildingCategory, "default">;
      subtype?: "canteen" | "mess" | "gym" | "court" | "hostel" | "bank" | "clinic" | "parcel";
      /** Optional anchor building query (e.g. "ab1" when user says "eat before my exam in AB-1"). */
      anchor?: string;
      reason?: string;
    }
  | {
      kind: "on_the_way";
      category: Exclude<BuildingCategory, "default">;
      subtype?: "canteen" | "mess" | "gym" | "court" | "bank" | "clinic" | "parcel";
      reason?: string;
    }
  | {
      kind: "personal_slot";
      slot: "my_hostel" | "my_block" | "favorite_canteen";
      reason?: string;
    };

/** Structured intent plan returned by /api/plan-trip or localTripParser.ts. */
export interface AbstractTripPlan {
  intent: "multi_stop_trip" | "single_route" | "place_info" | "filter_category" | "tour" | "unknown";
  /** Ordered stops in the order the user should actually visit them. */
  stops: TripStopSpec[];
  /** Optional explicit start query if the user said "from X ...". Null means current origin (GPS or Main Gate). */
  originQuery?: string | null;
  /** Optional category filter for filter_category intent. */
  category?: FilterCategory;
  /** Optional short conversational reply grounded in intent only (no guessed distances). */
  reply: string;
  /** True when the user asked for something ambiguous or missing info. */
  needsClarification?: boolean;
}

export interface ResolvedTripStop {
  order: number; // 1-based for display
  id: string;
  name: string;
  subtitle?: string;
  category: BuildingCategory;
  center: [number, number, number];
  reason?: string;
  /** True for the automatically inserted intermediate stop (e.g. closest canteen). */
  autoPicked?: boolean;
}

export interface RouteLeg {
  index: number; // 0-based
  from: ResolvedTripStop;
  to: ResolvedTripStop;
  route: RouteResult;
  steps: DirectionStep[];
}

export interface MultiStopRouteResult {
  stops: ResolvedTripStop[];
  legs: RouteLeg[];
  totalDistanceM: number;
  totalElevationGainM: number;
  totalElevationLossM: number;
  totalSeconds: number;
  totalMinutes: number;
  bounds: {
    center: [number, number, number];
    radius: number;
  };
}

export interface ResolvedTripPlan {
  plan: AbstractTripPlan;
  route: MultiStopRouteResult | null;
  /** Set when a personal_slot like "my_hostel" isn't saved on device yet. */
  missingSlot?: "my_hostel" | "my_block" | "favorite_canteen";
  /** Human-readable source label for debugging/badges. */
  source: "openrouter-free" | "gemini-free" | "groq-free" | "cerebras-free" | "cache" | "local-parser";
  warnings?: string[];
}

export interface StudentProfile {
  myHostelId: string | null;
  myBlockId: string | null;
  favoriteCanteenId: string | null;
}

export interface PlanTripRequest {
  query: string;
  originName?: string;
  profileHints?: {
    hasHostel: boolean;
    hasBlock: boolean;
    hasFavoriteCanteen: boolean;
  };
}

export interface PlanTripResponse {
  plan: AbstractTripPlan;
  source: "openrouter-free" | "gemini-free" | "groq-free" | "cerebras-free" | "cache";
  cached?: boolean;
}
```

---

## 5. Team Assignment Overview (Zero File Conflicts)

| Member | Track | Branch | Files Owned (New Only) |
|---|---|---|---|
| **Member 1** | Multi-Stop Pathfinding & Spatial Detour Optimizer | `feat/ai-m1-multi-stop-solver` | `web/src/lib/multiStopRoute.ts`, `web/src/lib/tripPlanner.ts`, `web/tests/tripPlanner.test.mjs` |
| **Member 2** | Free Multi-Provider LLM Router & Caching API | `feat/ai-m2-free-llm-router` | `web/src/lib/llmProviders.ts`, `web/src/pages/api/plan-trip.ts`, `web/tests/planTripApi.test.mjs` |
| **Member 3** | 3D Multi-Stop Route Ribbon & Waypoint Pins | `feat/ai-m3-3d-multistop-ribbon` | `web/src/components/MultiStopRouteRibbon.tsx` |
| **Member 4** | Multi-Stop Directions Card, URL State & Leg Voice | `feat/ai-m4-multistop-directions` | `web/src/components/MultiStopDirectionsCard.tsx`, `web/src/lib/multiStopUrlState.ts`, `web/tests/multiStopUrl.test.mjs` |
| **Member 5** | Student Profile Memory, Offline Parser & Canteen Aliases | `feat/ai-m5-profile-and-offline-parser` | `web/src/lib/studentProfile.ts`, `web/src/lib/localTripParser.ts`, `web/src/lib/canteenAliases.ts`, `web/tests/localTripParser.test.mjs` |
| **Member 6** | Conversational Trip Cards, Hostel Picker & Trip Client | `feat/ai-m6-trip-ui-and-client` | `web/src/components/TripPlanCard.tsx`, `web/src/components/HostelPickerCard.tsx`, `web/src/lib/aiTripClient.ts`, `web/tests/aiTripClient.test.mjs` |

---

## 6. Detailed Member Tracks (Copy-Paste Agent Prompts)

### Member 1 — Multi-Stop Pathfinding & Spatial Detour Optimizer
- **Branch:** `feat/ai-m1-multi-stop-solver`
- **Owns:**
  - `web/src/lib/multiStopRoute.ts`
  - `web/src/lib/tripPlanner.ts`
  - `web/tests/tripPlanner.test.mjs`
- **Do NOT touch:** any existing file (`pathfinding.ts`, `directions.ts`, `CampusMapShell.tsx`, etc.).
- **Deliverables:**
  1. `findMultiStopRoute(graph, adj, buildings, orderedStops): MultiStopRouteResult | null` — chains `findWalkingRoute` across consecutive stops, runs `buildDirectionSteps` per leg, sums `distanceM`, `elevationGainM`, `elevationLossM`, `estimatedSeconds`, `estimatedMinutes`, and computes combined bounding box `center` + `radius`.
  2. `resolveAbstractTripPlan(plan, { buildings, origin, profile, graph, adj, source }): ResolvedTripPlan`:
     - Resolves `place` using `searchBuildings` + `destinationQuery`.
     - Resolves `category_near`:
       - If `anchor` is given (e.g. `"ab1"` for `"eat before exam in AB-1"`), picks the matching candidate (respecting `subtype`, e.g. `"canteen"` matches `Main Canteen`, `IT Canteen`, `MBA Canteen`) with the shortest real `walk(candidate, anchor)` distance (breaking ties by total walk `origin -> candidate -> anchor`). That resolves `"eat before AB-1 exam"` → **Main Canteen (Sopanam) → AB-1**!
       - If no `anchor`, picks closest to `origin`.
     - Resolves `on_the_way`: picks the candidate minimizing `walk(prev, cand) + walk(cand, next)`.
     - Resolves `personal_slot` from `profile` (`myHostelId`, `myBlockId`, `favoriteCanteenId`). If missing, returns `missingSlot` so Member 6 can show the Hostel Picker card immediately!
     - Deduplicates consecutive identical stop IDs and builds crisp `warnings` if any stop couldn't be matched.
  3. Unit tests covering: 2-stop `"eat before AB-1 exam"` (picks Main Canteen `way/546394562` then AB-1 `way/380925364`), 2-stop `"tennis before my hostel"` (both with `myHostelId` set and missing), `"on the way"` detour minimization, and 3-stop chains.

**Copy-Paste Prompt for Member 1's Agent:**
```text
You are working on branch `feat/ai-m1-multi-stop-solver` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Section 4 contract + Member 1). If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY these files (do NOT modify any existing files):
1. `web/src/lib/multiStopRoute.ts` — export `findMultiStopRoute(graph, adj, allBuildings, stopEntries)` reusing existing `findWalkingRoute` (`./pathfinding`) and `buildDirectionSteps` (`./directions`). Sum totals and compute merged route bounds.
2. `web/src/lib/tripPlanner.ts` — export `resolveAbstractTripPlan(plan, ctx)` handling `place`, `category_near` (anchor-aware + subtype filtering for canteen/mess/gym/court/hostel/bank/clinic/parcel), `on_the_way` (true detour minimization using walk distances), and `personal_slot` (returning `missingSlot` if unset). Use exact IDs/aliases from `search.ts` (also recognize "sopanam" -> Main Canteen, "samudra" -> IT Canteen, "prasada" -> MBA Canteen even before integration).
3. `web/tests/tripPlanner.test.mjs` — test against real `web/public/data/campus_meta.json` and `web/public/data/walk_graph.json`:
   - Eat before AB-1 exam -> Main Canteen (`way/546394562`) -> AB-1 (`way/380925364`)
   - Play tennis before my hostel (with missingSlot when unset, and full 2-leg route when `myHostelId` is set to Kashyapa `custom/kashyapa-bhavanam`)
   - 3-stop ATM -> Anokha Hub -> AB-3 route
   - `on_the_way` canteen detour selection

Verify with:
- `node --experimental-strip-types --test web/tests/tripPlanner.test.mjs`
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

### Member 2 — Free Multi-Provider LLM Router & Caching API
- **Branch:** `feat/ai-m2-free-llm-router`
- **Owns:**
  - `web/src/lib/llmProviders.ts`
  - `web/src/pages/api/plan-trip.ts`
  - `web/tests/planTripApi.test.mjs`
- **Do NOT touch:** `next.config.ts`, `api/realtime.ts`, `api/ai-chat.ts`, or any frontend component.
- **Deliverables:**
  1. `web/src/lib/llmProviders.ts`:
     - Strict cost guard helper `isAllowedFreeOpenRouterModel(id)` — allows ONLY `"openrouter/free"` or IDs ending in `":free"`. Throws/refuses any paid model so the team's remaining \$4 OpenRouter balance can **never** be charged!
     - Provider waterfall (`planTripWithWaterfall(req)`):
       1. **OpenRouter Free** (`OPENROUTER_API_KEY`): tries `openrouter/free` (with fallback list `["scaledown/toolcall:free", "z-ai/glm-5.3:free"]`), `HTTP-Referer`, `X-Title: "Amrita 3D Campus Map"`, 10s timeout.
       2. **Gemini Free** (`GEMINI_API_KEY`): Flash-Lite free JSON endpoint (`responseMimeType: "application/json"`), 8s timeout.
       3. **Groq Free** (`GROQ_API_KEY`, optional): `openai/gpt-oss-20b` / `qwen/qwen3.8-27b` OpenAI-compatible JSON endpoint, 6s timeout.
       4. **Cerebras Free** (`CEREBRAS_API_KEY`, optional): OpenAI-compatible JSON endpoint, 6s timeout.
     - Compact system prompt (~350 tokens) teaching official & common canteen names (`Main Canteen = Sopanam`, `IT Canteen = Samudra`, `MBA Canteen = Prasada`), ordering rules (`"X before Y"` -> `[X, Y]`; `"Y, but before that X"` -> `[X, Y]`; `"eat before exam in AB-1"` -> `[{ kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1" }, { kind: "place", query: "ab1" }]`; `"my hostel"` -> `{ kind: "personal_slot", slot: "my_hostel" }`), and strict prohibition against guessing distances/hours.
     - Strict runtime validator `validateAbstractTripPlan(raw): AbstractTripPlan | null` rejecting malformed JSON, >5 stops, invalid kinds/categories/slots, or oversized strings.
  2. `web/src/pages/api/plan-trip.ts`:
     - `POST` only, `Cache-Control: no-store`, body limit `4kb`.
     - Normalized in-memory intent cache (LRU-like Map capped at 500 entries, 24h TTL) so repeated campus questions consume **0 extra API calls**.
     - Per-IP sliding-window rate limiter (`15 requests / 10 min` per IP) returning `429` with `Retry-After` so one user cannot drain the daily free pool.
     - Returns `503` cleanly when no LLM keys are configured (so client seamlessly falls back to local parser).
     - Never leaks API keys or upstream error bodies.
  3. Unit tests mocking `globalThis.fetch` covering: `:free` guard rejection, OpenRouter 429 → Gemini failover, cache hit skipping upstream fetch, per-IP rate limiting, malformed JSON rejection, and `POST`-only / missing-env `503`.

**Copy-Paste Prompt for Member 2's Agent:**
```text
You are working on branch `feat/ai-m2-free-llm-router` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Sections 2, 3, 4, and Member 2). If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY these files (do NOT modify `next.config.ts` or any existing file):
1. `web/src/lib/llmProviders.ts` — strict zero-cost multi-provider waterfall:
   - OpenRouter (`OPENROUTER_API_KEY`) strictly locked to `openrouter/free` or model IDs ending in `:free` (NEVER allow paid models, protecting the remaining $4 credit balance!).
   - Gemini Free (`GEMINI_API_KEY`) automatic failover on 429/5xx/timeout.
   - Optional Groq (`GROQ_API_KEY`) and Cerebras (`CEREBRAS_API_KEY`) free fallbacks.
   - Compact system prompt mentioning Main Canteen (Sopanam), IT Canteen (Samudra), MBA Canteen (Prasada), and exact `TripStopSpec` JSON schema examples ("eat before exam in AB-1" -> `[category_near(food/canteen, anchor: ab1), place(ab1)]`; "go to my hostel, but before that play tennis" -> `[place(tennis courts), personal_slot(my_hostel)]`).
   - Strict runtime validator `validateAbstractTripPlan(raw)` (max 5 stops, clean enums, no hallucinated fields).
2. `web/src/pages/api/plan-trip.ts` — POST-only API route (4kb body limit, `Cache-Control: no-store`), normalized intent cache (500 entries, 24h TTL), per-IP sliding-window rate limiter (15 req / 10 min), returns `{ plan, source, cached }`. Returns `503` if no provider keys are set.
3. `web/tests/planTripApi.test.mjs` — mock `fetch` to verify: paid OpenRouter model rejected, 429 failover from OpenRouter -> Gemini -> Groq, cache hit skips upstream fetch, per-IP 429 limit, invalid JSON rejected, GET returns 405, no keys returns 503.

Verify with:
- `node --experimental-strip-types --test web/tests/planTripApi.test.mjs`
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

### Member 3 — 3D Multi-Stop Route Ribbon & Numbered Waypoint Pins
- **Branch:** `feat/ai-m3-3d-multistop-ribbon`
- **Owns:** `web/src/components/MultiStopRouteRibbon.tsx`
- **Do NOT touch:** `RouteRibbon.tsx`, `CampusCanvas.tsx`, `CampusModel.tsx`, or any existing file.
- **Deliverables:**
  1. `MultiStopRouteRibbon({ route, activeLegIndex, onSelectStop })`:
     - Renders each leg of `MultiStopRouteResult.legs` using distinct high-contrast leg colors (e.g. Leg 1 `#941342` Amrita Maroon, Leg 2 `#0EA5E9` Sky Blue, Leg 3 `#D97706` Amber, Leg 4 `#059669` Emerald).
     - Highlights the active leg (`activeLegIndex`) brightly while slightly dimming completed/upcoming legs (`opacity: 0.45`).
     - Animated directional arrows/flow along each leg (respecting `prefers-reduced-motion`).
     - Numbered 3D stop markers & clickable `ScreenLabel` pills at every stop (`1 · Main Canteen (Sopanam)`, `2 · AB-1`), with a subtle pulsing ground ring on the final destination.
     - Proper geometry/material disposal on unmount (no WebGL memory leaks) and depth tie-breaking compatible with the existing `depthTieBreak.ts` / terrain shader (`y + 0.6` lift so ribbons never z-fight roads).

**Copy-Paste Prompt for Member 3's Agent:**
```text
You are working on branch `feat/ai-m3-3d-multistop-ribbon` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Section 4 contract + Member 3), and read existing `web/src/components/RouteRibbon.tsx` and `web/src/components/ScreenLabel.tsx` to match the repo's exact R3F, depth, and reduced-motion conventions. If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY `web/src/components/MultiStopRouteRibbon.tsx` (do NOT modify `RouteRibbon.tsx`, `CampusCanvas.tsx`, or any existing file):
- Accept `{ route: MultiStopRouteResult; activeLegIndex?: number; onSelectStop?: (stop: ResolvedTripStop) => void }`.
- Draw distinct colored 3D ribbons for each leg (Leg 1 `#941342`, Leg 2 `#0EA5E9`, Leg 3 `#D97706`, Leg 4 `#059669`), lifted above terrain/roads to avoid z-fighting, with brighter emphasis on `activeLegIndex` when provided.
- Render subtle pulsing ring on the final destination + clickable numbered `ScreenLabel` waypoint pills (`1 · Stop Name`, showing subtitle if present, e.g. `1 · Main Canteen (Sopanam)`).
- Respect `prefers-reduced-motion`, avoid React 19 `react-hooks/refs` / `set-state-in-effect` lint errors, and dispose Three.js geometries/materials properly in cleanup.

Verify with:
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

### Member 4 — Multi-Stop Directions Card, URL Sharing & Leg Voice Transitions
- **Branch:** `feat/ai-m4-multistop-directions`
- **Owns:**
  - `web/src/components/MultiStopDirectionsCard.tsx`
  - `web/src/lib/multiStopUrlState.ts`
  - `web/tests/multiStopUrl.test.mjs`
- **Do NOT touch:** `DirectionsPanel.tsx`, `VoiceGuide.tsx`, `urlState.ts`, or `CampusMapShell.tsx`.
- **Deliverables:**
  1. `MultiStopDirectionsCard.tsx`:
     - Clean glass card matching the Amrita Maroon UI (supports both light & night themes, responsive mobile bottom sheet).
     - Displays numbered stop list (`Start` → `1 · Main Canteen (Sopanam)` → `2 · AB-1`), optional `reason` tags (`"Quick meal before exam"`, `"Exam venue"`), total walking time / distance / climb.
     - Controls: `Move up` / `Move down` reorder buttons, `Remove` stop button, `+ Add stop` inline searchable picker (using existing `searchBuildings`), `Frame whole trip`, `Share trip link`, and `Clear`.
     - Collapsible per-leg turn-by-turn steps with leg highlight selection (`onSelectLeg(legIndex)`).
  2. `multiStopUrlState.ts`:
     - `encodeMultiStopSearch(stopIds, slugIndex)` → `?from=<slug>&via=<slug1>,<slug2>&to=<slug>`
     - `decodeMultiStopSearch(search, buildings, slugIndex)` → ordered `BuildingMeta[] | null`
     - `buildLegTransitionCue(leg, nextLeg)` → crisp spoken sentence when arriving at an intermediate stop (e.g., `"You’ve reached Main Canteen (Sopanam). Next stop: Academic Block 1, a 4 minute walk."`).
  3. Unit tests for URL round-tripping (2 stops, 3 stops, invalid slugs ignored) and leg transition cues.

**Copy-Paste Prompt for Member 4's Agent:**
```text
You are working on branch `feat/ai-m4-multistop-directions` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Section 4 contract + Member 4), plus existing `web/src/components/DirectionsPanel.tsx`, `web/src/lib/urlState.ts`, and `web/src/lib/ui.ts` to match styling and helpers. If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY these files (do NOT modify any existing files):
1. `web/src/lib/multiStopUrlState.ts` — export `encodeMultiStopSearch`, `decodeMultiStopSearch`, and `buildLegTransitionCue(completedLeg, nextLeg)` (spoken cue for intermediate stop arrivals).
2. `web/src/components/MultiStopDirectionsCard.tsx` — responsive light/night Amrita Maroon card displaying the multi-stop itinerary (`totalMinutes`, `totalDistanceM`, `totalElevationGainM`), numbered stops with `reason` chips and `autoPicked` badge, reorder up/down, remove stop, `+ Add stop` searchable picker (`searchBuildings`), collapsible per-leg steps calling `onSelectLeg(idx)`, frame-all button, and share button.
3. `web/tests/multiStopUrl.test.mjs` — test URL encode/decode round-trips (2/3/4 stops, missing/unknown slugs) and `buildLegTransitionCue` phrasing.

Verify with:
- `node --experimental-strip-types --test web/tests/multiStopUrl.test.mjs`
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

### Member 5 — On-Device Student Profile Memory, Offline Multi-Stop Parser & Canteen Aliases
- **Branch:** `feat/ai-m5-profile-and-offline-parser`
- **Owns:**
  - `web/src/lib/studentProfile.ts`
  - `web/src/lib/localTripParser.ts`
  - `web/src/lib/canteenAliases.ts`
  - `web/tests/localTripParser.test.mjs`
- **Do NOT touch:** `storage.ts`, `search.ts`, `campusAssistant.ts`, or any existing file.
- **Deliverables:**
  1. `studentProfile.ts`:
     - Privacy-first `localStorage` helpers (`STUDENT_PROFILE_KEY = "campusStudentProfile.v1"`): `readStudentProfile()`, `saveStudentProfile(patch)`, `clearStudentProfile()`, and React hook `useStudentProfile()`. Never throws in SSR/private browsing.
  2. `canteenAliases.ts`:
     - Single source of truth for the official Ettimadai canteen names & aliases:
       - `way/546394562`: display `"Main Canteen"`, official `"Sopanam"`, aliases `["sopanam", "sopanam canteen", "sopanam main canteen", "main canteen", "mc"]`
       - `way/1080744354`: display `"IT Canteen"`, official `"Samudra"`, aliases `["samudra", "samudra canteen", "it canteen", "ab2 canteen"]`
       - `way/380829760`: display `"MBA Canteen"`, official `"Prasada"`, aliases `["prasada", "prasada canteen", "mba canteen", "asb canteen"]`
     - Exports `CANTEEN_BRANDING`, `getCanteenDisplayLabel(id, name)`, and `CANTEEN_ALIAS_RULES` (for final integration into `search.ts`).
  3. `localTripParser.ts`:
     - Zero-API-key deterministic offline multi-stop parser `parseLocalTripPlan(rawQuery): AbstractTripPlan | null`:
       - Handles `"eat before my exam in AB-1"` / `"grab food before AB1"` → `[{ kind: "category_near", category: "food", subtype: "canteen", anchor: "ab1" }, { kind: "place", query: "ab1" }]`
       - Handles `"go to my hostel, but before that play tennis"` / `"before going to my hostel, play tennis"` → `[{ kind: "place", query: "tennis courts" }, { kind: "personal_slot", slot: "my_hostel" }]`
       - Handles `"first X then Y"`, `"X, then Y, then Z"`, `"X after Y"` (reverses order cleanly!)
       - Handles `"stop at a canteen on the way from Main Gate to AB-2"` → `originQuery: "Main Gate"`, `[{ kind: "on_the_way", category: "food", subtype: "canteen" }, { kind: "place", query: "ab2" }]`
       - Handles `"my hostel"`, `"my block"`, `"sopanam"`, `"samudra"`, `"prasada"`.
       - Returns `null` for plain single-intent queries so `campusAssistant.ts` Layer 0 keeps handling them fast.
  4. Unit tests verifying all phrasings above + profile persistence/SSR safety + canteen alias lookup.

**Copy-Paste Prompt for Member 5's Agent:**
```text
You are working on branch `feat/ai-m5-profile-and-offline-parser` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Sections 2, 4, and Member 5). If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY these files (do NOT modify `storage.ts`, `search.ts`, or any existing file):
1. `web/src/lib/studentProfile.ts` — safe `localStorage` helpers + `useStudentProfile()` hook for `myHostelId`, `myBlockId`, `favoriteCanteenId` under key `"campusStudentProfile.v1"`.
2. `web/src/lib/canteenAliases.ts` — canonical mapping for Main Canteen (`way/546394562`, official `"Sopanam"`), IT Canteen (`way/1080744354`, official `"Samudra"`), and MBA Canteen (`way/380829760`, official `"Prasada"`), keeping common names primary and official names as subtitle/aliases. Export `CANTEEN_BRANDING`, `CANTEEN_ALIAS_RULES`, and `formatCanteenLabel(id, name)`.
3. `web/src/lib/localTripParser.ts` — export `parseLocalTripPlan(text): AbstractTripPlan | null` covering:
   - "eat/food/snack before exam in AB-1" -> `[category_near(food/canteen, anchor: "ab1"), place("ab1")]`
   - "go to my hostel, but before that play tennis" -> `[place("tennis courts"), personal_slot("my_hostel")]`
   - "X after Y" -> `[Y, X]`
   - "first X then Y (then Z)" -> `[X, Y (, Z)]`
   - "canteen on the way from A to B" -> `originQuery: A, [on_the_way(food/canteen), place(B)]`
   - Return `null` for plain single-destination queries.
4. `web/tests/localTripParser.test.mjs` — thorough tests for every pattern above, canteen mappings (Sopanam/Samudra/Prasada), and SSR-safe profile defaults.

Verify with:
- `node --experimental-strip-types --test web/tests/localTripParser.test.mjs`
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

### Member 6 — Conversational Trip Cards, Hostel Picker & AI Trip Client
- **Branch:** `feat/ai-m6-trip-ui-and-client`
- **Owns:**
  - `web/src/components/TripPlanCard.tsx`
  - `web/src/components/HostelPickerCard.tsx`
  - `web/src/lib/aiTripClient.ts`
  - `web/tests/aiTripClient.test.mjs`
- **Do NOT touch:** `VoiceSearch.tsx`, `VoiceSearch.module.css`, or any existing file.
- **Deliverables:**
  1. `web/src/lib/aiTripClient.ts`:
     - Export `requestAbstractTripPlan(req, { apiEnabled, fetchImpl, timeoutMs, localParse })`:
       - Calls `POST /api/plan-trip` when `apiEnabled` is true (with 10s AbortSignal timeout).
       - On any network error, timeout, `429`, `502`, or `503` (or when static export mode has no API), silently falls back to `localParse(req.query)`.
       - Returns `{ plan, source, fallbackUsed }`.
     - Pure helper `looksLikeMultiStopQuery(text)` so simple queries stay instant in `campusAssistant.ts` Layer 0 and only multi-stop / natural conversational queries hit `/api/plan-trip`!
  2. `TripPlanCard.tsx`:
     - Polished Amrita Maroon itinerary card rendered inside the AI Guide chat feed.
     - Displays numbered vertical timeline (`1 · Main Canteen (Sopanam)` → `2 · AB-1`), small `"Auto-picked nearest"` chip for `autoPicked` stops, leg duration/distance connectors (`7 min · 479 m`), total trip badge, subtle provider pill (`OpenRouter Free` / `Gemini Free` / `Cached` / `Offline`), and two buttons: primary **`Start X-stop route`** and secondary **`Edit stops`**.
  3. `HostelPickerCard.tsx`:
     - Appears whenever `missingSlot === "my_hostel"` (e.g., `"play tennis before my hostel"` on a first visit).
     - Shows all named campus Bhavanams (`Kashyapa`, `Gargi`, `Adithi`, `Bhrigu`, `Vasishta`, `Gauthama`, `Agasthya`, `Yagnavalkya`, `Nachiketas`, `Kapila`, `Mythreyi`) as one-tap pills + `"Remember on this device"` note; tapping one immediately saves `myHostelId` and invokes `onPick(hostel)` to launch the 2-stop trip!
  4. Unit tests mocking `fetch` for `looksLikeMultiStopQuery`, API success path, `429`/`503` graceful fallback to `localParse`, and timeout handling.

**Copy-Paste Prompt for Member 6's Agent:**
```text
You are working on branch `feat/ai-m6-trip-ui-and-client` off latest `origin/main` in `IDEA-Amrita/Amrita-3D-Map`.
Read `docs/AI_TEAM_ROADMAP.md` (Section 4 contract + Member 6). If `web/src/types/aiTrip.ts` does not exist yet, create it verbatim from Section 4.

Create ONLY these files (do NOT modify `VoiceSearch.tsx` or any existing file):
1. `web/src/lib/aiTripClient.ts` — export:
   - `looksLikeMultiStopQuery(text: string): boolean` (detects "before", "after", "then", "first ... then", "on the way", "my hostel", "my block", "before my exam", etc.)
   - `requestAbstractTripPlan(req, opts)` calling `POST /api/plan-trip` with timeout, gracefully falling back to injected `localParse` on error / 429 / 503 / disabled API.
2. `web/src/components/TripPlanCard.tsx` — responsive light/night Amrita Maroon itinerary timeline card displaying `ResolvedTripPlan` (numbered stops with subtitle/reason/`Auto-picked` badge, leg distance/minutes between stops, total summary, tiny source badge, `Start N-stop route` primary button, `Edit stops` secondary button).
3. `web/src/components/HostelPickerCard.tsx` — clean Bhavanam picker card filtering `buildings` to named hostels (deduplicated), calling `onPick(hostel)` and noting that the choice stays on-device in `localStorage`.
4. `web/tests/aiTripClient.test.mjs` — test `looksLikeMultiStopQuery`, API success, 429/503/timeout fallback to `localParse`.

Verify with:
- `node --experimental-strip-types --test web/tests/aiTripClient.test.mjs`
- `npm --prefix web run lint`
- `npm --prefix web run build`
Then commit, push, and open a PR to `main`.
```

---

## 7. Final Step — Master 1-Prompt Integration (Run After All 6 PRs Merge)

Once Members 1–6 have all merged their PRs into `main`, one person opens a fresh branch (`feat/ai-multistop-integration`) and pastes this **single prompt** into their AI agent:

```text
All 6 AI multi-stop roadmap PRs from `docs/AI_TEAM_ROADMAP.md` are merged into `main`.
Read `docs/AI_TEAM_ROADMAP.md` and inspect the 6 new modules:
- Member 1: `web/src/lib/multiStopRoute.ts`, `web/src/lib/tripPlanner.ts`
- Member 2: `web/src/lib/llmProviders.ts`, `web/src/pages/api/plan-trip.ts`
- Member 3: `web/src/components/MultiStopRouteRibbon.tsx`
- Member 4: `web/src/components/MultiStopDirectionsCard.tsx`, `web/src/lib/multiStopUrlState.ts`
- Member 5: `web/src/lib/studentProfile.ts`, `web/src/lib/localTripParser.ts`, `web/src/lib/canteenAliases.ts`
- Member 6: `web/src/components/TripPlanCard.tsx`, `web/src/components/HostelPickerCard.tsx`, `web/src/lib/aiTripClient.ts`

Wire everything together cleanly with minimal edits to shared files:
1. `web/next.config.ts`: Enable server mode (`output: undefined`) when ANY of `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, or `CEREBRAS_API_KEY` is set; expose `NEXT_PUBLIC_TRIP_AI_ENABLED` = String(hasAnyTripKey). Preserve static export when none are set.
2. `web/src/lib/search.ts`: Import and spread `CANTEEN_ALIAS_RULES` from `canteenAliases.ts` so "Sopanam" -> Main Canteen, "Samudra" -> IT Canteen, and "Prasada" -> MBA Canteen resolve everywhere (search, AI, directions). Keep common names ("Main Canteen", "IT Canteen", "MBA Canteen") primary and show official names as subtitles via `CANTEEN_BRANDING`.
3. `web/src/components/CampusMapShell.tsx`:
   - Add `multiStopRoute` state (`MultiStopRouteResult | null`), `activeLegIndex`, and `useStudentProfile()`.
   - Hydrate `?from=...&via=...&to=...` using `decodeMultiStopSearch` and sync share URLs with `encodeMultiStopSearch`.
   - Pass `multiStopRoute` & `activeLegIndex` to `CampusCanvas` and `DirectionsPanel`.
   - Provide `onStartMultiStop(resolvedRoute)` and `onUpdateMultiStopStops(newOrderedBuildings)` callbacks (recomputing `findMultiStopRoute`).
4. `web/src/components/CampusCanvas.tsx`: When `multiStopRoute` is set (2+ legs), render `<MultiStopRouteRibbon />` instead of single-leg `<RouteRibbon />`.
5. `web/src/components/DirectionsPanel.tsx` & `web/src/components/VoiceGuide.tsx`: When `multiStopRoute` is active, render `<MultiStopDirectionsCard />` and announce intermediate arrivals using `buildLegTransitionCue`.
6. `web/src/components/VoiceSearch.tsx`:
   - On `submit(text)`, if `looksLikeMultiStopQuery(text)` is true, call `requestAbstractTripPlan` (with `apiEnabled: process.env.NEXT_PUBLIC_TRIP_AI_ENABLED === "true"` and `localParse: parseLocalTripPlan`) -> `resolveAbstractTripPlan`.
   - Render `<TripPlanCard />` with `Start X-stop route` / `Edit stops`, and `<HostelPickerCard />` when `missingSlot === "my_hostel"` (saving to `studentProfile` and immediately re-resolving the pending plan!).

Verify thoroughly:
1. `node --experimental-strip-types --test web/tests/*.test.mjs`
2. `npm --prefix web run lint`
3. `npm --prefix web run build` (both static export mode AND with `OPENROUTER_API_KEY=test` server mode)
4. Headless Chrome screenshot verification of:
   - `"I have an exam in AB1 and I want to eat something before my exam"` -> 2-stop route `Main Canteen (Sopanam)` -> `AB-1` rendered on the 3D map with numbered waypoint pills!
   - `"I want to go to my hostel right now, but before that I want to play tennis"` -> Hostel picker card -> tap a Bhavanam -> 2-stop route `Tennis Courts` -> `[Hostel]`!
   - Search `"Sopanam"`, `"Samudra"`, and `"Prasada"` -> resolve to Main Canteen, IT Canteen, MBA Canteen respectively.
5. Open a PR to `main`.
```

---

## 8. Vercel Deployment Checklist (After Integration PR Merges)

Add these in **Vercel Project Settings → Environment Variables** (never commit them):

| Variable | Required? | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | Recommended | Primary **1,000 req/day `:free`** tier (strictly locked to `:free`, **\$0 charged** from your \$4 balance) |
| `GEMINI_API_KEY` | Recommended | Automatic free-tier fallback + optional Gemini Flash chat |
| `GROQ_API_KEY` | Optional | Extra free failover pool |
| `CEREBRAS_API_KEY` | Optional | Extra free failover pool |
| `VOICE_ACCESS_CODE` | Optional | Only needed to unlock Gemini Live two-way pilot voice |

Then redeploy on Vercel! Even without **any** API keys, the entire multi-stop AI guide still works cleanly via the on-device `localTripParser.ts` fallback.
