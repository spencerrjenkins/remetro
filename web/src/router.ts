// Client-side journey planner on the same line-expanded graph used by the Python model
// (src/remetro/network/skim.py): hub node per station, one node per (line, stop);
// boarding = expected wait (min(headway/2, 10 min)) [+ transfer penalty when generalised],
// riding = scheduled/kinematic segment time, walking links between nearby stations.

import type { Network } from "./data";

export interface Leg {
  kind: "ride" | "walk";
  line?: string;
  color?: string;
  from: string;
  to: string;
  stops: number;
  minutes: number;
  wait?: number;
}
export interface Journey {
  legs: Leg[];
  minutes: number;
  transfers: number;
}

const WAIT_CAP = 10;
const TRANSFER_PENALTY = 10;
const TRANSFER_WALK = 3;
const WALK_M_PER_MIN = 80 / 1.3; // 4.8 km/h with 1.3 circuity

interface Edge { to: number; w: number; t: number; kind: 0 | 1 | 2 | 3; li: number }  // 0 board 1 alight 2 ride 3 walk

export class Router {
  private adj: Edge[][] = [];
  private hub = new Map<string, number>();
  private nodeStation: string[] = [];
  private nodeLine: number[] = [];
  constructor(private net: Network) {
    net.stations.forEach((s, i) => {
      this.hub.set(s.id, i);
      this.nodeStation.push(s.id);
      this.nodeLine.push(-1);
      this.adj.push([]);
    });
    const lineNodesAt = new Map<string, number[]>();
    net.lines.forEach((ln, li) => {
      const hw = ln.headway_peak_min ?? 6;
      const wait = Math.min(hw / 2, WAIT_CAP);
      const ids = ln.stations.map((sid) => {
        const n = this.adj.length;
        this.adj.push([]);
        this.nodeStation.push(sid);
        this.nodeLine.push(li);
        const h = this.hub.get(sid)!;
        this.adj[h].push({ to: n, w: 2 * wait + TRANSFER_PENALTY + TRANSFER_WALK, t: wait, kind: 0, li });
        this.adj[n].push({ to: h, w: 1e-6, t: 0, kind: 1, li });
        if (!lineNodesAt.has(sid)) lineNodesAt.set(sid, []);
        lineNodesAt.get(sid)!.push(n);
        return n;
      });
      for (let i = 0; i + 1 < ids.length; i++) {
        const m = (ln.seg_time_s[i] ?? 120) / 60;
        this.adj[ids[i]].push({ to: ids[i + 1], w: m, t: m, kind: 2, li });
        this.adj[ids[i + 1]].push({ to: ids[i], w: m, t: m, kind: 2, li });
      }
    });
    for (const l of net.transfer_links ?? []) {
      const m = l.walk_m / WALK_M_PER_MIN;
      for (const [a, b] of [[l.a, l.b], [l.b, l.a]]) {
        for (const n of lineNodesAt.get(a) ?? []) this.adj[n].push({ to: this.hub.get(b)!, w: 2 * m, t: m, kind: 3, li: -1 });
      }
    }
  }

  private dijkstra(src: number, generalised: boolean): { dist: Float64Array; time: Float64Array; prev: Int32Array; prevEdge: (Edge | null)[] } {
    const N = this.adj.length;
    const dist = new Float64Array(N).fill(Infinity);
    const time = new Float64Array(N).fill(Infinity);
    const prev = new Int32Array(N).fill(-1);
    const prevEdge: (Edge | null)[] = new Array(N).fill(null);
    dist[src] = 0;
    time[src] = 0;
    const heap: [number, number][] = [[0, src]];
    const push = (x: [number, number]) => {
      heap.push(x);
      let i = heap.length - 1;
      while (i > 0) {
        const p = (i - 1) >> 1;
        if (heap[p][0] <= heap[i][0]) break;
        [heap[p], heap[i]] = [heap[i], heap[p]];
        i = p;
      }
    };
    const pop = () => {
      const top = heap[0];
      const last = heap.pop()!;
      if (heap.length) {
        heap[0] = last;
        let i = 0;
        for (;;) {
          const l = 2 * i + 1;
          const r = l + 1;
          let m = i;
          if (l < heap.length && heap[l][0] < heap[m][0]) m = l;
          if (r < heap.length && heap[r][0] < heap[m][0]) m = r;
          if (m === i) break;
          [heap[m], heap[i]] = [heap[i], heap[m]];
          i = m;
        }
      }
      return top;
    };
    while (heap.length) {
      const [d, u] = pop();
      if (d > dist[u]) continue;
      for (const e of this.adj[u]) {
        const w = generalised ? e.w : e.t;
        const nd = d + w;
        if (nd < dist[e.to]) {
          dist[e.to] = nd;
          time[e.to] = time[u] + e.t;
          prev[e.to] = u;
          prevEdge[e.to] = e;
          push([nd, e.to]);
        }
      }
    }
    return { dist, time, prev, prevEdge };
  }

  /** Door-to-door (station-to-station) journey minimising generalised cost. */
  plan(fromId: string, toId: string): Journey | null {
    const s = this.hub.get(fromId);
    const t = this.hub.get(toId);
    if (s == null || t == null || s === t) return null;
    const { time, prev, prevEdge } = this.dijkstra(s, true);
    if (!isFinite(time[t])) return null;
    const path: Edge[] = [];
    for (let n = t; prev[n] >= 0; n = prev[n]) path.unshift(prevEdge[n]!);
    const legs: Leg[] = [];
    let cur: Leg | null = null;
    let wait = 0;
    let atStation = fromId;
    for (const e of path) {
      if (e.kind === 0) {
        wait = e.t;
        cur = { kind: "ride", line: this.net.lines[e.li].name, color: this.net.lines[e.li].color, from: this.nodeStation[e.to], to: this.nodeStation[e.to], stops: 0, minutes: 0, wait };
      } else if (e.kind === 2 && cur) {
        cur.stops += 1;
        cur.minutes += e.t;
        cur.to = this.nodeStation[e.to];
      } else if (e.kind === 1 && cur) {
        legs.push(cur);
        atStation = cur.to;
        cur = null;
      } else if (e.kind === 3) {
        if (cur) {
          legs.push(cur);
          atStation = cur.to;
          cur = null;
        }
        legs.push({ kind: "walk", from: atStation, to: this.nodeStation[e.to], stops: 0, minutes: e.t });
        atStation = this.nodeStation[e.to];
      }
    }
    if (cur) legs.push(cur);
    return { legs, minutes: time[t], transfers: Math.max(0, legs.filter((l) => l.kind === "ride").length - 1) };
  }

  /** Minutes (actual time incl. waits) from a station to every station: isochrones. */
  timesFrom(fromId: string): Map<string, number> {
    const s = this.hub.get(fromId);
    const out = new Map<string, number>();
    if (s == null) return out;
    const { time } = this.dijkstra(s, true);
    this.net.stations.forEach((st, i) => out.set(st.id, time[i]));
    return out;
  }
}
