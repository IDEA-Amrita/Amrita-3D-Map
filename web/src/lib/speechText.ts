/**
 * Normalizes campus directions strictly for spoken TTS output (on-screen caption text stays untouched).
 */
export function formatForSpeech(text: string): string {
  return text
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/[\u2013\u2014]/g, ", ")
    .replace(/\bAB[-\s]?([1-4])\b/gi, "A B $1")
    .replace(/\bASB\b/g, "A S B")
    .replace(/\bCIR\b/g, "C I R")
    .replace(/\bIT\s+Canteen\b/gi, "I T Canteen")
    .replace(/\bMBA\b/g, "M B A")
    .replace(/\bSBI\b/g, "S B I")
    .replace(/\bATM\b/g, "A T M")
    .replace(/\bGPS\b/g, "G P S")
    .replace(/\s+/g, " ")
    .trim();
}
