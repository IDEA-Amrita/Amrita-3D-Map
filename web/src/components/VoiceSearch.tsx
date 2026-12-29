"use client";

import {
  ArrowRight, ArrowUp, AudioLines, BookOpen, Compass, Footprints, Landmark,
  LoaderCircle, LocateFixed, MapPin, Mic, MicOff, Navigation, PhoneOff,
  RotateCcw, Sparkles, Square, Sun, Trophy, Utensils, Volume2, VolumeX, X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { getBuildingDetails } from "@/data/buildingDetails";
import {
  askCampusAssistant,
  createInitialMemory,
  type AssistantMemory,
  type AssistantPlaceCard,
  type AssistantReply,
} from "@/lib/campusAssistant";
import { playGuide } from "@/lib/guideSpeech";
import { startConversation } from "@/lib/realtime";
import type { TimePreset } from "@/lib/solar";
import { interpretDestination } from "@/lib/voice";
import { CATEGORY_META, type BuildingMeta, type FilterCategory, type RouteResult } from "@/types/campus";
import type { LocateStatus } from "./HudBar";
import styles from "./VoiceSearch.module.css";

interface Recognition {
  lang: string;
  interimResults: boolean;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> }) => void;
  onerror: (e: { error: string }) => void;
  onend: () => void;
  start(): void;
  abort(): void;
}
type Engine = new () => Recognition;

interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  spoken?: string;
  aiEnhanced?: boolean;
  reply?: AssistantReply;
}

const QUICK_PROMPTS = [
  { label: "I'm hungry", Icon: Utensils },
  { label: "Highlight sports", Icon: Trophy },
  { label: "About Central Library", Icon: BookOpen },
  { label: "AB-1 to AB-3", Icon: Navigation },
  { label: "Freshers tour", Icon: Compass },
  { label: "Golden hour", Icon: Sun },
];

type Props = {
  isNight: boolean;
  onOpen: () => void;
  buildings: BuildingMeta[];
  gate?: BuildingMeta;
  position: BuildingMeta | null;
  locateStatus: LocateStatus;
  onLocate: () => void;
  walk: (from: BuildingMeta, to: BuildingMeta) => RouteResult | null;
  onRoute: (toId: string, gps: boolean, fromId?: string | null) => void;
  onSelectBuilding: (building: BuildingMeta) => void;
  onSelectCategory: (category: FilterCategory) => void;
  onStartTour: (tourId: string) => void;
  onSetTimePreset: (preset: Exclude<TimePreset, "custom">) => void;
};

export default function VoiceSearch({
  isNight,
  onOpen,
  buildings,
  gate,
  position,
  locateStatus,
  onLocate,
  walk,
  onRoute,
  onSelectBuilding,
  onSelectCategory,
  onStartTour,
  onSetTimePreset,
}: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const feedRef = useRef<HTMLDivElement>(null);
  const recognition = useRef<Recognition | null>(null);
  const stopReply = useRef<(() => void) | null>(null);
  const conversation = useRef<ReturnType<typeof startConversation> | null>(null);
  const memoryRef = useRef<AssistantMemory>(createInitialMemory());
  const msgSeqRef = useRef(1);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [heard, setHeard] = useState("");
  const [listening, setListening] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(true);
  const [notice, setNotice] = useState("");
  const [gps, setGps] = useState(false);

  const [chat, setChat] = useState(false);
  const [ready, setReady] = useState(false);
  const [muted, setMuted] = useState(false);
  const [liveStatus, setLiveStatus] = useState("");
  const [code, setCode] = useState("");

  const origin = gps ? position : gate;
  const byId = new Map(buildings.map((b) => [b.id, b]));
  const named = buildings.filter((b) => b.isNamed);

  useEffect(() => {
    feedRef.current?.scrollTo({ top: feedRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, listening]);

  useEffect(() => () => {
    recognition.current?.abort();
    conversation.current?.stop();
    stopReply.current?.();
  }, []);

  const stopAudio = useCallback(() => {
    const mic = recognition.current;
    recognition.current = null;
    mic?.abort();
    setListening(false);
    setHeard("");
    stopReply.current?.();
    stopReply.current = null;
  }, []);

  const stopLive = useCallback(() => {
    conversation.current?.stop();
    conversation.current = null;
    setChat(false);
    setReady(false);
    setMuted(false);
    setLiveStatus("");
  }, []);

  const stopAll = useCallback(() => {
    stopAudio();
    stopLive();
  }, [stopAudio, stopLive]);

  const closeAndNavigate = useCallback((toId: string, useGps = gps, fromId?: string | null) => {
    stopAll();
    dialog.current?.close();
    onRoute(toId, useGps, fromId);
  }, [gps, onRoute, stopAll]);

  const closeAndFocus = useCallback((building: BuildingMeta) => {
    stopAll();
    dialog.current?.close();
    onSelectBuilding(building);
  }, [onSelectBuilding, stopAll]);

  const closeAndFilter = useCallback((category: FilterCategory) => {
    stopAll();
    dialog.current?.close();
    onSelectCategory(category);
  }, [onSelectCategory, stopAll]);

  const closeAndTour = useCallback((tourId: string) => {
    stopAll();
    dialog.current?.close();
    onStartTour(tourId);
  }, [onStartTour, stopAll]);

  const speak = useCallback((text: string) => {
    stopReply.current?.();
    stopReply.current = playGuide(text);
  }, []);

  function lookupForLive(query: string) {
    const start = origin ?? gate;
    if (!start) return [];
    const results = askCampusAssistant(query, { buildings, origin: start, originIsGps: gps && Boolean(position), walk }).places ?? [];
    return results.flatMap((card) => {
      const target = byId.get(card.id);
      if (!target) return [];
      const route = walk(start, target);
      return route ? [{ id: target.id, name: target.name, metres: Math.round(route.distanceM), minutes: route.estimatedMinutes }] : [];
    });
  }

  function submit(raw: string, fromVoice = false) {
    const text = raw.trim();
    if (!text) return;
    stopAudio();
    setInput("");
    setNotice("");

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

    const userId = msgSeqRef.current++;
    const botId = msgSeqRef.current++;
    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", text },
      { id: botId, role: "assistant", text: result.reply, spoken: result.spokenReply, reply: result },
    ]);

    if (fromVoice || speakReplies) {
      speak(result.spokenReply);
    }

    // Immediate non-disruptive map updates behind the dialog for category/time/focus intents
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
        closeAndNavigate(fx.toId, fx.useGps, fx.fromId);
      } else if (fx.type === "start_tour") {
        closeAndTour(fx.tourId);
      }
    }

    // Optional Gemini Flash enhancement when configured server-side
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
          if (!data?.reply) return;
          setMessages((prev) =>
            prev.map((m) => (m.id === botId ? { ...m, text: data.reply!, aiEnhanced: true } : m)),
          );
        })
        .catch(() => {});
    }
  }

  function listen() {
    stopAudio();
    setNotice("");
    const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
    const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
    if (!Speech) {
      setNotice("Voice input isn't available in this browser. Type your question below.");
      return;
    }
    const mic = new Speech();
    recognition.current = mic;
    mic.lang = "en-IN";
    mic.interimResults = true;
    mic.onresult = (e) => {
      if (recognition.current !== mic) return;
      const text = e.results[0][0].transcript;
      if (e.results[0].isFinal === false) {
        setHeard(text);
        return;
      }
      setHeard("");
      setListening(false);
      recognition.current = null;
      submit(text, true);
      void interpretDestination(text, named.map((b) => b.name)).catch(() => {});
    };
    mic.onerror = (e) => {
      if (recognition.current !== mic) return;
      setListening(false);
      setHeard("");
      setNotice(
        e.error === "not-allowed"
          ? "Allow microphone access to talk, or type your question below."
          : "Couldn't hear that clearly. Try again or type below.",
      );
    };
    mic.onend = () => {
      if (recognition.current === mic) {
        setListening(false);
        setHeard("");
        recognition.current = null;
      }
    };
    try {
      mic.start();
      setListening(true);
    } catch {
      setNotice("Microphone unavailable. Type your question below.");
    }
  }

  function connectLive() {
    if (!origin || !code.trim()) return;
    stopAll();
    setChat(true);
    setLiveStatus("Connecting to Gemini Live…");
    conversation.current = startConversation({
      ready: () => {
        setReady(true);
        setLiveStatus("");
      },
      code: code.trim(),
      origin: gps && position ? "Your location" : "Main Gate preview",
      lookup: lookupForLive,
      navigate: (id) => closeAndNavigate(id, gps && Boolean(position)),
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
      startTour: (tourId) => closeAndTour(tourId),
      status: setLiveStatus,
      ended: (reason) => {
        stopLive();
        setNotice(reason);
      },
    });
    setCode("");
  }

  function clearChat() {
    stopAudio();
    memoryRef.current = createInitialMemory();
    setMessages([]);
    setInput("");
    setNotice("");
  }

  function selectStart(live: boolean) {
    setGps(live);
    setNotice("");
    if (live && !position) onLocate();
  }

  const latestReply = [...messages].reverse().find((m) => m.role === "assistant")?.reply;
  const gpsLabel =
    locateStatus === "locating" ? "Locating…"
      : position ? "My GPS"
        : locateStatus === "outside" ? "Off campus"
          : locateStatus === "denied" ? "GPS blocked"
            : "My GPS";

  return (
    <>
      <button
        type="button"
        aria-label="AI Campus Guide"
        title="AI Campus Guide"
        aria-haspopup="dialog"
        className="grid size-12 place-items-center rounded-2xl border border-brand/60 bg-white text-brand shadow-md hover:bg-rose-50 sm:size-11"
        onClick={() => {
          onOpen();
          setGps(Boolean(position));
          setNotice("");
          dialog.current?.showModal();
        }}
      >
        <Sparkles size={21} strokeWidth={2.2} />
      </button>

      <dialog
        ref={dialog}
        onClose={stopAll}
        onKeyDown={(e) => e.stopPropagation()}
        aria-label="AI Campus Guide"
        className={styles.dialog}
        data-night={isNight}
        onClick={(e) => {
          if (e.target === e.currentTarget) e.currentTarget.close();
        }}
      >
        <div className={styles.header}>
          <div className={styles.headerTop}>
            <span className={styles.brandMark}><Sparkles size={18} /></span>
            <div className={styles.headerTitle}>
              <h2>AI Campus Guide</h2>
              <p>Amrita Coimbatore · Voice &amp; Chat</p>
            </div>
            {chat && ready && <TimeLeft />}
            <button
              type="button"
              className={styles.iconBtn}
              aria-label={speakReplies ? "Mute spoken replies" : "Speak replies aloud"}
              title={speakReplies ? "Mute spoken replies" : "Speak replies aloud"}
              onClick={() => {
                if (speakReplies) stopReply.current?.();
                setSpeakReplies((v) => !v);
              }}
            >
              {speakReplies ? <Volume2 size={16} /> : <VolumeX size={16} />}
            </button>
            {messages.length > 0 && !chat && (
              <button
                type="button"
                className={styles.iconBtn}
                aria-label="Clear conversation"
                title="Clear conversation"
                onClick={clearChat}
              >
                <RotateCcw size={15} />
              </button>
            )}
            <button
              type="button"
              className={styles.iconBtn}
              aria-label="Close AI Campus Guide"
              onClick={() => dialog.current?.close()}
            >
              <X size={18} />
            </button>
          </div>

          {!chat && (
            <div className={styles.controlsRow} role="group" aria-label="Starting point">
              <button
                type="button"
                className={styles.originPill}
                aria-pressed={!gps}
                onClick={() => selectStart(false)}
              >
                <Landmark size={13} /> Main Gate
              </button>
              <button
                type="button"
                className={styles.originPill}
                aria-pressed={gps}
                onClick={() => selectStart(true)}
              >
                <LocateFixed size={13} /> {gpsLabel}
              </button>
              {gps && !position && (
                <span className="ml-1 text-[11px] text-rose-100">
                  {locateStatus === "locating" ? "Getting fix…" : "Using preview"}
                </span>
              )}
            </div>
          )}
        </div>

        {chat ? (
          <div className={styles.liveActive}>
            <button
              type="button"
              className={styles.liveMicBig}
              disabled={!ready}
              aria-label={muted ? "Unmute microphone" : "Mute microphone"}
              onClick={() => {
                conversation.current?.setMuted(!muted);
                setMuted(!muted);
              }}
            >
              {!ready ? <LoaderCircle className="animate-spin" size={28} /> : muted ? <MicOff size={26} /> : <AudioLines size={28} />}
            </button>
            <h3>{!ready ? "Connecting…" : muted ? "Microphone muted" : "Listening live"}</h3>
            <p aria-live="polite">
              {liveStatus || "Ask about any building, department, food spot, sports court, or start a campus tour."}
            </p>
            <button type="button" className={styles.primary} style={{ flex: "none", minWidth: 190 }} onClick={stopLive}>
              <PhoneOff size={16} /> End voice chat
            </button>
          </div>
        ) : (
          <>
            {listening && (
              <div className={styles.listenBanner}>
                <span className={styles.waveMini} aria-hidden="true">
                  <i style={{ height: 10, animationDelay: "0s" }} />
                  <i style={{ height: 18, animationDelay: "-0.2s" }} />
                  <i style={{ height: 14, animationDelay: "-0.4s" }} />
                  <i style={{ height: 19, animationDelay: "-0.1s" }} />
                </span>
                <p aria-live="polite">{heard ? `“${heard}”` : "Listening… speak naturally"}</p>
                <button type="button" className={styles.miniBtn} onClick={stopAudio}>
                  <Square size={10} fill="currentColor" /> Stop
                </button>
              </div>
            )}

            <div ref={feedRef} className={styles.feed}>
              {messages.length === 0 ? (
                <div className={styles.emptyState}>
                  <div className={styles.introCard}>
                    <h3>Ask me anything about campus</h3>
                    <p>
                      Get walking routes, find the nearest canteen or sports court, highlight entire categories on the 3D map, learn about departments and floors, or switch to Golden Hour or Night.
                    </p>
                  </div>
                  <div>
                    <div className={styles.sectionLabel}>Quick prompts</div>
                    <div className={styles.chipGrid}>
                      {QUICK_PROMPTS.map(({ label, Icon }) => (
                        <button key={label} type="button" className={styles.chip} onClick={() => submit(label)}>
                          <Icon size={14} /> {label}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                messages.map((msg) => (
                  <MessageBubble
                    key={msg.id}
                    msg={msg}
                    byId={byId}
                    useGps={gps && Boolean(position)}
                    onSpeak={speak}
                    onNavigate={closeAndNavigate}
                    onFocus={closeAndFocus}
                    onTour={closeAndTour}
                    onFilter={closeAndFilter}
                  />
                ))
              )}

              {latestReply && latestReply.followUps.length > 0 && (
                <div className={styles.chipGrid}>
                  {latestReply.followUps.map((f) => (
                    <button key={f} type="button" className={styles.chip} onClick={() => submit(f)}>
                      {f}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {process.env.NEXT_PUBLIC_VOICE_ENABLED === "true" && (
              <details className={styles.liveBox} onToggle={(e) => { if (e.currentTarget.open) stopAudio(); }}>
                <summary>Switch to Gemini Live (two-way voice)</summary>
                <p>Real-time audio processed by Google. Ends after 90 seconds or when walking guidance begins.</p>
                <input
                  type="password"
                  autoComplete="off"
                  aria-label="Pilot access code"
                  placeholder="Pilot access code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                />
                <button type="button" className={styles.primary} style={{ width: "100%" }} disabled={!origin || !code.trim()} onClick={connectLive}>
                  Start live voice chat
                </button>
              </details>
            )}

            <div className={styles.footer}>
              {notice && <p className={styles.notice} role="status">{notice}</p>}
              <form
                className={styles.composer}
                onSubmit={(e) => {
                  e.preventDefault();
                  submit(input);
                }}
              >
                <input
                  aria-label="Ask AI Campus Guide"
                  placeholder="Ask about buildings, routes, food, sports…"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                />
                <button
                  type="button"
                  data-active={listening}
                  className={styles.micBtn}
                  aria-label={listening ? "Stop listening" : "Speak a question"}
                  onClick={() => (listening ? stopAudio() : listen())}
                >
                  {listening ? <Square size={14} fill="currentColor" /> : <Mic size={18} />}
                </button>
                <button
                  type="submit"
                  className={styles.sendBtn}
                  aria-label="Send"
                  disabled={!input.trim()}
                >
                  <ArrowUp size={18} />
                </button>
              </form>
              <p className={styles.privacy}>
                Grounded in Amrita Coimbatore map data · voice uses browser speech recognition.
              </p>
            </div>
          </>
        )}
      </dialog>
    </>
  );
}

function MessageBubble({
  msg,
  byId,
  useGps,
  onSpeak,
  onNavigate,
  onFocus,
  onTour,
  onFilter,
}: {
  msg: ChatMessage;
  byId: Map<string, BuildingMeta>;
  useGps: boolean;
  onSpeak: (text: string) => void;
  onNavigate: (toId: string, gps: boolean, fromId?: string | null) => void;
  onFocus: (building: BuildingMeta) => void;
  onTour: (tourId: string) => void;
  onFilter: (category: FilterCategory) => void;
}) {
  if (msg.role === "user") {
    return <div className={styles.msgUser}>{msg.text}</div>;
  }
  const r = msg.reply;
  const offer = r?.routeOffer;
  const filterCat = r?.intent === "filter_category" && r.mapEffect?.type === "filter_category" && r.mapEffect.category !== "all"
    ? r.mapEffect.category
    : null;

  return (
    <div className={styles.msgBot}>
      <div className={styles.botBubble}>
        <div>{msg.text}</div>
        <div className={styles.botFooter}>
          {msg.spoken && (
            <button type="button" className={styles.replayBtn} onClick={() => onSpeak(msg.spoken!)}>
              <Volume2 size={13} /> Speak
            </button>
          )}
          {msg.aiEnhanced && <span className={styles.aiBadge}>Gemini Flash</span>}
        </div>
      </div>

      {offer && (
        <div className={styles.routeCard}>
          <div className={styles.routeMeta}><Footprints size={13} /> Walking route</div>
          <div className={styles.routeTitle}>{offer.fromName} → {offer.toName}</div>
          <div className={styles.routeStats}>
            <span>{offer.minutes} min</span>
            <span>·</span>
            <span>{offer.distanceM} m</span>
            {offer.elevationGainM > 2 && (
              <>
                <span>·</span>
                <span>+{offer.elevationGainM} m climb</span>
              </>
            )}
          </div>
          <div className={styles.routeActions}>
            <button
              type="button"
              className={styles.primary}
              onClick={() => onNavigate(offer.toId, offer.fromId === null, offer.fromId)}
            >
              Start walking guide <ArrowRight size={15} />
            </button>
            <button
              type="button"
              className={styles.secondaryBtn}
              onClick={() => {
                const target = byId.get(offer.toId);
                if (target) onFocus(target);
              }}
            >
              Show
            </button>
          </div>
        </div>
      )}

      {r?.tours && r.tours.length > 0 && (
        <div className={styles.placeList}>
          {r.tours.map((t) => (
            <div key={t.id} className={styles.placeCard}>
              <div className={styles.placeTop}>
                <div className={styles.placeInfo}>
                  <div className={styles.placeName}>{t.title}</div>
                  <div className={styles.placeSub}>{t.description} · {t.stopCount} stops</div>
                </div>
              </div>
              <div className={styles.placeActions}>
                <span className={styles.distPill}><Compass size={12} /> Guided 3D tour</span>
                <button type="button" className={styles.miniPrimary} onClick={() => onTour(t.id)}>
                  Start <ArrowRight size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {r?.places && r.places.length > 0 && !offer && (
        <div className={styles.placeList}>
          {r.places.map((p) => (
            <PlaceRow
              key={p.id}
              place={p}
              onShow={() => {
                const b = byId.get(p.id);
                if (b) onFocus(b);
              }}
              onWalk={() => onNavigate(p.id, useGps)}
            />
          ))}
        </div>
      )}

      {filterCat && (
        <button type="button" className={styles.secondaryBtn} onClick={() => onFilter(filterCat)}>
          View highlighted map
        </button>
      )}
    </div>
  );
}

function PlaceRow({
  place,
  onShow,
  onWalk,
}: {
  place: AssistantPlaceCard;
  onShow: () => void;
  onWalk: () => void;
}) {
  const cat = CATEGORY_META[place.category];
  return (
    <div className={styles.placeCard}>
      <div className={styles.placeTop}>
        <span className={styles.catDot} style={{ backgroundColor: cat.highlightColor }} aria-hidden="true" />
        <div className={styles.placeInfo}>
          <div className={styles.placeName}>{place.name}</div>
          {place.subtitle && <div className={styles.placeSub}>{place.subtitle}</div>}
          {!place.subtitle && place.highlights?.[0] && (
            <div className={styles.placeSub}>{place.highlights[0]}</div>
          )}
        </div>
        {place.isClosest && <span className={styles.closestTag}>Closest</span>}
      </div>
      <div className={styles.placeActions}>
        <span className={styles.distPill}>
          <MapPin size={12} />
          {place.distanceM !== undefined
            ? `${place.minutes} min · ${place.distanceM} m`
            : `${cat.label}${place.floors > 0 ? ` · ${place.floors}F` : ""}`}
        </span>
        <button type="button" className={styles.miniBtn} onClick={onShow}>Show</button>
        <button type="button" className={styles.miniPrimary} onClick={onWalk}>Walk</button>
      </div>
    </div>
  );
}

function TimeLeft() {
  const [seconds, setSeconds] = useState(90);
  useEffect(() => {
    const end = Date.now() + 90000;
    const timer = window.setInterval(() => setSeconds(Math.max(0, Math.ceil((end - Date.now()) / 1000))), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span className="text-xs font-medium tabular-nums text-rose-100">{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}</span>;
}
