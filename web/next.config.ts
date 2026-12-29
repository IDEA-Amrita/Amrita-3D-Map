import type { NextConfig } from "next";

// Preserve the static map unless Gemini server env vars are configured.
const hasGemini = Boolean(process.env.GEMINI_API_KEY);
const realtime = Boolean(process.env.GEMINI_API_KEY && process.env.VOICE_ACCESS_CODE);
const nextConfig: NextConfig = {
  output: hasGemini ? undefined : "export",
  env: {
    NEXT_PUBLIC_VOICE_ENABLED: String(realtime),
    NEXT_PUBLIC_AI_CHAT_ENABLED: String(hasGemini),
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
