/** Time only consecutive camera frames. Idle gaps must never count as slow frames. */
export function createMotionSampler() {
  let elapsed = 0;
  let frames = 0;
  let fastSeconds = 0;

  return (seconds: number): -1 | 0 | 1 => {
    if (seconds <= 0 || seconds > 0.5) {
      elapsed = frames = fastSeconds = 0;
      return 0;
    }
    elapsed += seconds;
    frames++;
    if (elapsed < 0.8 || frames < 5) return 0;
    const fps = frames / elapsed;
    fastSeconds = fps >= 50 ? fastSeconds + elapsed : 0;
    elapsed = frames = 0;

    // Drop quickly during a sustained slowdown. Recover only after several fast windows.
    if (fps < 27) return -1;
    if (fastSeconds >= 8) {
      fastSeconds = 0;
      return 1;
    }
    return 0;
  };
}
