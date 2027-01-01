import { resolveCanteenIdByAlias } from "./canteenAliases";
import { checkQuerySafety, normalizeCampusQuery } from "./safetyGuard";
import type { AbstractTripPlan, TripStopSpec } from "@/types/aiTrip";

function clean(raw: string): string {
  return raw
    .trim()
    .replace(/[’‘]/g, "'")
    .replace(/\s+/g, " ")
    .replace(/[.!?]+$/g, "")
    // Collapse common speech-recognition stutters / spaced block names ("ab ab 3" -> "AB-3", "ab 2" -> "AB-2").
    .replace(/\b(?:ab|a\s+b)\s+(?:ab|a\s+b)\s*([1-4])\b/gi, "AB-$1")
    .replace(/\ba\s+b\s*([1-4])\b/gi, "AB-$1")
    .replace(/\bab\s+([1-4])\b/gi, "AB-$1")
    .replace(/\bab([1-4])\b/gi, "AB-$1")
    .replace(/\b([a-z]{2,})\s+\1\b/gi, "$1")
    .trim();
}

function stripFillers(clause: string): string {
  return clause
    .replace(
      /^(?:hey(?:\s+man|\s+bro)?|yo|hi|hello|please|can you|could you|i(?:'m| am)?\s+(?:also\s+)?(?:want|need|would like)\s+to|(?:i\s+)?(?:also\s+)?(?:want|need|would like)\s+to|(?:i\s+have\s+)?(?:an?|my)?\s*(?:exam|class|lecture|lab|meeting|session|test)\s+(?:in|at)|take me\s+(?:back\s+)?to|head\s+(?:back\s+)?to|go\s+(?:back\s+)?to|walk\s+to|navigate\s+to|get\s+(?:to|some)|grab\s+(?:some\s+)?|pick\s+up\s+(?:my\s+)?|stop\s+(?:at|by)\s+(?:a|an|the)?|also|then|and|right now|first|but|just|some)\s+/i,
      "",
    )
    .replace(/\s+(?:right now|first|please|later|today|now|some|for a bit|for a while)$/i, "")
    .trim();
}

function stripAllFillers(raw: string): string {
  let out = raw.trim();
  for (let i = 0; i < 4; i++) {
    const next = stripFillers(out);
    if (next === out) break;
    out = next;
  }
  return out.trim();
}

function extractAnchor(text: string): string | undefined {
  const m = text.match(
    /\b(?:exam|class|lecture|lab|meeting|session|test)\s+(?:in|at)\s+([a-z0-9][a-z0-9\s-]{1,24}?)(?=\s+(?:and|but|then|before|after|so|,|$))/i,
  );
  if (m) {
    return m[1].trim().toLowerCase();
  }
  const ab = text.match(/\b(ab[\s-]?[1-4]|academic block\s*[1-4]|central library|library|asb)\b/i);
  return ab ? ab[1].replace(/\s+/g, "-").toLowerCase() : undefined;
}

function extractFoodLocation(clause: string): string | null {
  const m = clause.match(/\b(?:at|near|by|in|beside|around)\s+(.+)$/i);
  if (!m) return null;
  const loc = stripAllFillers(m[1]).replace(/^(?:the|a|an|my)\s+/i, "").trim();
  if (!loc || /^(?:exam|class|lecture|lab|canteen|mess|food|lunch|breakfast|dinner|snack|snacks|there|here)$/i.test(loc)) {
    return null;
  }
  return loc;
}

/** Map a free-text campus activity clause into a structured TripStopSpec. */
export function clauseToStopSpec(rawClause: string, reason?: string): TripStopSpec | null {
  const clause = clean(rawClause);
  if (!clause) {
    return null;
  }

  // Personal slots
  if (/\bmy\s+(?:hostel|room|bhavan|bhavanam|dorm)\b/i.test(clause)) {
    return { kind: "personal_slot", slot: "my_hostel", ...(reason ? { reason } : {}) };
  }
  if (/\bmy\s+(?:block|dept|department)\b/i.test(clause)) {
    return { kind: "personal_slot", slot: "my_block", ...(reason ? { reason } : {}) };
  }
  if (/\bmy\s+(?:fav(?:ou?rite)?|usual)\s+canteen\b/i.test(clause)) {
    return { kind: "personal_slot", slot: "favorite_canteen", ...(reason ? { reason } : {}) };
  }

  // Specific named canteen (Sopanam / Samudra / Prasada / Main / IT / MBA)
  const canteenId = resolveCanteenIdByAlias(clause);
  if (canteenId) {
    return { kind: "place", query: canteenId, ...(reason ? { reason } : {}) };
  }

  // Activity / need-based intents
  if (/\b(mess)\b/i.test(clause)) {
    return { kind: "category_near", category: "food", subtype: "mess", ...(reason ? { reason } : {}) };
  }
  if (/\b(eat|food|lunch|breakfast|dinner|snack|snacks|hungry|bite|meal|canteen|coffee|tea|chai|juice)\b/i.test(clause)) {
    const loc = extractFoodLocation(clause);
    if (loc) {
      const namedCanteen = resolveCanteenIdByAlias(loc);
      if (namedCanteen) {
        return { kind: "place", query: namedCanteen, ...(reason ? { reason } : {}) };
      }
      return { kind: "category_near", category: "food", subtype: "canteen", anchor: loc, ...(reason ? { reason } : {}) };
    }
    return { kind: "category_near", category: "food", subtype: "canteen", ...(reason ? { reason } : {}) };
  }
  if (/\b(tennis)\b/i.test(clause)) {
    return { kind: "place", query: "tennis courts", ...(reason ? { reason } : {}) };
  }
  if (/\b(basketball|volleyball|futsal|turf)\b/i.test(clause)) {
    return { kind: "place", query: "yagnavalkya courts", ...(reason ? { reason } : {}) };
  }
  if (/\b(swim|swimming|pool)\b/i.test(clause)) {
    return { kind: "place", query: "swimming pool", ...(reason ? { reason } : {}) };
  }
  if (/\b(badminton)\b/i.test(clause)) {
    return { kind: "place", query: "arogya", ...(reason ? { reason } : {}) };
  }
  if (/\b(football|cricket|track|stadium|sports?\s+ground|playground)\b/i.test(clause)) {
    return { kind: "place", query: "main sports ground", ...(reason ? { reason } : {}) };
  }
  if (/\b(gym|workout|fitness)\b/i.test(clause)) {
    return { kind: "category_near", category: "sports", subtype: "gym", ...(reason ? { reason } : {}) };
  }
  if (/\b(atm|bank|cash|withdraw|post office)\b/i.test(clause)) {
    return { kind: "category_near", category: "admin", subtype: "bank", ...(reason ? { reason } : {}) };
  }
  if (/\b(parcel|delivery|amazon|flipkart|courier|anokha)\b/i.test(clause)) {
    return { kind: "category_near", category: "landmark", subtype: "parcel", ...(reason ? { reason } : {}) };
  }
  if (/\b(clinic|doctor|medical|pharmacy|general store|stationery)\b/i.test(clause)) {
    return { kind: "category_near", category: "admin", subtype: "clinic", ...(reason ? { reason } : {}) };
  }

  // Fallback to concrete place query (strip verbose leading phrases)
  const stripped = stripAllFillers(clause);
  if (!stripped || /^(?:it|that|there|this|exam|class|lecture|my exam|my class)$/i.test(stripped)) {
    return null;
  }
  return { kind: "place", query: stripped, ...(reason ? { reason } : {}) };
}

function attachAnchor(stop: TripStopSpec, target: TripStopSpec): TripStopSpec {
  if (stop.kind === "category_near" && !stop.anchor && target.kind === "place") {
    return { ...stop, anchor: target.query };
  }
  return stop;
}

const COMPOUND_PLACE_AND =
  /\b(?:bank\s+and\s+post\s+office|agasthya\s+and\s+gauthama|yagnavalkya\s+and\s+[a-z]+|boys\s+and\s+girls)\b/i;

function cleanOriginPhrase(raw: string): string {
  const cleaned = clean(raw)
    .replace(/\s+(?:right now|currently|now|at the moment|for now)$/i, "")
    .replace(/^(?:the|my)\s+/i, "")
    .trim();
  return cleaned.replace(/\s+building$/i, "").trim();
}

/**
 * Extract inline "go from <origin> to <destinations>" (e.g. "i want to go from AB-2 to AB-3 and AB-4").
 * Does NOT match bare "AB-1 to AB-3" (no "from") or "on the way from ... to ...".
 */
function extractInlineFromTo(rawClause: string): { originQuery: string; remainder: string } | null {
  const text = clean(rawClause);
  if (!text || /\bon\s+the\s+way\s+from\b/i.test(text)) {
    return null;
  }
  const m = text.match(
    /(?:^|.*\b(?:go|head|walk|navigate|get|route|travel|move)\s+)from\s+(.+?)\s+to\s+(.+)$/i,
  );
  if (!m) {
    return null;
  }
  const originQuery = cleanOriginPhrase(m[1]);
  const remainder = clean(m[2]);
  if (!originQuery || !remainder) {
    return null;
  }
  return { originQuery, remainder };
}

/**
 * Extract an explicit spoken starting point from the beginning of a user query
 * (e.g. "I'm in ASB right now and I need to go to AB-1 and eat lunch",
 * "Currently at Central Library, take me to AB-3", "From Main Gate to AB-2").
 */
export function extractSpokenOrigin(
  rawText: string,
): { originQuery: string; remainder: string } | null {
  const text = clean(rawText).replace(/^(?:hey(?:\s+man|\s+bro)?|yo|hi|hello|ok(?:ay)?|please)[,\s]+/i, "");
  if (!text || /\bon\s+the\s+way\s+from\b/i.test(text)) {
    return null;
  }

  // Pattern A: "I'm in/at/near/by/outside/inside/from <origin> (right now)? (, | and | so | but | <action verb>) <remainder>"
  const atMatch = text.match(
    /^(?:right\s+now\s+)?(?:i(?:'m|\s+am)|im|currently|starting)\s+(?:currently\s+)?(?:in|at|near|by|outside|inside|from)\s+(.+?)(?:\s+(?:right\s+now|currently|now|at\s+the\s+moment))?(?:\s*,\s*|\s+(?:and|so|but)\s+|\s+(?=(?:i\s+(?:want|need|would\s+like)|take\s+me|go\s+to|head\s+to|walk\s+to|navigate\s+to|get\s+to|how\s+do\s+i\s+get|can\s+you|could\s+you)\b))(.+)$/i,
  );
  if (atMatch) {
    const originQuery = cleanOriginPhrase(atMatch[1]);
    const remainder = clean(atMatch[2]);
    if (originQuery && remainder && !/^(?:a|an|hurry|trouble|class|exam|love|need|time)$/i.test(originQuery)) {
      return { originQuery, remainder };
    }
  }

  // Pattern B: "From <origin> (to | , i need to go to | i want to | go to | ...) <remainder>"
  const fromMatch = text.match(
    /^from\s+(.+?)(?:\s*,\s*|\s+to\s+|\s+(?=(?:i\s+(?:want|need|would\s+like)|take\s+me|go\s+to|head\s+to|walk\s+to|navigate\s+to|get\s+to)\b))(.+)$/i,
  );
  if (fromMatch) {
    const originQuery = cleanOriginPhrase(fromMatch[1]);
    const remainder = clean(fromMatch[2]);
    if (originQuery && remainder) {
      return { originQuery, remainder };
    }
  }

  return null;
}

function stopSpecKey(spec: TripStopSpec): string {
  switch (spec.kind) {
    case "place":
      return `place:${spec.query.toLowerCase().replace(/[^a-z0-9]/g, "")}`;
    case "personal_slot":
      return `slot:${spec.slot}`;
    case "category_near":
      return `cat:${spec.category}:${spec.subtype ?? ""}:${(spec.anchor ?? "").toLowerCase().replace(/[^a-z0-9]/g, "")}`;
    case "on_the_way":
      return `way:${spec.category}:${spec.subtype ?? ""}`;
  }
}

/** Split a clause on "and" / "," lists into one or more deduplicated TripStopSpecs. */
function clauseToStopList(rawText: string): TripStopSpec[] {
  const text = clean(rawText);
  if (!text) {
    return [];
  }
  if (!COMPOUND_PLACE_AND.test(text) && /(?:,\s*and\s+|\s+and\s+(?:also\s+)?|,\s*)/i.test(text)) {
    const parts = text
      .split(/(?:,\s*and\s+|\s+and\s+(?:also\s+)?|,\s*)/i)
      .map((p) => p.trim())
      .filter(Boolean);
    const out: TripStopSpec[] = [];
    const seen = new Set<string>();
    let lastPlace: TripStopSpec | null = null;
    for (const part of parts) {
      const spec = clauseToStopSpec(part);
      if (!spec) continue;
      const anchored: TripStopSpec = lastPlace ? attachAnchor(spec, lastPlace) : spec;
      const key = stopSpecKey(anchored);
      if (seen.has(key)) continue;
      seen.add(key);
      if (anchored.kind === "place") {
        lastPlace = anchored;
      }
      out.push(anchored);
    }
    if (out.length > 0) {
      return out;
    }
  }
  const single = clauseToStopSpec(text);
  return single ? [single] : [];
}

/**
 * Deterministic offline multi-stop trip parser (Layer 4 fallback & zero-key static mode).
 * Returns `null` for plain single-destination queries so `campusAssistant.ts` Layer 0 stays fast.
 */
export function parseLocalTripPlan(rawText: string): AbstractTripPlan | null {
  const text = clean(normalizeCampusQuery(rawText));
  if (!text || checkQuerySafety(rawText)) {
    return null;
  }

  // 1. "stop at <A> on the way from <Origin> to <Dest>" / "<A> on the way to <Dest>"
  const onWayMatch = text.match(
    /^(?:stop\s+(?:at|by)\s+|grab\s+|get\s+)?(.+?)\s+on\s+the\s+way\s+(?:from\s+(.+?)\s+)?to\s+(.+)$/i,
  );
  if (onWayMatch) {
    const midRaw = clauseToStopSpec(onWayMatch[1]);
    const originQuery = onWayMatch[2] ? clean(onWayMatch[2]) : null;
    const dest = clauseToStopSpec(onWayMatch[3]);
    if (midRaw && dest) {
      const mid: TripStopSpec =
        midRaw.kind === "category_near"
          ? {
              kind: "on_the_way",
              category: midRaw.category,
              subtype: midRaw.subtype === "hostel" ? undefined : midRaw.subtype,
              reason: "On the way",
            }
          : midRaw;
      return {
        intent: "multi_stop_trip",
        originQuery,
        stops: [mid, dest],
        reply: "Found a stop along your way and built a 2-stop walking route.",
      };
    }
  }

  const extractedOrigin = extractSpokenOrigin(text);
  const spokenOrigin = extractedOrigin?.originQuery ?? null;
  const workingText = extractedOrigin ? extractedOrigin.remainder : text;
  const buildOriginField = (extraOrigin?: string | null) => {
    const o = spokenOrigin ?? extraOrigin ?? null;
    return o ? { originQuery: o } : {};
  };

  // 2. "<Y>, but before that <X>" (e.g. "I want to go from AB-2 to AB-3 and AB-4 before that I want to eat at ASB")
  const beforeThatMatch = workingText.match(/^(.+?),?\s+(?:but\s+)?before\s+(?:that|going(?:\s+there)?)\s+(.+)$/i);
  if (beforeThatMatch) {
    const inlineLater = !spokenOrigin ? extractInlineFromTo(beforeThatMatch[1]) : null;
    const laterStops = clauseToStopList(inlineLater ? inlineLater.remainder : beforeThatMatch[1]);
    const earlierStops = clauseToStopList(beforeThatMatch[2]).map((s) =>
      laterStops[0] ? attachAnchor(s, laterStops[0]) : s,
    );
    const stops = [...earlierStops, ...laterStops].slice(0, 5);
    if (earlierStops.length > 0 && laterStops.length > 0) {
      return {
        intent: "multi_stop_trip",
        ...buildOriginField(inlineLater?.originQuery),
        stops,
        reply: "Planning your first stop before heading to your final destination.",
      };
    }
  }

  // 3. "before (going to) <Y>, <X>"
  const leadingBeforeMatch = workingText.match(/^before\s+(?:going\s+to\s+|heading\s+to\s+)?(.+?),\s*(.+)$/i);
  if (leadingBeforeMatch) {
    const inlineLater = !spokenOrigin ? extractInlineFromTo(leadingBeforeMatch[1]) : null;
    const laterStops = clauseToStopList(inlineLater ? inlineLater.remainder : leadingBeforeMatch[1]);
    const earlierStops = clauseToStopList(leadingBeforeMatch[2]).map((s) =>
      laterStops[0] ? attachAnchor(s, laterStops[0]) : s,
    );
    const stops = [...earlierStops, ...laterStops].slice(0, 5);
    if (earlierStops.length > 0 && laterStops.length > 0) {
      return {
        intent: "multi_stop_trip",
        ...buildOriginField(inlineLater?.originQuery),
        stops,
        reply: "Added your quick stop first, then your main destination.",
      };
    }
  }

  // 4. "<X> before <Y>" (including "I have an exam in AB1 and I want to eat before my exam")
  const xBeforeYMatch = workingText.match(/^(.+?)\s+before\s+(.+)$/i);
  if (xBeforeYMatch) {
    const leftRaw = xBeforeYMatch[1];
    const rightRaw = xBeforeYMatch[2];
    const mentionsExam = /\bexam\b/i.test(workingText);
    const anchorFromContext = extractAnchor(workingText);

    // Handle "I have an exam in AB1 and I want to eat before my exam"
    const examFirstSplit = leftRaw.match(/^(.+?)\s+and\s+(?:i\s+(?:also\s+)?(?:want|need)\s+to\s+)?(.+)$/i);
    if (examFirstSplit && anchorFromContext && /\b(?:exam|class|lecture|lab)\b/i.test(rightRaw)) {
      const earlier = clauseToStopSpec(examFirstSplit[2], mentionsExam ? "Quick meal before exam" : "Before destination");
      const later: TripStopSpec = {
        kind: "place",
        query: anchorFromContext,
        reason: mentionsExam ? "Exam venue" : "Main stop",
      };
      if (earlier) {
        return {
          intent: "multi_stop_trip",
          ...buildOriginField(),
          stops: [attachAnchor(earlier, later), later],
          reply: "Stopping at the closest spot near your destination first, then heading straight there.",
        };
      }
    }

    const inlineLater = !spokenOrigin ? extractInlineFromTo(rightRaw) : null;
    const earlierStops = clauseToStopList(leftRaw);
    const laterStopsCandidate = clauseToStopList(inlineLater ? inlineLater.remainder : rightRaw);
    const laterStops: TripStopSpec[] =
      laterStopsCandidate.length > 0
        ? laterStopsCandidate
        : anchorFromContext
          ? [{ kind: "place", query: anchorFromContext, reason: mentionsExam ? "Exam venue" : undefined }]
          : [];

    if (earlierStops.length > 0 && laterStops.length > 0) {
      const anchoredEarlier = earlierStops.map((s) => attachAnchor(s, laterStops[0]));
      return {
        intent: "multi_stop_trip",
        ...buildOriginField(inlineLater?.originQuery),
        stops: [...anchoredEarlier, ...laterStops].slice(0, 5),
        reply: "Stopping first as requested, then heading to your destination.",
      };
    }
  }

  // 5. "<X> after <Y>" -> [Y, X] (do NOT match "after that", which is sequential Rule 6)
  if (!/\bafter\s+that\b/i.test(workingText)) {
    const afterMatch = workingText.match(/^(.+?)\s+after\s+(.+)$/i);
    if (afterMatch) {
      const laterStops = clauseToStopList(afterMatch[1]);
      const earlierStops = clauseToStopList(afterMatch[2]);
      if (earlierStops.length > 0 && laterStops.length > 0) {
        return {
          intent: "multi_stop_trip",
          ...buildOriginField(),
          stops: [...earlierStops, ...laterStops].slice(0, 5),
          reply: "Sequenced your stops in order.",
        };
      }
    }
  }

  // Extract inline "go from <Origin> to <Destinations>" for Rules 6/6b/7b
  const inlineTop = !spokenOrigin ? extractInlineFromTo(workingText) : null;
  const effectiveOrigin = spokenOrigin ?? inlineTop?.originQuery ?? null;
  const effectiveText = inlineTop ? inlineTop.remainder : workingText;
  const originField = effectiveOrigin ? { originQuery: effectiveOrigin } : {};

  // 6. Chained "first X, then Y (, then Z)" / "X and then after that Y"
  if (/\b(?:then|and then|after that)\b/i.test(effectiveText)) {
    const cleaned = effectiveText.replace(/^first\s+/i, "");
    const parts = cleaned
      .split(
        /\s*(?:,\s*)?(?:(?:and\s+)?then(?:\s+after\s+that)?|(?:and\s+)?after\s+that)\s+|,\s*/i,
      )
      .map((p) => p.trim())
      .filter(Boolean);
    const stops = parts.flatMap((p) => clauseToStopList(p));
    if (stops.length >= 2) {
      return {
        intent: "multi_stop_trip",
        ...originField,
        stops: stops.slice(0, 5),
        reply: `Built a ${Math.min(stops.length, 5)}-stop walking route in order.`,
      };
    }
  }

  // 6b. Natural "and" multi-stop split (e.g. "I need to go to AB-1 and eat lunch", "AB-3 and AB-4")
  if (!COMPOUND_PLACE_AND.test(effectiveText) && /(?:,\s*and\s+|\s+and\s+(?:also\s+)?)/i.test(effectiveText)) {
    const stops = clauseToStopList(effectiveText);
    if (stops.length >= 2) {
      return {
        intent: "multi_stop_trip",
        ...originField,
        stops: stops.slice(0, 5),
        reply: `Built a ${Math.min(stops.length, 5)}-stop walking route in order.`,
      };
    }
  }

  // 7. Single personal-slot navigation (e.g. "take me back to my hostel")
  if (/\bmy\s+(?:hostel|room|bhavan|bhavanam|dorm|block|dept|department|fav(?:ou?rite)?\s+canteen|usual\s+canteen)\b/i.test(effectiveText)) {
    const single = clauseToStopSpec(effectiveText);
    if (single && single.kind === "personal_slot") {
      return {
        intent: "single_route",
        ...originField,
        stops: [single],
        reply: "Routing you to your saved campus place.",
      };
    }
  }

  // 7b. Single destination with explicit spoken/inline origin (e.g. "I'm in Library, take me to AB-3")
  if (effectiveOrigin) {
    const single = clauseToStopSpec(effectiveText);
    if (single) {
      return {
        intent: "single_route",
        originQuery: effectiveOrigin,
        stops: [single],
        reply: "Built a walking route from your starting location.",
      };
    }
  }

  return null;
}
