import type { DirectionStep } from "./directions";
import type { FilterCategory } from "@/types/campus";

// Use an installed browser model only. Never trigger a model download or send GPS to a model.
interface PromptAPI {
  availability(): Promise<string>;
  create(): Promise<{ prompt(text: string): Promise<string>; destroy(): void }>;
}

export async function interpretDestination(input: string, names: string[]) {
  const api = (window as Window & { LanguageModel?: PromptAPI }).LanguageModel;
  if (!api || await api.availability() !== "available") return;
  const session = await api.create();
  try {
    const answer = await session.prompt(
      "Select the requested campus destination. Return only one exact name from this list or UNKNOWN if ambiguous: " +
      JSON.stringify(names) + "\nRequest: " + JSON.stringify(input.slice(0, 300))
    );
    return names.find(name => name === answer.trim());
  } finally {
    session.destroy();
  }
}

export function liveCue(steps: DirectionStep[], distance: number) {
  const [first, next] = steps;
  if (!first) return "";
  if (distance <= 12 || first.kind === "arrive") return "You’re near the mapped destination. Check the signs for the entrance.";
  if (next && first.distanceM <= 30 && next.kind !== "arrive") {
    const meters = Math.max(1, Math.round(first.distanceM));
    return `In ${meters} ${meters === 1 ? "meter" : "meters"}, ${next.text[0].toLowerCase()}${next.text.slice(1)}`;
  }
  return first.text;
}

export type WalkOption = { id: string; name: string; metres: number; minutes: number };

export function confirmsWalk(text: string) {
  return /^(?:yes|yeah|yep|sure|ok(?:ay)?|let'?s go|take me there|start)(?: let'?s go| please)?$/i
    .test(text.trim().replace(/[.,?!]/g, "").replace(/’/g, "'"));
}

export type MapToolArgs = {
  query?: string;
  id?: string;
  category?: string;
  tour_id?: string;
};

export interface MapToolExtras {
  getDetails?: (id: string) => Record<string, unknown> | null;
  focusPlace?: (id: string) => void;
  filterCategory?: (category: FilterCategory) => void;
  startTour?: (tourId: string) => void;
}

const VALID_CATEGORIES = new Set<FilterCategory>(["all", "academic", "hostel", "food", "sports"]);
const VALID_TOURS = new Set(["freshers", "parents", "sports", "food"]);

// Restrict routes and focus targets to results of the latest successful search in this conversation.
export function createMapTools(
  origin: string,
  lookup: (query: string) => WalkOption[],
  extras: MapToolExtras = {},
) {
  let choices: WalkOption[] = [];
  return (name: string, args: MapToolArgs) => {
    if (name === "find_places" && typeof args.query === "string" && args.query.trim()) {
      choices = lookup(args.query.slice(0, 120));
      return { origin, choices };
    }
    if (name === "start_route" && choices.some(place => place.id === args.id)) {
      return { destination: args.id };
    }
    if (name === "get_place_details" && typeof args.id === "string" && choices.some(place => place.id === args.id)) {
      const details = extras.getDetails?.(args.id) ?? null;
      return details ? { id: args.id, ...details } : { error: "No extra details found for that place." };
    }
    if (name === "focus_place" && typeof args.id === "string" && choices.some(place => place.id === args.id)) {
      extras.focusPlace?.(args.id);
      return { ok: true, focus: args.id };
    }
    if (name === "filter_category" && typeof args.category === "string") {
      const cat = args.category.toLowerCase() as FilterCategory;
      if (!VALID_CATEGORIES.has(cat)) {
        return { error: "Category must be one of: all, academic, hostel, food, sports." };
      }
      extras.filterCategory?.(cat);
      return { ok: true, category: cat };
    }
    if (name === "start_tour" && typeof args.tour_id === "string") {
      const tourId = args.tour_id.toLowerCase();
      if (!VALID_TOURS.has(tourId)) {
        return { error: "Tour must be one of: freshers, parents, sports, food." };
      }
      extras.startTour?.(tourId);
      return { ok: true, tourId };
    }
    return { error: "Search for a valid campus place first." };
  };
}
