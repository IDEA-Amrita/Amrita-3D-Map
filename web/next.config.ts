import type { NextConfig } from "next";

// Preserve the static map unless at least one AI provider env var is configured.
const hasGemini = Boolean(process.env.GEMINI_API_KEY);
const hasTripProvider = Boolean(
  process.env.OPENROUTER_API_KEY ||
    process.env.GEMINI_API_KEY ||
    process.env.GROQ_API_KEY ||
    process.env.CEREBRAS_API_KEY,
);
const realtime = Boolean(process.env.GEMINI_API_KEY && process.env.VOICE_ACCESS_CODE);
const nextConfig: NextConfig = {
  output: hasTripProvider ? undefined : "export",
  env: {
    NEXT_PUBLIC_VOICE_ENABLED: String(realtime),
    NEXT_PUBLIC_AI_CHAT_ENABLED: String(hasGemini),
    NEXT_PUBLIC_AI_TRIP_ENABLED: String(hasTripProvider),
    NEXT_PUBLIC_TTS_ENABLED: String(hasGemini),
  },
  images: {
    unoptimized: true,
  },
  turbopack: {
    rules: {
      "globals.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
