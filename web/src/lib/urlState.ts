/**
 * Shareable deep links.
 *
 *   ?b=central-library            open a building
 *   ?from=main-gate&to=ab-3       open walking directions (from may be "me" for the viewer's location)
 *   ?tour=food&stop=2             open a themed tour at a stop (1-based)
 *
 * Buildings are addressed by a readable slug derived from their name; the raw id (e.g. way/380702790)
 * is accepted too so old links keep working. `debug=1` is always preserved.
 */

import type { BuildingMeta } from "@/types/campus";

export const MY_LOCATION_TOKEN = "me";

export interface UrlState {
  buildingId: string | null;
  fromId: string | null;
  toId: string | null;
  tourId: string | null;
  tourStop: number | null;
}

const MANUAL_SLUGS: Record<string, string> = {
  "way/380925364": "ab-1",
  "way/380702789": "ab-2",
  "way/380829415": "ab-3",
  "custom/academic-block-4": "ab-4",
  "hero/main-gate": "main-gate",
};

function kebab(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\(.*?\)/g, " ")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
}

export interface SlugIndex {
  slugById: Map<string, string>;
  idBySlug: Map<string, string>;
}

export function buildSlugIndex(buildings: BuildingMeta[]): SlugIndex {
  const slugById = new Map<string, string>();
  const idBySlug = new Map<string, string>();
  const ordered = [...buildings].sort((a, b) => Number(b.isNamed) - Number(a.isNamed));
  for (const b of ordered) {
    let slug = MANUAL_SLUGS[b.id] ?? kebab(b.name);
    if (!slug) {
      slug = kebab(b.id);
    }
    if (idBySlug.has(slug)) {
      slug = `${slug}-${kebab(b.id).replace(/^(way|custom|hero|overture)-/, "")}`;
    }
    slugById.set(b.id, slug);
    idBySlug.set(slug, b.id);
  }
  return { slugById, idBySlug };
}

function resolveId(token: string | null, index: SlugIndex, knownIds: Set<string>): string | null {
  if (!token) {
    return null;
  }
  if (token === MY_LOCATION_TOKEN) {
    return MY_LOCATION_TOKEN;
  }
  const bySlug = index.idBySlug.get(token.toLowerCase());
  if (bySlug) {
    return bySlug;
  }
  return knownIds.has(token) ? token : null;
}

export function parseUrlState(search: string, buildings: BuildingMeta[], index: SlugIndex): UrlState {
  const params = new URLSearchParams(search);
  const knownIds = new Set(buildings.map((b) => b.id));
  const stopRaw = params.get("stop");
  const stop = stopRaw ? Number.parseInt(stopRaw, 10) : NaN;
  return {
    buildingId: resolveId(params.get("b"), index, knownIds),
    fromId: resolveId(params.get("from"), index, knownIds),
    toId: resolveId(params.get("to"), index, knownIds),
    tourId: params.get("tour"),
    tourStop: Number.isFinite(stop) && stop > 0 ? stop - 1 : null,
  };
}

export function buildSearch(state: Partial<UrlState>, index: SlugIndex, keepDebug: boolean): string {
  const params = new URLSearchParams();
  if (keepDebug) {
    params.set("debug", "1");
  }
  const slug = (id: string | null | undefined) =>
    !id ? null : id === MY_LOCATION_TOKEN ? MY_LOCATION_TOKEN : (index.slugById.get(id) ?? id);
  if (state.tourId) {
    params.set("tour", state.tourId);
    if (typeof state.tourStop === "number") {
      params.set("stop", String(state.tourStop + 1));
    }
  } else if (state.fromId || state.toId) {
    const from = slug(state.fromId);
    const to = slug(state.toId);
    if (from) {
      params.set("from", from);
    }
    if (to) {
      params.set("to", to);
    }
  } else if (state.buildingId) {
    const b = slug(state.buildingId);
    if (b) {
      params.set("b", b);
    }
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

/** Share a link with the native share sheet when available, otherwise copy it. Returns what happened. */
export async function shareLink(url: string, title: string): Promise<"shared" | "copied" | "cancelled" | "failed"> {
  try {
    if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
      await navigator.share({ title, url });
      return "shared";
    }
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      return "cancelled";
    }
  }
  try {
    await navigator.clipboard.writeText(url);
    return "copied";
  } catch {
    return "failed";
  }
}
