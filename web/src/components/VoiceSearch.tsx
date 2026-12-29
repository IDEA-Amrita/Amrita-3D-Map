"use client";

import {
  ArrowRight, ArrowUp, AudioLines, BookOpen, Building2, Check, Compass, Footprints,
  Keyboard, Landmark, LoaderCircle, LocateFixed, MapPin, Mic, MicOff, Navigation,
  PhoneOff, RotateCcw, Square, Trophy, Utensils, Volume2, VolumeX, X,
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

interface ActiveTurn {
  question: string;
  reply: AssistantReply;
  text: string;
  aiEnhanced?: boolean;
}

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
  const recognition = useRef<Recognition | null>(null);
  const stopReply = useRef<(() => void) | null>(null);
  const conversation = useRef<ReturnType<typeof startConversation> | null>(null);
  const memoryRef = useRef<AssistantMemory>(createInitialMemory());
  const turnIdRef = useRef(0);

  const [ready, setReady] = useState(false);
  const [muted, setMuted] = useState(false);
  const [heard, setHeard] = useState("");
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState("");
  const [input, setInput] = useState("");
  const [gps, setGps] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(true);
  const [turn, setTurn] = useState<ActiveTurn | null>(null);
  const [chat, setChat] = useState(false);
  const [code, setCode] = useState("");

  const origin = gps ? position : gate;
  const byId = new Map(buildings.map((b) => [b.id, b]));
  const named = buildings.filter((b) => b.isNamed);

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
    memoryRef.current = createInitialMemory();
    setTurn(null);
    setInput("");
    setMessage("");
    setCode("");
  }

  function ask(raw: string, fromVoice = false) {
    const text = raw.trim();
    if (!text) return;
    stopAudio();
    setInput("");
    setMessage("");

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

    const myTurnId = ++turnIdRef.current;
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
        return;
      } else if (fx.type === "start_tour") {
        launchTour(fx.tourId);
        return;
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
  }

  function listen() {
    stopAudio();
    setMessage("");
    const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
    const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
    if (!Speech) return setMessage("Voice input unavailable. Type a destination below.");
    const mic = new Speech();
    recognition.current = mic;
    mic.lang = "en-IN";
    mic.interimResults = true;
    mic.onresult = (e) => {
      if (recognition.current !== mic) return;
      const text = e.results[0][0].transcript;
      if (e.results[0].isFinal === false) return setHeard(text);
      setHeard("");
      setListening(false);
      recognition.current = null;
      ask(text, true);
      void interpretDestination(text, named.map((b) => b.name)).catch(() => {});
    };
    mic.onerror = (e) => {
      if (recognition.current !== mic) return;
      setListening(false);
      setHeard("");
      setMessage(
        e.error === "not-allowed"
          ? "Allow microphone access or type below."
          : "Couldn’t hear that. Try again or type below.",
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
      setMessage("Microphone unavailable. Type below.");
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
    : listening ? "Listening…" : offer ? "Ready to go?" : turn ? "Campus guide" : "Where to?";
  const hint = chat
    ? (ready ? "Ask about a place or say “I’m hungry”" : "Setting up your voice chat")
    : listening
      ? (offer ? "Say “Yes, let’s go” to start" : "Try “Take me to the library”")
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

  return (
    <>
      <button
        type="button"
        aria-label="Campus guide"
        title="Campus guide"
        aria-haspopup="dialog"
        className="grid size-12 place-items-center rounded-2xl border border-brand/60 bg-white text-brand shadow-md hover:bg-rose-50 sm:size-11"
        onClick={() => {
          onOpen();
          setGps(Boolean(position));
          setMessage("");
          dialog.current?.showModal();
        }}
      >
        <AudioLines size={23} strokeWidth={2.4} />
      </button>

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
              {turn && !chat && (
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
                } else if (listening) stopAudio();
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

              {!turn && (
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
                      <button type="button" onClick={() => ask("Library")}><BookOpen />Library</button>
                      <button type="button" onClick={() => ask("AB 3")}><Building2 />AB 3</button>
                      <button type="button" onClick={() => ask("Highlight sports")}><Trophy />Sports</button>
                      <button type="button" onClick={() => ask("AB-1 to AB-3")}><Navigation />AB-1 → AB-3</button>
                    </div>
                  </div>
                </>
              )}

              {turn && (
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

              <p className={styles.privacy}>Your browser may process speech online.</p>
            </>
          )}
        </div>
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
