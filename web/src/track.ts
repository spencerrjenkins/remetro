// Where a line runs and how far along it a train is.  Existing segments follow the built track
// (geometry.json); new segments are straight, because the model picks stations and not routes.
//
// Positions along a line are measured in *scheduled seconds* from the end a train started at,
// the unit shared by the timetable, the simulated trains and the live feeds.

import { segKey } from "./compare";
import type { Line, Network, TrackGeometry } from "./data";

export type LngLat = [number, number];
export type Dir = 1 | -1;

const R = 6371008.8;
const rad = Math.PI / 180;
export function metres(a: LngLat, b: LngLat): number {
  const k = Math.cos(((a[1] + b[1]) / 2) * rad);
  return R * rad * Math.hypot((b[0] - a[0]) * k, b[1] - a[1]);
}
export function bearing(a: LngLat, b: LngLat): number {
  const k = Math.cos(((a[1] + b[1]) / 2) * rad);
  return (Math.atan2((b[0] - a[0]) * k, b[1] - a[1]) / rad + 360) % 360;
}

/** Polyline of one segment in the direction a → b, and whether it is surveyed track. */
export function segCoords(a: string, b: string, at: (id: string) => LngLat, geom: TrackGeometry): { coords: LngLat[]; built: boolean } {
  const g = geom[segKey(a, b)];
  if (!g) return { coords: [at(a), at(b)], built: false };
  return { coords: a < b ? g : [...g].reverse(), built: true };
}

export interface LinePath {
  line: Line;
  coords: LngLat[];
  /** metres from the first station at each vertex / each station */
  vertexM: number[];
  stationM: number[];
  /** scheduled seconds from the first station at each station */
  stationS: number[];
  runS: number;
}

const DEFAULT_SEG_S = 120;
export function buildPath(line: Line, at: (id: string) => LngLat, geom: TrackGeometry): LinePath {
  const coords: LngLat[] = [at(line.stations[0])];
  const vertexM = [0];
  const stationM = [0];
  const stationS = [0];
  for (let i = 0; i + 1 < line.stations.length; i++) {
    for (const c of segCoords(line.stations[i], line.stations[i + 1], at, geom).coords) {
      const d = metres(coords[coords.length - 1], c);
      if (d < 0.5) continue;
      coords.push(c);
      vertexM.push(vertexM[vertexM.length - 1] + d);
    }
    stationM.push(vertexM[vertexM.length - 1]);
    stationS.push(stationS[i] + Math.max(20, line.seg_time_s[i] ?? DEFAULT_SEG_S));
  }
  return { line, coords, vertexM, stationM, stationS, runS: stationS[stationS.length - 1] };
}

export function buildPaths(net: Network, geom: TrackGeometry): LinePath[] {
  const st = new Map(net.stations.map((s) => [s.id, [s.lon, s.lat] as LngLat]));
  return net.lines.map((l) => buildPath(l, (id) => st.get(id)!, geom));
}

/** Index of the last element ≤ v in an ascending array, capped so i + 1 exists. */
function below(a: number[], v: number): number {
  let lo = 0;
  let hi = a.length - 1;
  while (lo < hi) {
    const m = (lo + hi + 1) >> 1;
    if (a[m] <= v) lo = m;
    else hi = m - 1;
  }
  return Math.max(0, Math.min(lo, a.length - 2));
}

const DWELL_S = 20; // part of each segment's time spent standing at its departure station

export interface Placed {
  lngLat: LngLat;
  bearing: number;
  /** station just left (or stood at) and next station, as indexes in travel order */
  from: number;
  to: number;
}

/** Position of a train `x` scheduled seconds after leaving its terminus in direction `dir`. */
export function place(p: LinePath, dir: Dir, x: number): Placed {
  const fwd = dir === 1 ? Math.min(Math.max(x, 0), p.runS) : Math.min(Math.max(p.runS - x, 0), p.runS);
  const i = below(p.stationS, dir === 1 ? fwd : Math.max(0, fwd - 1e-6));
  const t0 = p.stationS[i];
  const T = p.stationS[i + 1] - t0;
  const gone = dir === 1 ? fwd - t0 : t0 + T - fwd; // seconds into this segment, in travel order
  const dwell = Math.min(DWELL_S, T * 0.3);
  const f = Math.max(0, gone - dwell) / (T - dwell);
  const g = dir === 1 ? f : 1 - f;
  const m = p.stationM[i] + g * (p.stationM[i + 1] - p.stationM[i]);
  const v = below(p.vertexM, m);
  const span = p.vertexM[v + 1] - p.vertexM[v] || 1;
  const h = Math.min(1, Math.max(0, (m - p.vertexM[v]) / span));
  const a = p.coords[v];
  const b = p.coords[v + 1];
  return {
    lngLat: [a[0] + (b[0] - a[0]) * h, a[1] + (b[1] - a[1]) * h],
    bearing: dir === 1 ? bearing(a, b) : bearing(b, a),
    from: dir === 1 ? i : i + 1,
    to: dir === 1 ? i + 1 : i,
  };
}

/** Nearest point of a line to a reported position: scheduled seconds from its first station,
 *  distance off the track (m), and the track's bearing there. */
export function project(p: LinePath, q: LngLat): { s: number; off: number; bearing: number } {
  let best = { m: 0, off: Infinity, v: 0 };
  const k = Math.cos(q[1] * rad);
  for (let v = 0; v + 1 < p.coords.length; v++) {
    const [ax, ay] = [(p.coords[v][0] - q[0]) * k, p.coords[v][1] - q[1]];
    const [bx, by] = [(p.coords[v + 1][0] - q[0]) * k, p.coords[v + 1][1] - q[1]];
    const dx = bx - ax;
    const dy = by - ay;
    const t = Math.min(1, Math.max(0, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
    const off = R * rad * Math.hypot(ax + t * dx, ay + t * dy);
    if (off < best.off) best = { m: p.vertexM[v] + t * (p.vertexM[v + 1] - p.vertexM[v]), off, v };
  }
  const i = below(p.stationM, best.m);
  const f = (best.m - p.stationM[i]) / (p.stationM[i + 1] - p.stationM[i] || 1);
  return { s: p.stationS[i] + f * (p.stationS[i + 1] - p.stationS[i]), off: best.off, bearing: bearing(p.coords[best.v], p.coords[best.v + 1]) };
}
