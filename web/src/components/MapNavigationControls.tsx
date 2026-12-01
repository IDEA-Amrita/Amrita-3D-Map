"use client";

import { useEffect, type RefObject } from "react";
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Home,
  Minus,
  Navigation,
  Plus,
  RotateCcw,
  RotateCw,
} from "lucide-react";

export interface CameraNavInput {
  panForward: number;
  panRight: number;
  rotateLeft: number;
  zoomDelta: number;
  stepZoomTotal: number;
  alignNorthNonce: number;
}

export type ContinuousNavField = "panForward" | "panRight" | "rotateLeft" | "zoomDelta";

export function createCameraNavInput(): CameraNavInput {
  return {
    panForward: 0,
    panRight: 0,
    rotateLeft: 0,
    zoomDelta: 0,
    stepZoomTotal: 0,
    alignNorthNonce: 0,
  };
}

interface MapNavigationControlsProps {
  compassNeedleRef: RefObject<HTMLDivElement | null>;
  isNight: boolean;
  hideOnMobile?: boolean;
  onHoldStart: (field: ContinuousNavField, value: number) => void;
  onHoldEnd: (field: ContinuousNavField, value: number) => void;
  onClearAll: () => void;
  onStepZoom: (delta: number) => void;
  onAlignNorth: () => void;
  onResetView?: () => void;
}

export default function MapNavigationControls({
  compassNeedleRef,
  isNight,
  hideOnMobile = false,
  onHoldStart,
  onHoldEnd,
  onClearAll,
  onStepZoom,
  onAlignNorth,
  onResetView,
}: MapNavigationControlsProps) {
  useEffect(() => {
    window.addEventListener("blur", onClearAll);
    window.addEventListener("pointerup", onClearAll);
    window.addEventListener("pointercancel", onClearAll);
    return () => {
      window.removeEventListener("blur", onClearAll);
      window.removeEventListener("pointerup", onClearAll);
      window.removeEventListener("pointercancel", onClearAll);
    };
  }, [onClearAll]);

  const shellCls = isNight
    ? "border-slate-300/15 bg-slate-900/86 text-slate-100"
    : "border-slate-900/12 bg-[#FAFBF9]/90 text-slate-800";

  const btnCls = `flex h-10 w-10 touch-none sm:h-8 sm:w-8 items-center justify-center rounded-lg transition-all duration-100 select-none active:scale-95 active:bg-[#1D5C63] active:text-white focus-visible:outline-2 focus-visible:outline-[#1D5C63] ${
    isNight
      ? "text-slate-200 hover:bg-slate-800 hover:text-white"
      : "text-slate-700 hover:bg-slate-900/8 hover:text-slate-950"
  }`;

  return (
    <aside
      aria-label="Map movement controls"
      className={`fixed right-3 bottom-4 z-20 flex-col items-end gap-1.5 ${
        hideOnMobile ? "hidden md:flex" : "flex"
      }`}
    >
      {/* 4-way hold-to-pan directional pad with live North compass center */}
      <div
        className={`grid grid-cols-3 grid-rows-3 gap-0.5 rounded-2xl max-md:grid-cols-1 max-md:grid-rows-1 border p-1 shadow-[0_10px_28px_-8px_rgba(15,23,42,0.22)] backdrop-blur-md ${shellCls}`}
      >
        <div className="max-md:hidden" />
        <button
          type="button"
          aria-label="Pan forward"
          title="Move forward (W or Up Arrow)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("panForward", 1);
          }}
          onPointerUp={() => onHoldEnd("panForward", 1)}
          onPointerLeave={() => onHoldEnd("panForward", 1)}
          onPointerCancel={() => onHoldEnd("panForward", 1)}
          className={`${btnCls} max-md:hidden`}
        >
          <ChevronUp className="h-4 w-4" />
        </button>
        <div className="max-md:hidden" />

        <button
          type="button"
          aria-label="Pan left"
          title="Move left (A or Left Arrow)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("panRight", -1);
          }}
          onPointerUp={() => onHoldEnd("panRight", -1)}
          onPointerLeave={() => onHoldEnd("panRight", -1)}
          onPointerCancel={() => onHoldEnd("panRight", -1)}
          className={`${btnCls} max-md:hidden`}
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button
          type="button"
          aria-label="Align camera North"
          title="Face North (click)"
          onClick={onAlignNorth}
          className={`flex h-10 w-10 items-center justify-center rounded-lg transition-colors focus-visible:outline-2 focus-visible:outline-[#1D5C63] md:h-7 md:w-7 ${
            isNight
              ? "bg-slate-800/80 text-teal-300 hover:bg-slate-700"
              : "bg-slate-900/5 text-[#1D5C63] hover:bg-slate-900/10"
          }`}
        >
          <div
            ref={compassNeedleRef}
            className="flex items-center justify-center transition-transform duration-75 will-change-transform"
          >
            <Navigation className="h-3.5 w-3.5 fill-current" />
          </div>
        </button>
        <button
          type="button"
          aria-label="Pan right"
          title="Move right (D or Right Arrow)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("panRight", 1);
          }}
          onPointerUp={() => onHoldEnd("panRight", 1)}
          onPointerLeave={() => onHoldEnd("panRight", 1)}
          onPointerCancel={() => onHoldEnd("panRight", 1)}
          className={`${btnCls} max-md:hidden`}
        >
          <ChevronRight className="h-4 w-4" />
        </button>

        <div className="max-md:hidden" />
        <button
          type="button"
          aria-label="Pan backward"
          title="Move backward (S or Down Arrow)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("panForward", -1);
          }}
          onPointerUp={() => onHoldEnd("panForward", -1)}
          onPointerLeave={() => onHoldEnd("panForward", -1)}
          onPointerCancel={() => onHoldEnd("panForward", -1)}
          className={`${btnCls} max-md:hidden`}
        >
          <ChevronDown className="h-4 w-4" />
        </button>
        <div className="max-md:hidden" />
      </div>

      {onResetView && (
        <button
          type="button"
          aria-label="Reset view to the whole campus"
          title="Reset view"
          onClick={onResetView}
          className={`flex h-10 items-center gap-1.5 rounded-xl border px-3 text-[0.8125rem] font-medium shadow-[0_10px_28px_-8px_rgba(15,23,42,0.22)] backdrop-blur-md transition-all duration-150 active:scale-[0.97] focus-visible:outline-2 focus-visible:outline-[#1D5C63] sm:h-9 ${shellCls}`}
        >
          <Home className="h-4 w-4" />
          <span className="max-md:sr-only">Reset view</span>
        </button>
      )}

      {/* Rotate + Zoom compact row */}
      <div
        className={`flex items-center gap-0.5 rounded-xl border p-1 shadow-[0_10px_28px_-8px_rgba(15,23,42,0.22)] backdrop-blur-md ${shellCls}`}
      >
        <button
          type="button"
          aria-label="Rotate camera left"
          title="Rotate left (Q or Shift+Left)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("rotateLeft", 1);
          }}
          onPointerUp={() => onHoldEnd("rotateLeft", 1)}
          onPointerLeave={() => onHoldEnd("rotateLeft", 1)}
          onPointerCancel={() => onHoldEnd("rotateLeft", 1)}
          className={`${btnCls} max-md:hidden`}
        >
          <RotateCcw className="h-4 w-4" />
        </button>
        <button
          type="button"
          aria-label="Rotate camera right"
          title="Rotate right (E or Shift+Right)"
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("rotateLeft", -1);
          }}
          onPointerUp={() => onHoldEnd("rotateLeft", -1)}
          onPointerLeave={() => onHoldEnd("rotateLeft", -1)}
          onPointerCancel={() => onHoldEnd("rotateLeft", -1)}
          className={`${btnCls} max-md:hidden`}
        >
          <RotateCw className="h-4 w-4" />
        </button>
        <div
          className={`mx-0.5 h-4 w-px max-md:hidden ${
            isNight ? "bg-slate-300/15" : "bg-slate-900/12"
          }`}
        />
        <button
          type="button"
          aria-label="Zoom out"
          title="Zoom out (-)"
          onClick={() => onStepZoom(-1)}
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("zoomDelta", -1);
          }}
          onPointerUp={() => onHoldEnd("zoomDelta", -1)}
          onPointerLeave={() => onHoldEnd("zoomDelta", -1)}
          onPointerCancel={() => onHoldEnd("zoomDelta", -1)}
          className={btnCls}
        >
          <Minus className="h-4 w-4" />
        </button>
        <button
          type="button"
          aria-label="Zoom in"
          title="Zoom in (+)"
          onClick={() => onStepZoom(1)}
          onPointerDown={(e) => {
            e.preventDefault();
            onHoldStart("zoomDelta", 1);
          }}
          onPointerUp={() => onHoldEnd("zoomDelta", 1)}
          onPointerLeave={() => onHoldEnd("zoomDelta", 1)}
          onPointerCancel={() => onHoldEnd("zoomDelta", 1)}
          className={btnCls}
        >
          <Plus className="h-4 w-4" />
        </button>
      </div>
    </aside>
  );
}
