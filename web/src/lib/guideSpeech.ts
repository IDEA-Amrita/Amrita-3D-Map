// Match the whole cue so an updated route never plays stale directions.
const recordings = new Map([
  ["Main Canteen is the closest. It’s 479 meters from Main Gate. Shall we go?", "offer"],
  ["From Main Gate, head east for 350 meters. You’ll pass the tennis courts on your left.", "east"],
  ["Turn left and walk 97 meters.", "left"],
  ["Turn right at Amriteshwari Hall and walk 30 meters.", "hall"],
  ["You’ve reached Main Canteen.", "arrival"],
]);

const MAX_CLIENT_CACHE = 40;
const TTS_TIMEOUT_MS = 6000;
const ttsAudioCache = new Map<string, string>();
let activeGuideAudioCount = 0;

export function isGuideSpeaking(): boolean {
  if (activeGuideAudioCount > 0) return true;
  if (typeof window !== "undefined" && window.speechSynthesis) {
    return window.speechSynthesis.speaking || window.speechSynthesis.pending;
  }
  return false;
}

const ROBOTIC_VOICE_RE =
  /\b(?:google|espeak|compact|eloquence|fred|albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox)\b/i;

export type VoiceLike = Pick<SpeechSynthesisVoice, "name" | "lang" | "default" | "voiceURI">;

export function recordingFor(text: string): string | undefined {
  return recordings.get(text);
}

function scoreLocalVoice(voice: VoiceLike): number {
  let score = 0;
  if (/natural|neural|premium|enhanced/i.test(voice.name)) score += 12;
  if (/\b(?:ava|samantha|isha|rishi|aria|jenny|sonia|siri|zoe|allison|nicky|evan)\b/i.test(voice.name)) score += 6;
  if (/^en[-_]IN$/i.test(voice.lang)) score += 3;
  if (voice.default) score += 1;
  return score;
}

/**
 * Pick the single most natural English OS voice, strictly skipping robotic
 * Google Translate / eSpeak / novelty voices whenever any better voice exists.
 */
export function pickNaturalLocalVoice(voices: ReadonlyArray<VoiceLike>): VoiceLike | null {
  const english = voices.filter((v) => /^en([-_]|$)/i.test(v.lang));
  if (english.length === 0) return null;
  const nonRobotic = english.filter((v) => !ROBOTIC_VOICE_RE.test(v.name));
  const pool = nonRobotic.length > 0 ? nonRobotic : english;
  return [...pool].sort((a, b) => scoreLocalVoice(b) - scoreLocalVoice(a))[0] ?? null;
}

function getCachedTtsUrl(key: string): string | undefined {
  const hit = ttsAudioCache.get(key);
  if (!hit) return undefined;
  ttsAudioCache.delete(key);
  ttsAudioCache.set(key, hit);
  return hit;
}

function setCachedTtsUrl(key: string, url: string): void {
  if (ttsAudioCache.has(key)) ttsAudioCache.delete(key);
  ttsAudioCache.set(key, url);
  if (ttsAudioCache.size > MAX_CLIENT_CACHE) {
    const oldestKey = ttsAudioCache.keys().next().value;
    if (oldestKey !== undefined) {
      const oldestUrl = ttsAudioCache.get(oldestKey);
      if (oldestUrl && typeof URL !== "undefined") {
        URL.revokeObjectURL(oldestUrl);
      }
      ttsAudioCache.delete(oldestKey);
    }
  }
}

/**
 * Plays a single warm, natural campus-guide voice:
 *   1. Exact pre-recorded studio clip (/public/voice/*.mp3)
 *   2. Cached Gemini neural TTS (/api/tts, single locked voice "Aoede")
 *   3. Single best non-robotic OS fallback voice (never exposes a robotic picker)
 */
export function playGuide(text: string): () => void {
  const normalized = text.replace(/\s+/g, " ").trim();
  const clip = recordingFor(text);
  let stopped = false;
  let speaking = false;
  let activeAudio: HTMLAudioElement | null = null;
  let audioTracked = false;
  let controller: AbortController | null = null;

  function releaseAudioElement(audio: HTMLAudioElement | null) {
    if (!audio) return;
    if (audioTracked) {
      audioTracked = false;
      activeGuideAudioCount = Math.max(0, activeGuideAudioCount - 1);
    }
    audio.onended = null;
    audio.onerror = null;
    try {
      audio.pause();
      audio.currentTime = 0;
      audio.removeAttribute("src");
      audio.load();
    } catch {
      // Ignore cleanup errors on detached audio elements.
    }
  }

  function synthesize() {
    if (stopped || typeof window === "undefined" || !window.speechSynthesis) return;
    const utterance = new SpeechSynthesisUtterance(text);
    const chosen = pickNaturalLocalVoice(window.speechSynthesis.getVoices());
    if (chosen) {
      const real = window.speechSynthesis.getVoices().find((v) => v.voiceURI === chosen.voiceURI);
      if (real) utterance.voice = real;
    }
    utterance.lang = chosen?.lang ?? "en-IN";
    utterance.rate = 0.96;
    utterance.onend = utterance.onerror = () => {
      speaking = false;
    };
    speaking = true;
    window.speechSynthesis.speak(utterance);
  }

  function playUrl(url: string, onFail: () => void) {
    if (stopped) return;
    const audio = new Audio(url);
    activeAudio = audio;
    audioTracked = true;
    activeGuideAudioCount += 1;
    audio.onended = () => {
      if (activeAudio === audio) {
        releaseAudioElement(audio);
        activeAudio = null;
      }
    };
    audio.onerror = () => {
      if (activeAudio === audio) {
        releaseAudioElement(audio);
        activeAudio = null;
      }
    };
    void audio.play().catch(() => {
      if (activeAudio === audio) {
        releaseAudioElement(audio);
        activeAudio = null;
      }
      onFail();
    });
  }

  if (clip) {
    playUrl(`/voice/${clip}.mp3`, synthesize);
  } else if (
    normalized &&
    process.env.NEXT_PUBLIC_TTS_ENABLED === "true" &&
    typeof fetch === "function"
  ) {
    const cacheKey = normalized.toLowerCase();
    const cachedUrl = getCachedTtsUrl(cacheKey);
    if (cachedUrl) {
      playUrl(cachedUrl, synthesize);
    } else {
      controller = new AbortController();
      const timer = window.setTimeout(() => controller?.abort(), TTS_TIMEOUT_MS);
      void fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: normalized }),
        signal: controller.signal,
      })
        .then(async (res) => {
          if (!res.ok) throw new Error("TTS unavailable");
          const blob = await res.blob();
          if (stopped || blob.size === 0) return;
          const url = URL.createObjectURL(blob);
          setCachedTtsUrl(cacheKey, url);
          playUrl(url, synthesize);
        })
        .catch(() => {
          if (!stopped) synthesize();
        })
        .finally(() => {
          window.clearTimeout(timer);
        });
    }
  } else {
    synthesize();
  }

  return () => {
    stopped = true;
    controller?.abort();
    releaseAudioElement(activeAudio);
    activeAudio = null;
    if (typeof window !== "undefined" && window.speechSynthesis) {
      if (speaking || window.speechSynthesis.speaking || window.speechSynthesis.pending) {
        speaking = false;
        window.speechSynthesis.cancel();
      }
    }
  };
}
