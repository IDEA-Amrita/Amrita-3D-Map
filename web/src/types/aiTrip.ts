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
  source: "openrouter-free" | "gemini-free" | "groq-free" | "cerebras-free" | "cache" | "local-parser" | "guard";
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
  source: "openrouter-free" | "gemini-free" | "groq-free" | "cerebras-free" | "cache" | "local-parser" | "guard";
  cached?: boolean;
}
