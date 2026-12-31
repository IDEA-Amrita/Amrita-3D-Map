"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { getBuildingDetails } from "@/data/buildingDetails";
import { OUTDOOR_PLACES } from "@/data/places";
import { TOURS, getTour } from "@/data/tourStops";
import { PAGE_TONE } from "@/lib/pageTone";
import { computePlacesFraming, getCategoryPlaces } from "@/lib/categories";
import { buildDirectionSteps } from "@/lib/directions";
import { DEFAULT_ORIGIN, formatMeters, formatWalkMinutes, isInsideBbox, latLonToLocal } from "@/lib/geo";
import { findMultiStopRoute } from "@/lib/multiStopRoute";
import { decodeMultiStopSearch, encodeMultiStopSearch } from "@/lib/multiStopUrlState";
import { buildAdjacency, findNearestNodeId, findWalkingRoute } from "@/lib/pathfinding";
import { TIME_PRESETS, computeSolarLighting, getCurrentIstMinutes, type TimePreset } from "@/lib/solar";
import {
  FOG_ENABLED_KEY,
  GRAPHICS_QUALITY_KEY,
  IST_MINUTES_KEY,
  ONBOARDING_KEY,
  PERFORMANCE_MODE_KEY,
  RECENT_KEY,
  SAVED_KEY,
  SHADOWS_ENABLED_KEY,
  TEXT_SCALE_KEY,
  TIME_PRESET_KEY,
  isBoolean,
  isFiniteNumber,
  isOneOf,
  isStringArray,
  pushRecent,
  toggleSaved,
  useStoredValue,
} from "@/lib/storage";
import { useRenderProfile, type QualityPreference } from "@/lib/deviceProfile";
import { useIsMobile, useReducedMotion } from "@/lib/ui";
import { MY_LOCATION_TOKEN, buildSearch, buildSlugIndex, parseUrlState, shareLink } from "@/lib/urlState";
import BottomSheet, { type SheetSnap } from "./BottomSheet";
import BuildingInfoCard, { type WalkInfo } from "./BuildingInfoCard";
import { AboutModal, CampusListPanel } from "./CampusHudPanels";
import DebugInspectorOverlay from "./DebugInspectorOverlay";
import { DevPerfBadge } from "./DevPerfMonitor";
import DirectionsPanel from "./DirectionsPanel";
import MultiStopDirectionsCard from "./MultiStopDirectionsCard";
import HudBar, { type HudMenu, type LocateStatus } from "./HudBar";
import LoadingOverlay from "./LoadingOverlay";
import MapNavigationControls, {
  createCameraNavInput,
  type CameraNavInput,
  type ContinuousNavField,
} from "./MapNavigationControls";
import OnboardingHints from "./OnboardingHints";
import PointerEffects from "./PointerEffects";
import Presence from "./Presence";
import SearchBar from "./SearchBar";
import VoiceSearch from "./VoiceSearch";
import SettingsMenu, { type TextScale } from "./SettingsMenu";
import Toast, { type ToastMessage } from "./Toast";
import TourOverlay from "./TourOverlay";
import type { UserLocation3D } from "./UserLocationMarker";
import type { MultiStopRouteResult, ResolvedTripStop } from "@/types/aiTrip";
import type {
  BuildingMeta,
  CampusMeta,
  FilterCategory,
  InspectableFeature,
  StreetlampsData,
  TreesData,
  WalkGraph,
} from "@/types/campus";

const CampusCanvas = dynamic(() => import("./CampusCanvas"), { ssr: false });

const MAIN_GATE_ID = "hero/main-gate";
const FALLBACK_BBOX: [number, number, number, number] = [10.8965, 76.8935, 10.9095, 76.9075];
/** Accept fixes slightly outside the modelled bbox (GPS jitter at the gate / boundary roads). */
const ON_CAMPUS_MARGIN_DEG = 0.0012;
const EMPTY_IDS: string[] = [];
const GOLDEN_HOUR_MINUTES = 17 * 60 + 35;
const isTimePreset = isOneOf(["sunrise", "midday", "golden", "night", "live", "custom"] as const);
const isTextScale = isOneOf(["normal", "large"] as const);
const isQualityPreference = isOneOf(["auto", "low", "medium", "high"] as const);
const isIstMinutes = (v: unknown): v is number => isFiniteNumber(v) && v >= 0 && v <= 1439;

function subscribeLocation(callback: () => void) {
  window.addEventListener("popstate", callback);
  return () => window.removeEventListener("popstate", callback);
}

function getDebugModeSnapshot() {
  return new URLSearchParams(window.location.search).get("debug") === "1";
}

function getDebugModeServerSnapshot() {
  return false;
}

interface GeoFix {
  lat: number;
  lon: number;
  accuracy: number;
}

export default function CampusMapShell() {
  const debugMode = useSyncExternalStore(subscribeLocation, getDebugModeSnapshot, getDebugModeServerSnapshot);
  const isMobile = useIsMobile();
  const reducedMotion = useReducedMotion();

  const [meta, setMeta] = useState<CampusMeta | null>(null);
  const [walkGraph, setWalkGraph] = useState<WalkGraph | null>(null);
  const [treesData, setTreesData] = useState<TreesData | null>(null);
  const [lampsData, setLampsData] = useState<StreetlampsData | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [urlHydrated, setUrlHydrated] = useState(false);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [debugSelected, setDebugSelected] = useState<InspectableFeature | null>(null);
  const [debugHovered, setDebugHovered] = useState<InspectableFeature | null>(null);
  const [activeCategory, setActiveCategory] = useState<FilterCategory>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [focusNonce, setFocusNonce] = useState(0);
  const [routeFocusNonce, setRouteFocusNonce] = useState(0);
  const [tourFocusNonce, setTourFocusNonce] = useState(0);
  const [resetToken, setResetToken] = useState(0);
  const [customFocusTarget, setCustomFocusTarget] = useState<{
    center: [number, number, number];
    offset?: [number, number, number];
    nonce: number;
  } | null>(null);

  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [directionsOpen, setDirectionsOpen] = useState(false);
  const [listOpen, setListOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [openMenu, setOpenMenu] = useState<HudMenu>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  const [fromId, setFromId] = useState<string | null>(null);
  const [toId, setToId] = useState<string | null>(null);
  const [multiStopIds, setMultiStopIds] = useState<string[] | null>(null);
  const [multiStopOverride, setMultiStopOverride] = useState<MultiStopRouteResult | null>(null);
  const [activeLegIndex, setActiveLegIndex] = useState(0);
  const [multiStopSnap, setMultiStopSnap] = useState<SheetSnap>("peek");
  const [multiStopSnapReq, setMultiStopSnapReq] = useState<{ snap: SheetSnap; nonce: number } | null>(null);

  const [activeTourId, setActiveTourId] = useState<string | null>(null);
  const [tourIndex, setTourIndex] = useState<number | null>(null);

  // Default to Golden Hour (5:35 PM IST) and remember every setting in localStorage.
  const [timePreset, setTimePreset] = useStoredValue<TimePreset>(TIME_PRESET_KEY, "golden", isTimePreset);
  const [istMinutes, setIstMinutes] = useStoredValue<number>(IST_MINUTES_KEY, GOLDEN_HOUR_MINUTES, isIstMinutes);
  const [fogEnabled, setFogEnabled] = useStoredValue<boolean>(FOG_ENABLED_KEY, true, isBoolean);
  const [performanceMode, setPerformanceMode] = useStoredValue(PERFORMANCE_MODE_KEY, false, isBoolean);
  const [shadowPreference, setShadowsEnabled] = useStoredValue<boolean>(SHADOWS_ENABLED_KEY, true, isBoolean);
  const shadowsEnabled = shadowPreference && !performanceMode;

  const [dataProgress, setDataProgress] = useState(0);
  const [loadProgress, setLoadProgress] = useState(0);
  const [modelReady, setModelReady] = useState(false);
  const [loadingRevealed, setLoadingRevealed] = useState(false);

  // Persisted per-device preferences
  const [recentIds, setRecentIds] = useStoredValue<string[]>(RECENT_KEY, EMPTY_IDS, isStringArray);
  const [savedIds, setSavedIds] = useStoredValue<string[]>(SAVED_KEY, EMPTY_IDS, isStringArray);
  const [onboardingSeen, setOnboardingSeen] = useStoredValue<boolean>(ONBOARDING_KEY, false, isBoolean);
  const [textScale, setTextScale] = useStoredValue<TextScale>(TEXT_SCALE_KEY, "normal", isTextScale);
  const [savedQuality, setQualityPreference] = useStoredValue<QualityPreference>(GRAPHICS_QUALITY_KEY, "auto", isQualityPreference);
  const qualityPreference = performanceMode ? "low" : savedQuality;
  const { profile: renderProfile } = useRenderProfile(qualityPreference);

  // Geolocation ("you are here")
  const [geoFix, setGeoFix] = useState<GeoFix | null>(null);
  const [locateStatus, setLocateStatus] = useState<LocateStatus>("idle");
  const watchIdRef = useRef<number | null>(null);
  const pendingLocateRef = useRef<{ focus: boolean; asStart: boolean }>({ focus: false, asStart: false });
  const bboxRef = useRef<[number, number, number, number]>(FALLBACK_BBOX);
  const originRef = useRef<[number, number]>(DEFAULT_ORIGIN);
  const walkGraphRef = useRef<WalkGraph | null>(null);

  const navInputRef = useRef<CameraNavInput>(createCameraNavInput());
  const compassNeedleRef = useRef<HTMLDivElement | null>(null);
  const voiceOpenRef = useRef<(() => void) | null>(null);
  const handleOpenVoice = useCallback(() => voiceOpenRef.current?.(), []);

  // Cartography debug overlay tools (?debug=1)
  const [debugSatelliteEnabled, setDebugSatelliteEnabled] = useState(false);
  const [debugSatelliteOpacity, setDebugSatelliteOpacity] = useState(0.85);
  const [debugSatelliteStatus, setDebugSatelliteStatus] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [debugGhostBuildings, setDebugGhostBuildings] = useState(false);
  const [debugShowPois, setDebugShowPois] = useState(false);
  const [debugTraceMode, setDebugTraceMode] = useState(false);
  const [tracedPoints, setTracedPoints] = useState<Array<[number, number, number]>>([]);
  const [tracedHoverPoint, setTracedHoverPoint] = useState<[number, number, number] | null>(null);
  const [topDownNonce, setTopDownNonce] = useState(0);

  const showToast = useCallback((text: string, tone: ToastMessage["tone"] = "info") => {
    setToast({ id: Date.now(), text, tone });
  }, []);
  const clearToast = useCallback(() => setToast(null), []);

  const handleNavHoldStart = useCallback((field: ContinuousNavField, value: number) => {
    navInputRef.current[field] = value;
    navInputRef.current.requestFrame();
  }, []);
  const handleNavHoldEnd = useCallback((field: ContinuousNavField, value: number) => {
    if (navInputRef.current[field] === value) {
      navInputRef.current[field] = 0;
    }
  }, []);
  const handleNavClearAll = useCallback(() => {
    const inp = navInputRef.current;
    inp.panForward = 0;
    inp.panRight = 0;
    inp.rotateLeft = 0;
    inp.zoomDelta = 0;
  }, []);
  const handleNavStepZoom = useCallback((delta: number) => {
    navInputRef.current.stepZoomTotal += delta;
    navInputRef.current.requestFrame();
  }, []);
  const handleNavAlignNorth = useCallback(() => {
    navInputRef.current.alignNorthNonce += 1;
    navInputRef.current.requestFrame();
  }, []);

  /* ------------------------------------------------------------------ */
  /* Geolocation                                                         */
  /* ------------------------------------------------------------------ */

  const stopWatch = useCallback(() => {
    if (watchIdRef.current !== null && typeof navigator !== "undefined" && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
    }
    watchIdRef.current = null;
  }, []);

  const localPointFor = useCallback((fix: GeoFix): [number, number, number] => {
    const { x, z } = latLonToLocal(fix.lat, fix.lon, originRef.current);
    const graph = walkGraphRef.current;
    const y = graph && graph.nodes.length > 0 ? graph.nodes[findNearestNodeId(graph.nodes, [x, 0, z])][1] : 0;
    return [x, y, z];
  }, []);

  const startLocate = useCallback(
    (opts: { focus: boolean; asStart: boolean }) => {
      if (typeof navigator === "undefined" || !navigator.geolocation) {
        setLocateStatus("unavailable");
        showToast("Location isn't available in this browser.", "warn");
        return;
      }
      pendingLocateRef.current = {
        focus: pendingLocateRef.current.focus || opts.focus,
        asStart: pendingLocateRef.current.asStart || opts.asStart,
      };
      if (watchIdRef.current !== null) {
        return;
      }
      setLocateStatus("locating");
      watchIdRef.current = navigator.geolocation.watchPosition(
        (pos) => {
          const fix = { lat: pos.coords.latitude, lon: pos.coords.longitude, accuracy: pos.coords.accuracy };
          const pending = pendingLocateRef.current;
          pendingLocateRef.current = { focus: false, asStart: false };
          if (!isInsideBbox(fix.lat, fix.lon, bboxRef.current, ON_CAMPUS_MARGIN_DEG)) {
            stopWatch();
            setGeoFix(null);
            setLocateStatus("outside");
            setFromId((prev) => (prev === MY_LOCATION_TOKEN ? null : prev));
            showToast("You're not on campus right now, so your location can't be shown on the map.", "warn");
            return;
          }
          setGeoFix(fix);
          setLocateStatus("active");
          if (pending.asStart) {
            setFromId(MY_LOCATION_TOKEN);
          }
          if (pending.focus) {
            setSelectedId(null);
            setCustomFocusTarget({ center: localPointFor(fix), offset: [70, 95, 90], nonce: Date.now() });
          }
        },
        (err) => {
          pendingLocateRef.current = { focus: false, asStart: false };
          if (err.code === err.PERMISSION_DENIED) {
            stopWatch();
            setGeoFix(null);
            setLocateStatus("denied");
            setFromId((prev) => (prev === MY_LOCATION_TOKEN ? null : prev));
            showToast("Location permission was denied. You can allow it in your browser settings.", "warn");
          } else {
            setLocateStatus((prev) => (prev === "active" ? prev : "unavailable"));
            showToast("Couldn't get your location. Try again outdoors.", "warn");
          }
        },
        { enableHighAccuracy: true, maximumAge: 10_000, timeout: 20_000 },
      );
    },
    [showToast, stopWatch, localPointFor],
  );

  useEffect(() => stopWatch, [stopWatch]);

  /* ------------------------------------------------------------------ */
  /* Data loading + deep-link hydration                                  */
  /* ------------------------------------------------------------------ */

  useEffect(() => {
    const controller = new AbortController();
    const load = <T,>(url: string, label: string) =>
      fetch(url, { signal: controller.signal }).then((res) => {
        if (!res.ok) {
          throw new Error(`Failed to load ${label} (HTTP ${res.status})`);
        }
        return res.json() as Promise<T>;
      });

    Promise.all([
      load<CampusMeta>("/data/campus_meta.json", "campus metadata"),
      load<WalkGraph>("/data/walk_graph.json", "walk graph"),
      load<TreesData>("/data/trees.json", "trees data"),
      fetch("/data/streetlamps.json", { signal: controller.signal }).then((res) =>
        res.ok ? (res.json() as Promise<StreetlampsData>) : null,
      ),
    ])
      .then(([campusData, graphData, treesJson, lampsJson]) => {
        if (campusData.bbox) {
          bboxRef.current = campusData.bbox as [number, number, number, number];
        }
        if (campusData.origin) {
          originRef.current = campusData.origin as [number, number];
        }
        walkGraphRef.current = graphData;
        setMeta(campusData);
        setWalkGraph(graphData);
        setTreesData(treesJson);
        setLampsData(lampsJson);
        setDataProgress(100);

        // Apply ?b= / ?from=&via=&to= / ?tour= deep links once the building list is known.
        const all = [...campusData.buildings, ...OUTDOOR_PLACES];
        const slugIdx = buildSlugIndex(all);
        const parsed = parseUrlState(window.location.search, all, slugIdx);
        const multiStops = decodeMultiStopSearch(window.location.search, all, slugIdx);
        const tour = getTour(parsed.tourId);
        if (tour) {
          setActiveTourId(tour.id);
          setTourIndex(Math.min(parsed.tourStop ?? 0, tour.stops.length - 1));
          setTourFocusNonce((n) => n + 1);
        } else if (multiStops && multiStops.length >= 3) {
          setDirectionsOpen(true);
          setMultiStopIds(multiStops.map((s) => s.id));
          setActiveLegIndex(0);
          setRouteFocusNonce((n) => n + 1);
        } else if (parsed.fromId || parsed.toId) {
          setDirectionsOpen(true);
          setToId(parsed.toId);
          if (parsed.fromId === MY_LOCATION_TOKEN) {
            startLocate({ focus: false, asStart: true });
          } else {
            setFromId(parsed.fromId);
          }
        } else if (parsed.buildingId) {
          setSelectedId(parsed.buildingId);
          setFocusNonce((n) => n + 1);
        }
        setUrlHydrated(true);
      })
      .catch((err: unknown) => {
        if (err instanceof Error && err.name === "AbortError") {
          return;
        }
        setMetaError(err instanceof Error ? err.message : "Failed to load campus data");
      });

    return () => controller.abort();
  }, [startLocate]);

  useEffect(() => {
    if (timePreset !== "live") {
      return;
    }
    const syncId = window.setTimeout(() => setIstMinutes(getCurrentIstMinutes()), 0);
    const intervalId = window.setInterval(() => setIstMinutes(getCurrentIstMinutes()), 30_000);
    return () => {
      window.clearTimeout(syncId);
      window.clearInterval(intervalId);
    };
  }, [timePreset, setIstMinutes]);

  // Text size preference scales every rem-based size in the UI.
  useEffect(() => {
    document.documentElement.dataset.textScale = textScale;
  }, [textScale]);

  /* ------------------------------------------------------------------ */
  /* Derived data                                                        */
  /* ------------------------------------------------------------------ */

  const lighting = useMemo(() => computeSolarLighting(istMinutes), [istMinutes]);

  // the map is taller than the visible area on iPhone, so put the page back after the keyboard closes
  useEffect(() => {
    const settle = () => window.scrollTo(0, 0);
    window.addEventListener("focusout", settle);
    return () => window.removeEventListener("focusout", settle);
  }, []);

  const isNight = lighting.isNight;

  // Keep the root fallback background aligned with the dark hillside/dusk/night tones.
  // Remove meta[name="theme-color"] once revealed so iOS 26 Safari Liquid Glass stops tinting bars sky blue.
  const pageTone = !loadingRevealed ? PAGE_TONE.loading : isNight ? PAGE_TONE.night : lighting.statusBarColor;
  useEffect(() => {
    document.documentElement.style.setProperty("--page-bg", pageTone);
    document.body.style.backgroundColor = pageTone;
    const metas = document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]');
    if (!loadingRevealed) {
      if (metas.length === 0) {
        const meta = document.createElement("meta");
        meta.name = "theme-color";
        meta.setAttribute("content", PAGE_TONE.loading);
        document.head.appendChild(meta);
      } else {
        metas.forEach((meta) => meta.setAttribute("content", PAGE_TONE.loading));
      }
    } else {
      metas.forEach((meta) => meta.remove());
    }
    return () => {
      document.body.style.backgroundColor = "";
    };
  }, [pageTone, loadingRevealed]);

  const buildings = useMemo(() => (meta ? [...meta.buildings, ...OUTDOOR_PLACES] : []), [meta]);
  const inspectables = useMemo(() => meta?.inspectables ?? [], [meta]);
  const slugIndex = useMemo(() => buildSlugIndex(buildings), [buildings]);
  const byId = useMemo(() => new Map(buildings.map((b) => [b.id, b])), [buildings]);
  const adjacency = useMemo(() => (walkGraph ? buildAdjacency(walkGraph) : null), [walkGraph]);

  const userLocation = useMemo<UserLocation3D | null>(() => {
    if (!geoFix || locateStatus !== "active") {
      return null;
    }
    const { x, z } = latLonToLocal(geoFix.lat, geoFix.lon, (meta?.origin as [number, number]) ?? DEFAULT_ORIGIN);
    const nodeId = walkGraph && walkGraph.nodes.length > 0 ? findNearestNodeId(walkGraph.nodes, [x, 0, z]) : -1;
    const y = nodeId >= 0 && walkGraph ? walkGraph.nodes[nodeId][1] : 0;
    return { x, y, z, accuracyM: geoFix.accuracy };
  }, [geoFix, locateStatus, meta, walkGraph]);

  const myLocationBuilding = useMemo<BuildingMeta | null>(() => {
    if (!userLocation || !walkGraph) {
      return null;
    }
    return {
      id: MY_LOCATION_TOKEN,
      meshName: "USER_LOCATION",
      name: "Your location",
      isNamed: false,
      category: "default",
      tags: [],
      departments: [],
      floors: 0,
      heightM: 0,
      center: [userLocation.x, userLocation.y, userLocation.z],
      boundingRadius: 6,
      nearestNodeId: findNearestNodeId(walkGraph.nodes, [userLocation.x, 0, userLocation.z]),
    };
  }, [userLocation, walkGraph]);

  const resolveBuilding = useCallback(
    (id: string | null) => (!id ? null : id === MY_LOCATION_TOKEN ? myLocationBuilding : (byId.get(id) ?? null)),
    [byId, myLocationBuilding],
  );

  const selectedBuilding = useMemo(() => resolveBuilding(selectedId), [resolveBuilding, selectedId]);
  const fromBuilding = useMemo(() => resolveBuilding(fromId), [resolveBuilding, fromId]);
  const toBuilding = useMemo(() => resolveBuilding(toId), [resolveBuilding, toId]);

  const activeTour = getTour(activeTourId);
  const activeTourStop = activeTour && tourIndex !== null ? (activeTour.stops[tourIndex] ?? null) : null;

  const activeMultiStopRoute = useMemo<MultiStopRouteResult | null>(() => {
    if (!directionsOpen || activeTourStop || !walkGraph || !adjacency) {
      return null;
    }
    if (multiStopOverride) {
      return multiStopOverride;
    }
    if (multiStopIds && multiStopIds.length >= 3) {
      const stopInputs = multiStopIds.flatMap((id) => {
        const b = resolveBuilding(id);
        return b ? [{ building: b }] : [];
      });
      return stopInputs.length >= 3 ? findMultiStopRoute(walkGraph, adjacency, buildings, stopInputs) : null;
    }
    return null;
  }, [directionsOpen, activeTourStop, walkGraph, adjacency, multiStopOverride, multiStopIds, resolveBuilding, buildings]);

  const activeRoute = useMemo(() => {
    if (activeMultiStopRoute || !directionsOpen || activeTourStop || !walkGraph || !adjacency || !fromBuilding || !toBuilding || fromBuilding.id === toBuilding.id) {
      return null;
    }
    return findWalkingRoute(walkGraph, adjacency, fromBuilding, toBuilding);
  }, [activeMultiStopRoute, directionsOpen, activeTourStop, walkGraph, adjacency, fromBuilding, toBuilding]);

  const directionSteps = useMemo(
    () => (activeRoute && fromBuilding && toBuilding ? buildDirectionSteps(activeRoute, fromBuilding.name, toBuilding.name, buildings) : []),
    [activeRoute, fromBuilding, toBuilding, buildings],
  );

  // Walk time on the info card: from the viewer when they're on campus, otherwise from the Main Gate.
  const walkInfo = useMemo<WalkInfo | null>(() => {
    if (!selectedBuilding || !walkGraph || !adjacency) {
      return null;
    }
    const origin = myLocationBuilding ?? byId.get(MAIN_GATE_ID) ?? null;
    if (!origin || origin.id === selectedBuilding.id) {
      return null;
    }
    const r = findWalkingRoute(walkGraph, adjacency, origin, selectedBuilding);
    if (!r) {
      return null;
    }
    return {
      seconds: r.estimatedSeconds,
      distanceM: r.distanceM,
      fromLabel: origin.id === MY_LOCATION_TOKEN ? "your location" : "Main Gate",
    };
  }, [selectedBuilding, walkGraph, adjacency, myLocationBuilding, byId]);

  const selectedDetails = useMemo(() => (selectedBuilding ? getBuildingDetails(selectedBuilding.id) : null), [selectedBuilding]);

  /* ------------------------------------------------------------------ */
  /* URL sync (replaceState keeps Back meaningful)                        */
  /* ------------------------------------------------------------------ */

  const currentSearch = useMemo(() => {
    if (!activeTour && directionsOpen && activeMultiStopRoute && activeMultiStopRoute.stops.length >= 3) {
      return encodeMultiStopSearch(
        activeMultiStopRoute.stops.map((s) => s.id),
        slugIndex,
        debugMode,
      );
    }
    return buildSearch(
      activeTour
        ? { tourId: activeTour.id, tourStop: tourIndex }
        : directionsOpen
          ? { fromId, toId }
          : { buildingId: selectedBuilding && selectedBuilding.id !== MY_LOCATION_TOKEN ? selectedBuilding.id : null },
      slugIndex,
      debugMode,
    );
  }, [activeTour, tourIndex, directionsOpen, activeMultiStopRoute, fromId, toId, selectedBuilding, slugIndex, debugMode]);

  useEffect(() => {
    if (!urlHydrated) {
      return;
    }
    if (window.location.search !== currentSearch) {
      window.history.replaceState(window.history.state, "", `${window.location.pathname}${currentSearch}${window.location.hash}`);
    }
  }, [urlHydrated, currentSearch]);

  const shareUrlFor = useCallback(
    (search: string) => `${window.location.origin}${window.location.pathname}${search.replace(/([?&])debug=1&?/, "$1").replace(/[?&]$/, "")}`,
    [],
  );

  const doShare = useCallback(
    async (search: string, title: string) => {
      const result = await shareLink(shareUrlFor(search), title);
      if (result === "copied") {
        showToast("Link copied to clipboard");
      } else if (result === "failed") {
        showToast("Couldn't share this link.", "warn");
      }
    },
    [shareUrlFor, showToast],
  );

  /* ------------------------------------------------------------------ */
  /* Handlers                                                            */
  /* ------------------------------------------------------------------ */

  const rememberRecent = useCallback(
    (id: string) => {
      if (id !== MY_LOCATION_TOKEN && byId.get(id)?.isNamed) {
        setRecentIds(pushRecent(recentIds, id));
      }
    },
    [byId, recentIds, setRecentIds],
  );

  const handleSelectBuilding = useCallback(
    (building: BuildingMeta) => {
      setActiveTourId(null);
      setTourIndex(null);
      setListOpen(false);
      setAboutOpen(false);
      setOpenMenu(null);
      setDirectionsOpen(false);
      setMultiStopOverride(null);
      setMultiStopIds(null);
      setActiveLegIndex(0);
      setCustomFocusTarget(null);
      setSearchQuery("");
      setSelectedId(building.id);
      setFocusNonce((n) => n + 1);
      rememberRecent(building.id);
    },
    [rememberRecent],
  );

  const handleCanvasSelect = useCallback(
    (id: string | null) => {
      if (activeTourStop) {
        return;
      }
      if (directionsOpen) {
        if (!id) {
          return;
        }
        if (activeMultiStopRoute) {
          const stopIds = activeMultiStopRoute.stops.map((s) => s.id);
          if (stopIds.length >= 5) {
            showToast("Maximum 5 stops reached. Remove a stop to add another.", "info");
            return;
          }
          if (id === stopIds[stopIds.length - 1] || id === stopIds[stopIds.length - 2]) {
            showToast("Already in your route.", "info");
            return;
          }
          const picked = byId.get(id);
          const next = [...stopIds];
          next.splice(Math.max(1, next.length - 1), 0, id);
          setMultiStopOverride(null);
          setMultiStopIds(next);
          setActiveLegIndex(0);
          setRouteFocusNonce((n) => n + 1);
          if (picked) {
            showToast(`Added ${picked.name} to your trip`);
          }
          return;
        }
        if (!fromId) {
          setFromId(id);
        } else if (id !== fromId) {
          setToId(id);
        }
        return;
      }
      setListOpen(false);
      setOpenMenu(null);
      setCustomFocusTarget(null);
      setSelectedId(id);
      if (id) {
        setFocusNonce((n) => n + 1);
        rememberRecent(id);
      }
    },
    [activeTourStop, activeMultiStopRoute, directionsOpen, fromId, byId, showToast, rememberRecent],
  );

  const handleCategoryChange = useCallback(
    (nextCategory: FilterCategory) => {
      setActiveCategory(nextCategory);
      if (nextCategory !== "all") {
        if (selectedBuilding && selectedBuilding.category !== nextCategory) {
          setSelectedId(null);
        }
        const framing = computePlacesFraming(getCategoryPlaces(buildings, nextCategory));
        if (framing) {
          setCustomFocusTarget({ center: framing.center, offset: framing.offset, nonce: Date.now() });
        }
      }
    },
    [selectedBuilding, buildings],
  );

  const handleReady = useCallback(() => {
    setModelReady(true);
    setLoadProgress(100);
  }, []);

  const handleResetView = useCallback(() => {
    setSelectedId(null);
    setDebugSelected(null);
    setDebugTraceMode(false);
    setTracedPoints([]);
    setTracedHoverPoint(null);
    setCustomFocusTarget(null);
    setDirectionsOpen(false);
    setMultiStopOverride(null);
    setMultiStopIds(null);
    setActiveLegIndex(0);
    setListOpen(false);
    setAboutOpen(false);
    setOpenMenu(null);
    setActiveTourId(null);
    setTourIndex(null);
    setResetToken((n) => n + 1);
  }, []);

  const handleTraceClick = useCallback((pt: { x: number; y: number; z: number }) => {
    setTracedPoints((prev) => [...prev, [Number(pt.x.toFixed(2)), Number(pt.y.toFixed(2)), Number(pt.z.toFixed(2))]]);
  }, []);

  const handleTraceHover = useCallback((pt: { x: number; y: number; z: number } | null) => {
    setTracedHoverPoint(pt ? [Number(pt.x.toFixed(2)), Number(pt.y.toFixed(2)), Number(pt.z.toFixed(2))] : null);
  }, []);

  const openDirections = useCallback(
    (destinationId: string | null) => {
      setActiveTourId(null);
      setTourIndex(null);
      setListOpen(false);
      setOpenMenu(null);
      setMultiStopOverride(null);
      setMultiStopIds(null);
      setActiveLegIndex(0);
      if (destinationId) {
        setToId(destinationId);
        if (fromId === destinationId) {
          setFromId(null);
        }
      }
      // Default the start to the viewer's position when we already know they're on campus.
      if (!fromId && myLocationBuilding && destinationId !== MY_LOCATION_TOKEN) {
        setFromId(MY_LOCATION_TOKEN);
      }
      setSelectedId(null);
      setVoiceEnabled(false);
      setDirectionsOpen(true);
    },
    [fromId, myLocationBuilding],
  );

  const handleStartMultiStopRoute = useCallback((route: MultiStopRouteResult) => {
    setActiveTourId(null);
    setTourIndex(null);
    setListOpen(false);
    setAboutOpen(false);
    setOpenMenu(null);
    setSelectedId(null);
    setFromId(null);
    setToId(null);
    setMultiStopOverride(route);
    setMultiStopIds(route.stops.map((s) => s.id));
    setActiveLegIndex(0);
    setDirectionsOpen(true);
    setRouteFocusNonce((n) => n + 1);
  }, []);

  const handleUpdateMultiStopStops = useCallback((nextStopIds: string[]) => {
    setMultiStopOverride(null);
    if (nextStopIds.length >= 3) {
      setMultiStopIds(nextStopIds);
      setActiveLegIndex(0);
      setRouteFocusNonce((n) => n + 1);
    } else if (nextStopIds.length === 2) {
      setMultiStopIds(null);
      setFromId(nextStopIds[0]);
      setToId(nextStopIds[1]);
      setActiveLegIndex(0);
      setRouteFocusNonce((n) => n + 1);
    } else {
      setMultiStopIds(null);
      setFromId(null);
      setToId(null);
      setActiveLegIndex(0);
    }
  }, []);

  const handlePromoteToMultiStop = useCallback(
    (extraBuilding: BuildingMeta) => {
      if (!fromId || !toId || fromId === toId) {
        return;
      }
      if (extraBuilding.id === toId || extraBuilding.id === fromId) {
        showToast("Choose a different intermediate stop.", "info");
        return;
      }
      setMultiStopOverride(null);
      setMultiStopIds([fromId, extraBuilding.id, toId]);
      setActiveLegIndex(0);
      setMultiStopSnap("peek");
      setRouteFocusNonce((n) => n + 1);
      showToast(`Added ${extraBuilding.name} to your trip`);
    },
    [fromId, toId, showToast],
  );

  const handleSelectMultiStopStop = useCallback((stop: ResolvedTripStop) => {
    setCustomFocusTarget({ center: stop.center, nonce: Date.now() });
  }, []);

  const handleStartTour = useCallback((tourId: string) => {
    setSelectedId(null);
    setDebugSelected(null);
    setDirectionsOpen(false);
    setMultiStopOverride(null);
    setMultiStopIds(null);
    setActiveLegIndex(0);
    setListOpen(false);
    setAboutOpen(false);
    setOpenMenu(null);
    setActiveTourId(tourId);
    setTourIndex(0);
    setTourFocusNonce((n) => n + 1);
  }, []);

  const handleExitTour = useCallback(() => {
    setActiveTourId(null);
    setTourIndex(null);
  }, []);

  const handleTourIndex = useCallback((idx: number) => {
    setTourIndex(idx);
    setTourFocusNonce((n) => n + 1);
  }, []);

  const handleLocate = useCallback(() => {
    setOpenMenu(null);
    if (locateStatus === "active" && geoFix) {
      setSelectedId(null);
      setCustomFocusTarget({ center: localPointFor(geoFix), offset: [70, 95, 90], nonce: Date.now() });
      return;
    }
    startLocate({ focus: true, asStart: false });
  }, [locateStatus, geoFix, localPointFor, startLocate]);

  const handleUseMyLocation = useCallback(() => {
    if (myLocationBuilding) {
      setFromId(MY_LOCATION_TOKEN);
    } else {
      startLocate({ focus: false, asStart: true });
    }
  }, [myLocationBuilding, startLocate]);

  const handleSelectPreset = useCallback((preset: Exclude<TimePreset, "custom">) => {
    setTimePreset(preset);
    const found = TIME_PRESETS.find((p) => p.id === preset);
    setIstMinutes(preset === "live" || !found || found.minutes === null ? getCurrentIstMinutes() : found.minutes);
  }, [setTimePreset, setIstMinutes]);

  const handleChangeMinutes = useCallback((minutes: number) => {
    setTimePreset("custom");
    setIstMinutes(minutes);
  }, [setTimePreset, setIstMinutes]);

  const dismissOnboarding = useCallback(() => {
    setHelpOpen(false);
    setOnboardingSeen(true);
  }, [setOnboardingSeen]);

  // Escape closes the top-most open panel (dialogs and lists handle their own Escape first).
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || e.defaultPrevented || document.querySelector("dialog[open]")) {
        return;
      }
      const target = e.target as HTMLElement | null;
      if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
        return;
      }
      if (openMenu) {
        setOpenMenu(null);
      } else if (listOpen) {
        setListOpen(false);
      } else if (activeTourStop) {
        handleExitTour();
      } else if (directionsOpen) {
        setDirectionsOpen(false);
      } else if (selectedId) {
        setSelectedId(null);
      } else {
        return;
      }
      e.preventDefault();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [openMenu, listOpen, activeTourStop, directionsOpen, selectedId, handleExitTour]);

  /* ------------------------------------------------------------------ */
  /* Render                                                              */
  /* ------------------------------------------------------------------ */

  const canvasSelectedId = activeTourStop
    ? (activeTourStop.buildingId ?? null)
    : directionsOpen
      ? (toId ?? fromId)
      : selectedId === MY_LOCATION_TOKEN
        ? null
        : selectedId;

  const combinedLoadingProgress = modelReady
    ? 100
    : Math.round(dataProgress * 0.2 + loadProgress * 0.8);
  const sceneReady = modelReady && Boolean(meta);
  const showInfoCard = !activeTourStop && !directionsOpen && !debugMode && Boolean(selectedBuilding);
  const hideToolsOnMobile = showInfoCard || directionsOpen;
  const hideNavOnMobile = hideToolsOnMobile || Boolean(activeTourStop) || listOpen || Boolean(openMenu);
  const showOnboarding = helpOpen || (sceneReady && loadingRevealed && !onboardingSeen && !debugMode);

  // Polite live-region text so screen readers hear what the map just did.
  const announcement = activeTourStop && activeTour && tourIndex !== null
    ? `${activeTour.title}, stop ${tourIndex + 1} of ${activeTour.stops.length}: ${activeTourStop.title}`
    : directionsOpen && activeMultiStopRoute
      ? `Multi-stop route with ${activeMultiStopRoute.stops.length} stops: ${formatWalkMinutes(activeMultiStopRoute.totalSeconds)}, ${formatMeters(activeMultiStopRoute.totalDistanceM)}`
      : directionsOpen && activeRoute && fromBuilding && toBuilding
        ? `Walking route from ${fromBuilding.name} to ${toBuilding.name}: ${formatWalkMinutes(activeRoute.estimatedSeconds)}, ${formatMeters(activeRoute.distanceM)}`
        : showInfoCard && selectedBuilding
          ? `Selected ${selectedBuilding.name}`
          : "";

  const settingsContent = (
    <SettingsMenu
      isNight={isNight}
      preset={timePreset}
      minutesIst={istMinutes}
      lighting={lighting}
      fogEnabled={fogEnabled}
      shadowsEnabled={shadowsEnabled}
      qualityPreference={qualityPreference}
      activeQualityTier={renderProfile.tier}
      performanceMode={performanceMode}
      onTogglePerformance={setPerformanceMode}
      textScale={textScale}
      onSelectPreset={handleSelectPreset}
      onChangeMinutes={handleChangeMinutes}
      onToggleFog={setFogEnabled}
      onToggleShadows={setShadowsEnabled}
      onQualityPreference={setQualityPreference}
      onTextScale={setTextScale}
      onShowHelp={() => {
        setOpenMenu(null);
        setHelpOpen(true);
      }}
      onShowAbout={() => {
        setOpenMenu(null);
        setAboutOpen(true);
      }}
    />
  );

  return (
    <main
      className="map-scrim fixed inset-0 overflow-hidden transition-colors duration-500"
      style={{ backgroundColor: pageTone }}
      data-theme={isNight ? "night" : "day"}
    >
      <h1 className="sr-only">Amrita Vishwa Vidyapeetham Coimbatore, interactive 3D campus map</h1>

      <CampusCanvas
        buildings={buildings}
        inspectables={inspectables}
        overturePois={meta?.overturePois}
        origin={meta?.origin}
        bbox={meta?.bbox}
        treesData={treesData}
        lampsData={lampsData}
        terrainBounds={meta?.terrainBounds}
        navInputRef={navInputRef}
        compassNeedleRef={compassNeedleRef}
        lighting={lighting}
        fogEnabled={fogEnabled}
        shadowsEnabled={shadowsEnabled}
        qualityPreference={qualityPreference}
        performanceMode={performanceMode}
        selectedId={canvasSelectedId}
        hoveredId={hoveredId}
        debugMode={debugMode}
        debugSatelliteEnabled={debugSatelliteEnabled}
        debugSatelliteOpacity={debugSatelliteOpacity}
        debugGhostBuildings={debugGhostBuildings}
        debugShowPois={debugShowPois}
        debugTraceMode={debugTraceMode}
        tracedPoints={tracedPoints}
        tracedHoverPoint={tracedHoverPoint}
        topDownNonce={topDownNonce}
        isTourActive={Boolean(activeTourStop)}
        debugSelected={debugSelected}
        debugHovered={debugHovered}
        activeCategory={directionsOpen || activeTourStop ? "all" : activeCategory}
        activeRoute={activeRoute}
        activeMultiStopRoute={activeMultiStopRoute}
        activeLegIndex={activeLegIndex}
        onSelectMultiStopStop={handleSelectMultiStopStop}
        activeTourStop={activeTourStop}
        customFocusTarget={customFocusTarget}
        focusNonce={focusNonce}
        routeFocusNonce={routeFocusNonce}
        tourFocusNonce={tourFocusNonce}
        resetToken={resetToken}
        userLocation={userLocation}
        onHover={setHoveredId}
        onSelect={handleCanvasSelect}
        onSelectLandmark={handleSelectBuilding}
        onDebugHover={setDebugHovered}
        onDebugSelect={setDebugSelected}
        onTraceClick={handleTraceClick}
        onTraceHover={handleTraceHover}
        onSatelliteStatusChange={setDebugSatelliteStatus}
        onProgress={setLoadProgress}
        onReady={handleReady}
      />

      <div
        inert={!loadingRevealed ? true : undefined}
        className={`transition-opacity duration-500 ${loadingRevealed ? "opacity-100" : "pointer-events-none opacity-0"}`}
      >
        <HudBar
          isNight={isNight}
          listOpen={listOpen}
          tourActive={Boolean(activeTourStop)}
          hideOnMobile={hideToolsOnMobile}
          openMenu={openMenu}
          locateStatus={locateStatus}
          tours={TOURS}
          settingsContent={settingsContent}
          onToggleList={() => {
            setOpenMenu(null);
            setListOpen((v) => !v);
          }}
          onLocate={handleLocate}
          onOpenVoice={handleOpenVoice}
          onSetMenu={(menu) => {
            if (menu) setListOpen(false);
            setOpenMenu(menu);
          }}
          onStartTour={handleStartTour}
          onExitTour={handleExitTour}
        />

        {/* Search and directions share the top-left slot on desktop; directions become a swipeable bottom sheet on mobile. */}
        <Presence show={!activeTourStop && directionsOpen}>
          {(leaving) =>
            activeMultiStopRoute ? (
              <BottomSheet
                label="Multi-stop walking directions"
                isNight={isNight}
                desktopClassName="top-[calc(env(safe-area-inset-top)+0.75rem)] left-3 w-[400px]"
                initialSnap="peek"
                resetKey={activeMultiStopRoute.stops.map((s) => s.id).join("->")}
                snapRequest={multiStopSnapReq}
                onSnapChange={setMultiStopSnap}
                peekHeight={172}
                topClearance={76}
                zIndexClass="z-30"
                desktopPaddingClass="p-3.5"
                leaving={leaving}
              >
                <MultiStopDirectionsCard
                  embedded
                  sheetSnap={multiStopSnap}
                  voiceEnabled={voiceEnabled}
                  location={activeMultiStopRoute.stops[0]?.id === MY_LOCATION_TOKEN ? userLocation : null}
                  onToggleVoice={() => setVoiceEnabled((v) => !v)}
                  onRequestExpand={(snap = "half") =>
                    setMultiStopSnapReq((prev) => ({ snap, nonce: (prev?.nonce ?? 0) + 1 }))
                  }
                  route={activeMultiStopRoute}
                  buildings={buildings}
                  activeLegIndex={activeLegIndex}
                  isNight={isNight}
                  onSelectLeg={setActiveLegIndex}
                  onUpdateStops={handleUpdateMultiStopStops}
                  onFrameRoute={() => setRouteFocusNonce((n) => n + 1)}
                  onShareRoute={() =>
                    void doShare(
                      encodeMultiStopSearch(
                        activeMultiStopRoute.stops.map((s) => s.id),
                        slugIndex,
                        false,
                      ),
                      `Multi-stop campus route (${activeMultiStopRoute.stops.length} stops)`,
                    )
                  }
                  onClearRoute={() => {
                    setMultiStopOverride(null);
                    setMultiStopIds(null);
                    setFromId(null);
                    setToId(null);
                    setActiveLegIndex(0);
                  }}
                  onClose={() => setDirectionsOpen(false)}
                />
              </BottomSheet>
            ) : (
              <DirectionsPanel
                leaving={leaving}
                buildings={buildings}
                fromBuilding={fromBuilding}
                toBuilding={toBuilding}
                route={activeRoute}
                steps={directionSteps}
                voiceEnabled={voiceEnabled}
                toggleVoice={() => setVoiceEnabled(v => !v)}
                location={fromId === MY_LOCATION_TOKEN ? userLocation : null}
                locating={fromId === MY_LOCATION_TOKEN && locateStatus === "locating"}
                isNight={isNight}
                geolocationSupported={locateStatus !== "denied" && locateStatus !== "outside" && locateStatus !== "unavailable"}
                onSelectFrom={(b) => setFromId(b?.id ?? null)}
                onSelectTo={(b) => setToId(b?.id ?? null)}
                onUseMyLocation={handleUseMyLocation}
                onSwap={() => {
                  setFromId(toId);
                  setToId(fromId);
                }}
                onFrameRoute={() => setRouteFocusNonce((n) => n + 1)}
                onShareRoute={() =>
                  void doShare(
                    buildSearch({ fromId, toId }, slugIndex, false),
                    `Walking route to ${toBuilding?.name ?? "campus"}`,
                  )
                }
                onClearRoute={() => {
                  setFromId(null);
                  setToId(null);
                }}
                onAddStop={handlePromoteToMultiStop}
                onClose={() => setDirectionsOpen(false)}
              />
            )
          }
        </Presence>

        <Presence show={!activeTourStop && !directionsOpen}>
          {(leaving) => (
            <SearchBar
              leaving={leaving}
              buildings={buildings}
              query={searchQuery}
              activeCategory={activeCategory}
              isNight={isNight}
              savedIds={savedIds}
              recentIds={recentIds}
              onSearchFocus={() => {
                if (isMobile) {
                  setListOpen(false);
                  setOpenMenu(null);
                }
              }}
              onQueryChange={setSearchQuery}
              onCategoryChange={handleCategoryChange}
              onSelectBuilding={handleSelectBuilding}
              onOpenVoice={handleOpenVoice}
              onOpenDirections={() => openDirections(selectedBuilding?.id ?? null)}
              onClearRecent={() => setRecentIds([])}
            />
          )}
        </Presence>

        {/* Single shared AI Campus Guide modal (opened from mobile bottom dock center hero or desktop search bar) */}
        <VoiceSearch
          hideTrigger
          openTriggerRef={voiceOpenRef}
          isNight={isNight}
          onOpen={() => {
            setListOpen(false);
            setOpenMenu(null);
          }}
          buildings={buildings}
          gate={byId.get(MAIN_GATE_ID)}
          position={myLocationBuilding}
          locateStatus={locateStatus}
          onLocate={() => startLocate({ focus: false, asStart: false })}
          walk={(from, to) => walkGraph && adjacency ? findWalkingRoute(walkGraph, adjacency, from, to) : null}
          walkGraph={walkGraph}
          adjacency={adjacency}
          onStartMultiStopRoute={handleStartMultiStopRoute}
          onRoute={(toId, gps, explicitFromId) => {
            openDirections(toId);
            setVoiceEnabled(true);
            if (explicitFromId) {
              setFromId(explicitFromId);
            } else {
              setFromId(gps ? MY_LOCATION_TOKEN : MAIN_GATE_ID);
              if (gps && !myLocationBuilding) startLocate({ focus: false, asStart: false });
            }
          }}
          onSelectBuilding={handleSelectBuilding}
          onSelectCategory={handleCategoryChange}
          onStartTour={handleStartTour}
          onSetTimePreset={handleSelectPreset}
        />

        <Presence show={listOpen && !activeTourStop}>
          {(leaving) => (
            <CampusListPanel
              buildings={buildings}
              selectedId={selectedId}
              activeCategory={activeCategory}
              isNight={isNight}
              leaving={leaving}
              onSelect={handleSelectBuilding}
              onClose={() => setListOpen(false)}
            />
          )}
        </Presence>

        <Presence show={Boolean(showInfoCard && selectedBuilding)} exitMs={380}>
          {(leaving) =>
            selectedBuilding && (
          <BuildingInfoCard
            leaving={leaving}
            building={selectedBuilding}
            details={selectedDetails}
            walkInfo={walkInfo}
            isSaved={savedIds.includes(selectedBuilding.id)}
            isNight={isNight}
            onClose={() => setSelectedId(null)}
            onFocus={() => setFocusNonce((n) => n + 1)}
            onRouteHere={() => openDirections(selectedBuilding.id)}
            onShare={() => void doShare(buildSearch({ buildingId: selectedBuilding.id }, slugIndex, false), selectedBuilding.name)}
            onToggleSave={() => {
              const wasSaved = savedIds.includes(selectedBuilding.id);
              setSavedIds(toggleSaved(savedIds, selectedBuilding.id));
              showToast(wasSaved ? `Removed ${selectedBuilding.name} from saved` : `Saved ${selectedBuilding.name}`);
            }}
          />
            )
          }
        </Presence>

        {debugMode && !activeTourStop && (
          <DebugInspectorOverlay
            selected={debugSelected}
            origin={meta?.origin ?? DEFAULT_ORIGIN}
            overtureRelease={meta?.overtureRelease}
            unmatchedPoiCount={meta?.overturePois?.length ?? 0}
            isNight={isNight}
            satelliteEnabled={debugSatelliteEnabled}
            satelliteOpacity={debugSatelliteOpacity}
            satelliteStatus={debugSatelliteStatus}
            ghostBuildings={debugGhostBuildings}
            showPois={debugShowPois}
            traceMode={debugTraceMode}
            tracedPoints={tracedPoints}
            onCloseFeature={() => setDebugSelected(null)}
            onToggleSatellite={() => setDebugSatelliteEnabled((v) => !v)}
            onSatelliteOpacityChange={setDebugSatelliteOpacity}
            onToggleGhost={() => setDebugGhostBuildings((v) => !v)}
            onTopDownView={() => setTopDownNonce((n) => n + 1)}
            onTogglePois={() => setDebugShowPois((v) => !v)}
            onToggleTrace={() => {
              setDebugTraceMode((prev) => {
                const next = !prev;
                if (!next) {
                  setTracedHoverPoint(null);
                }
                return next;
              });
            }}
            onUndoTracePoint={() => setTracedPoints((prev) => prev.slice(0, -1))}
            onClearTracePoints={() => setTracedPoints([])}
          />
        )}

        <Presence show={Boolean(activeTour && activeTourStop && tourIndex !== null)}>
          {(leaving) =>
            activeTour &&
            tourIndex !== null && (
              <TourOverlay
                tour={activeTour}
                currentIndex={tourIndex}
                isNight={isNight}
                reducedMotion={reducedMotion}
                leaving={leaving}
                onSelectIndex={handleTourIndex}
                onExit={handleExitTour}
              />
            )
          }
        </Presence>

        <MapNavigationControls
          compassNeedleRef={compassNeedleRef}
          isNight={isNight}
          hideOnMobile={isMobile && hideNavOnMobile}
          onHoldStart={handleNavHoldStart}
          onHoldEnd={handleNavHoldEnd}
          onClearAll={handleNavClearAll}
          onStepZoom={handleNavStepZoom}
          onAlignNorth={handleNavAlignNorth}
          onResetView={handleResetView}
        />

        <Presence show={aboutOpen}>
          {(leaving) => (
            <AboutModal
              buildingCount={meta?.counts.namedBuildings ?? buildings.filter((b) => b.isNamed).length}
              treeCount={treesData?.count ?? 0}
              lampCount={lampsData?.count ?? 0}
              isNight={isNight}
              leaving={leaving}
              onClose={() => setAboutOpen(false)}
            />
          )}
        </Presence>

        <Presence show={showOnboarding}>
          {(leaving) => <OnboardingHints isNight={isNight} leaving={leaving} onDismiss={dismissOnboarding} />}
        </Presence>

        <Toast toast={toast} isNight={isNight} onDone={clearToast} />

        <PointerEffects />

        <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">
          {announcement}
        </div>

        {process.env.NODE_ENV === "development" && (
          <DevPerfBadge isNight={isNight} qualityPreference={qualityPreference} />
        )}
      </div>

      {metaError && (
        <div
          role="alert"
          className="fixed bottom-16 left-1/2 z-30 -translate-x-1/2 rounded-xl border border-red-900/20 bg-red-50/95 px-4 py-2 text-sm font-medium text-red-900 shadow-md backdrop-blur-md"
        >
          {metaError}
        </div>
      )}

      <LoadingOverlay
        progress={combinedLoadingProgress}
        ready={sceneReady}
        isNight={isNight}
        onRevealStart={() => setLoadingRevealed(true)}
      />
    </main>
  );
}
