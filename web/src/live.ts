// Real train positions.  Two kinds of source:
//   gtfs_rt   GTFS-Realtime VehiclePositions (protobuf): reported coordinates
//   bart_etd  BART's station countdowns: a train "5 min from Embarcadero" is placed 5 scheduled
//             minutes before Embarcadero, which is an inference and is labelled as one
// Keys belong to the visitor and stay in this browser (localStorage); requests go straight from
// the browser to the agency.

import type { Line, LiveFeed } from "./data";
import type { Conditions } from "./sim";
import { project, type Dir, type LinePath } from "./track";

export interface LiveTrain {
  id: string;
  lineId: string;
  dir: Dir;
  /** scheduled seconds since the terminus, on the path it was matched to, at time `at` */
  x: number;
  at: number; // epoch ms
  delayS: number | null;
  label: string | null;
  inferred: boolean;
}

// -------------------------------------------------------- GTFS-Realtime (protobuf)
export interface RtVehicle {
  id: string;
  label: string | null;
  routeId: string;
  direction: number | null;
  lat: number;
  lon: number;
  bearing: number | null;
  timestamp: number | null;
}

/** Protobuf wire-format reader: calls `on(field, wireType, value)`; nested messages arrive as bytes. */
function walk(b: Uint8Array, on: (field: number, v: number | Uint8Array) => void): void {
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  let i = 0;
  const varint = (): number => {
    let r = 0;
    let m = 1;
    for (let k = 0; k < 10; k++) {
      if (i >= b.length) throw new Error("truncated protobuf");
      const c = b[i++];
      r += (c & 127) * m; // beyond 2^53 only for negative ints, which no field used here has
      if (!(c & 128)) return r;
      m *= 128;
    }
    throw new Error("bad varint");
  };
  while (i < b.length) {
    const tag = varint();
    const field = Math.floor(tag / 8);
    switch (tag % 8) {
      case 0:
        on(field, varint());
        break;
      case 1:
        if (i + 8 > b.length) throw new Error("truncated protobuf");
        on(field, dv.getFloat64(i, true));
        i += 8;
        break;
      case 2: {
        const n = varint();
        if (i + n > b.length) throw new Error("truncated protobuf");
        on(field, b.subarray(i, i + n));
        i += n;
        break;
      }
      case 5:
        if (i + 4 > b.length) throw new Error("truncated protobuf");
        on(field, dv.getFloat32(i, true));
        i += 4;
        break;
      default:
        throw new Error("not a GTFS-Realtime feed");
    }
  }
}
const utf8 = new TextDecoder();
const text = (v: number | Uint8Array) => (typeof v === "number" ? String(v) : utf8.decode(v));
const bytes = (v: number | Uint8Array, f: (b: Uint8Array) => void) => {
  if (typeof v !== "number") f(v);
};

/** VehiclePositions of a FeedMessage (gtfs-realtime.proto field numbers). */
export function decodeVehiclePositions(buf: Uint8Array): RtVehicle[] {
  const out: RtVehicle[] = [];
  walk(buf, (f, v) => {
    if (f !== 2) return; // FeedMessage.entity
    bytes(v, (entity) => {
      const r: RtVehicle = { id: "", label: null, routeId: "", direction: null, lat: NaN, lon: NaN, bearing: null, timestamp: null };
      let isVehicle = false;
      walk(entity, (g, w) => {
        if (g === 1 && !r.id) r.id = text(w);
        if (g !== 4) return; // FeedEntity.vehicle
        isVehicle = true;
        bytes(w, (vp) =>
          walk(vp, (h, x) => {
            if (h === 1)
              bytes(x, (trip) =>
                walk(trip, (k, y) => {
                  if (k === 5) r.routeId = text(y);
                  if (k === 6 && typeof y === "number") r.direction = y;
                }),
              );
            else if (h === 2)
              bytes(x, (pos) =>
                walk(pos, (k, y) => {
                  if (typeof y !== "number") return;
                  if (k === 1) r.lat = y;
                  if (k === 2) r.lon = y;
                  if (k === 3) r.bearing = y;
                }),
              );
            else if (h === 5 && typeof x === "number") r.timestamp = x;
            else if (h === 8)
              bytes(x, (d) =>
                walk(d, (k, y) => {
                  if (k === 1) r.id = text(y);
                  if (k === 2) r.label = text(y);
                }),
              );
          }),
        );
      });
      if (isVehicle && Number.isFinite(r.lat) && Number.isFinite(r.lon)) out.push(r);
    });
  });
  return out;
}

const angle = (a: number, b: number) => Math.abs(((a - b + 540) % 360) - 180);
const OFF_TRACK_M = 500;

/** Match reported vehicles to lines by route id and snap them to the track. */
export function matchVehicles(feed: LiveFeed, vs: RtVehicle[], paths: LinePath[], prev: Map<string, LiveTrain>, now: number): LiveTrain[] {
  const byRoute = new Map<string, LinePath>();
  for (const p of paths) for (const r of p.line.routes) byRoute.set(r.toLowerCase(), p);
  const out: LiveTrain[] = [];
  for (const v of vs) {
    const p = byRoute.get(`${feed.id_prefix}${v.routeId}`.toLowerCase());
    if (!p) continue;
    const q = project(p, [v.lon, v.lat]);
    if (q.off > OFF_TRACK_M) continue; // in a yard, or running on another line's track
    const id = `${feed.id}:${v.id}`;
    const was = prev.get(id);
    const wasS = was && was.lineId === p.line.id ? (was.dir === 1 ? was.x : p.runS - was.x) : null;
    let dir: Dir;
    if (v.direction === 0 || v.direction === 1) dir = v.direction === 0 ? 1 : -1; // lines are stored in GTFS direction 0
    else if (wasS != null && Math.abs(q.s - wasS) > 15) dir = q.s > wasS ? 1 : -1;
    else if (v.bearing != null && v.bearing !== 0) dir = angle(v.bearing, q.bearing) <= 90 ? 1 : -1;
    else dir = was?.dir ?? 1;
    const at = v.timestamp && now - v.timestamp * 1000 < 10 * 60e3 ? Math.min(now, v.timestamp * 1000) : now;
    out.push({ id, lineId: p.line.id, dir, x: dir === 1 ? q.s : p.runS - q.s, at, delayS: null, label: v.label, inferred: false });
  }
  return out;
}

// ------------------------------------------------------------- BART countdowns
/** The feed names lines by colour; our lines are called "BART Yellow" and so on. */
const etdLine = (color: string, paths: LinePath[], prefix: string): LinePath | undefined => {
  const c = color.toLowerCase() === "beige" ? "grey" : color.toLowerCase();
  return paths.find((p) => p.line.id.startsWith(prefix) && p.line.name.toLowerCase().split(/\s+/).includes(c));
};

export function parseBartEtd(feed: LiveFeed, json: any, paths: LinePath[], now: number): LiveTrain[] {
  const stations: any[] = Array.isArray(json?.root?.station) ? json.root.station : [];
  interface Obs {
    m: number;
    x: number;
    st: number;
    delay: number;
    cars: string;
  }
  const groups = new Map<string, { p: LinePath; dir: Dir; obs: Obs[] }>();
  for (const s of stations)
    for (const e of Array.isArray(s.etd) ? s.etd : [])
      for (const q of Array.isArray(e.estimate) ? e.estimate : []) {
        if (q.cancelflag === "1") continue;
        const p = etdLine(String(q.color ?? ""), paths, feed.id_prefix);
        if (!p) continue;
        const i = p.line.stations.indexOf(feed.id_prefix + s.abbr);
        let d = p.line.stations.indexOf(feed.id_prefix + e.abbreviation);
        if (i < 0) continue;
        if (d < 0) {
          // a destination beyond this line's own terminus (evening through-services): nearer end wins by direction word
          d = q.direction === "North" ? (northEnd(p) ? p.line.stations.length - 1 : 0) : northEnd(p) ? 0 : p.line.stations.length - 1;
        }
        if (d === i) continue;
        const dir: Dir = d > i ? 1 : -1;
        const m = /^\d+$/.test(q.minutes) ? Number(q.minutes) : 0; // "Leaving"
        const atS = dir === 1 ? p.stationS[i] : p.runS - p.stationS[i];
        const k = `${p.line.id}:${dir}`;
        if (!groups.has(k)) groups.set(k, { p, dir, obs: [] });
        groups.get(k)!.obs.push({ m, x: atS - m * 60, st: i, delay: Number(q.delay) || 0, cars: String(q.length ?? "") });
      }
  const out: LiveTrain[] = [];
  for (const [k, { p, dir, obs }] of groups) {
    // One train is counted down at every station ahead of it.  The shortest countdown places it
    // best; longer ones that agree with it are the same train seen from farther away.
    obs.sort((a, b) => a.m - b.m || b.x - a.x);
    const trains: (Obs & { seen: Set<number> })[] = [];
    const half = Math.max(150, 0.45 * 60 * (p.line.headway_peak_min ?? 15));
    for (const o of obs) {
      const tol = Math.min(half, 100 + o.m * 8);
      const same = trains.filter((t) => !t.seen.has(o.st) && Math.abs(t.x - o.x) <= tol).sort((a, b) => Math.abs(a.x - o.x) - Math.abs(b.x - o.x))[0];
      if (same) same.seen.add(o.st);
      else if (o.x > -45) trains.push({ ...o, seen: new Set([o.st]) }); // below zero: still to leave its terminus
    }
    trains
      .sort((a, b) => b.x - a.x)
      .forEach((t, i) => out.push({ id: `${feed.id}:${k}:${i}`, lineId: p.line.id, dir, x: Math.max(0, t.x), at: now, delayS: t.delay, label: t.cars ? `${t.cars} cars` : null, inferred: true }));
  }
  return out;
}
function northEnd(p: LinePath): boolean {
  return p.coords[p.coords.length - 1][1] > p.coords[0][1];
}

// -------------------------------------------------------------------- learning
/** Compare live trains with the timetable to see how today differs from it. */
export function learn(prev: LiveTrain[], cur: LiveTrain[], expected: Map<string, number>): Conditions | null {
  const before = new Map(prev.filter((t) => !t.inferred).map((t) => [t.id, t]));
  const pace: number[] = [];
  for (const t of cur) {
    const b = before.get(t.id);
    if (!b || b.dir !== t.dir || b.lineId !== t.lineId) continue;
    const dt = (t.at - b.at) / 1000;
    if (dt >= 20 && dt < 300) pace.push((t.x - b.x) / dt);
  }
  let n = 0;
  let exp = 0;
  for (const [line, e] of expected) {
    const k = cur.filter((t) => t.lineId === line).length;
    if (!k || e < 0.5) continue;
    n += k;
    exp += e;
  }
  if (!exp && pace.length < 5) return null;
  // the mean, not the median: at any moment some trains stand in stations
  const mean = pace.length >= 5 ? pace.reduce((a, b) => a + b, 0) / pace.length : 1;
  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
  return { pace: clamp(mean, 0.6, 1.2), service: exp ? clamp(n / exp, 0.3, 1.5) : 1 };
}

// -------------------------------------------------------------------- fetching
/** Keys are kept per server: one 511.org key covers all of its operators. */
export const keyHost = (f: LiveFeed): string => new URL(f.url).host;
const KEY = (f: LiveFeed) => `remetro-key-${keyHost(f)}`;
export const storedKey = (f: LiveFeed): string | null => {
  try {
    return localStorage.getItem(KEY(f)) || f.public_key;
  } catch {
    return f.public_key;
  }
};
export const storeKey = (f: LiveFeed, v: string): void => {
  try {
    if (v.trim()) localStorage.setItem(KEY(f), v.trim());
    else localStorage.removeItem(KEY(f));
  } catch {
    // private browsing: the key lasts until the page is closed
  }
};

/** Feeds that no longer take a visitor's key: delete any key an earlier version of the app saved. */
const RETIRED_HOSTS = ["api.wmata.com"];
export const forgetRetiredKeys = (): void => {
  try {
    for (const h of RETIRED_HOSTS) localStorage.removeItem(`remetro-key-${h}`);
  } catch {
    // storage is unavailable, so nothing was saved
  }
};

/** Vite's dev server forwards these hosts (vite.config.ts); a static site has no server to do it. */
const devProxy = (url: string): string | null => (import.meta.env.DEV && url.startsWith("https://api.511.org/") ? url.replace("https://api.511.org/", "/proxy-511/") : null);
export const canRead = (f: LiveFeed): boolean => f.cors || devProxy(f.url) != null;

export function feedUrl(f: LiveFeed, key: string | null): string {
  const base = f.cors ? f.url : (devProxy(f.url) ?? f.url);
  if (!f.key_param || !key) return base;
  return `${base}${base.includes("?") ? "&" : "?"}${f.key_param}=${encodeURIComponent(key)}`;
}

export async function fetchFeed(f: LiveFeed, paths: LinePath[], prev: Map<string, LiveTrain>, timeoutMs = 12000): Promise<LiveTrain[]> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(feedUrl(f, storedKey(f)), { signal: ctl.signal, cache: "no-store", referrerPolicy: "no-referrer" });
    if (r.status === 401 || r.status === 403) throw new Error("the key was not accepted");
    if (r.status === 429) throw new Error("too many requests for this key; trying again later");
    if (!r.ok) throw new Error(`the server answered ${r.status}`);
    const now = Date.now();
    if (f.kind === "bart_etd") return parseBartEtd(f, await r.json(), paths, now);
    return matchVehicles(f, decodeVehiclePositions(new Uint8Array(await r.arrayBuffer())), paths, prev, now);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw new Error("no answer in time");
    if (e instanceof TypeError) throw new Error("the feed could not be reached from this browser");
    throw e;
  } finally {
    clearTimeout(timer);
  }
}

/** Live lines of the real network, as they appear in a proposal that may have extended them. */
export function coverage(real: Line, shown: LinePath): [number, number] | null {
  const idx = shown.line.stations.map((s, i) => (real.stations.includes(s) ? i : -1)).filter((i) => i >= 0);
  if (idx.length < 2) return null;
  return [shown.stationS[idx[0]], shown.stationS[idx[idx.length - 1]]];
}
