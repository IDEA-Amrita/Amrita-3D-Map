"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, Search, X } from "lucide-react";
import { IDEA_CLUB } from "@/data/makers";
import { searchBuildings } from "@/lib/search";
import { FOCUS_RING, PANEL_CAP, PANEL_SHADOW, mutedText, outlineBtn, panelCls, subtleBorder } from "@/lib/ui";
import { CATEGORY_META, type BuildingCategory, type BuildingMeta, type FilterCategory } from "@/types/campus";

const GROUP_ORDER: BuildingCategory[] = ["academic", "hostel", "food", "sports", "admin", "landmark", "default"];

interface CampusListPanelProps {
  buildings: BuildingMeta[];
  selectedId: string | null;
  activeCategory: FilterCategory;
  isNight: boolean;
  leaving?: boolean;
  onSelect: (building: BuildingMeta) => void;
  onClose: () => void;
}

/** A–Z directory grouped by category, fully keyboard navigable (arrows, Home/End, Enter, Esc). */
export function CampusListPanel({
  buildings,
  selectedId,
  activeCategory,
  isNight,
  leaving,
  onSelect,
  onClose,
}: CampusListPanelProps) {
  const listRef = useRef<HTMLDivElement | null>(null);
  const [filterQuery, setFilterQuery] = useState("");
  const muted = mutedText(isNight);

  const groups = useMemo(() => {
    const trimmed = filterQuery.trim();
    const matched = trimmed
      ? searchBuildings(buildings, trimmed, activeCategory, 100)
      : buildings
          .filter((b) => b.isNamed && (activeCategory === "all" || b.category === activeCategory))
          .sort((a, b) => a.name.localeCompare(b.name));
    const out: Array<{ category: BuildingCategory; label: string; items: BuildingMeta[]; start: number }> = [];
    let start = 0;
    for (const category of GROUP_ORDER) {
      const items = matched.filter((b) => b.category === category);
      if (items.length > 0) {
        out.push({ category, label: CATEGORY_META[category].label, items, start });
        start += items.length;
      }
    }
    return out;
  }, [buildings, activeCategory, filterQuery]);

  const flat = useMemo(() => groups.flatMap((g) => g.items), [groups]);
  const total = flat.length;

  const initialIdx = Math.max(0, flat.findIndex((b) => b.id === selectedId));
  const [focusIdx, setFocusIdx] = useState(initialIdx);

  // Move focus into the list when it opens so keyboard users land in it.
  useEffect(() => {
    const btn = listRef.current?.querySelector<HTMLButtonElement>(`[data-idx="${initialIdx}"]`);
    btn?.focus({ preventScroll: false });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const focusAt = (idx: number) => {
    const next = (idx + total) % total;
    setFocusIdx(next);
    listRef.current?.querySelector<HTMLButtonElement>(`[data-idx="${next}"]`)?.focus();
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (total === 0) {
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      focusAt(focusIdx + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      focusAt(focusIdx - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      focusAt(0);
    } else if (e.key === "End") {
      e.preventDefault();
      focusAt(total - 1);
    } else if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    }
  };

  return (
    <aside
      aria-label="Campus directory"
      className={`${leaving ? "animate-panel-out" : "animate-panel-in"} fixed max-md:bottom-(--map-dock-clearance) right-3 left-3 z-30 flex max-h-[min(560px,var(--map-panel-space))] md:max-h-[min(560px,calc(100dvh-env(safe-area-inset-top)-12rem))] flex-col overflow-hidden rounded-2xl border md:top-[calc(env(safe-area-inset-top)+4rem)] md:left-auto md:w-[360px] ${PANEL_SHADOW} ${panelCls(isNight)} ${PANEL_CAP}`}
    >
      <div className={`flex items-center justify-between gap-2 border-b px-3.5 py-2.5 ${subtleBorder(isNight)}`}>
        <div>
          <h2 className="text-base font-semibold tracking-tight">All places</h2>
          <p className={`text-xs ${muted}`}>
            {total} named places{activeCategory !== "all" ? ` · ${CATEGORY_META[activeCategory].label}` : ""}
          </p>
        </div>
        <button
          type="button"
          aria-label="Close directory"
          onClick={onClose}
          className={`flex h-11 w-11 items-center justify-center rounded-xl border sm:h-10 sm:w-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className={`border-b px-3 py-2 ${subtleBorder(isNight)}`}>
        <div
          className={`flex items-center gap-2 rounded-xl border px-2.5 ${subtleBorder(isNight)} ${
            isNight ? "bg-slate-800/75" : "bg-white/85"
          }`}
        >
          <Search className={`h-4 w-4 shrink-0 ${muted}`} aria-hidden="true" />
          <input
            type="search"
            aria-label="Filter places"
            placeholder="Filter places…"
            value={filterQuery}
            onChange={(e) => {
              setFilterQuery(e.target.value);
              setFocusIdx(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.stopPropagation();
                if (filterQuery) {
                  setFilterQuery("");
                  setFocusIdx(0);
                } else {
                  onClose();
                }
              }
            }}
            className={`h-9 min-w-0 flex-1 bg-transparent text-sm focus:outline-none [&::-webkit-search-cancel-button]:hidden ${
              isNight ? "text-slate-100 placeholder:text-slate-400" : "text-slate-900 placeholder:text-slate-500"
            }`}
          />
          {filterQuery && (
            <button
              type="button"
              aria-label="Clear filter"
              onClick={() => {
                setFilterQuery("");
                setFocusIdx(0);
              }}
              className={`flex h-7 w-7 items-center justify-center rounded-lg ${muted} hover:bg-black/5 ${FOCUS_RING}`}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      <div ref={listRef} role="list" onKeyDown={onKeyDown} className="overflow-y-auto overscroll-contain p-1.5">
        {groups.map((g) => (
          <div key={g.category} role="presentation">
            <div className={`flex items-center gap-1.5 px-2.5 pt-2.5 pb-1 text-sm font-semibold ${muted}`}>
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: CATEGORY_META[g.category].dotColor }} aria-hidden="true" />
              {g.label}
              <span className="font-normal normal-case">({g.items.length})</span>
            </div>
            {g.items.map((b, i) => {
              const idx = g.start + i;
              const isSelected = b.id === selectedId;
              return (
                <div role="listitem" key={b.id} className="animate-row-in" style={{ "--i": idx } as React.CSSProperties}>
                  <button
                    type="button"
                    data-idx={idx}
                    tabIndex={idx === focusIdx ? 0 : -1}
                    aria-current={isSelected ? "true" : undefined}
                    onFocus={() => setFocusIdx(idx)}
                    onClick={() => onSelect(b)}
                    className={`hover-glow-soft flex min-h-11 w-full items-center justify-between gap-2 rounded-xl px-2.5 py-1.5 text-left ${FOCUS_RING} ${
                      isSelected
                        ? "brand-fill text-white"
                        : isNight
                          ? "text-slate-100"
                          : "text-slate-900"
                    }`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-[0.9375rem] font-medium">{b.name}</span>
                      {b.subtitle && (
                        <span className={`block truncate text-xs ${isSelected ? "text-white/80" : muted}`}>{b.subtitle}</span>
                      )}
                    </span>
                    {b.floors > 0 && (
                      <span className={`shrink-0 text-xs ${isSelected ? "text-white/85" : muted}`}>{b.floors} floors</span>
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        ))}
        {total === 0 && (
          <p className={`px-3 py-6 text-center text-sm ${muted}`}>
            {filterQuery.trim() ? `No places match “${filterQuery.trim()}”.` : "No named places in this category."}
          </p>
        )}
      </div>
    </aside>
  );
}

interface AboutModalProps {
  buildingCount: number;
  treeCount: number;
  lampCount: number;
  isNight: boolean;
  leaving?: boolean;
  onClose: () => void;
}

export function AboutModal({ buildingCount, treeCount, lampCount, isNight, leaving, onClose }: AboutModalProps) {
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const muted = mutedText(isNight);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="about-title"
      className={`${leaving ? "animate-fade-out" : "animate-fade-in"} fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4`}
      onClick={onClose}
    >
      <div
        className={`${leaving ? "animate-panel-out" : "animate-panel-in"} glass-tilt w-full max-w-md rounded-2xl border p-5 shadow-2xl ${panelCls(isNight)} ${PANEL_CAP}`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="about-title" className="text-lg font-semibold tracking-tight">
              Amrita Vishwa Vidyapeetham · 3D Campus Map
            </h2>
            <p className={`mt-0.5 text-sm ${muted}`}>Ettimadai Campus, Coimbatore</p>
          </div>
          <button
            ref={closeRef}
            type="button"
            aria-label="Close about dialog"
            onClick={onClose}
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border sm:h-10 sm:w-10 ${outlineBtn(isNight)} ${FOCUS_RING}`}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className={`mt-3 text-sm leading-relaxed ${isNight ? "text-slate-200" : "text-slate-700"}`}>
          An interactive 3D model of the Ettimadai campus at the foothills of the Western Ghats, with hill-aware
          walking routes, real IST sun lighting and guided tours.
        </p>

        <div className={`mt-3 grid grid-cols-3 gap-2 rounded-xl border p-2.5 text-center ${subtleBorder(isNight)} ${isNight ? "bg-slate-800/60" : "bg-white/80"}`}>
          {[
            { v: buildingCount.toLocaleString(), l: "Places" },
            { v: treeCount.toLocaleString(), l: "Trees" },
            { v: lampCount.toLocaleString(), l: "Lamps" },
          ].map((s) => (
            <div key={s.l}>
              <div className="text-base font-semibold tabular-nums">{s.v}</div>
              <div className={`text-xs ${muted}`}>{s.l}</div>
            </div>
          ))}
        </div>

        <dl className={`mt-3 space-y-1.5 text-sm ${muted}`}>
          <div>
            <dt className="inline font-semibold">Data: </dt>
            <dd className="inline">OpenStreetMap contributors, Open-Meteo Elevation, Amrita sports facility guide.</dd>
          </div>
          <div>
            <dt className="inline font-semibold">Keyboard: </dt>
            <dd className="inline">
              <kbd>/</kbd> or <kbd>Ctrl K</kbd> search, arrows/<kbd>WASD</kbd> move, <kbd>Q</kbd>/<kbd>E</kbd> rotate,{" "}
              <kbd>+</kbd>/<kbd>−</kbd> zoom, <kbd>Esc</kbd> closes panels.
            </dd>
          </div>
          <div>
            <dt className="inline font-semibold">Privacy: </dt>
            <dd className="inline">Your location, recent and saved places stay on this device.</dd>
          </div>
        </dl>

        <a
          href="/makers"
          target="_blank"
          rel="noopener noreferrer"
          className={`hover-glow-soft mt-4 flex items-center justify-between gap-3 rounded-xl border p-2.5 ${subtleBorder(isNight)} ${
            isNight ? "bg-slate-800/60" : "bg-white/85"
          } ${FOCUS_RING}`}
        >
          <span className="flex min-w-0 items-center gap-3">
            <span className="flex h-10 w-12 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-[#070707]">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={IDEA_CLUB.logoSrc}
                alt="iDEA logo"
                width={1280}
                height={1065}
                className="h-full w-full object-contain"
              />
            </span>
            <span className="min-w-0">
              <span className="block truncate text-sm font-semibold">Built at {IDEA_CLUB.name}</span>
              <span className={`block truncate text-xs ${muted}`}>Meet the Makers</span>
            </span>
          </span>
          <ArrowUpRight className={`mr-1 h-4 w-4 shrink-0 ${muted}`} aria-hidden="true" />
          <span className="sr-only"> (opens in a new tab)</span>
        </a>
      </div>
    </div>
  );
}
