"use client";

import { useEffect, useRef, useState } from "react";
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
  const [index, setIndex] = useState(0);
  const previous = useRef("");
  const stopPlayback = useRef<(() => void) | null>(null);
  const [voice, setVoice] = useStoredValue(VOICE_KEY, "");
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  useEffect(() => {
    const engine = window.speechSynthesis;
    if (!engine) return;
    const update = () => setVoices(englishVoices());
    update();
    engine.addEventListener("voiceschanged", update);
    return () => engine.removeEventListener("voiceschanged", update);
  }, []);
  const start = route.points[0];
  const weak = location && (location.accuracyM > 25 || !start ||
    Math.hypot(location.x - start[0], location.z - start[2]) > 40);
  const cue = weak ? "Waiting for a better GPS fix. Check the map."
    : location ? liveCue(steps, route.distanceM) : steps[index].text;

  // The route is rebuilt on every fix. Announce turns once, ignoring small distance changes.
  const key = location ? cue.replace(/[0-9.]+\s*(?:kilo)?meters?\b/g, "#") : String(index);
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

  return <div className="mt-2 rounded-xl bg-slate-500/10 px-3 py-1 text-sm">
    <div className="flex items-center justify-between gap-2 font-semibold">
      <button className="min-h-10" onClick={toggle}>
        {enabled ? "Mute" : "Start"} voice {location ? "guide" : "preview"}
      </button>
      {enabled && <>
        <button className="min-h-10" onClick={() => replay(voice)}>Repeat</button>
        {!location && <button className="min-h-10" onClick={() => setIndex((index + 1) % steps.length)}>
          {index === steps.length - 1 ? "Restart" : "Next"}
        </button>}
      </>}
    </div>
    {enabled && <p className="pb-2">{cue}</p>}
    {enabled && voices.length > 0 && (
      <label className="flex items-center gap-2 border-t border-current/10 py-1 text-xs font-medium">
        Voice
        <select className="h-8 min-w-0 flex-1 truncate rounded-md bg-transparent px-1"
          value={voices.some(v => v.voiceURI === voice) ? voice : ""}
          onChange={event => {
            setVoice(event.target.value);
            replay(event.target.value);
          }}>
          <option value="">Auto · {recordingFor(cue) ? "Campus guide" : voices[0].name}</option>
          {voices.map(v => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}
        </select>
      </label>
    )}
  </div>;
}
