import { resolveCanteenIdByAlias } from "./canteenAliases";
import type { AbstractTripPlan, TripStopSpec } from "@/types/aiTrip";

function clean(raw: string): string {
  return raw
    .trim()
    .replace(/[’‘]/g, "'")
    .replace(/\s+/g, " ")
    .replace(/[.!?]+$/g, "")
    .trim();
}

function stripFillers(clause: string): string {
  return clause
    .replace(
      /^(?:hey(?:\s+man|\s+bro)?|yo|hi|hello|please|can you|could you|i(?:'m| am)?\s+(?:also\s+)?(?:want|need|would like)\s+to|i\s+(?:want|need)\s+to|(?:i\s+have\s+)?(?:an?|my)?\s*(?:exam|class|lecture|lab|meeting|session|test)\s+(?:in|at)|take me\s+(?:back\s+)?to|head\s+(?:back\s+)?to|go\s+(?:back\s+)?to|walk\s+to|navigate\s+to|get\s+(?:to|some)|grab\s+(?:some\s+)?|pick\s+up\s+(?:my\s+)?|stop\s+(?:at|by)\s+(?:a|an|the)?|also|then|and|right now|first|but|just|some)\s+/i,
      "",
    )
    .replace(/\s+(?:right now|first|please|later|today|now|some|for a bit|for a while)$/i, "")
    .trim();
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
  let stripped = clause;
  for (let i = 0; i < 4; i++) {
    const next = stripFillers(stripped);
    if (next === stripped) break;
    stripped = next;
  }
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

/**
 * Deterministic offline multi-stop trip parser (Layer 4 fallback & zero-key static mode).
 * Returns `null` for plain single-destination queries so `campusAssistant.ts` Layer 0 stays fast.
 */
export function parseLocalTripPlan(rawText: string): AbstractTripPlan | null {
  const text = clean(rawText);
  if (!text) {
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

  // 2. "<Y>, but before that <X>" (e.g. "I want to go to my hostel right now, but before that I want to play some tennis")
  const beforeThatMatch = text.match(/^(.+?),?\s+(?:but\s+)?before\s+(?:that|going(?:\s+there)?)\s+(.+)$/i);
  if (beforeThatMatch) {
    const later = clauseToStopSpec(beforeThatMatch[1]);
    const earlier = clauseToStopSpec(beforeThatMatch[2]);
    if (earlier && later) {
      return {
        intent: "multi_stop_trip",
        stops: [attachAnchor(earlier, later), later],
        reply: "Planning your first stop before heading to your final destination.",
      };
    }
  }

  // 3. "before (going to) <Y>, <X>"
  const leadingBeforeMatch = text.match(/^before\s+(?:going\s+to\s+|heading\s+to\s+)?(.+?),\s*(.+)$/i);
  if (leadingBeforeMatch) {
    const later = clauseToStopSpec(leadingBeforeMatch[1]);
    const earlier = clauseToStopSpec(leadingBeforeMatch[2]);
    if (earlier && later) {
      return {
        intent: "multi_stop_trip",
        stops: [attachAnchor(earlier, later), later],
        reply: "Added your quick stop first, then your main destination.",
      };
    }
  }

  // 4. "<X> before <Y>" (including "I have an exam in AB1 and I want to eat before my exam")
  const xBeforeYMatch = text.match(/^(.+?)\s+before\s+(.+)$/i);
  if (xBeforeYMatch) {
    const leftRaw = xBeforeYMatch[1];
    const rightRaw = xBeforeYMatch[2];
    const mentionsExam = /\bexam\b/i.test(text);
    const anchorFromContext = extractAnchor(text);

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
          stops: [attachAnchor(earlier, later), later],
          reply: "Stopping at the closest spot near your destination first, then heading straight there.",
        };
      }
    }

    const earlier = clauseToStopSpec(leftRaw);
    const laterCandidate = clauseToStopSpec(rightRaw);
    const later =
      laterCandidate ??
      (anchorFromContext
        ? ({ kind: "place", query: anchorFromContext, reason: mentionsExam ? "Exam venue" : undefined } as TripStopSpec)
        : null);

    if (earlier && later) {
      return {
        intent: "multi_stop_trip",
        stops: [attachAnchor(earlier, later), later],
        reply: "Stopping first as requested, then heading to your destination.",
      };
    }
  }

  // 5. "<X> after <Y>" -> [Y, X] (do NOT match "after that", which is sequential Rule 6)
  if (!/\bafter\s+that\b/i.test(text)) {
    const afterMatch = text.match(/^(.+?)\s+after\s+(.+)$/i);
    if (afterMatch) {
      const later = clauseToStopSpec(afterMatch[1]);
      const earlier = clauseToStopSpec(afterMatch[2]);
      if (earlier && later) {
        return {
          intent: "multi_stop_trip",
          stops: [earlier, later],
          reply: "Sequenced your stops in order.",
        };
      }
    }
  }

  // 6. Chained "first X, then Y (, then Z)" / "X and then after that Y"
  if (/\b(?:then|and then|after that)\b/i.test(text)) {
    const cleaned = text.replace(/^first\s+/i, "");
    const parts = cleaned
      .split(
        /\s*(?:,\s*)?(?:(?:and\s+)?then(?:\s+after\s+that)?|(?:and\s+)?after\s+that)\s+|,\s*/i,
      )
      .map((p) => p.trim())
      .filter(Boolean);
    const stops = parts.map((p) => clauseToStopSpec(p)).filter((s): s is TripStopSpec => s !== null);
    if (stops.length >= 2) {
      return {
        intent: "multi_stop_trip",
        stops: stops.slice(0, 5),
        reply: `Built a ${Math.min(stops.length, 5)}-stop walking route in order.`,
      };
    }
  }

  // 7. Single personal-slot navigation (e.g. "take me back to my hostel")
  if (/\bmy\s+(?:hostel|room|bhavan|bhavanam|dorm|block|dept|department|fav(?:ou?rite)?\s+canteen|usual\s+canteen)\b/i.test(text)) {
    const single = clauseToStopSpec(text);
    if (single && single.kind === "personal_slot") {
      return {
        intent: "single_route",
        stops: [single],
        reply: "Routing you to your saved campus place.",
      };
    }
  }

  return null;
}
