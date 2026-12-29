/**
 * Geographic helpers shared with the Python pipeline (`pipeline/config.py`).
 *
 * Local Three.js space: +X = East (m), +Z = South (m), Y = up, centred on the campus ORIGIN.
 * The projection is the same equirectangular approximation the pipeline uses, so a GPS fix lands on
 * the same spot as the baked buildings.
 */

export const EARTH_RADIUS_M = 6378137.0;
export const DEFAULT_ORIGIN: [number, number] = [10.9027, 76.9006];

const DEG = Math.PI / 180;

export function latLonToLocal(
  lat: number,
  lon: number,
  origin: [number, number] = DEFAULT_ORIGIN,
): { x: number; z: number } {
  const [oLat, oLon] = origin;
  const x = (lon - oLon) * DEG * EARTH_RADIUS_M * Math.cos(oLat * DEG);
  const z = -(lat - oLat) * DEG * EARTH_RADIUS_M;
  return { x, z };
}

export function localToLatLon(
  x: number,
  z: number,
  origin: [number, number] = DEFAULT_ORIGIN,
): [number, number] {
  const [oLat, oLon] = origin;
  const lat = oLat - z / EARTH_RADIUS_M / DEG;
  const lon = oLon + x / (EARTH_RADIUS_M * Math.cos(oLat * DEG)) / DEG;
  return [lat, lon];
}

/** bbox is [minLat, minLon, maxLat, maxLon] (campus_meta.json). */
export function isInsideBbox(
  lat: number,
  lon: number,
  bbox: [number, number, number, number],
  marginDeg = 0,
): boolean {
  const [minLat, minLon, maxLat, maxLon] = bbox;
  return (
    lat >= minLat - marginDeg &&
    lat <= maxLat + marginDeg &&
    lon >= minLon - marginDeg &&
    lon <= maxLon + marginDeg
  );
}

/** Average walking pace used for human-friendly estimates (~4.7 km/h). */
export const WALK_SPEED_MPS = 1.3;

export function formatWalkMinutes(seconds: number): string {
  if (seconds < 45) {
    return "< 1 min";
  }
  return `${Math.max(1, Math.round(seconds / 60))} min`;
}

export function formatMeters(meters: number): string {
  if (meters >= 1000) {
    return `${(meters / 1000).toFixed(1)} km`;
  }
  if (meters >= 100) {
    return `${Math.round(meters / 10) * 10} m`;
  }
  return `${Math.max(1, Math.round(meters))} m`;
}

/** Keep the same rounding as the map badges, but speak the unit in full. */
export function walkingDistance(meters: number): string {
  const [amount, unit] = formatMeters(meters).split(" ");
  const value = Number(amount);
  return `${value} ${unit === "km" ? "kilometer" : "meter"}${value === 1 ? "" : "s"}`;
}
