// "Sketch a line": click stations (existing or candidate) to draw a new line along the
// candidate segment graph.  Between clicked stations the shortest candidate path is used,
// so sketches respect the same right-of-way universe as the optimizers.  Shows length,
// alignment mix, a P50 capital cost with the same unit costs as the Python model, run
// time, and design-rule checks; exports JSON for `remetro evaluate-network`.

import type { Universe } from "./data";
import { MODE_NAME } from "./compare";
import { announce, esc, fmt, type Align, type UniverseEdge } from "./data";
import type { MapApi } from "./map";

const MIN_KM = 8;
const MAX_KM = 45;
const MIN_TURN = 110;

export class Sketch {
  private stops: number[] = [];
  private path: number[] = [];
  private active = false;
  /** technology sketched: the region's own, or an alternative it was evaluated with */
  private mode: string | null = null;
  private adj: Map<number, { v: number; e: number }[]> | null = null;
  constructor(private M: MapApi, private U: () => Universe | null, private onChange: () => void) {}

  setActive(on: boolean) {
    this.active = on;
    this.draw();
  }

  private graph(u: Universe) {
    if (this.adj) return this.adj;
    this.adj = new Map();
    u.edges.forEach((e, i) => {
      for (const [a, b] of [[e.u, e.v], [e.v, e.u]]) {
        if (!this.adj!.has(a)) this.adj!.set(a, []);
        this.adj!.get(a)!.push({ v: b, e: i });
      }
    });
    return this.adj;
  }

  private shortest(u: Universe, a: number, b: number): number[] | null {
    const g = this.graph(u);
    const dist = new Map<number, number>([[a, 0]]);
    const prev = new Map<number, number>();
    const q: [number, number][] = [[0, a]];
    const banned = new Set(this.path);
    banned.delete(a);
    while (q.length) {
      q.sort((x, y) => x[0] - y[0]);
      const [d, n] = q.shift()!;
      if (n === b) break;
      if (d > (dist.get(n) ?? Infinity)) continue;
      for (const { v, e } of g.get(n) ?? []) {
        if (banned.has(v)) continue;
        const nd = d + u.edges[e].time_s;
        if (nd < (dist.get(v) ?? Infinity)) {
          dist.set(v, nd);
          prev.set(v, n);
          q.push([nd, v]);
        }
      }
    }
    if (!prev.has(b)) return null;
    const p = [b];
    while (p[0] !== a) p.unshift(prev.get(p[0])!);
    return p;
  }

  add(id: string) {
    const u = this.U();
    if (!u) return;
    const i = u.stations.findIndex((s) => s.id === id);
    if (i < 0) return;
    if (!this.path.length) {
      this.stops = [i];
      this.path = [i];
    } else {
      const seg = this.shortest(u, this.path[this.path.length - 1], i);
      if (!seg) {
        announce(`No candidate corridor reaches ${u.stations[i].name} without doubling back`);
        return;
      }
      this.stops.push(i);
      this.path.push(...seg.slice(1));
    }
    announce(`Added ${u.stations[i].name}`);
    this.draw();
    this.onChange();
  }

  undo() {
    const u = this.U();
    if (!u || !this.stops.length) return;
    this.stops.pop();
    this.path = [];
    const st = [...this.stops];
    this.stops = [];
    for (const s of st) this.add(u.stations[s].id);
    this.draw();
    this.onChange();
  }

  clear() {
    this.stops = [];
    this.path = [];
    this.draw();
    this.onChange();
  }

  private draw() {
    const u = this.U();
    if (!u || !this.active) return this.M.setSketch([], []);
    const coords = this.path.map((i) => [u.stations[i].lon, u.stations[i].lat] as [number, number]);
    this.M.setSketch(coords, this.path.map((i) => u.stations[i]));
  }

  private build(u: Universe, e: UniverseEdge): { align: Align; time: number; cost: number } {
    const alt = this.mode && !e.existing ? e[`alt_${this.mode}`] : undefined;
    const rates = (alt && u.alternatives?.[this.mode!]) || u.unit_cost_musd_per_km;
    const align = alt?.[0] ?? e.align;
    return { align, time: alt?.[1] ?? e.time_s, cost: e.existing ? 0 : e.km * rates[align] + e.water_km * u.water_premium_musd_per_km };
  }

  private stats(u: Universe) {
    const idx = new Map(u.edges.map((e, i) => [`${Math.min(e.u, e.v)}-${Math.max(e.u, e.v)}`, i]));
    let km = 0, time = 0, cost = 0;
    const byAlign: Record<string, number> = { tunnel: 0, elevated: 0, at_grade: 0 };
    let reused = 0;
    for (let k = 0; k + 1 < this.path.length; k++) {
      const a = this.path[k], b = this.path[k + 1];
      const e = u.edges[idx.get(`${Math.min(a, b)}-${Math.max(a, b)}`)!];
      km += e.km;
      const seg = this.build(u, e);
      time += seg.time;
      byAlign[seg.align] += e.km;
      if (e.existing) reused += e.km;
      cost += seg.cost;
    }
    let minTurn = 180;
    for (let k = 1; k + 1 < this.path.length; k++) {
      const [p, q, r] = [this.path[k - 1], this.path[k], this.path[k + 1]].map((i) => u.stations[i]);
      const kx = Math.cos((q.lat * Math.PI) / 180);
      const v1 = [(p.lon - q.lon) * kx, p.lat - q.lat];
      const v2 = [(r.lon - q.lon) * kx, r.lat - q.lat];
      const cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (Math.hypot(...v1) * Math.hypot(...v2) || 1);
      minTurn = Math.min(minTurn, (Math.acos(Math.max(-1, Math.min(1, cos))) * 180) / Math.PI);
    }
    return { km, time, cost, byAlign, reused, minTurn };
  }

  html(): string {
    const u = this.U();
    if (!u) return `<h2>Sketch a line</h2><p class="muted">Loading candidate stations…</p>`;
    const s = this.stats(u);
    const ok = (c: boolean, t: string) => `<li>${c ? "✓" : "✗"} ${t}</li>`;
    const names = this.path.map((i) => u.stations[i].name);
    return `<h2>Sketch a line</h2>
      <p class="muted small">Click stations on the map to draw your own line. Gray dots are places the model considers for a station. Between clicks the line takes the quickest route through those places. This tab prices the line; to estimate riders, save it and run <code>remetro evaluate-network sketch.json</code>.</p>
      ${
        u.alternatives && Object.keys(u.alternatives).length && u.mode
          ? `<div class="seg" role="group" aria-label="Technology">${[u.mode, ...Object.keys(u.alternatives)].map((m) => `<button type="button" data-mode="${esc(m)}" aria-pressed="${(this.mode ?? u.mode) === m}">${esc(MODE_NAME[m] ?? m)}</button>`).join("")}</div>`
          : ""
      }
      ${this.path.length > 1 ? `<div class="kpis">
        <div class="kpi"><div class="label">Length</div><div class="value">${fmt.one(s.km)} km</div><div class="sub">${this.path.length} stations</div></div>
        <div class="kpi"><div class="label">End to end</div><div class="value">${Math.round(s.time / 60)} min</div><div class="sub">avg ${fmt.one(s.km / (s.time / 3600 || 1))} km/h</div></div>
        <div class="kpi"><div class="label">Cost to build</div><div class="value">${fmt.busd(s.cost)}</div><div class="sub">middle estimate, without trains${s.reused > 0 ? `; ${fmt.one(s.reused)} km is existing track` : ""}</div></div>
        <div class="kpi"><div class="label">How it is built</div><div class="value small" style="font-size:13px">${Object.entries(s.byAlign).filter(([, v]) => v > 0).map(([k, v]) => `${{ tunnel: "tunnel", elevated: "elevated", at_grade: "ground level" }[k]} ${fmt.one(v)} km`).join("<br>") || "—"}</div></div>
      </div>
      <h3>Rules the model's own lines follow</h3><ul class="small" style="list-style:none;padding:0">
        ${ok(s.km >= MIN_KM && s.km <= MAX_KM, `length ${MIN_KM}–${MAX_KM} km`)}
        ${ok(s.minTurn >= MIN_TURN, `no turn sharper than ${MIN_TURN}° (sharpest ${Math.round(s.minTurn)}°)`)}
        ${ok(this.path.length <= 40, "at most 40 stations")}
      </ul>
      <p class="small">${names.map(esc).join(" → ")}</p>` : this.path.length ? `<p>Starts at <b>${esc(names[0])}</b>. Click the next station.</p>` : `<p>Click a station on the map to start.</p>`}
      <div class="row"><button class="btn" id="skUndo" ${this.stops.length ? "" : "disabled"}>Undo</button><button class="btn" id="skClear" ${this.stops.length ? "" : "disabled"}>Clear</button><button class="btn primary" id="skExport" ${this.path.length > 1 ? "" : "disabled"}>Save sketch</button></div>`;
  }

  bind(root: HTMLElement) {
    root.querySelectorAll<HTMLButtonElement>("[data-mode]").forEach((b) =>
      b.addEventListener("click", () => {
        this.mode = b.dataset.mode === this.U()?.mode ? null : b.dataset.mode!;
        this.onChange();
      }),
    );
    root.querySelector("#skUndo")?.addEventListener("click", () => this.undo());
    root.querySelector("#skClear")?.addEventListener("click", () => this.clear());
    root.querySelector("#skExport")?.addEventListener("click", () => {
      const u = this.U()!;
      const blob = new Blob([JSON.stringify({ name: "Sketched line", lines: [{ id: "SKETCH", name: "Sketched line", stations: this.path.map((i) => u.stations[i].id), headway_peak_min: 6, existing: false, ...(this.mode ? { mode: this.mode } : {}) }] }, null, 1)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "sketch.json";
      a.click();
      URL.revokeObjectURL(a.href);
    });
  }
}
