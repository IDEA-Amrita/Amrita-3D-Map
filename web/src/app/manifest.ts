import type { MetadataRoute } from "next";
import { PAGE_TONE } from "@/lib/pageTone";

export const dynamic = "force-static";

/** Added to the home screen, the map opens with no browser bars at all. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Amrita Campus 3D Map",
    short_name: "Amrita Map",
    start_url: "/",
    // browsers without full screen (iPhone) fall back to standalone
    display: "fullscreen",
    background_color: PAGE_TONE.loading,
    theme_color: PAGE_TONE.loading,
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/apple-icon.png", sizes: "180x180", type: "image/png" },
    ],
  };
}
