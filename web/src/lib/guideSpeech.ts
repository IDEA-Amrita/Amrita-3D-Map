import { isWalkingCue } from "./safetyGuard";
import { formatForSpeech } from "./speechText";

const MAX_CLIENT_CACHE = 60;
const TTS_TIMEOUT_MS = 11500;
const VOICES_WAIT_MS = 250;
const ttsAudioCache = new Map<string, string>();
const ttsInflight = new Map<string, Promise<string | null>>();
let activeGuideAudioCount = 0;
let activeStop: (() => void) | null = null;

export interface PlayGuideOptions {
  /** Called if Gemini TTS is unavailable and no high-quality Apple/Edge male local voice exists. */
  onUnavailable?: () => void;
}

export function isGuideSpeaking(): boolean {
  if (activeGuideAudioCount > 0) return true;
  if (typeof window !== "undefined" && window.speechSynthesis) {
    return window.speechSynthesis.speaking || window.speechSynthesis.pending;
  }
  return false;
}

export type VoiceLike = Pick<SpeechSynthesisVoice, "name" | "lang" | "default" | "voiceURI">;

const BLOCKED_VOICE_RE =
  /\b(?:google|espeak|compact|eloquence|desktop|fred|albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox|android)\b/i;

const FEMALE_VOICE_RE =
  /\b(?:female|ava|samantha|isha|aria|jenny|sonia|zoe|allison|nicky|neerja|victoria|karen|moira|tessa|veena|serena|martha|sangeeta|zira|hazel|susan|catherine|emma|michelle|ana|libby|natasha|clara|heera|kate|fiona|sara|stephanie|amy|joanna|kendra|kimberly|salli|ivy|rachel|bella|elli|linda|helen|nancy|monica|melissa|emily|ashley|cora|elizabeth|jane)\b/i;

const EDGE_NATURAL_MALE_RE =
  /\b(?:prabhat|guy|andrew|brian|christopher|eric|ryan|steffan|william|liam|connor|mitchell|davis|tony|jason|brandon|jacob|roger|thomas|wayne|sam|luke|abeo|elim|chilemba)\b/i;

const APPLE_MALE_RE =
  /\b(?:rishi|daniel|evan|aaron|oliver|arthur|malcolm|gordon|jamie|lee|tom|alex|nathan|reed)\b/i;

const HIGH_QUALITY_RE = /\b(?:natural|neural|premium|enhanced|siri)\b/i;
const WARM_FLAGSHIP_RE = /\b(?:rishi|prabhat|daniel|guy|andrew|brian|evan|alex)\b/i;

function isAllowedMaleVoice(voice: VoiceLike): boolean {
  if (!/^en([-_]|$)/i.test(voice.lang)) return false;
  const name = voice.name ?? "";
  const uri = voice.voiceURI ?? "";
  if (BLOCKED_VOICE_RE.test(name) || BLOCKED_VOICE_RE.test(uri)) return false;
  if (FEMALE_VOICE_RE.test(name)) return false;

  const isNatural = HIGH_QUALITY_RE.test(name);
  // Verified Microsoft Edge Online Natural male voices
  if (isNatural && EDGE_NATURAL_MALE_RE.test(name)) return true;
  // Verified Apple (macOS / iOS) high-quality male voices
  const isAppleUri = /com\.apple\./i.test(uri) && !/compact|eloquence/i.test(uri);
  if (APPLE_MALE_RE.test(name) && (isNatural || isAppleUri)) return true;

  return false;
}

function scoreMaleVoice(voice: VoiceLike): number {
  let score = 0;
  if (HIGH_QUALITY_RE.test(voice.name)) score += 20;
  if (/^en[-_]IN$/i.test(voice.lang)) score += 8;
  if (WARM_FLAGSHIP_RE.test(voice.name)) score += 4;
  if (voice.default) score += 1;
  return score;
}

/**
 * Pick ONLY a verified high-quality Apple or Microsoft Edge Natural male English voice.
 * Returns null if none is installed — never falls back to female or robotic SAPI/Google/eSpeak voices.
 */
export function pickNaturalLocalVoice(voices: ReadonlyArray<VoiceLike>): VoiceLike | null {
  const allowed = voices.filter(isAllowedMaleVoice);
  if (allowed.length === 0) return null;
  return [...allowed].sort((a, b) => scoreMaleVoice(b) - scoreMaleVoice(a))[0] ?? null;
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

function normalizeCue(text: string): string {
  return text.replace(/\s+/g, " ").trim();
}

function fetchTtsUrl(normalized: string): Promise<string | null> {
  if (!isWalkingCue(normalized)) return Promise.resolve(null);
  const cacheKey = `charon:${normalized.toLowerCase()}`;
  const cached = getCachedTtsUrl(cacheKey);
  if (cached) return Promise.resolve(cached);

  const existing = ttsInflight.get(cacheKey);
  if (existing) return existing;

  const controller = new AbortController();
  const timer =
    typeof window !== "undefined"
      ? window.setTimeout(() => controller.abort(), TTS_TIMEOUT_MS)
      : undefined;

  const url = `/api/tts?v=charon&t=${encodeURIComponent(normalized)}`;
  const promise = fetch(url, { method: "GET", signal: controller.signal })
    .then(async (res) => {
      if (!res.ok) return null;
      const blob = await res.blob();
      if (blob.size === 0 || typeof URL === "undefined") return null;
      const objUrl = URL.createObjectURL(blob);
      setCachedTtsUrl(cacheKey, objUrl);
      return objUrl;
    })
    .catch(() => null)
    .finally(() => {
      if (timer !== undefined && typeof window !== "undefined") {
        window.clearTimeout(timer);
      }
      ttsInflight.delete(cacheKey);
    });

  ttsInflight.set(cacheKey, promise);
  return promise;
}

/**
 * Quietly warm the CDN & browser cache for an upcoming direction step so "Next" plays instantly.
 */
export function prefetchGuide(text: string): void {
  const normalized = normalizeCue(text);
  if (!normalized || process.env.NEXT_PUBLIC_TTS_ENABLED !== "true" || typeof fetch !== "function") {
    return;
  }
  void fetchTtsUrl(normalized);
}

/**
 * Plays one consistent, warm, natural male campus-guide voice:
 *   1. Edge-cached Gemini 2.5 Flash TTS (/api/tts?v=charon, locked male voice "Charon")
 *   2. High-quality Apple / Microsoft Edge Natural male-only local fallback
 *   3. Quiet onUnavailable callback (never plays female or robotic Google/eSpeak/SAPI voices)
 */
export function playGuide(text: string, options?: PlayGuideOptions): () => void {
  activeStop?.();

  const normalized = normalizeCue(text);
  let stopped = false;
  let speaking = false;
  let activeAudio: HTMLAudioElement | null = null;
  let audioTracked = false;
  let voicesTimer: number | undefined;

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
    } catch {
      // Ignore cleanup errors on detached audio elements.
    }
  }

  function speakWithMaleVoice(voices: SpeechSynthesisVoice[]) {
    if (stopped || typeof window === "undefined" || !window.speechSynthesis) return;
    const chosen = pickNaturalLocalVoice(voices);
    if (!chosen) {
      options?.onUnavailable?.();
      return;
    }
    const real = voices.find((v) => v.voiceURI === chosen.voiceURI);
    if (!real) {
      options?.onUnavailable?.();
      return;
    }
    const utterance = new SpeechSynthesisUtterance(formatForSpeech(normalized));
    utterance.voice = real;
    utterance.lang = real.lang;
    utterance.rate = 0.96;
    utterance.onend = utterance.onerror = () => {
      speaking = false;
    };
    speaking = true;
    window.speechSynthesis.speak(utterance);
  }

  function synthesizeFallback() {
    if (stopped) return;
    if (typeof window === "undefined" || !window.speechSynthesis) {
      options?.onUnavailable?.();
      return;
    }
    const synth = window.speechSynthesis;
    const current = synth.getVoices();
    if (current.length > 0) {
      speakWithMaleVoice(current);
      return;
    }
    let settled = false;
    const finish = () => {
      if (settled || stopped) return;
      settled = true;
      synth.removeEventListener?.("voiceschanged", finish);
      if (voicesTimer !== undefined) {
        window.clearTimeout(voicesTimer);
        voicesTimer = undefined;
      }
      speakWithMaleVoice(synth.getVoices());
    };
    synth.addEventListener?.("voiceschanged", finish);
    voicesTimer = window.setTimeout(finish, VOICES_WAIT_MS);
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
      onFail();
    };
    void audio.play().catch(() => {
      if (activeAudio === audio) {
        releaseAudioElement(audio);
        activeAudio = null;
      }
      onFail();
    });
  }

  if (normalized && process.env.NEXT_PUBLIC_TTS_ENABLED === "true" && typeof fetch === "function") {
    void fetchTtsUrl(normalized).then((url) => {
      if (stopped) return;
      if (url) {
        playUrl(url, synthesizeFallback);
      } else {
        synthesizeFallback();
      }
    });
  } else {
    synthesizeFallback();
  }

  const stop = () => {
    if (stopped) return;
    stopped = true;
    if (activeStop === stop) activeStop = null;
    if (voicesTimer !== undefined && typeof window !== "undefined") {
      window.clearTimeout(voicesTimer);
      voicesTimer = undefined;
    }
    releaseAudioElement(activeAudio);
    activeAudio = null;
    if (typeof window !== "undefined" && window.speechSynthesis) {
      if (speaking || window.speechSynthesis.speaking || window.speechSynthesis.pending) {
        speaking = false;
        window.speechSynthesis.cancel();
      }
    }
  };

  activeStop = stop;
  return stop;
}
