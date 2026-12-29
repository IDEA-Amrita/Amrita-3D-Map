"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { Vector3 } from "three";
import { createMotionSampler } from "@/lib/motionSampler";

interface FrameSchedulerProps {
  ready: boolean;
  moving: boolean;
  animateMarkers: boolean;
  adaptive: boolean;
  onMotionChange: (moving: boolean) => void;
  onAdjust: (direction: -1 | 1) => void;
}

/** Only navigation runs at full speed. A static scene has no recurring frame requests. */
export default function FrameScheduler({
  ready, moving, animateMarkers, adaptive, onMotionChange, onAdjust,
}: FrameSchedulerProps) {
  const invalidate = useThree((state) => state.invalidate);
  const sample = useMemo(() => createMotionSampler(), []);
  const previous = useMemo(() => new Vector3(), []);
  const visibleSince = useRef(-Infinity);
  const settle = useRef<number | undefined>(undefined);

  useEffect(() => {
    invalidate();
    if (!animateMarkers || moving) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) invalidate();
    }, 1000 / 24);
    return () => window.clearInterval(timer);
  }, [animateMarkers, moving, invalidate]);

  useEffect(() => {
    const reset = () => {
      window.clearTimeout(settle.current);
      settle.current = undefined;
      sample(0);
      onMotionChange(false);
      if (!document.hidden) {
        visibleSince.current = performance.now();
        invalidate();
      }
    };
    document.addEventListener("visibilitychange", reset);
    return () => {
      window.clearTimeout(settle.current);
      document.removeEventListener("visibilitychange", reset);
      onMotionChange(false);
    };
  }, [invalidate, onMotionChange, sample]);

  useFrame(({ camera }, delta) => {
    // Orbit, pan, zoom, keyboard, tour and focus flights all move this camera.
    const changed = previous.distanceToSquared(camera.position) > 1e-7;
    previous.copy(camera.position);
    if (!ready || !changed || document.hidden) return;

    if (settle.current === undefined) {
      onMotionChange(true);
    } else {
      window.clearTimeout(settle.current);
      if (adaptive && performance.now() - visibleSince.current >= 3000) {
        const adjustment = sample(delta);
        if (adjustment) onAdjust(adjustment);
      }
    }
    settle.current = window.setTimeout(() => {
      settle.current = undefined;
      sample(0);
      onMotionChange(false);
      invalidate();
    }, 200);
  });
  return null;
}
