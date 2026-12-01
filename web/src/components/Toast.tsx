"use client";

import { useEffect } from "react";
import { PANEL_SHADOW, panelCls } from "@/lib/ui";

export interface ToastMessage {
  id: number;
  text: string;
  tone?: "info" | "warn";
}

interface ToastProps {
  toast: ToastMessage | null;
  isNight: boolean;
  onDone: () => void;
}

/** Transient confirmation ("Link copied") that is also announced to screen readers. */
export default function Toast({ toast, isNight, onDone }: ToastProps) {
  useEffect(() => {
    if (!toast) {
      return;
    }
    const id = window.setTimeout(onDone, 3200);
    return () => window.clearTimeout(id);
  }, [toast, onDone]);

  return (
    <div className="pointer-events-none fixed inset-x-0 top-[11rem] z-50 flex justify-center px-3 md:top-auto md:bottom-6" role="status" aria-live="polite">
      {toast && (
        <div
          key={toast.id}
          className={`animate-panel-in pointer-events-auto max-w-sm rounded-2xl border px-4 py-2.5 text-sm font-medium backdrop-blur-md ${PANEL_SHADOW} ${
            toast.tone === "warn"
              ? isNight
                ? "border-amber-300/30 bg-amber-950/90 text-amber-100"
                : "border-amber-700/25 bg-amber-50/95 text-amber-950"
              : panelCls(isNight)
          }`}
        >
          {toast.text}
        </div>
      )}
    </div>
  );
}
