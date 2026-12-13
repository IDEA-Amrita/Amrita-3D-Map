"use client";

import { useEffect } from "react";

/** How far (px) a magnetic control leans toward the pointer at most. */
const MAGNET_MAX = 4;
/** Fraction of the pointer's offset from centre that a magnetic control follows. */
const MAGNET_PULL = 0.16;
/** Max tilt (deg) of a glass card toward the pointer: depth you notice, not motion you watch. */
const TILT_X = 1.6;
const TILT_Y = 2.2;

/** Start the hover wave on `el`, spreading from the given point (see .hover-glow in globals.css). */
function startWave(el: HTMLElement, clientX: number, clientY: number) {
  const r = el.getBoundingClientRect();
  if (r.width === 0 || r.height === 0) {
    return;
  }
  el.style.setProperty("--wx", `${(((clientX - r.left) / r.width) * 100).toFixed(1)}%`);
  el.style.setProperty("--wy", `${(((clientY - r.top) / r.height) * 100).toFixed(1)}%`);
  // Alternate between two identically-defined animations so a new hover always restarts the wave, without
  // forcing a reflow.
  if (el.classList.contains("wave-a")) {
    el.classList.replace("wave-a", "wave-b");
  } else {
    el.classList.remove("wave-b");
    el.classList.add("wave-a");
  }
}

function waveTarget(target: EventTarget | null): HTMLElement | null {
  const el = target instanceof Element ? (target.closest(".hover-glow") as HTMLElement | null) : null;
  if (!el || (el as HTMLButtonElement).disabled) {
    return null;
  }
  return el;
}

/**
 * Hover/press wave for every pointer type, plus pointer-driven depth for mouse/trackpad users.
 * Everything is a no-op with reduced motion.
 *  - `.hover-glow` controls: a wave of light spreads from where the pointer entered (or the finger pressed)
 *    and is gone in under a second; it finishes on its own even if the pointer leaves or the finger lifts.
 *  - `.magnetic` controls lean a few px toward the cursor and spring back when it leaves.
 *  - `.glass-tilt` cards tilt in 3D toward the cursor and a specular highlight follows it.
 *  - `[data-parallax-root]` receives -1..1 pointer coordinates for layered parallax (loading screen).
 *
 * One passive pointermove listener, coalesced to a single requestAnimationFrame. Each frame reads at most two
 * rects and then writes CSS custom properties on just the elements involved (never on <html>, which would
 * restyle the whole page). All movement is translate/transform only, so it stays on the compositor.
 */
export default function PointerEffects() {
  useEffect(() => {
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)");
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (reduceMotion.matches) {
      return;
    }

    // --- Wave (all pointer types) ---
    const onOver = (e: PointerEvent) => {
      // Touch "hovers" on tap; touch gets its wave from pointerdown instead.
      if (e.pointerType === "touch") {
        return;
      }
      const el = waveTarget(e.target);
      // Only when entering from outside, not when moving between the icon and label inside it.
      if (!el || (e.relatedTarget instanceof Node && el.contains(e.relatedTarget))) {
        return;
      }
      startWave(el, e.clientX, e.clientY);
    };
    const onDown = (e: PointerEvent) => {
      const el = waveTarget(e.target);
      if (el) {
        startWave(el, e.clientX, e.clientY);
      }
    };
    const onWaveEnd = (e: AnimationEvent) => {
      if ((e.animationName === "wave-a" || e.animationName === "wave-b") && e.target instanceof HTMLElement) {
        e.target.classList.remove("wave-a", "wave-b");
      }
    };
    document.addEventListener("pointerover", onOver, { passive: true });
    document.addEventListener("pointerdown", onDown, { passive: true });
    document.addEventListener("animationend", onWaveEnd);
    const removeWave = () => {
      document.removeEventListener("pointerover", onOver);
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("animationend", onWaveEnd);
    };

    // --- Magnetic lean, glass tilt, parallax (mouse/trackpad only) ---
    if (!finePointer.matches) {
      return removeWave;
    }

    let raf = 0;
    let x = 0;
    let y = 0;
    let target: Element | null = null;
    let magnet: HTMLElement | null = null;
    let tilt: HTMLElement | null = null;

    const release = (el: HTMLElement | null, props: string[]) => {
      if (el) {
        for (const p of props) {
          el.style.removeProperty(p);
        }
      }
    };

    const frame = () => {
      raf = 0;

      const nextMagnet = (target?.closest(".magnetic") as HTMLElement | null) ?? null;
      if (nextMagnet !== magnet) {
        release(magnet, ["--mx", "--my"]);
        magnet = nextMagnet;
      }
      const nextTilt = (target?.closest(".glass-tilt") as HTMLElement | null) ?? null;
      if (nextTilt !== tilt) {
        release(tilt, ["--rx", "--ry", "--gx", "--gy"]);
        tilt = nextTilt;
      }

      // Reads first...
      const mRect = magnet?.getBoundingClientRect();
      const tRect = tilt?.getBoundingClientRect();

      // ...then writes.
      if (magnet && mRect) {
        const dx = (x - (mRect.left + mRect.width / 2)) * MAGNET_PULL;
        const dy = (y - (mRect.top + mRect.height / 2)) * MAGNET_PULL;
        magnet.style.setProperty("--mx", `${Math.max(-MAGNET_MAX, Math.min(MAGNET_MAX, dx)).toFixed(2)}px`);
        magnet.style.setProperty("--my", `${Math.max(-MAGNET_MAX, Math.min(MAGNET_MAX, dy)).toFixed(2)}px`);
      }
      if (tilt && tRect && tRect.width > 0 && tRect.height > 0) {
        const nx = (x - tRect.left) / tRect.width; // 0..1
        const ny = (y - tRect.top) / tRect.height;
        tilt.style.setProperty("--ry", `${((nx - 0.5) * 2 * TILT_Y).toFixed(3)}deg`);
        tilt.style.setProperty("--rx", `${((0.5 - ny) * 2 * TILT_X).toFixed(3)}deg`);
        tilt.style.setProperty("--gx", `${(nx * 100).toFixed(1)}%`);
        tilt.style.setProperty("--gy", `${(ny * 100).toFixed(1)}%`);
      }

      const roots = document.querySelectorAll<HTMLElement>("[data-parallax-root]");
      if (roots.length) {
        const px = ((x / window.innerWidth) * 2 - 1).toFixed(3);
        const py = ((y / window.innerHeight) * 2 - 1).toFixed(3);
        roots.forEach((r) => {
          r.style.setProperty("--plx", px);
          r.style.setProperty("--ply", py);
        });
      }
    };

    const onMove = (e: PointerEvent) => {
      if (e.pointerType !== "mouse" && e.pointerType !== "pen") {
        return;
      }
      x = e.clientX;
      y = e.clientY;
      target = e.target instanceof Element ? e.target : null;
      if (!raf) {
        raf = requestAnimationFrame(frame);
      }
    };

    const onLeave = () => {
      target = null;
      if (!raf) {
        raf = requestAnimationFrame(frame);
      }
    };

    document.addEventListener("pointermove", onMove, { passive: true });
    document.documentElement.addEventListener("pointerleave", onLeave);
    return () => {
      removeWave();
      document.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      cancelAnimationFrame(raf);
      release(magnet, ["--mx", "--my"]);
      release(tilt, ["--rx", "--ry", "--gx", "--gy"]);
    };
  }, []);

  return null;
}
