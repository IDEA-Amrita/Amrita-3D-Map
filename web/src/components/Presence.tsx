"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

interface PresenceProps {
  show: boolean;
  /** How long the exit animation runs before the content is unmounted. */
  exitMs?: number;
  /** Receives `leaving` so the content can swap its enter class for an exit class. */
  children: (leaving: boolean) => ReactNode;
}

/**
 * Keeps content mounted while its exit animation plays. While `show` is true it renders `children(false)`;
 * once `show` turns false it keeps rendering the last version (so it still has its data) as `children(true)`
 * for `exitMs`, then unmounts. Reduced-motion users get an instant unmount.
 */
export default function Presence({ show, exitMs = 180, children }: PresenceProps) {
  const [mounted, setMounted] = useState(show);
  const lastRender = useRef(children);

  if (show) {
    if (!mounted) {
      setMounted(true);
    }
  }

  useEffect(() => {
    if (show) {
      lastRender.current = children;
    }
  });

  useEffect(() => {
    if (show || !mounted) {
      return;
    }
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const id = window.setTimeout(() => setMounted(false), reduced ? 0 : exitMs);
    return () => window.clearTimeout(id);
  }, [show, mounted, exitMs]);

  if (!mounted && !show) {
    return null;
  }
  // Deliberate: after `show` flips to false the parent's props are already gone, so the exit pass has to
  // replay the last render function captured while it was still shown.
  // eslint-disable-next-line react-hooks/refs
  return <>{show ? children(false) : lastRender.current(true)}</>;
}
