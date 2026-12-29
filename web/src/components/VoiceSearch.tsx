"use client";

import { ArrowUp, Mic, X } from "lucide-react";
import { useRef, useState, useEffect } from "react";
import { searchBuildings } from "@/lib/search";
import { confirmsWalk, destinationQuery, interpretDestination, wantsFood, type WalkOption } from "@/lib/voice";
import { playGuide } from "@/lib/guideSpeech";
import { startConversation } from "@/lib/realtime";
import type { BuildingMeta, RouteResult } from "@/types/campus";
import type { LocateStatus } from "./HudBar";

interface Recognition {
  lang: string;
  onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: (e: { error: string }) => void;
  onend: () => void;
  start(): void;
  abort(): void;
}
type Engine = new () => Recognition;

type Props = {
  buildings: BuildingMeta[];
  gate?: BuildingMeta;
  position: BuildingMeta | null;
  locateStatus: LocateStatus;
  onLocate: () => void;
  walk: (from: BuildingMeta, to: BuildingMeta) => RouteResult | null;
  onRoute: (id: string, gps: boolean) => void;
};

export default function VoiceSearch({ buildings, gate, position, locateStatus, onLocate, walk, onRoute }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const recognition = useRef<Recognition | null>(null);
  const stopReply = useRef<(() => void) | null>(null);
  const disconnect = useRef<(() => void) | null>(null);
  const [listening, setListening] = useState(false);
  const [message, setMessage] = useState("");
  const [input, setInput] = useState("");
  const [gps, setGps] = useState(true);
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
    disconnect.current?.();
    stopReply.current?.();
  }, []);

  function stop() {
    const mic = recognition.current;
    recognition.current = null;
    mic?.abort();
    setListening(false);
    disconnect.current?.();
    disconnect.current = null;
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

  function ask(text: string) {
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
    // A preview must never claim to know the user's location.
    const live = gps && !!position;
    const [nearest] = lookup(text, live ? position : gate);
    if (!nearest) return setMessage("No mapped walk found. Try a different starting point.");
    setGps(live);
    setOffer(nearest);
    const unit = nearest.metres === 1 ? "meter" : "meters";
    const reply = `${nearest.name} is the closest. It’s ${nearest.metres} ${unit} from ${live ? "your location" : "Main Gate"}. Shall we go?`;
    setMessage(reply);
    stopReply.current = playGuide(reply);
  }

  function listen() {
    stop();
    const browser = window as Window & { SpeechRecognition?: Engine; webkitSpeechRecognition?: Engine };
    const Speech = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;
    if (!Speech) return setMessage("Voice input unavailable. Type a destination or try Chrome.");
    setInput("");
    setSuggestion("");
    setMessage("");
    const mic = new Speech();
    recognition.current = mic;
    mic.lang = "en-IN";
    mic.onresult = e => {
      if (recognition.current !== mic) return;
      const text = e.results[0][0].transcript;
      if (wantsFood(text) || offer) return ask(text);
      setInput(text);
      void interpretDestination(text, named.map(b => b.name)).then(name => {
        if (name && recognition.current === mic) setSuggestion(name);
      }).catch(() => {}); // Local alias search remains available.
    };
    mic.onerror = e => {
      if (recognition.current === mic) setMessage(e.error === "not-allowed"
        ? "Allow microphone access or type below." : "Couldn’t hear that. Try again or type below.");
    };
    mic.onend = () => { if (recognition.current === mic) setListening(false); };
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
    setMessage("Connecting to Gemini Live…");
    disconnect.current = startConversation({
      code, origin: gps ? "Your location" : "Main Gate preview", lookup, navigate, status: setMessage,
      ended: reason => { setChat(false); setMessage(reason); },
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

  return <>
    <button type="button" aria-label="Voice guide" title="Voice guide"
      className="grid size-11 shrink-0 place-items-center rounded-2xl bg-white text-brand shadow-md hover:bg-rose-50"
      onClick={() => { dialog.current?.showModal(); listen(); }}><Mic size={20} /></button>
    <dialog ref={dialog} onClose={reset} aria-label="Voice guide"
      className="m-auto w-[min(92vw,400px)] rounded-3xl bg-white p-5 text-slate-900 shadow-xl backdrop:bg-slate-950/40">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">{chat ? "Gemini Live" : "Where to?"}</h2>
        <button aria-label="Close voice guide" onClick={() => dialog.current?.close()}><X /></button>
      </div>
      <p role="status" className="my-3 text-sm">{message || (listening ? "Listening… " : "") + "Try “Take me to AB three”"}</p>
      {chat ? <button className="w-full rounded-xl bg-brand py-3 text-white" onClick={reset}>End voice chat</button> : <>
        <form className="flex gap-2" onSubmit={e => { e.preventDefault(); if (input.trim()) ask(input); }}>
          <input aria-label="Destination" placeholder={offer ? "Say yes or type a place" : "Ask or type a destination"} value={input}
            onChange={e => { stop(); setSuggestion(""); setInput(e.target.value); }}
            className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3" />
          {input && <button aria-label="Send" className="px-1 text-brand"><ArrowUp size={19} /></button>}
          <button type="button" aria-label={listening ? "Stop listening" : "Listen again"} onClick={listening ? stop : listen}
            className="grid size-11 place-items-center rounded-full bg-brand text-white">
            <Mic className={listening ? "animate-pulse" : ""} size={19} />
          </button>
        </form>
        <label className="my-4 flex items-center gap-2 text-sm">Start from
          <select className="rounded-lg bg-slate-100 p-2" value={gps ? "gps" : "gate"} onChange={e => {
            stop();
            setOffer(null);
            setMessage("");
            setGps(e.target.value === "gps");
            if (e.target.value === "gps" && !position) onLocate();
          }}>
            <option value="gps">My location · Live</option><option value="gate">Main Gate · Preview</option>
          </select>
        </label>
        {gps && !position && <button className="mb-3 text-sm font-medium text-brand" onClick={onLocate}>
          {locateStatus === "locating" ? "Finding you…" : "Enable campus GPS for nearby places"}
        </button>}
        {offer && <div className="mb-3 flex items-center gap-3">
          <button className="rounded-xl bg-brand px-4 py-2 font-semibold text-white" onClick={() => navigate(offer.id)}>Yes, let’s go</button>
          <button onClick={reset}>Cancel</button>
        </div>}
        {!offer && input && !matches.length && !wantsFood(input) && <p>No matching place. Try another name.</p>}
        {!offer && matches.map(b => <button key={b.id} className="block w-full border-t border-slate-200 py-3 text-left font-medium text-brand"
          onClick={() => navigate(b.id)}>{b.name}</button>)}
        {!offer && <button className="w-full rounded-xl bg-rose-50 px-3 py-3 text-left text-sm font-medium text-brand"
          onClick={() => ask("I’m hungry")}>Try “I’m hungry” · {gps && position ? "Nearby demo" : "Main Gate demo"}</button>}
        {process.env.NEXT_PUBLIC_VOICE_ENABLED === "true" && <details className="mt-4 text-sm" onToggle={e => {
          if (e.currentTarget.open) stop();
        }}>
          <summary className="cursor-pointer font-semibold text-brand">Talk to Gemini Live</summary>
          <p className="my-2">Google processes your audio and place results and may use free-tier data to improve its products. Avoid personal details. GPS coordinates stay on this device. Chat ends after 90 seconds or when guidance starts.</p>
          <input type="password" autoComplete="off" aria-label="Pilot access code" placeholder="Pilot access code"
            className="w-full rounded-xl border p-2" value={code} onChange={e => setCode(e.target.value)} />
          <button className="mt-2 w-full rounded-xl bg-brand py-2 text-white disabled:opacity-50" disabled={!origin || !code}
            onClick={connect}>Start AI voice chat</button>
        </details>}
        <p className="mt-3 text-xs text-slate-500">Your browser may process speech online. Live guidance uses campus GPS while the map is open.</p>
      </>}
    </dialog>
  </>;
}
