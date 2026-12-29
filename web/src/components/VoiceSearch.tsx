"use client";

import {
  ArrowRight, ArrowUp, AudioLines, BookOpen, Building2, Check, ChevronRight, Footprints,
  Keyboard, Landmark, LoaderCircle, LocateFixed, MapPin, Mic, MicOff, PhoneOff, Square, Utensils, X,
} from "lucide-react";
import styles from "./VoiceSearch.module.css";
import { useRef, useState, useEffect } from "react";
import { searchBuildings } from "@/lib/search";
import { confirmsWalk, destinationQuery, interpretDestination, wantsFood, type WalkOption } from "@/lib/voice";
import { playGuide } from "@/lib/guideSpeech";
import { startConversation } from "@/lib/realtime";
import type { BuildingMeta, RouteResult } from "@/types/campus";
import type { LocateStatus } from "./HudBar";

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
  onRoute: (id: string, gps: boolean) => void;
};

export default function VoiceSearch({ isNight, onOpen, buildings, gate, position, locateStatus, onLocate, walk, onRoute }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const recognition = useRef<Recognition | null>(null);
  const stopReply = useRef<(() => void) | null>(null);
  const conversation = useRef<ReturnType<typeof startConversation> | null>(null);
  const [ready, setReady] = useState(false);
  const [muted, setMuted] = useState(false);
  const [request, setRequest] = useState("");
  const [heard, setHeard] = useState("");
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState("");
  const [input, setInput] = useState("");
  const [gps, setGps] = useState(false);
  const [suggestion, setSuggestion] = useState("");
  const [offer, setOffer] = useState<WalkOption | null>(null);
  const [chat, setChat] = useState(false);
  const [code, setCode] = useState("");
  const origin = gps ? position : gate;
  const named = buildings.filter(b => b.isNamed && b.id !== origin?.id);
  const query = destinationQuery(input);
  const matches = query ? searchBuildings(named, query, "all", 4) : [];
  const best = named.find(b => b.name === suggestion);
  if (best) matches.splice(0, matches.length, best, ...matches.filter(b => b !== best));

  useEffect(() => () => {
    recognition.current?.abort();
    conversation.current?.stop();
    stopReply.current?.();
  }, []);

  function stop() {
    const mic = recognition.current;
    recognition.current = null;
    mic?.abort();
    setListening(false);
    setHeard("");
    conversation.current?.stop();
    conversation.current = null;
    setReady(false);
    setMuted(false);
    setChat(false);
    stopReply.current?.();
    stopReply.current = null;
  }

  function navigate(id: string, live = gps) {
    stop();
    dialog.current?.close();
    onRoute(id, live);
  }

  function lookup(text: string, start = origin): WalkOption[] {
    if (!start) return [];
    const food = wantsFood(text);
    const candidates = food
      ? buildings.filter(b => b.isNamed && /\bcanteen\b/i.test(b.name))
      : searchBuildings(named, destinationQuery(text), "all", 4);
    const options = candidates.flatMap(place => {
      const route = walk(start, place);
      return route ? [{ id: place.id, name: place.name, metres: route.distanceM, minutes: route.estimatedMinutes }] : [];
    });
    if (food) options.sort((a, b) => a.metres - b.metres);
    return options;
  }

  function ask(text: string, useGps = gps) {
    stop();
    setInput("");
    setSuggestion("");
    if (offer && confirmsWalk(text)) return navigate(offer.id);
    if (offer && /^(no|nope|cancel|stop|no thanks)[.!]?$/i.test(text.trim())) return reset();
    setOffer(null);
    setMessage("");
    if (!wantsFood(text)) {
      setInput(text);
      return;
    }
    if (useGps && !position) return setMessage("Choose Main Gate or wait for your GPS position.");
    // A preview must never claim to know the user's location.
    const live = useGps && !!position;
    const [nearest] = lookup(text, live ? position : gate);
    if (!nearest) return setMessage("No mapped walk found. Try a different starting point.");
    setGps(live);
    setOffer(nearest);
    setRequest(text);
    const unit = nearest.metres === 1 ? "meter" : "meters";
    const reply = `${nearest.name} is the closest. It’s ${nearest.metres} ${unit} from ${live ? "your location" : "Main Gate"}. Shall we go?`;
    stopReply.current = playGuide(reply);
  }

  function listen(useGps = gps) {
    stop();
    setInput("");
    setSuggestion("");
    setMessage("");
    const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
    const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
    if (!Speech) return setMessage("Voice input unavailable. Type a destination below.");
    const mic = new Speech();
    recognition.current = mic;
    mic.lang = "en-IN";
    mic.interimResults = true;
    mic.onresult = e => {
      if (recognition.current !== mic) return;
      const text = e.results[0][0].transcript;
      if (e.results[0].isFinal === false) return setHeard(text);
      setHeard("");
      setListening(false);
      if (wantsFood(text) || offer) return ask(text, useGps);
      setInput(text);
      void interpretDestination(text, named.map(b => b.name)).then(name => {
        if (name && recognition.current === mic) setSuggestion(name);
      }).catch(() => {}); // Local alias search remains available.
    };
    mic.onerror = e => {
      if (recognition.current === mic) setMessage(e.error === "not-allowed"
        ? "Allow microphone access or type below." : "Couldn’t hear that. Try again or type below.");
    };
    mic.onend = () => { if (recognition.current === mic) { setListening(false); setHeard(""); } };
    try {
      mic.start();
      setListening(true);
    } catch {
      setMessage("Microphone unavailable. Type below.");
    }
  }

  function connect() {
    if (!origin || !code) return;
    stop();
    setOffer(null);
    setChat(true);
    setMessage("");
    conversation.current = startConversation({
      ready: () => setReady(true),
      code, origin: gps ? "Your location" : "Main Gate preview", lookup, navigate, status: setMessage,
      ended: reason => { stop(); setMessage(reason); },
    });
    setCode("");
  }

  function reset() {
    stop();
    setInput("");
    setOffer(null);
    setSuggestion("");
    setMessage("");
    setCode("");
  }

  function selectStart(live: boolean) {
    stop();
    setOffer(null);
    setMessage("");
    setGps(live);
    if (live && !position) onLocate();
  }

  const canRoute = Boolean(origin);
  const pending = gps && !position;
  const activeMic = chat ? ready && !muted : listening;
  const title = chat ? (!ready ? "Connecting…" : muted ? "Microphone muted" : "Gemini Live")
    : listening ? "Listening…" : offer ? "Ready to go?" : input ? "Choose a destination" : "Where to?";
  const hint = chat ? (ready ? "Ask about a place or say “I’m hungry”" : "Setting up your voice chat")
    : listening ? (offer ? "Say “Yes, let’s go” to start" : "Try “Take me to the library”")
    : offer ? "Tap the mic to answer, or choose below" : input ? "Tap the mic to ask again" : "Tap the mic or type a place below";
  const gpsLabel = locateStatus === "locating" ? "Finding you…" : position ? "Live guidance" :
    locateStatus === "outside" ? "Off campus" : locateStatus === "denied" ? "GPS blocked" : "Use GPS";

  return <>
    <button type="button" aria-label="Voice guide" title="Voice guide" aria-haspopup="dialog"
      className="grid size-12 place-items-center rounded-2xl border border-brand/60 bg-white text-brand shadow-md hover:bg-rose-50 sm:size-11"
      onClick={() => {
        onOpen();
        setGps(Boolean(position));
        dialog.current?.showModal();
        listen(Boolean(position));
      }}><AudioLines size={23} strokeWidth={2.4} /></button>
    <dialog ref={dialog} onClose={reset} onKeyDown={e => e.stopPropagation()} aria-label="Voice guide" className={styles.dialog}
      data-night={isNight} onClick={event => {
        if (event.target === event.currentTarget) event.currentTarget.close();
      }}>
      <div className={styles.hero}>
        <div className={styles.top}>
          <AudioLines size={20} /> Campus guide
          {chat && ready && <TimeLeft />}
          <button type="button" aria-label="Close voice guide" onClick={() => dialog.current?.close()}><X size={19} /></button>
        </div>
        <div className={styles.stage} data-active={activeMic}>
          <Wave />
          <button type="button" className={styles.mic} disabled={chat && !ready}
            aria-label={chat ? (muted ? "Unmute microphone" : "Mute microphone") : listening ? "Stop listening" : "Listen again"}
            onClick={() => {
              if (chat) {
                conversation.current?.setMuted(!muted);
                setMuted(!muted);
              } else if (listening) stop();
              else listen();
            }}>
            {chat && !ready ? <LoaderCircle className="animate-spin" /> : muted ? <MicOff /> :
              listening ? <Square size={22} fill="currentColor" /> : <Mic size={30} />}
          </button>
          <Wave />
        </div>
        <h2>{title}</h2>
        <p aria-live="polite">{heard ? `“${heard}”` : hint}</p>
      </div>
      <div className={styles.body}>
        {chat ? <>
          <p className={styles.origin}><MapPin size={16} /> From {gps ? "your location" : "Main Gate · Preview"}</p>
          {message && <p role="status" className={styles.response}>{message}</p>}
          <button className={styles.primary} onClick={reset}><PhoneOff size={17} /> End voice chat</button>
        </> : <>
          {message && <p className={styles.notice} role="status">{message}</p>}
          {!offer && <fieldset>
            <legend>Start from</legend>
            <div className={styles.starts}>
              <button aria-pressed={!gps} onClick={() => selectStart(false)}>
                <Landmark /><span>Main Gate<small>Preview walk</small></span>{!gps && <Check />}
              </button>
              <button aria-pressed={gps} onClick={() => selectStart(true)}>
                <LocateFixed /><span>My location<small>{gpsLabel}</small></span>{gps && <Check />}
              </button>
            </div>
          </fieldset>}
          {pending && <p className={styles.notice} role="status">
            {locateStatus === "locating" ? "Waiting for a GPS fix…" : "Live guidance needs campus GPS. Try Main Gate to preview a route."}
          </p>}
          {offer && <>
            <p className={styles.question}>{request}</p>
            <div className={styles.place}>
              <div className="flex items-center gap-3">
                <span className={styles.badge}><Utensils size={20} /></span>
                <div><small>Closest canteen</small><h3>{offer.name}</h3></div>
              </div>
              <p><Footprints size={17} /> {offer.minutes} min · {offer.metres} {offer.metres === 1 ? "meter" : "meters"} from {gps ? "your location" : "Main Gate"}</p>
              <div className="flex gap-2">
                <button className={styles.cancel} onClick={reset}>Cancel</button>
                <button className={styles.primary} disabled={!canRoute} onClick={() => navigate(offer.id)}>
                  Yes, let’s go <ArrowRight size={18} />
                </button>
              </div>
            </div>
          </>}
          {!offer && !input && <div>
            <h3 className={styles.caption}>Try asking</h3>
            <div className={styles.suggestions}>
              <button onClick={() => ask("I’m hungry")}><Utensils />I’m hungry</button>
              <button onClick={() => ask("Library")}><BookOpen />Library</button>
              <button onClick={() => ask("AB 3")}><Building2 />AB 3</button>
            </div>
          </div>}
          <form className={styles.composer} onSubmit={e => { e.preventDefault(); if (input.trim()) ask(input.trim()); }}>
            <Keyboard size={20} />
            <input aria-label="Destination" placeholder={offer ? "Type a reply…" : "Type a destination…"} value={input}
              onFocus={() => { stop(); setMessage(""); }}
              onChange={e => { stop(); setMessage(""); setSuggestion(""); setInput(e.target.value); }} />
            <button aria-label="Send" type="submit" disabled={!input.trim()}><ArrowUp size={19} /></button>
          </form>
          {!offer && input && <div className={styles.matches}>
            {wantsFood(input) ? <button onClick={() => ask(input)}><Utensils />Find the closest canteen<ChevronRight /></button>
              : matches.length ? matches.map(b => <button key={b.id} disabled={!canRoute} onClick={() => navigate(b.id)}>
                <MapPin />{b.name}<ChevronRight />
              </button>) : <p role="status">No match. Try another place name.</p>}
          </div>}
          {process.env.NEXT_PUBLIC_VOICE_ENABLED === "true" && !offer && <details onToggle={e => {
            if (e.currentTarget.open) stop();
          }}>
            <summary>Talk to Gemini Live</summary>
            <p>Google processes your audio and place results and may use free-tier data to improve its products. Avoid personal details. Chat ends after 90 seconds or when guidance starts.</p>
            <input type="password" autoComplete="off" aria-label="Pilot access code" placeholder="Pilot access code"
              value={code} onChange={e => setCode(e.target.value)} />
            <button className={styles.primary} disabled={!origin || !code} onClick={connect}>Start AI voice chat</button>
          </details>}
          <p className={styles.privacy}>Your browser may process speech online.</p>
        </>}
      </div>
    </dialog>
  </>;
}

function Wave() {
  return <span aria-hidden="true" className={styles.wave}>
    {[4, 7, 11, 17, 9, 26, 37, 19, 10, 24, 46, 32, 16, 9, 19, 29, 14, 6].map((height, i) =>
      <i key={i} style={{ height, animationDelay: `${-i * 0.17}s` }} />)}
  </span>;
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
