// Map features for two networks: one set of lines showing what the proposal would look like,
// with new track emphasized, plus the track the proposal would give up.  Pure, no MapLibre.

import { lineSegs, type NetDiff, type Status } from "./compare";
import type { Line, Network, TrackGeometry } from "./data";
import { segCoords, type LngLat } from "./track";

export type ColorBy = "line" | "change" | "headway" | "riders";

export interface Palette {
  fresh: string;
  same: string;
  gone: string;
  /** least → most, readable on the theme's basemap */
  ramp: string[];
}

// kept out of map.ts so the legend does not pull in MapLibre
export const PALETTE: Record<"light" | "dark", Palette> = {
  light: { fresh: "#257de0", same: "#8d8d8d", gone: "#c4380a", ramp: ["#a9cdf6", "#7db3f0", "#4f97e8", "#257de0", "#1757ac", "#0e3d7e"] },
  dark: { fresh: "#57a5f5", same: "#7d7d7d", gone: "#e5702f", ramp: ["#274b78", "#2d62a3", "#347dcf", "#57a5f5", "#93c6fa", "#d6eaff"] },
};

/** Peak headway classes (minutes), most frequent last to match the ramp. */
export const HEADWAY_CLASSES: { max: number; label: string }[] = [
  { max: Infinity, label: "over 30 min" },
  { max: 30, label: "16–30 min" },
  { max: 15, label: "11–15 min" },
  { max: 10, label: "7–10 min" },
  { max: 6, label: "5–6 min" },
  { max: 4.5, label: "4 min or less" },
];
export const headwayClass = (h: number | null): number => {
  if (h == null) return 0;
  for (let i = HEADWAY_CLASSES.length - 1; i >= 0; i--) if (h <= HEADWAY_CLASSES[i].max) return i;
  return 0;
};
export const RIDER_BREAKS = [2000, 5000, 10000, 25000, 60000];

/** Side-by-side position (…, −1, 0, 1, …) of each line on every segment it runs on, so lines that
 *  share track stay apart.  Sides are kept along a trunk by measuring them relative to the
 *  direction of the first line in the bundle. */
export function lanes(lines: Line[]): Map<string, number>[] {
  const on = new Map<string, { i: number; fwd: boolean }[]>();
  lines.forEach((l, i) =>
    lineSegs(l).forEach((k, j) => {
      if (!on.has(k)) on.set(k, []);
      on.get(k)!.push({ i, fwd: l.stations[j] < l.stations[j + 1] });
    }),
  );
  const out: Map<string, number>[] = lines.map(() => new Map());
  for (const [k, users] of on) {
    const ref = users[0].fwd;
    users.forEach((u, n) => out[u.i].set(k, (n - (users.length - 1) / 2) * (u.fwd === ref ? 1 : -1)));
  }
  return out;
}

export interface LineProps {
  lid: string;
  name: string;
  color: string;
  /** colour under the current colouring */
  c: string;
  lane: number;
  fresh: boolean;
  status: Status;
  /** line width multiplier (riders view) */
  w: number;
}
type Feat<P> = GeoJSON.Feature<GeoJSON.LineString, P>;

export function lineFeatures(shown: Network, diff: NetDiff, geom: TrackGeometry, by: ColorBy, pal: Palette): Feat<LineProps>[] {
  const at = new Map(shown.stations.map((s) => [s.id, [s.lon, s.lat] as LngLat]));
  const status = new Map(diff.lines.filter((d) => d.prop).map((d) => [d.prop!, d.status]));
  const lane = lanes(shown.lines);
  const out: Feat<LineProps>[] = [];
  shown.lines.forEach((l, li) => {
    let cur: Feat<LineProps> | null = null;
    let sig = "";
    lineSegs(l).forEach((k, i) => {
      const { coords } = segCoords(l.stations[i], l.stations[i + 1], (s) => at.get(s)!, geom);
      const fresh = diff.newSegs.has(diff.track(l, k));
      const riders = l.seg_load ? (l.seg_load[0]?.[i] ?? 0) + (l.seg_load[1]?.[i] ?? 0) : 0;
      const rc = RIDER_BREAKS.filter((b) => riders >= b).length;
      const c = by === "change" ? (fresh ? pal.fresh : pal.same) : by === "headway" ? pal.ramp[headwayClass(l.headway_peak_min)] : by === "riders" ? pal.ramp[rc] : l.color;
      const props: LineProps = { lid: l.id, name: l.name, color: l.color, c, lane: lane[li].get(k) ?? 0, fresh, status: status.get(l) ?? "same", w: by === "riders" ? 0.6 + rc * 0.45 : 1 };
      const s = `${props.lane}|${fresh}|${c}|${props.w}`;
      if (cur && s === sig) cur.geometry.coordinates.push(...coords.slice(1));
      else {
        cur = { type: "Feature", properties: props, geometry: { type: "LineString", coordinates: [...coords] } };
        out.push(cur);
        sig = s;
      }
    });
  });
  return out;
}

/** Track only the baseline has. */
export function goneFeatures(base: Network, diff: NetDiff, geom: TrackGeometry): Feat<{ lid: string; name: string }>[] {
  const at = new Map(base.stations.map((s) => [s.id, [s.lon, s.lat] as LngLat]));
  const seen = new Set<string>();
  const out: Feat<{ lid: string; name: string }>[] = [];
  for (const l of base.lines)
    lineSegs(l).forEach((k, i) => {
      if (!diff.goneSegs.has(k) || seen.has(k)) return;
      seen.add(k);
      out.push({ type: "Feature", properties: { lid: l.id, name: l.name }, geometry: { type: "LineString", coordinates: segCoords(l.stations[i], l.stations[i + 1], (s) => at.get(s)!, geom).coords } });
    });
  return out;
}

/** Whole route of a line as one path (labels, selection). */
export function routeCoords(net: Network, l: Line, geom: TrackGeometry): LngLat[] {
  const at = new Map(net.stations.map((s) => [s.id, [s.lon, s.lat] as LngLat]));
  const out: LngLat[] = [at.get(l.stations[0])!];
  for (let i = 0; i + 1 < l.stations.length; i++) out.push(...segCoords(l.stations[i], l.stations[i + 1], (s) => at.get(s)!, geom).coords.slice(1));
  return out;
}
