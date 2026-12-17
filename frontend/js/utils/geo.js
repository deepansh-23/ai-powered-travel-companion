/**
 * Geographic frontend formatting and bounds calculation utilities.
 * Distances are calculated by the backend; this utility only formats them (Section 50.2).
 */

export function formatDistance(meters) {
  if (meters === null || meters === undefined || isNaN(meters)) {
    return "";
  }
  const m = Math.round(Number(meters));
  if (m < 1000) {
    return `${m} m`;
  }
  const km = (m / 1000.0).toFixed(1);
  return `${km} km`;
}

/**
 * Great-circle (Haversine) distance in kilometres between two lat/lng points.
 * Returns null if any coordinate is missing or non-finite.
 */
export function haversineKm(lat1, lng1, lat2, lng2) {
  const a1 = Number(lat1);
  const o1 = Number(lng1);
  const a2 = Number(lat2);
  const o2 = Number(lng2);
  if (
    lat1 === null || lat1 === undefined || lat1 === "" ||
    lng1 === null || lng1 === undefined || lng1 === "" ||
    lat2 === null || lat2 === undefined || lat2 === "" ||
    lng2 === null || lng2 === undefined || lng2 === "" ||
    !Number.isFinite(a1) || !Number.isFinite(o1) ||
    !Number.isFinite(a2) || !Number.isFinite(o2)
  ) {
    return null;
  }
  const toRad = (deg) => (deg * Math.PI) / 180;
  const R = 6371.0;
  const dLat = toRad(a2 - a1);
  const dLng = toRad(o2 - o1);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(a1)) * Math.cos(toRad(a2)) * Math.sin(dLng / 2) ** 2;
  const km = 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
  return Math.round(km * 10) / 10;
}

export function computeBounds(coordinatesList) {
  if (!coordinatesList || coordinatesList.length === 0) {
    return null;
  }
  let minLng = Infinity;
  let minLat = Infinity;
  let maxLng = -Infinity;
  let maxLat = -Infinity;

  for (const [lng, lat] of coordinatesList) {
    if (lng < minLng) minLng = lng;
    if (lng > maxLng) maxLng = lng;
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
  }

  return [[minLng, minLat], [maxLng, maxLat]];
}
