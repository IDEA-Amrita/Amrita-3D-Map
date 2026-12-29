import { readStored } from "./storage";

// Match the whole cue so an updated route never plays stale directions.
const recordings = new Map([
  ["Main Canteen is the closest. It’s 479 meters from Main Gate. Shall we go?", "offer"],
  ["From Main Gate, head east for 350 meters. You’ll pass the tennis courts on your left.", "east"],
  ["Turn left and walk 97 meters.", "left"],
  ["Turn right at Amriteshwari Hall and walk 30 meters.", "hall"],
  ["You’ve reached Main Canteen.", "arrival"],
]);

export const VOICE_KEY = "guideVoice.v1";

export function recordingFor(text: string) {
  return recordings.get(text);
}

function preference(voice: SpeechSynthesisVoice) {
  const quality = /natural|neural|premium|enhanced/i.test(voice.name) ? 10 :
    /google/i.test(voice.name) ? 6 : /espeak|compact/i.test(voice.name) ? -10 : 0;
  return quality + (/^en[-_]IN$/i.test(voice.lang) ? 3 : 0) + Number(voice.default);
}

export function englishVoices() {
  return (window.speechSynthesis?.getVoices() ?? [])
    .filter(v => /^en([-_]|$)/i.test(v.lang))
    .sort((a, b) => preference(b) - preference(a));
}

// Each caller owns its cancellation handle, including while a clip is loading.
export function playGuide(text: string, choice = readStored(VOICE_KEY, "")): () => void {
  const voices = englishVoices();
  const preferred = voices.find(v => v.voiceURI === choice);
  const clip = !preferred && recordingFor(text);
  let stopped = false;
  let speaking = false;
  const player = clip ? new Audio(`/voice/${clip}.mp3`) : null;

  function synthesize() {
    if (stopped || !window.speechSynthesis) return;
    const utterance = new SpeechSynthesisUtterance(text);
    const voice = preferred ?? voices[0];
    if (voice) utterance.voice = voice;
    utterance.lang = voice?.lang ?? "en-IN";
    utterance.rate = 0.96;
    utterance.onend = utterance.onerror = () => { speaking = false; };
    speaking = true;
    window.speechSynthesis.speak(utterance);
  }

  if (player) void player.play().catch(synthesize);
  else synthesize();

  return () => {
    stopped = true;
    player?.pause();
    if (speaking) window.speechSynthesis.cancel();
  };
}
