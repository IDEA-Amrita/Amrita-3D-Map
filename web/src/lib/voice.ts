import type { DirectionStep } from "./directions";

export function destinationQuery(input: string) {
  const numbers: Record<string, string> = { one: "1", two: "2", three: "3", four: "4", to: "2", for: "4" };
  return input.toLowerCase().replace(/[.,?!]/g, "").trim()
    .replace(/^(?:.*\b(?:to|towards|where is|find|show me)\s+)(?!(?:please)?$)/, "")
    .replace(/^the\s+|\s+(?:please|from here)$/g, "")
    .replace(/\ba\s+b\b/g, "ab")
    .replace(/\b(ab|block)\s+(one|two|three|four|to|for)$/, (_, prefix, n) => prefix + " " + numbers[n]);
}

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

export function wantsFood(text: string) {
  return /\b(hungry|starving|food|eat|lunch|breakfast|dinner|snacks?)\b/i.test(text) ||
    /^(?:(?:nearest|closest|nearby) )?canteens?$/i.test(destinationQuery(text));
}

export function confirmsWalk(text: string) {
  return /^(?:yes|yeah|yep|sure|ok(?:ay)?|let'?s go|take me there|start)(?: let'?s go| please)?$/i
    .test(text.trim().replace(/[.,?!]/g, "").replace(/’/g, "'"));
}

// Restrict routes to results of the latest successful search in this conversation.
export function createMapTools(origin: string, lookup: (query: string) => WalkOption[]) {
  let choices: WalkOption[] = [];
  return (name: string, args: { query?: string; id?: string }) => {
    if (name === "find_places" && typeof args.query === "string" && args.query.trim()) {
      choices = lookup(args.query.slice(0, 120));
      return { origin, choices };
    }
    if (name === "start_route" && choices.some(place => place.id === args.id)) {
      return { destination: args.id };
    }
    return { error: "Search for a valid campus place first." };
  };
}
