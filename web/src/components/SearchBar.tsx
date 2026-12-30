"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { AudioLines, History, Navigation, Search, Star, TrendingUp, X } from "lucide-react";
import { POPULAR_PLACES } from "@/data/places";
import { getCategoryPlaces } from "@/lib/categories";
import { searchBuildings, suggestBuildings } from "@/lib/search";
import { BRAND_BAR, FOCUS_RING, PANEL_CAP, PANEL_SHADOW, mutedText, panelCls } from "@/lib/ui";
import {
  CATEGORY_META,
  FILTER_PILLS,
  type BuildingMeta,
  type FilterCategory,
} from "@/types/campus";

interface SearchBarProps {
  onOpenVoice: () => void;
  buildings: BuildingMeta[];
  query: string;
  activeCategory: FilterCategory;
  isNight: boolean;
  leaving?: boolean;
  savedIds: string[];
  recentIds: string[];
  onSearchFocus: () => void;
  onQueryChange: (q: string) => void;
  onCategoryChange: (cat: FilterCategory) => void;
  onSelectBuilding: (building: BuildingMeta) => void;
  onOpenDirections: () => void;
  onClearRecent: () => void;
}

interface Option {
  key: string;
  building: BuildingMeta;
  label: string;
  section: "saved" | "recent" | "popular" | "results";
}

const SECTION_META = {
  saved: { title: "Saved", Icon: Star },
  recent: { title: "Recent", Icon: History },
  popular: { title: "Popular places", Icon: TrendingUp },
  results: { title: "Results", Icon: Search },
} as const;

export default function SearchBar({
  buildings,
  query,
  activeCategory,
  isNight,
  leaving,
  savedIds,
  recentIds,
  onSearchFocus,
  onQueryChange,
  onCategoryChange,
  onSelectBuilding,
  onOpenVoice,
  onOpenDirections,
  onClearRecent,
}: SearchBarProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [highlightedIdx, setHighlightedIdx] = useState(0);
  const muted = mutedText(isNight);

  const byId = useMemo(() => new Map(buildings.map((b) => [b.id, b])), [buildings]);
  const hasQuery = query.trim().length > 0;

  const options = useMemo<Option[]>(() => {
    if (hasQuery) {
      return searchBuildings(buildings, query, activeCategory, 12).map((b) => ({
        key: `r-${b.id}`,
        building: b,
        label: b.name,
        section: "results" as const,
      }));
    }
    const inCategory = (b: BuildingMeta) => activeCategory === "all" || b.category === activeCategory;
    const out: Option[] = [];
    const seen = new Set<string>();
    const add = (id: string, section: Option["section"], label?: string) => {
      const b = byId.get(id);
      if (!b || seen.has(id) || !inCategory(b)) {
        return;
      }
      seen.add(id);
      out.push({ key: `${section}-${id}`, building: b, label: label ?? b.name, section });
    };
    savedIds.forEach((id) => add(id, "saved"));
    recentIds.forEach((id) => add(id, "recent"));
    if (activeCategory === "all") {
      POPULAR_PLACES.forEach((p) => add(p.id, "popular", p.label));
    } else {
      searchBuildings(buildings, "", activeCategory, 10).forEach((b) => add(b.id, "popular"));
    }
    return out;
  }, [hasQuery, buildings, query, activeCategory, byId, savedIds, recentIds]);

  const suggestions = useMemo(
    () => (hasQuery && options.length === 0 ? suggestBuildings(buildings, query, 3) : []),
    [hasQuery, options.length, buildings, query],
  );

  // Global keyboard shortcut: '/' or Cmd/Ctrl+K focuses search
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (document.querySelector("dialog[open]")) return;
      const target = e.target as HTMLElement | null;
      const isTyping =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target?.isContentEditable;

      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
        return;
      }

      if (e.key === "/" && !isTyping) {
        e.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Close results dropdown on outside pointer down
  useEffect(() => {
    const onPointerDown = (e: PointerEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, []);

  const activeIdx = options.length === 0 ? -1 : Math.min(highlightedIdx, options.length - 1);

  const commitSelection = (building: BuildingMeta) => {
    onSelectBuilding(building);
    setIsOpen(false);
    inputRef.current?.blur();
  };

  const handleInputKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
      }
      if (options.length > 0) {
        setHighlightedIdx((prev) => (prev + 1) % options.length);
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (options.length > 0) {
        setHighlightedIdx((prev) => (prev <= 0 ? options.length - 1 : prev - 1));
      }
    } else if (e.key === "Home" && isOpen && options.length > 0) {
      setHighlightedIdx(0);
    } else if (e.key === "End" && isOpen && options.length > 0) {
      setHighlightedIdx(options.length - 1);
    } else if (e.key === "Enter" && isOpen && activeIdx >= 0) {
      e.preventDefault();
      commitSelection(options[activeIdx].building);
    } else if (e.key === "Escape") {
      setIsOpen(false);
      inputRef.current?.blur();
    }
  };

  const shell = `${PANEL_SHADOW} ${panelCls(isNight)}`;

  return (
    <div
      ref={containerRef}
      className={`${leaving ? "animate-panel-out" : "animate-panel-in"} fixed top-[calc(env(safe-area-inset-top)+0.75rem)] left-3 right-3 z-30 flex flex-col gap-2 md:right-auto md:w-[440px] lg:w-[500px]`}
    >
      <div className="flex items-center gap-2">
        <div
          className={`relative flex min-w-0 flex-1 items-center rounded-2xl border-[1.5px] transition-shadow duration-200 focus-within:ring-[3px] focus-within:ring-brand/30 focus-within:shadow-[0_8px_28px_-8px_rgba(142,18,56,0.5)] search-shell ${shell} !border-brand/70`}
        >
          <Search className={`pointer-events-none ml-3.5 h-5 w-5 shrink-0 ${muted}`} aria-hidden="true" />
          <input
            ref={inputRef}
            type="search"
            role="combobox"
            value={query}
            aria-label="Search campus buildings and places"
            aria-autocomplete="list"
            aria-expanded={isOpen}
            aria-controls="campus-search-results"
            aria-activedescendant={isOpen && activeIdx >= 0 ? `campus-opt-${options[activeIdx].key}` : undefined}
            placeholder="Search buildings, canteens, hostels…"
            enterKeyHint="search"
            autoComplete="off"
            onFocus={() => {
              onSearchFocus();
              setIsOpen(true);
            }}
            onChange={(e) => {
              onQueryChange(e.target.value);
              setHighlightedIdx(0);
              setIsOpen(true);
            }}
            onKeyDown={handleInputKeyDown}
            className={`h-12 w-full bg-transparent px-3 text-base focus:outline-none sm:h-11 sm:text-[0.9375rem] [&::-webkit-search-cancel-button]:hidden ${
              isNight ? "text-slate-100 placeholder:text-slate-400" : "text-slate-900 placeholder:text-slate-500"
            }`}
          />
          {query ? (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => {
                onQueryChange("");
                setHighlightedIdx(0);
                inputRef.current?.focus();
              }}
              className={`hover-glow mr-1.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${FOCUS_RING} ${
                isNight ? "text-slate-300" : "text-slate-600"
              }`}
            >
              <X className="h-4 w-4" />
            </button>
          ) : (
            <kbd className={`mr-3 hidden shrink-0 !border-0 !bg-transparent text-xs font-medium sm:inline-block ${muted}`}>
              Ctrl K
            </kbd>
          )}
        </div>

        <button
          type="button"
          aria-label="Campus guide"
          title="Campus guide"
          aria-haspopup="dialog"
          onClick={() => {
            setIsOpen(false);
            onOpenVoice();
          }}
          className={`hidden shrink-0 place-items-center rounded-2xl border border-brand/60 bg-white text-brand shadow-md hover:bg-rose-50 md:grid md:size-11 ${FOCUS_RING}`}
        >
          <AudioLines size={22} strokeWidth={2.4} />
        </button>
        <button
          type="button"
          aria-label="Open walking directions"
          onClick={() => {
            setIsOpen(false);
            onOpenDirections();
          }}
          className={`inline-flex h-12 shrink-0 items-center gap-1.5 rounded-2xl border px-3.5 text-[0.9375rem] font-semibold lift magnetic hover-glow sm:h-11 ${FOCUS_RING} ${PANEL_SHADOW} ${BRAND_BAR}`}
        >
          <Navigation className="h-4 w-4" />
          <span className="hidden sm:inline">Directions</span>
        </button>
      </div>

      {/* Category chips double as the colour legend for the map labels */}
      <div role="group" aria-label="Filter by category" className="scrollbar-none flex items-center gap-1.5 overflow-x-auto pb-2.5 -mb-2">
        {FILTER_PILLS.map((pill) => {
          const active = activeCategory === pill.value;
          const dot = pill.value === "all" ? null : CATEGORY_META[pill.value].highlightColor;
          const count = active && pill.value !== "all" ? getCategoryPlaces(buildings, pill.value).length : 0;
          return (
            <button
              key={pill.value}
              type="button"
              aria-pressed={active}
              onClick={() => {
                onCategoryChange(pill.value);
                setHighlightedIdx(0);
              }}
              className={`lift magnetic inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full border px-3.5 text-[0.875rem] font-medium ${PANEL_SHADOW} ${FOCUS_RING} ${
                active ? "brand-fill border-white/20 text-white" : `hover-glow ${panelCls(isNight)}`
              }`}
            >
              {dot && <span className="h-2.5 w-2.5 rounded-full ring-1 ring-black/10" style={{ backgroundColor: dot }} aria-hidden="true" />}
              {pill.label}
              {count > 0 && (
                <span className="ml-0.5 rounded-full bg-white/22 px-1.5 py-0.25 text-[0.7rem] font-semibold leading-tight tabular-nums text-white">
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {isOpen && (
        <div
          id="campus-search-results"
          role="listbox"
          aria-label={hasQuery ? "Search results" : "Suggested places"}
          className={`animate-panel-in max-h-[min(420px,58dvh)] max-md:max-h-[min(420px,58dvh,var(--map-panel-space))] overflow-y-auto overscroll-contain rounded-2xl border p-1.5 ${shell} ${PANEL_CAP}`}
        >
          {options.length === 0 && hasQuery && (
            <div className={`px-3 py-4 text-sm ${muted}`}>
              <p>No places match “{query.trim()}”.</p>
              {suggestions.length > 0 && (
                <p className="mt-2 flex flex-wrap items-center gap-1.5">
                  <span>Did you mean</span>
                  {suggestions.map((b) => (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => {
                        onQueryChange(b.name);
                        commitSelection(b);
                      }}
                      className={`rounded-lg border px-2.5 py-1 text-[0.8125rem] font-medium ${FOCUS_RING} ${
                        isNight ? "border-brand-soft/30 text-brand-soft hover:bg-slate-800" : "border-brand/30 text-brand hover:bg-brand/8"
                      }`}
                    >
                      {b.name}
                    </button>
                  ))}
                </p>
              )}
            </div>
          )}

          {options.map((opt, idx) => {
            const b = opt.building;
            const cat = CATEGORY_META[b.category];
            const isHighlighted = idx === activeIdx;
            const header = !hasQuery && (idx === 0 || options[idx - 1].section !== opt.section) ? opt.section : null;
            const SectionIcon = header ? SECTION_META[header].Icon : null;
            return (
              <div key={opt.key} role="presentation" className="animate-row-in" style={{ "--i": idx } as React.CSSProperties}>
                {header && SectionIcon && (
                  <div className={`flex items-center justify-between px-2.5 pt-2 pb-1 text-sm font-semibold ${muted}`} role="presentation">
                    <span className="flex items-center gap-1.5">
                      <SectionIcon className="h-3.5 w-3.5" aria-hidden="true" />
                      {SECTION_META[header].title}
                    </span>
                    {header === "recent" && (
                      <button
                        type="button"
                        onClick={onClearRecent}
                        className={`rounded-md px-1.5 py-0.5 text-xs font-medium underline-offset-2 hover:underline ${FOCUS_RING}`}
                      >
                        Clear
                      </button>
                    )}
                  </div>
                )}
                <button
                  id={`campus-opt-${opt.key}`}
                  type="button"
                  role="option"
                  aria-selected={isHighlighted}
                  onMouseEnter={() => setHighlightedIdx(idx)}
                  onClick={() => commitSelection(b)}
                  className={`hover-glow-soft flex min-h-12 w-full items-center justify-between gap-2.5 rounded-xl px-2.5 py-2 text-left sm:min-h-11 ${
                    isHighlighted
                      ? isNight
                        ? "bg-brand-soft/15 text-white"
                        : "bg-brand/10 text-slate-950"
                      : isNight
                        ? "text-slate-100"
                        : "text-slate-900"
                  }`}
                >
                  <span className="flex min-w-0 items-center gap-2.5">
                    <span className="h-3 w-3 shrink-0 rounded-full ring-1 ring-black/10" style={{ backgroundColor: cat.dotColor }} aria-hidden="true" />
                    <span className="min-w-0">
                      <span className="block truncate text-[0.9375rem] font-medium">{opt.label}</span>
                      {b.subtitle && opt.section === "results" && (
                        <span className={`block truncate text-xs ${muted}`}>{b.subtitle}</span>
                      )}
                    </span>
                  </span>
                  <span className={`shrink-0 text-xs ${muted}`}>
                    {cat.label}
                    {b.floors > 0 ? ` · ${b.floors}F` : ""}
                  </span>
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
