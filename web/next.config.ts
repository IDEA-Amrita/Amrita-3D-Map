import type { NextConfig } from "next";

// Preserve the static map unless a private Gemini Live server is configured.
const realtime = !!(process.env.GEMINI_API_KEY && process.env.VOICE_ACCESS_CODE);
const nextConfig: NextConfig = {
  output: realtime ? undefined : "export",
  env: { NEXT_PUBLIC_VOICE_ENABLED: String(realtime) },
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
