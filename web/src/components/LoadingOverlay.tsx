"use client";

import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "@/lib/ui";
import FeedbackLink from "./FeedbackLink";

interface LoadingOverlayProps {
  progress: number;
  ready: boolean;
  isNight?: boolean;
  onRevealStart?: () => void;
}

type RevealPhase = "loading" | "exiting" | "done";

const CONTROL_TIPS = [
  "TIP: Drag to pan · Right-drag to orbit · Scroll to zoom",
  "TIP: Use arrow keys or WASD to glide across Ettimadai campus",
  "TIP: Click any building for info & walking directions",
] as const;

/** Time since page load before the art may leave. */
const MIN_SHOWN_MS = 2200;

function getMilestoneLabel(pct: number, ready: boolean): string {
  if (ready) {
    return "Ready";
  }
  if (pct < 28) {
    return "Loading campus data";
  }
  if (pct < 55) {
    return "Fetching 3D terrain";
  }
  if (pct < 85) {
    return "Placing campus landmarks";
  }
  if (pct < 100) {
    return "Populating trees & lights";
  }
  return "Preparing 3D scene";
}

export default function LoadingOverlay({
  progress,
  ready,
  isNight = false,
  onRevealStart,
}: LoadingOverlayProps) {
  const [phase, setPhase] = useState<RevealPhase>("loading");
  const [tipIndex, setTipIndex] = useState(0);
  const reducedMotion = useReducedMotion();
  const onRevealStartRef = useRef(onRevealStart);

  useEffect(() => {
    onRevealStartRef.current = onRevealStart;
  }, [onRevealStart]);

  useEffect(() => {
    if (!ready) {
      return;
    }
    const holdMs = reducedMotion ? 0 : Math.max(250, MIN_SHOWN_MS - performance.now());
    const exitMs = reducedMotion ? 40 : 540;

    let doneTimer: number | undefined;
    const holdTimer = window.setTimeout(() => {
      setPhase("exiting");
      onRevealStartRef.current?.();
      doneTimer = window.setTimeout(() => {
        setPhase("done");
      }, exitMs);
    }, holdMs);

    return () => {
      window.clearTimeout(holdTimer);
      if (doneTimer !== undefined) {
        window.clearTimeout(doneTimer);
      }
    };
  }, [ready, reducedMotion]);

  useEffect(() => {
    if (phase !== "loading" || reducedMotion) {
      return;
    }
    const intervalId = window.setInterval(() => {
      setTipIndex((prev) => (prev + 1) % CONTROL_TIPS.length);
    }, 3800);
    return () => window.clearInterval(intervalId);
  }, [phase, reducedMotion]);

  if (phase === "done") {
    return null;
  }

  const displayPct = ready ? 100 : Math.max(0, Math.min(100, Math.round(progress)));
  const isExiting = phase === "exiting";
  const statusLabel = getMilestoneLabel(displayPct, ready);

  return (
    <div
      aria-live="polite"
      aria-hidden={isExiting}
      inert={isExiting}
      data-parallax-root
      className={`fixed inset-0 z-50 flex flex-col items-center px-4 pb-[calc(env(safe-area-inset-bottom)+4.25rem)] pt-[6vh] ${
        isExiting ? "pointer-events-none" : ""
      }`}
    >
      {/* Golden-hour art of the campus, rendered from the map's own model, with a slow push-in */}
      <div
        aria-hidden="true"
        className="absolute inset-0 overflow-hidden bg-[#2b1a1f]"
        style={{
          opacity: isExiting ? 0 : 1,
          transition: "opacity 700ms cubic-bezier(0.23, 1, 0.32, 1)",
        }}
      >
        <picture>
          <source media="(orientation: portrait)" srcSet="/images/loading-tall.webp" />
          <img
            src="/images/loading-wide.webp"
            alt=""
            fetchPriority="high"
            className={`absolute inset-0 h-full w-full select-none object-cover ${reducedMotion ? "" : "loading-art"}`}
            style={{ filter: isNight ? "brightness(0.42) saturate(0.7) hue-rotate(-12deg)" : undefined }}
          />
        </picture>
        {/* Keep the title, progress and feedback prompt legible against the campus artwork. */}
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(180deg, rgba(18,14,34,0.58) 0%, rgba(18,14,34,0.20) 22%, rgba(20,6,12,0) 34%, rgba(20,6,12,0) min(68%, calc(100% - 225px)), rgba(34,4,16,0.68) 85%, rgba(34,4,16,0.90) 100%)",
          }}
        />
      </div>

      <div
        className="relative z-10 flex h-full w-full max-w-[440px] flex-col px-2 text-center"
        style={{
          opacity: isExiting ? 0 : 1,
          transform: isExiting ? "translate3d(0, -12px, 0)" : "translate3d(0, 0, 0)",
          textShadow: "0 1px 14px rgba(14, 2, 8, 0.6)",
          transition:
            "opacity 380ms cubic-bezier(0.23, 1, 0.32, 1), transform 380ms cubic-bezier(0.23, 1, 0.32, 1)",
        }}
      >
        {/* Official Amrita Vishwa Vidyapeetham vector logotype (white reverse variant) */}
        <div className="pt-1 pb-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src="/images/amrita-logo.svg"
            alt="Amrita Vishwa Vidyapeetham"
            width={244}
            height={55}
            className="mx-auto h-[50px] sm:h-[54px] w-auto select-none"
            style={{ filter: "brightness(0) invert(1)" }}
          />
        </div>

        <div className="my-2 h-px w-full bg-gradient-to-r from-transparent via-white/35 to-transparent" />

        {/* Institutional subtitle */}
        <h1 className="text-[14.5px] font-semibold tracking-[0.03em] text-white">
          Coimbatore Campus &middot; 3D Map
        </h1>
        <p className="mt-1 text-[12px] font-normal tracking-[0.01em] text-white/72">
          Ettimadai &middot; Interactive Campus Navigator
        </p>

        {/* Status milestone + slim hairline gradient progress bar */}
        <div
          role="progressbar"
          aria-label="Loading the campus"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={displayPct}
          className="mt-auto w-full"
        >
          <div className="mb-2 flex items-center justify-between gap-3">
            <span className="text-[12px] font-normal tracking-wide text-white/80">
              {statusLabel}
            </span>
            <span className="text-[12px] font-semibold tabular-nums text-[#F5D283]">
              {displayPct}%
            </span>
          </div>
          <div className="h-[3.5px] w-full overflow-hidden rounded-full bg-[#FFECD6]/18">
            <div
              className="h-full w-full origin-left rounded-full"
              style={{
                background: "linear-gradient(90deg, #E23B6B 0%, #EA9A4C 58%, #F6D88C 100%)",
                transform: `scaleX(${displayPct / 100})`,
                transition: "transform 280ms cubic-bezier(0.23, 1, 0.32, 1)",
              }}
            />
          </div>
        </div>
        <p className="mt-2 text-[13px] text-white sm:text-sm">
          Have feedback or suggestions?{" "}
          <FeedbackLink className="inline-block rounded px-1 py-2 font-semibold text-[#F6D88C] underline underline-offset-4 hover:text-white focus-visible:outline-2 focus-visible:outline-white">
            Click here<span className="sr-only"> to share feedback</span>
          </FeedbackLink>
        </p>
        <p className="mt-0.5 text-[12px] text-white/80">
          Built at iDEA &middot;{" "}
          <a
            href="/makers"
            target="_blank"
            rel="noopener noreferrer"
            className="rounded px-1 py-1 font-medium text-white underline underline-offset-4 hover:text-[#F6D88C] focus-visible:outline-2 focus-visible:outline-white"
          >
            Meet the Makers<span className="sr-only"> (opens in a new tab)</span>
          </a>
        </p>
      </div>

      {/* Floating control tip */}
      <p
        className="fixed inset-x-0 bottom-[calc(env(safe-area-inset-bottom)+1.75rem)] z-10 px-5 text-center text-[11.5px] sm:text-[12px] font-normal tracking-[0.01em] text-white/85"
        style={{
          textShadow: "0 1px 10px rgba(10, 2, 6, 0.65)",
          opacity: isExiting ? 0 : 1,
          transform: isExiting ? "translate3d(0, 4px, 0)" : "translate3d(0, 0, 0)",
          transition:
            "opacity 300ms cubic-bezier(0.23, 1, 0.32, 1), transform 300ms cubic-bezier(0.23, 1, 0.32, 1)",
        }}
      >
        {CONTROL_TIPS[tipIndex]}
      </p>
    </div>
  );
}
