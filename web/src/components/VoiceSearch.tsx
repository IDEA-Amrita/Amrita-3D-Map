"use client";

import {
  ArrowRight, ArrowUp, AudioLines, BookOpen, Check, Compass, Footprints,
  Keyboard, Landmark, LoaderCircle, LocateFixed, MapPin, Mic, MicOff, Navigation,
  PhoneOff, RotateCcw, Square, Trophy, Utensils, Volume2, VolumeX, X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { getBuildingDetails } from "@/data/buildingDetails";
import { looksLikeMultiStopQuery, requestAbstractTripPlan } from "@/lib/aiTripClient";
import {
  askCampusAssistant,
  createInitialMemory,
  type AssistantMemory,
  type AssistantPlaceCard,
  type AssistantReply,
} from "@/lib/campusAssistant";
import { isGuideSpeaking, playGuide } from "@/lib/guideSpeech";
import { extractSpokenOrigin, parseLocalTripPlan } from "@/lib/localTripParser";
import type { AdjacencyList } from "@/lib/pathfinding";
import { startConversation } from "@/lib/realtime";
import { checkQuerySafety } from "@/lib/safetyGuard";
import type { TimePreset } from "@/lib/solar";
import { useStudentProfile } from "@/lib/studentProfile";
import { resolveAbstractTripPlan } from "@/lib/tripPlanner";
import type {
  AbstractTripPlan,
  MultiStopRouteResult,
  ResolvedTripPlan,
  StudentProfile,
} from "@/types/aiTrip";
import { CATEGORY_META, type BuildingMeta, type FilterCategory, type RouteResult, type WalkGraph } from "@/types/campus";
import HostelPickerCard from "./HostelPickerCard";
import type { LocateStatus } from "./HudBar";
import TripPlanCard from "./TripPlanCard";
import styles from "./VoiceSearch.module.css";

interface SpeechResultListItem {
  isFinal?: boolean;
  0: { transcript: string };
}
interface Recognition {
  lang: string;
  continuous?: boolean;
  interimResults: boolean;
  maxAlternatives?: number;
  onstart?: () => void;
  onaudiostart?: () => void;
  onsoundstart?: () => void;
  onspeechstart?: () => void;
  onresult: ((e: { results: ArrayLike<SpeechResultListItem> }) => void) | null;
  onspeechend?: () => void;
  onaudioend?: () => void;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type Engine = new () => Recognition;

type Props = {
  isNight: boolean;
  onOpen: () => void;
  openTriggerRef?: React.RefObject<(() => void) | null>;
  hideTrigger?: boolean;
  buildings: BuildingMeta[];
  gate?: BuildingMeta;
  position: BuildingMeta | null;
  locateStatus: LocateStatus;
  onLocate: () => void;
  walk: (from: BuildingMeta, to: BuildingMeta) => RouteResult | null;
  walkGraph?: WalkGraph | null;
  adjacency?: AdjacencyList | null;
  onRoute: (toId: string, gps: boolean, fromId?: string | null) => void;
  onStartMultiStopRoute?: (route: MultiStopRouteResult) => void;
  onSelectBuilding: (building: BuildingMeta) => void;
  onSelectCategory: (category: FilterCategory) => void;
  onStartTour: (tourId: string) => void;
  onSetTimePreset: (preset: Exclude<TimePreset, "custom">) => void;
};

interface ActiveTurn {
  question: string;
  reply: AssistantReply;
  text: string;
  aiEnhanced?: boolean;
}

interface PendingHostelPlan {
  plan: AbstractTripPlan;
  source: ResolvedTripPlan["source"];
  question: string;
  fromVoice: boolean;
}

export default function VoiceSearch({
  isNight,
  onOpen,
  openTriggerRef,
  hideTrigger = false,
  buildings,
  gate,
  position,
  locateStatus,
  onLocate,
  walk,
  walkGraph = null,
  adjacency = null,
  onRoute,
  onStartMultiStopRoute,
  onSelectBuilding,
  onSelectCategory,
  onStartTour,
  onSetTimePreset,
}: Props) {
  const { profile: studentProfile, updateProfile } = useStudentProfile();
  const dialog = useRef<HTMLDialogElement>(null);
  const recognition = useRef<Recognition | null>(null);
  const stopReply = useRef<(() => void) | null>(null);
  const conversation = useRef<ReturnType<typeof startConversation> | null>(null);
  const memoryRef = useRef<AssistantMemory>(createInitialMemory());
  const turnIdRef = useRef(0);
  const micSessionIdRef = useRef(0);
  const endingMicPromiseRef = useRef<Promise<void>>(Promise.resolve());
  const micTeardownPendingRef = useRef(false);
  const heardRef = useRef("");
  const submittedRef = useRef(false);
  const silenceTimerRef = useRef<number | null>(null);
  const noSpeechTimerRef = useRef<number | null>(null);
  const stopFallbackTimerRef = useRef<number | null>(null);
  const micStartTimerRef = useRef<number | null>(null);
  const audioWatchdogTimerRef = useRef<number | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const vadRafRef = useRef<number | null>(null);
  const maxRecTimerRef = useRef<number | null>(null);
  const transcribeAbortRef = useRef<AbortController | null>(null);

  const [ready, setReady] = useState(false);
  const [muted, setMuted] = useState(false);
  const [heard, setHeard] = useState("");
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [micReady, setMicReady] = useState(false);
  const [message, setMessage] = useState("");
  const [input, setInput] = useState("");
  const [gps, setGps] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(true);
  const [turn, setTurn] = useState<ActiveTurn | null>(null);
  const [tripPlanning, setTripPlanning] = useState(false);
  const [resolvedTrip, setResolvedTrip] = useState<ResolvedTripPlan | null>(null);
  const [pendingHostelPlan, setPendingHostelPlan] = useState<PendingHostelPlan | null>(null);
  const [chat, setChat] = useState(false);
  const [code, setCode] = useState("");

  const origin = gps ? position : gate;
  const byId = new Map(buildings.map((b) => [b.id, b]));

  const clearMicTimers = useCallback(() => {
    if (silenceTimerRef.current !== null) {
      window.clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (noSpeechTimerRef.current !== null) {
      window.clearTimeout(noSpeechTimerRef.current);
      noSpeechTimerRef.current = null;
    }
    if (stopFallbackTimerRef.current !== null) {
      window.clearTimeout(stopFallbackTimerRef.current);
      stopFallbackTimerRef.current = null;
    }
    if (micStartTimerRef.current !== null) {
      window.clearTimeout(micStartTimerRef.current);
      micStartTimerRef.current = null;
    }
    if (audioWatchdogTimerRef.current !== null) {
      window.clearTimeout(audioWatchdogTimerRef.current);
      audioWatchdogTimerRef.current = null;
    }
  }, []);

  const stopRecordingCleanup = useCallback(() => {
    if (vadRafRef.current !== null) {
      cancelAnimationFrame(vadRafRef.current);
      vadRafRef.current = null;
    }
    if (maxRecTimerRef.current !== null) {
      window.clearTimeout(maxRecTimerRef.current);
      maxRecTimerRef.current = null;
    }
    const stream = mediaStreamRef.current;
    mediaStreamRef.current = null;
    if (stream) {
      stream.getTracks().forEach((track) => {
        try {
          track.stop();
        } catch {
          // Ignore track teardown errors.
        }
      });
    }
    const ctx = audioCtxRef.current;
    audioCtxRef.current = null;
    if (ctx && ctx.state !== "closed") {
      void ctx.close().catch(() => {});
    }
  }, []);

  const teardownRecognition = useCallback((mic: Recognition | null, mode: "stop" | "abort" = "stop") => {
    if (!mic) return;
    mic.onstart = undefined;
    mic.onaudiostart = undefined;
    mic.onsoundstart = undefined;
    mic.onspeechstart = undefined;
    mic.onresult = null;
    mic.onspeechend = undefined;
    mic.onaudioend = undefined;
    mic.onerror = null;
    micTeardownPendingRef.current = true;
    const ended = new Promise<void>((resolve) => {
      let done = false;
      const finish = () => {
        if (done) return;
        done = true;
        mic.onend = null;
        micTeardownPendingRef.current = false;
        resolve();
      };
      mic.onend = finish;
      window.setTimeout(finish, 320);
    });
    endingMicPromiseRef.current = ended;
    try {
      if (mode === "abort") mic.abort();
      else mic.stop();
    } catch {
      try {
        if (mode === "abort") mic.stop();
        else mic.abort();
      } catch {
        // Already stopped.
      }
    }
  }, []);

  useEffect(() => () => {
    micSessionIdRef.current += 1;
    clearMicTimers();
    transcribeAbortRef.current?.abort();
    const rec = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (rec && rec.state !== "inactive") {
      rec.onstop = null;
      rec.ondataavailable = null;
      try {
        rec.stop();
      } catch {
        // Already stopped.
      }
    }
    stopRecordingCleanup();
    teardownRecognition(recognition.current, "abort");
    recognition.current = null;
    conversation.current?.stop();
    stopReply.current?.();
  }, [clearMicTimers, stopRecordingCleanup, teardownRecognition]);

  const stopAudio = useCallback(() => {
    micSessionIdRef.current += 1;
    clearMicTimers();
    transcribeAbortRef.current?.abort();
    transcribeAbortRef.current = null;
    const rec = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (rec && rec.state !== "inactive") {
      rec.onstop = null;
      rec.ondataavailable = null;
      try {
        rec.stop();
      } catch {
        // Already stopped.
      }
    }
    stopRecordingCleanup();
    audioChunksRef.current = [];
    const mic = recognition.current;
    recognition.current = null;
    heardRef.current = "";
    submittedRef.current = false;
    teardownRecognition(mic, "abort");
    setListening(false);
    setTranscribing(false);
    setMicReady(false);
    setHeard("");
    stopReply.current?.();
    stopReply.current = null;
    if (typeof window !== "undefined" && window.speechSynthesis) {
      if (window.speechSynthesis.speaking || window.speechSynthesis.pending) {
        window.speechSynthesis.cancel();
      }
    }
  }, [clearMicTimers, stopRecordingCleanup, teardownRecognition]);

  const stopLive = useCallback(() => {
    conversation.current?.stop();
    conversation.current = null;
    setChat(false);
    setReady(false);
    setMuted(false);
  }, []);

  const stopAll = useCallback(() => {
    stopAudio();
    stopLive();
  }, [stopAudio, stopLive]);

  const navigate = useCallback((id: string, live = gps, fromId?: string | null) => {
    stopAll();
    dialog.current?.close();
    onRoute(id, live, fromId);
  }, [gps, onRoute, stopAll]);

  const focusBuilding = useCallback((building: BuildingMeta) => {
    stopAll();
    dialog.current?.close();
    onSelectBuilding(building);
  }, [onSelectBuilding, stopAll]);

  const filterCategory = useCallback((category: FilterCategory) => {
    stopAll();
    dialog.current?.close();
    onSelectCategory(category);
  }, [onSelectCategory, stopAll]);

  const launchTour = useCallback((tourId: string) => {
    stopAll();
    dialog.current?.close();
    onStartTour(tourId);
  }, [onStartTour, stopAll]);

  const speak = useCallback((text: string) => {
    stopReply.current?.();
    stopReply.current = playGuide(text);
  }, []);

  function lookupForLive(text: string) {
    if (checkQuerySafety(text)) return [];
    const start = origin ?? gate;
    if (!start) return [];
    const results = askCampusAssistant(text, { buildings, origin: start, originIsGps: gps && Boolean(position), walk }).places ?? [];
    return results.flatMap((card) => {
      const target = byId.get(card.id);
      if (!target) return [];
      const route = walk(start, target);
      return route ? [{ id: target.id, name: target.name, metres: Math.round(route.distanceM), minutes: route.estimatedMinutes }] : [];
    });
  }

  function reset() {
    stopAll();
    turnIdRef.current += 1;
    memoryRef.current = createInitialMemory();
    setTurn(null);
    setTripPlanning(false);
    setResolvedTrip(null);
    setPendingHostelPlan(null);
    setInput("");
    setMessage("");
    setCode("");
  }

  function presentResolvedTrip(
    plan: AbstractTripPlan,
    source: ResolvedTripPlan["source"],
    question: string,
    fromVoice: boolean,
    profileOverride?: StudentProfile,
  ): boolean {
    if (!walkGraph || !adjacency) return false;
    const live = gps && Boolean(position);
    const startOrigin = live ? position : (gate ?? null);
    const fallbackOrigin = !plan.originQuery ? extractSpokenOrigin(question)?.originQuery : undefined;
    const effectivePlan = fallbackOrigin ? { ...plan, originQuery: fallbackOrigin } : plan;
    const resolved = resolveAbstractTripPlan(effectivePlan, {
      buildings,
      origin: startOrigin,
      profile: profileOverride ?? studentProfile,
      graph: walkGraph,
      adj: adjacency,
      source,
    });

    if (resolved.missingSlot === "my_hostel") {
      setPendingHostelPlan({ plan, source, question, fromVoice });
      setResolvedTrip(null);
      setTurn(null);
      if (fromVoice || speakReplies) {
        speak("Which hostel do you stay in? Pick it below and I’ll plan your route.");
      }
      return true;
    }

    if (resolved.route && resolved.route.stops.length >= 2) {
      setResolvedTrip(resolved);
      setPendingHostelPlan(null);
      setTurn(null);
      if (fromVoice || speakReplies) {
        speak(resolved.plan.reply || `Planned a ${resolved.route.stops.length}-stop campus route.`);
      }
      return true;
    }

    return false;
  }

  function runSingleStop(text: string, fromVoice: boolean, myTurnId: number): AssistantReply {
    const live = gps && Boolean(position);
    const result = askCampusAssistant(
      text,
      {
        buildings,
        origin: live ? position : (gate ?? null),
        originIsGps: live,
        walk,
      },
      memoryRef.current,
    );
    memoryRef.current = result.memory;

    setResolvedTrip(null);
    setPendingHostelPlan(null);
    setTurn({ question: text, reply: result, text: result.reply });

    if (fromVoice || speakReplies) {
      speak(result.spokenReply);
    }

    const fx = result.mapEffect;
    if (fx) {
      if (fx.type === "filter_category") {
        onSelectCategory(fx.category);
      } else if (fx.type === "set_time") {
        onSetTimePreset(fx.preset);
      } else if (fx.type === "focus_place") {
        const target = byId.get(fx.id);
        if (target) onSelectBuilding(target);
      } else if (fx.type === "start_route") {
        navigate(fx.toId, fx.useGps, fx.fromId);
        return result;
      } else if (fx.type === "start_tour") {
        launchTour(fx.tourId);
        return result;
      }
    }

    if (
      process.env.NEXT_PUBLIC_AI_CHAT_ENABLED === "true" &&
      (result.intent === "place_info" || result.intent === "no_match" || result.intent === "need_match" || result.intent === "greeting")
    ) {
      const ctxLines = (result.places ?? []).slice(0, 4).map((p) =>
        `${p.name}${p.subtitle ? ` (${p.subtitle})` : ""}${p.distanceM !== undefined ? `, ${p.distanceM}m walk` : ""}${p.highlights?.length ? ` — ${p.highlights[0]}` : ""}`,
      );
      void fetch("/api/ai-chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: text,
          context: ctxLines.length > 0 ? ctxLines.join("\n") : result.reply,
        }),
      })
        .then((res) => (res.ok ? res.json() : null))
        .then((data: { reply?: string } | null) => {
          if (!data?.reply || turnIdRef.current !== myTurnId) return;
          setTurn((prev) => (prev ? { ...prev, text: data.reply!, aiEnhanced: true } : prev));
        })
        .catch(() => {});
    }
    return result;
  }

  function ask(raw: string, fromVoice = false) {
    const text = raw.trim();
    if (!text) return;
    stopAudio();
    setInput("");
    setMessage("");
    setPendingHostelPlan(null);

    const myTurnId = ++turnIdRef.current;
    if (checkQuerySafety(text)) {
      setTripPlanning(false);
      runSingleStop(text, fromVoice, myTurnId);
      return;
    }
    const canPlanMultiStop = Boolean(walkGraph && adjacency && onStartMultiStopRoute);
    const live = gps && Boolean(position);
    const startOrigin = live ? position : (gate ?? null);
    const planReq = {
      query: text,
      originName: startOrigin?.name,
      profileHints: {
        hasHostel: Boolean(studentProfile.myHostelId),
        hasBlock: Boolean(studentProfile.myBlockId),
        hasFavoriteCanteen: Boolean(studentProfile.favoriteCanteenId),
      },
    };
    const tripApiEnabled = process.env.NEXT_PUBLIC_AI_TRIP_ENABLED === "true";

    if (canPlanMultiStop && (looksLikeMultiStopQuery(text) || Boolean(parseLocalTripPlan(text)))) {
      setTurn(null);
      setResolvedTrip(null);
      setTripPlanning(true);
      void requestAbstractTripPlan(planReq, {
        apiEnabled: tripApiEnabled,
        localParse: parseLocalTripPlan,
      })
        .then((res) => {
          if (turnIdRef.current !== myTurnId) return;
          setTripPlanning(false);
          if (res.plan && presentResolvedTrip(res.plan, res.source, text, fromVoice)) {
            return;
          }
          runSingleStop(text, fromVoice, myTurnId);
        })
        .catch(() => {
          if (turnIdRef.current !== myTurnId) return;
          setTripPlanning(false);
          runSingleStop(text, fromVoice, myTurnId);
        });
      return;
    }

    setTripPlanning(false);
    const result = runSingleStop(text, fromVoice, myTurnId);
    if (canPlanMultiStop && tripApiEnabled && result.intent === "no_match" && text.split(/\s+/).length >= 4) {
      void requestAbstractTripPlan(planReq, {
        apiEnabled: true,
        localParse: parseLocalTripPlan,
      })
        .then((res) => {
          if (turnIdRef.current !== myTurnId || !res.plan) return;
          presentResolvedTrip(res.plan, res.source, text, fromVoice);
        })
        .catch(() => {});
    }
  }

  function submitHeard() {
    if (submittedRef.current) return;
    const text = heardRef.current.trim();
    micSessionIdRef.current += 1;
    clearMicTimers();
    submittedRef.current = true;
    const mic = recognition.current;
    recognition.current = null;
    heardRef.current = "";
    setHeard("");
    setListening(false);
    setMicReady(false);
    teardownRecognition(mic, "stop");
    if (!text) return;
    ask(text, true);
  }

  function finishListening() {
    clearMicTimers();
    const rec = mediaRecorderRef.current;
    if (rec && rec.state !== "inactive") {
      try {
        rec.stop();
      } catch {
        stopRecordingCleanup();
        setListening(false);
        setMicReady(false);
      }
      return;
    }
    if (!submittedRef.current && heardRef.current.trim()) {
      submitHeard();
      return;
    }
    const mic = recognition.current;
    if (!mic) {
      setListening(false);
      setMicReady(false);
      return;
    }
    try {
      mic.stop();
    } catch {
      recognition.current = null;
      setListening(false);
      setMicReady(false);
      setHeard("");
      return;
    }
    // Safety net if the browser never fires onend after stop()
    stopFallbackTimerRef.current = window.setTimeout(() => {
      if (recognition.current === mic) {
        if (!submittedRef.current && heardRef.current.trim()) {
          submitHeard();
        } else {
          recognition.current = null;
          teardownRecognition(mic, "stop");
          setListening(false);
          setMicReady(false);
          setHeard("");
          setMessage("Didn’t catch that. Tap the mic to try again or type below.");
        }
      }
    }, 700);
  }

  function blobToBase64(blob: Blob): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => {
        const result = typeof reader.result === "string" ? reader.result : "";
        const comma = result.indexOf(",");
        resolve(comma >= 0 ? result.slice(comma + 1) : result);
      };
      reader.onerror = () => reject(new Error("Failed to read recorded audio"));
      reader.readAsDataURL(blob);
    });
  }

  function startRecordedListen(mySession: number) {
    setListening(true);
    setTranscribing(false);
    setMicReady(false);
    audioChunksRef.current = [];

    void navigator.mediaDevices
      .getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
      .then((stream) => {
        if (micSessionIdRef.current !== mySession) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        mediaStreamRef.current = stream;

        const candidates = ["audio/mp4", "audio/webm;codecs=opus", "audio/webm", "audio/ogg"];
        const chosenMime =
          typeof MediaRecorder.isTypeSupported === "function"
            ? candidates.find((c) => MediaRecorder.isTypeSupported(c))
            : undefined;
        const recorder = chosenMime ? new MediaRecorder(stream, { mimeType: chosenMime }) : new MediaRecorder(stream);
        mediaRecorderRef.current = recorder;

        recorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) {
            audioChunksRef.current.push(ev.data);
          }
        };

        recorder.onstart = () => {
          if (micSessionIdRef.current !== mySession) return;
          setMicReady(true);
        };

        recorder.onerror = () => {
          if (micSessionIdRef.current !== mySession) return;
          mediaRecorderRef.current = null;
          stopRecordingCleanup();
          setListening(false);
          setMicReady(false);
          setTranscribing(false);
          setMessage("Couldn’t record audio. Tap the mic to try again or type below.");
        };

        recorder.onstop = () => {
          const isCurrent = micSessionIdRef.current === mySession;
          const chunks = audioChunksRef.current;
          const mime = (recorder.mimeType || chosenMime || "audio/mp4").split(";")[0] || "audio/mp4";
          mediaRecorderRef.current = null;
          audioChunksRef.current = [];
          stopRecordingCleanup();
          if (!isCurrent) return;

          const blob = new Blob(chunks, { type: mime });
          setListening(false);
          setMicReady(false);
          if (blob.size < 1200) {
            setMessage("Didn’t catch that. Tap the mic to try again or type below.");
            return;
          }

          setTranscribing(true);
          const abort = new AbortController();
          transcribeAbortRef.current = abort;
          void blobToBase64(blob)
            .then((audioBase64) =>
              fetch("/api/transcribe", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ audioBase64, mimeType: mime }),
                signal: abort.signal,
              }),
            )
            .then(async (res) => {
              if (!res.ok) throw new Error(`HTTP ${res.status}`);
              return (await res.json()) as { transcript?: string };
            })
            .then((data) => {
              if (micSessionIdRef.current !== mySession) return;
              transcribeAbortRef.current = null;
              setTranscribing(false);
              const text = (data.transcript ?? "").trim();
              if (!text) {
                setMessage("Didn’t hear anything. Tap the mic to try again, or type below.");
                return;
              }
              ask(text, true);
            })
            .catch(() => {
              if (micSessionIdRef.current !== mySession) return;
              transcribeAbortRef.current = null;
              setTranscribing(false);
              setMessage("Couldn’t transcribe audio right now. Tap the mic or type below.");
            });
        };

        // Lightweight RMS voice-activity detector so speech auto-submits after a natural pause.
        const AudioCtx =
          window.AudioContext ?? (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
        if (AudioCtx) {
          try {
            const ctx = new AudioCtx();
            audioCtxRef.current = ctx;
            void ctx.resume().catch(() => {});
            const source = ctx.createMediaStreamSource(stream);
            const analyser = ctx.createAnalyser();
            analyser.fftSize = 512;
            source.connect(analyser);
            const samples = new Uint8Array(analyser.fftSize);
            const startedAt = performance.now();
            let spoke = false;
            let lastLoudAt = startedAt;

            const tick = () => {
              if (micSessionIdRef.current !== mySession || recorder.state === "inactive") return;
              analyser.getByteTimeDomainData(samples);
              let sumSq = 0;
              for (let i = 0; i < samples.length; i++) {
                const v = (samples[i] - 128) / 128;
                sumSq += v * v;
              }
              const rms = Math.sqrt(sumSq / samples.length);
              const now = performance.now();
              if (rms > 0.022) {
                spoke = true;
                lastLoudAt = now;
              }
              if ((spoke && now - lastLoudAt > 1600) || (!spoke && now - startedAt > 8000)) {
                try {
                  recorder.stop();
                } catch {
                  // Ignore.
                }
                return;
              }
              vadRafRef.current = requestAnimationFrame(tick);
            };
            vadRafRef.current = requestAnimationFrame(tick);
          } catch {
            // If AudioContext is blocked, user can still tap Stop manually (or hit 15s cap).
          }
        }

        maxRecTimerRef.current = window.setTimeout(() => {
          if (recorder.state !== "inactive") {
            try {
              recorder.stop();
            } catch {
              // Ignore.
            }
          }
        }, 15_000);

        recorder.start(250);
      })
      .catch((err: unknown) => {
        if (micSessionIdRef.current !== mySession) return;
        stopRecordingCleanup();
        setListening(false);
        setMicReady(false);
        setTranscribing(false);
        const name = err instanceof Error ? err.name : "";
        setMessage(
          name === "NotAllowedError" || name === "PermissionDeniedError"
            ? "Microphone blocked. Allow mic access in browser settings, or type below."
            : "Couldn’t access the microphone. Tap the mic to try again or type below.",
        );
      });
  }

  function listen() {
    const hadTts = isGuideSpeaking();
    const hadMic = Boolean(recognition.current) || micTeardownPendingRef.current;
    stopAudio();
    setMessage("");

    const isIos = typeof navigator !== "undefined" && /iPad|iPhone|iPod/i.test(navigator.userAgent);
    const canRecord =
      typeof navigator !== "undefined" &&
      typeof navigator.mediaDevices?.getUserMedia === "function" &&
      typeof MediaRecorder !== "undefined";
    const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
    const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;

    // On iOS Safari, webkitSpeechRecognition frequently enters a zombie state on Turn 2+.
    // Use MediaRecorder + /api/transcribe when Gemini is enabled (or when SpeechRecognition is missing).
    if (canRecord && ((isIos && process.env.NEXT_PUBLIC_AI_CHAT_ENABLED === "true") || (!Speech && process.env.NEXT_PUBLIC_AI_CHAT_ENABLED === "true"))) {
      const mySession = micSessionIdRef.current;
      startRecordedListen(mySession);
      return;
    }

    if (!Speech) return setMessage("Voice input unavailable. Type a destination below.");

    const mySession = micSessionIdRef.current;
    setListening(true);
    setMicReady(false);

    const startAttempt = (attempt: number) => {
      if (micSessionIdRef.current !== mySession) return;
      clearMicTimers();

      const mic = new Speech();
      recognition.current = mic;
      heardRef.current = "";
      submittedRef.current = false;
      setHeard("");

      let started = false;
      let audioCaptured = false;
      let sessionEnded = false;
      const attemptStartedAt = Date.now();

      // Use the device's English locale when available so iOS Safari never silently fails
      // when the en-IN dictation pack isn't installed.
      mic.lang = typeof navigator !== "undefined" && /^en/i.test(navigator.language) ? navigator.language : "en-IN";
      mic.continuous = false;
      mic.interimResults = true;
      mic.maxAlternatives = 1;

      const armNoSpeechTimer = () => {
        if (noSpeechTimerRef.current !== null) window.clearTimeout(noSpeechTimerRef.current);
        noSpeechTimerRef.current = window.setTimeout(() => {
          if (micSessionIdRef.current === mySession && recognition.current === mic && !submittedRef.current && !heardRef.current.trim()) {
            recognition.current = null;
            teardownRecognition(mic);
            setListening(false);
            setMicReady(false);
            setHeard("");
            setMessage("No speech detected. Check mic permission or type below.");
          }
        }, 10000);
      };

      const markAudioLive = () => {
        if (micSessionIdRef.current !== mySession || recognition.current !== mic) return;
        started = true;
        audioCaptured = true;
        setMicReady(true);
        if (audioWatchdogTimerRef.current !== null) {
          window.clearTimeout(audioWatchdogTimerRef.current);
          audioWatchdogTimerRef.current = null;
        }
        armNoSpeechTimer();
      };

      const retryOnce = () => {
        if (micSessionIdRef.current !== mySession || attempt >= 1) return false;
        recognition.current = null;
        teardownRecognition(mic, "stop");
        setMicReady(false);
        micStartTimerRef.current = window.setTimeout(() => {
          if (micSessionIdRef.current === mySession) startAttempt(attempt + 1);
        }, 260);
        return true;
      };

      mic.onstart = () => {
        if (micSessionIdRef.current !== mySession || recognition.current !== mic) return;
        started = true;
        setMicReady(true);
        // Keep audioWatchdogTimerRef armed until real audio/results arrive (onstart can fire on wedged WebKit sessions).
        armNoSpeechTimer();
      };
      mic.onaudiostart = markAudioLive;
      mic.onsoundstart = markAudioLive;
      mic.onspeechstart = markAudioLive;

      // Detect Chromium/Safari wedged 2nd/3rd-turn SpeechRecognition (even if onstart fires without real audio).
      audioWatchdogTimerRef.current = window.setTimeout(() => {
        if (
          micSessionIdRef.current === mySession &&
          recognition.current === mic &&
          !audioCaptured &&
          !submittedRef.current &&
          !heardRef.current.trim()
        ) {
          if (!retryOnce()) {
            recognition.current = null;
            teardownRecognition(mic, "abort");
            setListening(false);
            setMicReady(false);
            setHeard("");
            setMessage("Mic didn’t capture audio. Tap the mic to try again or type below.");
          }
        }
      }, started ? 3500 : 2800);

      mic.onresult = (e) => {
        if (micSessionIdRef.current !== mySession || recognition.current !== mic || submittedRef.current) return;
        markAudioLive();
        if (noSpeechTimerRef.current !== null) {
          window.clearTimeout(noSpeechTimerRef.current);
          noSpeechTimerRef.current = null;
        }
        const parts: string[] = [];
        let allFinal = e.results.length > 0;
        for (let i = 0; i < e.results.length; i++) {
          const res = e.results[i];
          const t = res?.[0]?.transcript?.trim();
          if (t) parts.push(t);
          if (!res?.isFinal) allFinal = false;
        }
        const text = parts.join(" ").trim();
        if (!text) return;
        heardRef.current = text;
        setHeard(text);
        if (allFinal) {
          submitHeard();
          return;
        }
        // Auto-submit after 1.6s of silence (iOS Safari often omits isFinal: true).
        if (silenceTimerRef.current !== null) window.clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = window.setTimeout(() => {
          if (micSessionIdRef.current === mySession && recognition.current === mic && !submittedRef.current && heardRef.current.trim()) {
            submitHeard();
          }
        }, 1600);
      };

      mic.onspeechend = () => {
        if (micSessionIdRef.current !== mySession || recognition.current !== mic || submittedRef.current) return;
        if (heardRef.current.trim()) {
          if (silenceTimerRef.current !== null) window.clearTimeout(silenceTimerRef.current);
          silenceTimerRef.current = window.setTimeout(() => {
            if (micSessionIdRef.current === mySession && recognition.current === mic && !submittedRef.current && heardRef.current.trim()) {
              submitHeard();
            }
          }, 450);
        }
      };

      mic.onerror = (e) => {
        clearMicTimers();
        if (micSessionIdRef.current !== mySession || recognition.current !== mic) return;
        if (!submittedRef.current && heardRef.current.trim() && (e.error === "no-speech" || e.error === "audio-capture")) {
          submitHeard();
          return;
        }
        if ((e.error === "aborted" || e.error === "audio-capture") && !audioCaptured && !heardRef.current.trim()) {
          if (retryOnce()) return;
        }
        if (e.error === "aborted") {
          recognition.current = null;
          setListening(false);
          setMicReady(false);
          return;
        }
        recognition.current = null;
        heardRef.current = "";
        setListening(false);
        setMicReady(false);
        setHeard("");
        const errorMsg =
          e.error === "not-allowed" || e.error === "service-not-allowed"
            ? "Microphone blocked. Allow mic access in browser settings, or type below."
            : e.error === "no-speech"
              ? "Didn’t hear anything. Tap the mic to try again, or type below."
              : e.error === "network"
                ? "Voice recognition needs an internet connection, or type below."
                : "Couldn’t hear that. Tap the mic to try again, or type below.";
        setMessage(errorMsg);
      };

      mic.onend = () => {
        if (sessionEnded) return;
        sessionEnded = true;
        clearMicTimers();
        if (micSessionIdRef.current !== mySession || recognition.current !== mic) return;
        if (!submittedRef.current && heardRef.current.trim()) {
          submitHeard();
          return;
        }
        // If the browser prematurely closed a fresh 2nd/3rd turn before capturing audio, retry once cleanly.
        const closedPrematurely = !audioCaptured && Date.now() - attemptStartedAt < 1800;
        if (closedPrematurely && !submittedRef.current && retryOnce()) {
          return;
        }
        recognition.current = null;
        heardRef.current = "";
        setListening(false);
        setMicReady(false);
        setHeard("");
      };

      try {
        mic.start();
      } catch {
        clearMicTimers();
        if (!retryOnce()) {
          recognition.current = null;
          setListening(false);
          setMicReady(false);
          setMessage("Microphone unavailable. Type below.");
        }
      }
    };

    if (isIos || (!hadMic && !hadTts)) {
      // Preserve synchronous user-gesture activation on iOS Safari and when no teardown is pending.
      startAttempt(0);
    } else {
      // Wait for prior SpeechRecognition teardown and TTS audio-route release before opening the mic again.
      void Promise.race([
        endingMicPromiseRef.current,
        new Promise<void>((resolve) => {
          window.setTimeout(resolve, 320);
        }),
      ]).then(() => {
        if (micSessionIdRef.current !== mySession) return;
        micStartTimerRef.current = window.setTimeout(() => {
          if (micSessionIdRef.current === mySession) startAttempt(0);
        }, hadTts ? 180 : 80);
      });
    }
  }

  function connectLive() {
    if (!origin || !code.trim()) return;
    stopAll();
    setTurn(null);
    setChat(true);
    setMessage("");
    conversation.current = startConversation({
      ready: () => setReady(true),
      code: code.trim(),
      origin: gps && position ? "Your location" : "Main Gate preview",
      lookup: lookupForLive,
      navigate: (id) => navigate(id, gps && Boolean(position)),
      getDetails: (id) => {
        const b = byId.get(id);
        const d = getBuildingDetails(id);
        if (!b) return null;
        return {
          name: b.name,
          subtitle: b.subtitle,
          floors: b.floors,
          departments: b.departments,
          highlights: d?.highlights,
          floorDirectory: d?.floorDirectory,
        };
      },
      focusPlace: (id) => {
        const b = byId.get(id);
        if (b) onSelectBuilding(b);
      },
      filterCategory: (cat) => onSelectCategory(cat),
      startTour: (tourId) => launchTour(tourId),
      status: setMessage,
      ended: (reason) => {
        stopLive();
        setMessage(reason);
      },
    });
    setCode("");
  }

  function selectStart(live: boolean) {
    stopAudio();
    setMessage("");
    setGps(live);
    if (live && !position) onLocate();
  }

  const offer = turn?.reply.routeOffer;
  const activeMic = chat ? ready && !muted : listening;
  const title = chat
    ? (!ready ? "Connecting…" : muted ? "Microphone muted" : "Gemini Live")
    : transcribing
      ? "Transcribing…"
      : listening
        ? "Listening…"
        : tripPlanning
          ? "Planning route…"
          : pendingHostelPlan
            ? "Quick setup"
            : resolvedTrip
              ? "Trip plan ready"
              : offer
                ? "Ready to go?"
                : turn
                  ? "Campus guide"
                  : "Where to?";
  const hint = chat
    ? (ready ? "Ask about a place or say “I’m hungry”" : "Setting up your voice chat")
    : transcribing
      ? "Turning your speech into a route"
      : listening
        ? (offer ? "Say “Yes, let’s go” to start" : "Try “Eat before my exam in AB-1”")
        : tripPlanning
          ? "Finding the best stops across campus"
          : pendingHostelPlan
            ? "Pick your hostel once to finish your route"
            : resolvedTrip
              ? "Review stops below or ask another question"
              : offer
                ? "Tap the mic to answer, or choose below"
                : turn
                  ? "Tap the mic to ask a follow-up"
                  : "Tap the mic or type a place below";
  const gpsLabel =
    locateStatus === "locating" ? "Finding you…"
      : position ? "Live guidance"
        : locateStatus === "outside" ? "Off campus"
          : locateStatus === "denied" ? "GPS blocked"
            : "Use GPS";

  const filterCat =
    turn?.reply.intent === "filter_category" &&
    turn.reply.mapEffect?.type === "filter_category" &&
    turn.reply.mapEffect.category !== "all"
      ? turn.reply.mapEffect.category
      : null;

  const openDialog = useCallback(() => {
    onOpen();
    setGps(Boolean(position));
    setMessage("");
    dialog.current?.showModal();
  }, [onOpen, position]);

  useEffect(() => {
    if (!openTriggerRef) return;
    openTriggerRef.current = openDialog;
    return () => {
      if (openTriggerRef.current === openDialog) {
        openTriggerRef.current = null;
      }
    };
  }, [openTriggerRef, openDialog]);

  return (
    <>
      {!hideTrigger && (
        <button
          type="button"
          aria-label="Campus guide"
          title="Campus guide"
          aria-haspopup="dialog"
          className="grid size-12 place-items-center rounded-2xl border border-brand/60 bg-white text-brand shadow-md hover:bg-rose-50 sm:size-11"
          onClick={openDialog}
        >
          <AudioLines size={23} strokeWidth={2.4} />
        </button>
      )}

      <dialog
        ref={dialog}
        onClose={stopAll}
        onKeyDown={(e) => e.stopPropagation()}
        aria-label="Campus guide"
        className={styles.dialog}
        data-night={isNight}
        onClick={(event) => {
          if (event.target === event.currentTarget) event.currentTarget.close();
        }}
      >
        <div className={styles.hero}>
          <div className={styles.top}>
            <AudioLines size={20} /> Campus guide
            {chat && ready && <TimeLeft />}
            <div className={styles.topActions}>
              <button
                type="button"
                aria-label={speakReplies ? "Mute spoken replies" : "Speak replies aloud"}
                title={speakReplies ? "Mute spoken replies" : "Speak replies aloud"}
                onClick={() => {
                  if (speakReplies) stopReply.current?.();
                  setSpeakReplies((v) => !v);
                }}
              >
                {speakReplies ? <Volume2 size={16} /> : <VolumeX size={16} />}
              </button>
              {(turn || resolvedTrip || pendingHostelPlan) && !chat && (
                <button
                  type="button"
                  aria-label="Start over"
                  title="Start over"
                  onClick={reset}
                >
                  <RotateCcw size={15} />
                </button>
              )}
              <button
                type="button"
                aria-label="Close voice guide"
                onClick={() => dialog.current?.close()}
              >
                <X size={19} />
              </button>
            </div>
          </div>

          <div className={styles.stage} data-active={activeMic}>
            <Wave />
            <button
              type="button"
              className={styles.mic}
              disabled={chat && !ready}
              aria-label={chat ? (muted ? "Unmute microphone" : "Mute microphone") : listening ? "Stop listening" : "Listen"}
              onClick={() => {
                if (chat) {
                  conversation.current?.setMuted(!muted);
                  setMuted(!muted);
                } else if (listening) finishListening();
                else listen();
              }}
            >
              {chat && !ready ? (
                <LoaderCircle className="animate-spin" />
              ) : muted ? (
                <MicOff />
              ) : listening ? (
                <Square size={22} fill="currentColor" />
              ) : (
                <Mic size={30} />
              )}
            </button>
            <Wave />
          </div>

          <h2>{title}</h2>
          <p aria-live="polite">{heard ? `“${heard}”` : hint}</p>
        </div>

        <div className={styles.body}>
          {chat ? (
            <>
              <p className={styles.origin}>
                <MapPin size={16} /> From {gps && position ? "your location" : "Main Gate · Preview"}
              </p>
              {message && <p role="status" className={styles.response}>{message}</p>}
              <button type="button" className={styles.primary} onClick={reset}>
                <PhoneOff size={17} /> End voice chat
              </button>
            </>
          ) : (
            <>
              {message && <p className={styles.notice} role="status">{message}</p>}

              {transcribing && (
                <div
                  className="flex items-center justify-center gap-2 rounded-2xl border border-brand/20 bg-brand/5 px-4 py-2.5 text-sm font-medium text-brand"
                  role="status"
                  aria-live="polite"
                >
                  <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Transcribing your voice…
                </div>
              )}

              {listening && (
                <div
                  className="flex items-center gap-2.5 rounded-2xl border border-brand/25 bg-brand/6 px-3.5 py-2.5 text-sm"
                  role="status"
                  aria-live="polite"
                >
                  <span className="h-2.5 w-2.5 shrink-0 animate-pulse rounded-full bg-rose-600" aria-hidden="true" />
                  <span className={`min-w-0 flex-1 font-medium ${isNight ? "text-slate-100" : "text-slate-900"}`}>
                    {heard ? `“${heard}”` : micReady ? "Listening… speak now" : "Starting mic…"}
                  </span>
                  {heard && (
                    <button
                      type="button"
                      onClick={finishListening}
                      className="shrink-0 rounded-xl bg-brand px-3 py-1.5 text-xs font-semibold text-white active:scale-95"
                    >
                      Send
                    </button>
                  )}
                </div>
              )}

              {!turn && !resolvedTrip && !pendingHostelPlan && !tripPlanning && (
                <>
                  <fieldset>
                    <legend>Start from</legend>
                    <div className={styles.starts}>
                      <button type="button" aria-pressed={!gps} onClick={() => selectStart(false)}>
                        <Landmark />
                        <span>Main Gate<small>Preview walk</small></span>
                        {!gps && <Check />}
                      </button>
                      <button type="button" aria-pressed={gps} onClick={() => selectStart(true)}>
                        <LocateFixed />
                        <span>My location<small>{gpsLabel}</small></span>
                        {gps && <Check />}
                      </button>
                    </div>
                  </fieldset>

                  <div>
                    <h3 className={styles.caption}>Try asking</h3>
                    <div className={styles.suggestions}>
                      <button type="button" onClick={() => ask("I’m hungry")}><Utensils />I’m hungry</button>
                      <button type="button" onClick={() => ask("I want to eat before my exam in AB-1")}><Utensils />Eat before AB-1</button>
                      <button type="button" onClick={() => ask("Play tennis then go to my hostel")}><Navigation />Tennis then my hostel</button>
                      <button type="button" onClick={() => ask("Library")}><BookOpen />Library</button>
                      <button type="button" onClick={() => ask("Highlight sports")}><Trophy />Sports</button>
                    </div>
                  </div>
                </>
              )}

              {tripPlanning && (
                <div className="flex items-center justify-center gap-2 rounded-2xl border border-brand/20 bg-brand/5 px-4 py-3 text-sm font-medium text-brand" role="status">
                  <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden="true" />
                  Planning your multi-stop route…
                </div>
              )}

              {pendingHostelPlan && (
                <HostelPickerCard
                  buildings={buildings}
                  isNight={isNight}
                  onPick={(hostel) => {
                    const nextProfile = updateProfile({ myHostelId: hostel.id });
                    const p = pendingHostelPlan;
                    setPendingHostelPlan(null);
                    if (!presentResolvedTrip(p.plan, p.source, p.question, p.fromVoice, nextProfile)) {
                      runSingleStop(p.question, p.fromVoice, ++turnIdRef.current);
                    }
                  }}
                  onCancel={() => setPendingHostelPlan(null)}
                />
              )}

              {resolvedTrip && (
                <TripPlanCard
                  resolved={resolvedTrip}
                  isNight={isNight}
                  onStartRoute={(route) => {
                    stopAll();
                    dialog.current?.close();
                    onStartMultiStopRoute?.(route);
                  }}
                  onEditStops={(route) => {
                    stopAll();
                    dialog.current?.close();
                    onStartMultiStopRoute?.(route);
                  }}
                  onSelectStop={(stop) => {
                    const b = byId.get(stop.id);
                    if (b) focusBuilding(b);
                  }}
                />
              )}

              {turn && !resolvedTrip && !pendingHostelPlan && (
                <TurnView
                  turn={turn}
                  byId={byId}
                  useGps={gps && Boolean(position)}
                  filterCat={filterCat}
                  onSpeak={speak}
                  onCancel={reset}
                  onNavigate={navigate}
                  onFocus={focusBuilding}
                  onTour={launchTour}
                  onFilter={filterCategory}
                  onFollowUp={(q) => ask(q)}
                />
              )}

              {process.env.NEXT_PUBLIC_VOICE_ENABLED === "true" && !turn && (
                <details onToggle={(e) => { if (e.currentTarget.open) stopAudio(); }}>
                  <summary>Talk to Gemini Live</summary>
                  <p>Google processes your audio and place results and may use free-tier data to improve its products. Avoid personal details. Chat ends after 90 seconds or when guidance starts.</p>
                  <input
                    type="password"
                    autoComplete="off"
                    aria-label="Pilot access code"
                    placeholder="Pilot access code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                  />
                  <button type="button" className={styles.primary} disabled={!origin || !code.trim()} onClick={connectLive}>
                    Start AI voice chat
                  </button>
                </details>
              )}
            </>
          )}
        </div>

        {!chat && (
          <div className={styles.footer}>
            <form
              className={styles.composer}
              onSubmit={(e) => {
                e.preventDefault();
                if (input.trim()) ask(input.trim());
              }}
            >
              <Keyboard size={20} />
              <input
                aria-label="Destination"
                placeholder={offer ? "Type a reply…" : "Type a destination or question…"}
                value={input}
                onChange={(e) => {
                  setMessage("");
                  setInput(e.target.value);
                }}
              />
              <button aria-label="Send" type="submit" disabled={!input.trim()}>
                <ArrowUp size={19} />
              </button>
            </form>
            <p className={styles.privacy}>Your browser may process speech online.</p>
          </div>
        )}
      </dialog>
    </>
  );
}

function TurnView({
  turn,
  byId,
  useGps,
  filterCat,
  onSpeak,
  onCancel,
  onNavigate,
  onFocus,
  onTour,
  onFilter,
  onFollowUp,
}: {
  turn: ActiveTurn;
  byId: Map<string, BuildingMeta>;
  useGps: boolean;
  filterCat: FilterCategory | null;
  onSpeak: (text: string) => void;
  onCancel: () => void;
  onNavigate: (toId: string, gps: boolean, fromId?: string | null) => void;
  onFocus: (building: BuildingMeta) => void;
  onTour: (tourId: string) => void;
  onFilter: (category: FilterCategory) => void;
  onFollowUp: (q: string) => void;
}) {
  const r = turn.reply;
  const offer = r.routeOffer;

  return (
    <>
      <p className={styles.question}>{turn.question}</p>

      {offer ? (
        <div className={styles.place}>
          <div className="flex items-center gap-3">
            <span className={styles.badge}>
              {r.intent === "food_nearest" ? <Utensils size={20} /> : <Footprints size={20} />}
            </span>
            <div className="min-w-0">
              <small>{r.intent === "food_nearest" ? "Closest canteen" : "Walking route"}</small>
              <h3>{offer.toName}</h3>
            </div>
          </div>
          <p>
            <Footprints size={17} /> {offer.minutes} min · {offer.distanceM} {offer.distanceM === 1 ? "meter" : "meters"}
            {offer.elevationGainM > 2 ? ` · +${offer.elevationGainM} m` : ""} from {offer.fromName}
          </p>
          <div className="flex gap-2">
            <button type="button" className={styles.cancel} onClick={onCancel}>Cancel</button>
            <button
              type="button"
              className={styles.cancel}
              onClick={() => {
                const target = byId.get(offer.toId);
                if (target) onFocus(target);
              }}
            >
              Show
            </button>
            <button
              type="button"
              className={styles.primary}
              onClick={() => onNavigate(offer.toId, offer.fromId === null, offer.fromId)}
            >
              Yes, let’s go <ArrowRight size={17} />
            </button>
          </div>
        </div>
      ) : (
        <div className={styles.response} role="status">
          <div>{turn.text}</div>
          <div className={styles.responseActions}>
            <button type="button" className={styles.speakBtn} onClick={() => onSpeak(r.spokenReply)}>
              <Volume2 size={14} /> Speak
            </button>
            {turn.aiEnhanced && <span className="ml-auto text-xs text-[var(--secondary)]">Gemini Flash</span>}
          </div>
        </div>
      )}

      {!offer && r.tours && r.tours.length > 0 && (
        <div className={styles.cardList}>
          {r.tours.map((t) => (
            <div key={t.id} className={styles.cardRow}>
              <div className={styles.cardMeta}>
                <div className={styles.cardTitle}>{t.title}</div>
                <div className={styles.cardSub}>{t.description} · {t.stopCount} stops</div>
              </div>
              <div className={styles.cardActions}>
                <span className={styles.distNote}><Compass size={13} /> Guided tour</span>
                <button type="button" className={styles.miniPrimary} onClick={() => onTour(t.id)}>
                  Start <ArrowRight size={13} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {!offer && r.places && r.places.length > 0 && (
        <div className={styles.cardList}>
          {r.places.map((p: AssistantPlaceCard) => {
            const cat = CATEGORY_META[p.category];
            return (
              <div key={p.id} className={styles.cardRow}>
                <div className={styles.cardHead}>
                  <span className={styles.catDot} style={{ backgroundColor: cat.highlightColor }} aria-hidden="true" />
                  <div className={styles.cardMeta}>
                    <div className={styles.cardTitle}>{p.name}</div>
                    {(p.subtitle || p.highlights?.[0]) && (
                      <div className={styles.cardSub}>{p.subtitle ?? p.highlights?.[0]}</div>
                    )}
                  </div>
                </div>
                <div className={styles.cardActions}>
                  <span className={styles.distNote}>
                    <MapPin size={12} />
                    {p.distanceM !== undefined
                      ? `${p.minutes} min · ${p.distanceM} m`
                      : `${cat.label}${p.floors > 0 ? ` · ${p.floors}F` : ""}`}
                  </span>
                  <button
                    type="button"
                    className={styles.miniBtn}
                    onClick={() => {
                      const b = byId.get(p.id);
                      if (b) onFocus(b);
                    }}
                  >
                    Show
                  </button>
                  <button
                    type="button"
                    className={styles.miniPrimary}
                    onClick={() => onNavigate(p.id, useGps)}
                  >
                    Walk
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {filterCat && (
        <button type="button" className={styles.cancel} onClick={() => onFilter(filterCat)}>
          View highlighted map
        </button>
      )}

      {r.followUps.length > 0 && (
        <div className={styles.followUps}>
          {r.followUps.map((f) => (
            <button key={f} type="button" onClick={() => onFollowUp(f)}>{f}</button>
          ))}
        </div>
      )}
    </>
  );
}

function Wave() {
  return (
    <span aria-hidden="true" className={styles.wave}>
      {[4, 7, 11, 17, 9, 26, 37, 19, 10, 24, 46, 32, 16, 9, 19, 29, 14, 6].map((height, i) => (
        <i key={i} style={{ height, animationDelay: `${-i * 0.17}s` }} />
      ))}
    </span>
  );
}

function TimeLeft() {
  const [seconds, setSeconds] = useState(90);
  useEffect(() => {
    const end = Date.now() + 90000;
    const timer = window.setInterval(() => setSeconds(Math.max(0, Math.ceil((end - Date.now()) / 1000))), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span className="text-sm font-normal tabular-nums">{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")} left</span>;
}
