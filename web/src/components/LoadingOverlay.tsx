"use client";

import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "@/lib/ui";

interface LoadingOverlayProps {
  progress: number;
  ready: boolean;
  isNight?: boolean;
  onRevealStart?: () => void;
}

type RevealPhase = "loading" | "exiting" | "done";

const CONTROL_TIPS = [
  "TIP: Drag to pan · Right-drag to orbit · Scroll to zoom · Ctrl + K to search",
  "TIP: Use arrow keys or WASD to glide across Ettimadai campus",
  "TIP: Click any building for info & walking directions",
] as const;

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
    const holdMs = reducedMotion ? 0 : 250;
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
      data-parallax-root
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center px-4 ${
        isExiting ? "pointer-events-none" : ""
      }`}
    >
      {/* Full-screen AM Maroon (#A3133F) gradient mesh over blurred 3D canvas */}
      <div
        aria-hidden="true"
        className="absolute inset-0 overflow-hidden"
        style={{
          background: isNight
            ? "linear-gradient(135deg, rgba(18, 4, 10, 0.94) 0%, rgba(56, 8, 25, 0.89) 46%, rgba(92, 12, 38, 0.84) 74%, rgba(16, 4, 9, 0.94) 100%)"
            : "linear-gradient(135deg, rgba(42, 5, 18, 0.87) 0%, rgba(108, 13, 45, 0.83) 44%, rgba(163, 19, 63, 0.79) 74%, rgba(44, 8, 22, 0.88) 100%)",
          backdropFilter: isExiting ? "blur(0px) saturate(1)" : "blur(22px) saturate(1.25)",
          WebkitBackdropFilter: isExiting ? "blur(0px) saturate(1)" : "blur(22px) saturate(1.25)",
          opacity: isExiting ? 0 : 1,
          transition:
            "backdrop-filter 500ms cubic-bezier(0.23, 1, 0.32, 1), -webkit-backdrop-filter 500ms cubic-bezier(0.23, 1, 0.32, 1), opacity 500ms cubic-bezier(0.23, 1, 0.32, 1)",
        }}
      >
        <div
          className="absolute -left-24 -top-24 h-[460px] w-[460px] rounded-full"
          style={{
            background:
              "radial-gradient(circle, rgba(212, 38, 92, 0.36) 0%, rgba(163, 19, 63, 0.10) 52%, transparent 72%)",
            // Far layer: drifts with the pointer (set by PointerEffects; 0 on touch / reduced motion).
            translate: "calc(var(--plx, 0) * 28px) calc(var(--ply, 0) * 22px)",
            transition: "translate 900ms var(--ease-smooth)",
          }}
        />
        <div
          className="absolute -bottom-28 -right-24 h-[480px] w-[480px] rounded-full"
          style={{
            background:
              "radial-gradient(circle, rgba(234, 180, 92, 0.24) 0%, rgba(208, 114, 58, 0.08) 54%, transparent 74%)",
            // Opposite drift reads as depth between the two glows.
            translate: "calc(var(--plx, 0) * -22px) calc(var(--ply, 0) * -18px)",
            transition: "translate 900ms var(--ease-smooth)",
          }}
        />
      </div>

      {/* Centered luminous glassmorphic card */}
      <div
        className="relative z-10 w-[90%] max-w-[400px] rounded-2xl px-8 py-9 text-center"
        style={{
          background:
            "linear-gradient(155deg, rgba(255, 248, 240, 0.16) 0%, rgba(163, 19, 63, 0.16) 56%, rgba(30, 4, 14, 0.34) 100%)",
          border: "1px solid rgba(255, 236, 214, 0.28)",
          boxShadow:
            "inset 0 1px 0 rgba(255, 246, 232, 0.38), 0 30px 68px -16px rgba(18, 2, 8, 0.62)",
          backdropFilter: "blur(24px) saturate(1.35)",
          WebkitBackdropFilter: "blur(24px) saturate(1.35)",
          opacity: isExiting ? 0 : 1,
          transform: isExiting
            ? "translate3d(0, -12px, 0) scale(0.985)"
            : "translate3d(0, 0, 0) scale(1)",
          // Near layer: a slight counter-shift against the glows.
          translate: "calc(var(--plx, 0) * -7px) calc(var(--ply, 0) * -5px)",
          transition:
            "opacity 380ms cubic-bezier(0.23, 1, 0.32, 1), transform 380ms cubic-bezier(0.23, 1, 0.32, 1), translate 700ms var(--ease-smooth)",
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

        {/* Hairline divider */}
        <div className="my-5 h-px w-full bg-gradient-to-r from-transparent via-white/25 to-transparent" />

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
          className="mt-6 w-full"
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
      </div>

      {/* Floating control tip */}
      <p
        className="fixed inset-x-0 bottom-7 z-10 px-5 text-center text-[11.5px] sm:text-[12px] font-normal tracking-[0.01em] text-white/85"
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
