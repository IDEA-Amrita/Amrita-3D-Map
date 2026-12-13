/**
 * Tiny spring-physics kit (no dependencies) for gestures that CSS easing cannot express: anything that has to
 * start from the finger's current position and *velocity*, like flicking the bottom sheet.
 *
 * Springs are specified the way Apple/SwiftUI does it: `response` (seconds, roughly the period of one
 * oscillation, i.e. how quickly it moves) and `dampingRatio` (1 = no overshoot, < 1 = a little bounce).
 */

export interface SpringSpec {
  /** Seconds. Smaller = stiffer, faster. */
  response: number;
  /** 1 = critically damped (no overshoot). 0.8-0.9 feels like iOS sheets. */
  dampingRatio: number;
  /** kg-ish; only matters relative to stiffness. */
  mass?: number;
}

export const SPRINGS = {
  /** iOS sheet: quick, settles without visible bounce. */
  sheet: { response: 0.42, dampingRatio: 0.86 },
  /** Release after a flick: same feel, a touch looser so momentum reads. */
  flick: { response: 0.46, dampingRatio: 0.8 },
} satisfies Record<string, SpringSpec>;

function coefficients({ response, dampingRatio, mass = 1 }: SpringSpec) {
  const stiffness = Math.pow((2 * Math.PI) / response, 2) * mass;
  const damping = (4 * Math.PI * dampingRatio * mass) / response;
  return { stiffness, damping, mass };
}

interface AnimateOptions {
  from: number;
  to: number;
  /** Units per second, e.g. px/s from the gesture. */
  velocity?: number;
  spring: SpringSpec;
  onUpdate: (value: number) => void;
  onRest?: () => void;
  /** Stop when both position and speed are within these. */
  restDelta?: number;
  restSpeed?: number;
}

/**
 * Runs a damped spring from `from` to `to` on requestAnimationFrame and returns a cancel function. Integrates
 * with fixed 1/240 s sub-steps (semi-implicit Euler), so it stays stable and identical on 60 Hz and 120 Hz screens.
 */
export function animateSpring({
  from,
  to,
  velocity = 0,
  spring,
  onUpdate,
  onRest,
  restDelta = 0.4,
  restSpeed = 6,
}: AnimateOptions): () => void {
  const { stiffness, damping, mass } = coefficients(spring);
  const STEP = 1 / 240;
  let x = from;
  let v = velocity;
  let last = performance.now();
  let acc = 0;
  let raf = 0;
  let cancelled = false;

  const frame = (now: number) => {
    if (cancelled) {
      return;
    }
    // Clamp long gaps (tab hidden, slow frame) so the spring never "explodes".
    acc += Math.min(0.064, (now - last) / 1000);
    last = now;
    while (acc >= STEP) {
      const force = -stiffness * (x - to) - damping * v;
      v += (force / mass) * STEP;
      x += v * STEP;
      acc -= STEP;
    }
    if (Math.abs(x - to) < restDelta && Math.abs(v) < restSpeed) {
      onUpdate(to);
      onRest?.();
      return;
    }
    onUpdate(x);
    raf = requestAnimationFrame(frame);
  };

  raf = requestAnimationFrame(frame);
  return () => {
    cancelled = true;
    cancelAnimationFrame(raf);
  };
}

/**
 * iOS rubber-banding: past a limit, movement is resisted more the further you pull.
 * `overflow` is how far past the edge the finger is; `dimension` is the size that caps the stretch.
 */
export function rubberband(overflow: number, dimension: number, constant = 0.55): number {
  if (overflow <= 0) {
    return 0;
  }
  return (1 - 1 / ((overflow * constant) / dimension + 1)) * dimension;
}

/**
 * Where a flick would come to rest if it decelerated naturally, as UIScrollView does.
 * `velocity` in units/s; `decelerationRate` 0.998 = normal, 0.99 = fast.
 */
export function projectMomentum(velocity: number, decelerationRate = 0.99): number {
  return ((velocity / 1000) * decelerationRate) / (1 - decelerationRate);
}

/** Tracks recent pointer samples and reports release velocity in units/s (ignores stale samples). */
export class VelocityTracker {
  private samples: { t: number; v: number }[] = [];

  reset() {
    this.samples = [];
  }

  add(value: number, t = performance.now()) {
    this.samples.push({ t, v: value });
    // Keep only the last ~100 ms: release velocity should reflect the end of the gesture.
    while (this.samples.length > 2 && t - this.samples[0].t > 100) {
      this.samples.shift();
    }
  }

  velocity(now = performance.now()): number {
    const s = this.samples;
    if (s.length < 2) {
      return 0;
    }
    const first = s[0];
    const lastSample = s[s.length - 1];
    // A finger that stopped before lifting has no momentum.
    if (now - lastSample.t > 80) {
      return 0;
    }
    const dt = (lastSample.t - first.t) / 1000;
    return dt > 0 ? (lastSample.v - first.v) / dt : 0;
  }
}
