"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowRight, AudioLines, ChevronLeft, RotateCcw, Volume2, VolumeX } from "lucide-react";
import type { DirectionStep } from "@/lib/directions";
import type { RouteResult } from "@/types/campus";
import { englishVoices, playGuide, recordingFor, VOICE_KEY } from "@/lib/guideSpeech";
import { useStoredValue } from "@/lib/storage";
import { liveCue } from "@/lib/voice";
import type { UserLocation3D } from "./UserLocationMarker";

export default function VoiceGuide({ enabled, toggle, steps, route, location }: {
  enabled: boolean;
  toggle: () => void;
  steps: DirectionStep[];
  route: RouteResult;
  location: UserLocation3D | null;
}) {
  const routeKey = `${route.fromId}->${route.toId}`;
  const [stepState, setStepState] = useState({ routeKey, index: 0 });
  const index = stepState.routeKey === routeKey ? stepState.index : 0;
  const setIndex = (next: number) => setStepState({ routeKey, index: next });
  const previous = useRef("");
  const stopPlayback = useRef<(() => void) | null>(null);
  const [voice, setVoice] = useStoredValue(VOICE_KEY, "");
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  useEffect(() => {
    previous.current = "";
  }, [routeKey]);
  useEffect(() => {
    const engine = window.speechSynthesis;
    if (!engine) return;
    const update = () => setVoices(englishVoices());
    update();
    engine.addEventListener("voiceschanged", update);
    return () => engine.removeEventListener("voiceschanged", update);
  }, []);
  const safeIndex = Math.min(index, Math.max(0, steps.length - 1));
  const start = route.points[0];
  const weak = location && (location.accuracyM > 25 || !start ||
    Math.hypot(location.x - start[0], location.z - start[2]) > 40);
  const cue = weak ? "Waiting for a better GPS fix. Check the map."
    : location ? liveCue(steps, route.distanceM) : (steps[safeIndex]?.text ?? "");

  // The route is rebuilt on every fix. Announce turns once, ignoring small distance changes.
  const key = location ? cue.replace(/[0-9.]+\s*(?:kilo)?meters?\b/g, "#") : String(safeIndex);
  useEffect(() => {
    if (!enabled) return;
    return () => {
      previous.current = "";
      stopPlayback.current?.();
    };
  }, [enabled]);

  useEffect(() => {
    if (!enabled || previous.current === key) return;
    previous.current = key;
    stopPlayback.current?.();
    stopPlayback.current = playGuide(cue, voice);
  }, [enabled, cue, key, voice]);

  function replay(selected: string) {
    stopPlayback.current?.();
    stopPlayback.current = playGuide(cue, selected);
  }

  const mode = location ? "guide" : "preview";
  const last = safeIndex >= steps.length - 1;
  if (!enabled) return (
    <button type="button" onClick={toggle}
      className="mt-3 flex min-h-11 items-center justify-center gap-2 rounded-xl bg-brand text-sm font-semibold text-white">
      <Volume2 size={17} /> Start voice {mode}
    </button>
  );

  return (
    <section aria-label="Spoken directions"
      className="mt-3 shrink-0 rounded-2xl bg-linear-to-br from-[#971b47] to-[#5d102e] px-3 pb-2 text-white">
      <div className="flex items-center gap-2">
        <AudioLines className="text-rose-200" size={17} />
        <span className="text-sm font-semibold">{location ? "Live guidance" : "Voice preview"}</span>
        {!location && <span className="text-xs tabular-nums text-rose-100">Step {safeIndex + 1} of {steps.length}</span>}
        <button aria-label={`Mute voice ${mode}`} title="Mute voice" onClick={toggle}
          className="ml-auto grid size-10 place-items-center rounded-xl hover:bg-white/15">
          <VolumeX size={17} />
        </button>
      </div>
      {!location && <div className="mb-2 flex gap-1" aria-hidden="true">
        {steps.map((_, i) => <span key={i}
          className={`h-0.5 flex-1 rounded-full ${i <= safeIndex ? "bg-rose-100" : "bg-white/25"}`} />)}
      </div>}
      <p className="text-[0.97rem] leading-snug font-medium">{cue}</p>
      <div className="mt-2 flex items-center gap-1 text-sm font-semibold">
        <button onClick={() => replay(voice)} className="flex min-h-10 items-center gap-1.5 rounded-xl px-1 hover:bg-white/15">
          <RotateCcw size={15} /> Repeat
        </button>
        {voices.length > 0 && (
          <select aria-label="Guide voice" title="Guide voice" className="h-10 w-16 min-w-0 flex-1 truncate rounded-xl bg-white/10 px-1 text-xs font-medium [color-scheme:dark]"
            value={voices.some(v => v.voiceURI === voice) ? voice : ""}
            onChange={event => {
              setVoice(event.target.value);
              replay(event.target.value);
            }}>
            <option value="">Auto · {recordingFor(cue) ? "Campus guide" : voices[0].name}</option>
            {voices.map(v => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}
          </select>
        )}
        {!location && <>
          <button aria-label="Previous step" title="Previous step" disabled={safeIndex === 0} onClick={() => setIndex(Math.max(0, safeIndex - 1))}
            className="ml-auto grid size-10 shrink-0 place-items-center rounded-xl hover:bg-white/15 disabled:opacity-40">
            <ChevronLeft size={18} />
          </button>
          <button onClick={() => last && steps.length === 1 ? replay(voice) : setIndex(last ? 0 : safeIndex + 1)}
            className="flex h-10 shrink-0 items-center gap-1 rounded-xl bg-white px-3 text-brand hover:bg-rose-50">
            {last ? "Restart" : "Next"} {!last && <ArrowRight size={15} />}
          </button>
        </>}
      </div>
    </section>
  );
}
