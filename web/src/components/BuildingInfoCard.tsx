"use client";

import {
  Clock,
  Crosshair,
  Footprints,
  Layers,
  Navigation,
  Share2,
  Sparkles,
  Star,
  X,
} from "lucide-react";
import type { BuildingDetails } from "@/data/buildingDetails";
import { formatMeters, formatWalkMinutes } from "@/lib/geo";
import { FOCUS_RING, PRIMARY_BTN, mutedText, outlineBtn, subtleBorder } from "@/lib/ui";
import { CATEGORY_META, type BuildingMeta } from "@/types/campus";
import BottomSheet from "./BottomSheet";

export interface WalkInfo {
  seconds: number;
  distanceM: number;
  fromLabel: string;
}

interface BuildingInfoCardProps {
  building: BuildingMeta;
  details: BuildingDetails | null;
  walkInfo: WalkInfo | null;
  isSaved: boolean;
  isNight: boolean;
  leaving?: boolean;
  onClose: () => void;
  onFocus: () => void;
  onRouteHere: () => void;
  onShare: () => void;
  onToggleSave: () => void;
}

const GENERIC_TAGS = new Set(["university", "yes", "building", "campus", "academic", "hostel", "sports", "food"]);

export default function BuildingInfoCard({
  building,
  details,
  walkInfo,
  isSaved,
  isNight,
  leaving,
  onClose,
  onFocus,
  onRouteHere,
  onShare,
  onToggleSave,
}: BuildingInfoCardProps) {
  const cat = CATEGORY_META[building.category];
  const muted = mutedText(isNight);
  const border = subtleBorder(isNight);
  const isPlace = building.floors <= 0;
  const visibleTags = Array.from(
    new Set(building.tags.filter((t) => !GENERIC_TAGS.has(t.toLowerCase()))),
  ).slice(0, 8);
  const places = (building.places ?? []).filter((p) => p.name !== building.name);
  const sectionTitle = `mb-1.5 text-xs font-semibold uppercase tracking-[0.08em] ${muted}`;
  const actionBtn = `inline-flex h-11 items-center justify-center gap-1.5 rounded-xl border px-3 text-[0.8125rem] font-medium transition-all duration-150 active:scale-[0.97] sm:h-10 ${FOCUS_RING}`;

  return (
    <BottomSheet
      label={`Details for ${building.name}`}
      isNight={isNight}
      desktopClassName="bottom-4 left-3 w-[392px]"
      initialSnap="half"
      resetKey={building.id}
      leaving={leaving}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide ${
              isNight ? "border-white/15 bg-white/8 text-slate-100" : cat.badgeClass
            }`}
          >
            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: cat.dotColor }} aria-hidden="true" />
            {cat.label}
          </span>
          <h2 className="mt-2 text-xl font-semibold leading-tight tracking-tight">{building.name}</h2>
          {building.subtitle && <p className={`mt-0.5 text-sm ${muted}`}>{building.subtitle}</p>}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close building details"
          className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition-all duration-150 active:scale-[0.97] sm:h-10 sm:w-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Primary actions first: what people came to do */}
      <div className="mt-3 grid grid-cols-4 gap-1.5">
        <button type="button" onClick={onRouteHere} className={`${actionBtn} col-span-2 border-transparent ${PRIMARY_BTN}`}>
          <Navigation className="h-4 w-4" />
          Directions
        </button>
        <button type="button" onClick={onShare} aria-label={`Share a link to ${building.name}`} className={`${actionBtn} ${outlineBtn(isNight)}`}>
          <Share2 className="h-4 w-4" />
          <span className="sr-only sm:not-sr-only">Share</span>
        </button>
        <button
          type="button"
          onClick={onToggleSave}
          aria-pressed={isSaved}
          aria-label={isSaved ? `Remove ${building.name} from saved places` : `Save ${building.name}`}
          className={`${actionBtn} ${outlineBtn(isNight)}`}
        >
          <Star key={String(isSaved)} className={`h-4 w-4 ${isSaved ? "animate-pop-in fill-amber-400 text-amber-500" : ""}`} />
          <span className="sr-only sm:not-sr-only">{isSaved ? "Saved" : "Save"}</span>
        </button>
      </div>

      {walkInfo && (
        <p className={`mt-3 flex items-center gap-2 rounded-xl border px-3 py-2 text-sm ${border} ${isNight ? "bg-white/5" : "bg-brand/[0.04]"}`}>
          <Footprints className={`h-4 w-4 shrink-0 ${isNight ? "text-brand-soft" : "text-brand"}`} aria-hidden="true" />
          <span>
            <strong className="font-semibold">{formatWalkMinutes(walkInfo.seconds)} walk</strong>
            <span className={muted}> · {formatMeters(walkInfo.distanceM)} from {walkInfo.fromLabel}</span>
          </span>
        </p>
      )}

      {details?.photo && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={details.photo.src}
          alt={details.photo.alt}
          loading="lazy"
          className={`mt-3 aspect-video w-full rounded-xl border object-cover shadow-[0_6px_18px_-8px_rgba(30,0,10,0.5)] ${border}`}
        />
      )}

      {!isPlace && (
        <div className={`mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm ${muted}`}>
          <span className="inline-flex items-center gap-1.5">
            <Layers className="h-4 w-4" aria-hidden="true" />
            {building.floors} {building.floors === 1 ? "floor" : "floors"}
          </span>
          {details?.hours && (
            <span className="inline-flex items-center gap-1.5">
              <Clock className="h-4 w-4" aria-hidden="true" />
              {details.hours}
            </span>
          )}
        </div>
      )}

      {(building.departments.length > 0 || places.length > 0) && (
        <section className="mt-3.5">
          <h3 className={sectionTitle}>Inside</h3>
          <ul className="space-y-1 text-sm">
            {building.departments.map((d) => (
              <li key={`d-${d}`} className="flex items-start gap-2">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand" aria-hidden="true" />
                {d}
              </li>
            ))}
            {places.map((p) => (
              <li key={`p-${p.name}`} className="flex items-start gap-2">
                <span
                  className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full"
                  style={{ backgroundColor: CATEGORY_META[p.category].dotColor }}
                  aria-hidden="true"
                />
                {p.name}
              </li>
            ))}
          </ul>
        </section>
      )}

      {details?.highlights && details.highlights.length > 0 && (
        <section className="mt-3.5">
          <h3 className={sectionTitle}>Highlights</h3>
          <ul className="space-y-1 text-sm">
            {details.highlights.map((h) => (
              <li key={h} className="flex items-start gap-2">
                <Sparkles className={`mt-0.5 h-4 w-4 shrink-0 ${isNight ? "text-amber-300" : "text-amber-600"}`} aria-hidden="true" />
                {h}
              </li>
            ))}
          </ul>
        </section>
      )}

      {details?.floorDirectory && details.floorDirectory.length > 0 && (
        <section className="mt-3.5">
          <h3 className={sectionTitle}>Floor guide</h3>
          <dl className={`divide-y rounded-xl border text-sm ${border} ${isNight ? "divide-slate-300/10" : "divide-slate-900/8"}`}>
            {details.floorDirectory.map((f) => (
              <div key={f.level} className="flex gap-3 px-3 py-2">
                <dt className="w-20 shrink-0 font-medium">{f.level}</dt>
                <dd className={muted}>{f.items.join(", ")}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {visibleTags.length > 0 && (
        <div className="mt-3.5 flex flex-wrap gap-1.5" aria-label="Also known as">
          {visibleTags.map((t) => (
            <span key={t} className={`rounded-full border px-2.5 py-0.5 text-xs ${border} ${muted}`}>
              {t}
            </span>
          ))}
        </div>
      )}

      <div className={`mt-4 flex items-center justify-between gap-2 border-t pt-3 ${border}`}>
        <span className={`min-w-0 truncate text-xs ${muted}`}>
          {details?.source ? (
            details.source.url ? (
              <a href={details.source.url} target="_blank" rel="noreferrer" className="underline underline-offset-2">
                Source: {details.source.label}
              </a>
            ) : (
              <>Source: {details.source.label}</>
            )
          ) : (
            "Data: OpenStreetMap contributors"
          )}
        </span>
        <button
          type="button"
          onClick={onFocus}
          className={`inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl border px-3 text-[0.8125rem] font-medium transition-all duration-150 active:scale-[0.97] sm:h-9 ${outlineBtn(isNight)} ${FOCUS_RING}`}
        >
          <Crosshair className="h-4 w-4" />
          Focus
        </button>
      </div>
    </BottomSheet>
  );
}
