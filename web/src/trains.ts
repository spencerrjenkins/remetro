// Trains on the map: real positions where an operator publishes them, simulated trains on every
// other line of the network shown (including lines that do not exist), both on one clock.
//
// The simulation uses the network's own segment times and headways.  When live positions are
// available it is also adjusted to how the real system runs today (share of the timetable in
// service, running pace), so the imagined lines share the real ones' conditions.

import { announce, esc, fmt, type LiveFeed, type Meta, type Network, type TrackGeometry } from "./data";
import { canRead, coverage, fetchFeed, forgetRetiredKeys, keyHost, learn, storedKey, storeKey, type LiveTrain } from "./live";
import type { MapApi, TrainProps } from "./map";
import { clockText, fillUncovered, headwayAt, localClock, ON_PLAN, trainsAt, DAY_END, DAY_START, type Conditions, type Train } from "./sim";
import { buildPaths, place, project, type Dir, type LinePath } from "./track";

type Mode = "live" | "sim" | "off";
interface FeedState {
  feed: LiveFeed;
  status: "idle" | "ok" | "error" | "key" | "blocked";
  text: string;
  trains: LiveTrain[];
  next: number;
  fails: number;
}
/** A live train moved onto the line as the shown network has it. */
interface Shown {
  id: string;
  path: LinePath;
  dir: Dir;
  x: number;
  at: number;
  drawn: number | null;
  /** time between polls of its feed, ms */
  gap: number;
  src: LiveTrain;
}

const POLL_MS = { bart_etd: 30_000, gtfs_rt: 20_000 };
/** 511.org allows 60 requests an hour per key, shared by its four operators here. */
const pollMs = (f: LiveFeed) => (keyHost(f) === "api.511.org" ? 250_000 : POLL_MS[f.kind]);
const MAX_GUESS_S = 120; // how long a position is carried forward without news
const STALE_MS = 4 * 60_000;
/** Slowly polled feeds are carried forward, and kept, until the next report is due. */
const guessS = (gap: number) => Math.max(MAX_GUESS_S, gap / 1000);
const staleMs = (gap: number) => Math.max(STALE_MS, gap * 1.5);

export class Trains {
  private mode: Mode = "live";
  private simT = 8 * 3600;
  private speed = 30;
  private playing = true;
  private adjust = true;
  private cond: Conditions = ON_PLAN;
  private learned = false;
  private feeds: FeedState[] = [];
  private shown: LinePath[] = [];
  private realPaths: LinePath[] = [];
  private live: Shown[] = [];
  private net: Network | null = null;
  private lastFrame = 0;
  private lastText = 0;
  private reduced = matchMedia("(prefers-reduced-motion: reduce)");

  constructor(
    private M: MapApi,
    private root: HTMLElement,
    private meta: Meta,
    private real: Network,
    private geom: TrackGeometry,
  ) {
    forgetRetiredKeys();
    this.realPaths = buildPaths(real, geom);
    this.feeds = meta.region.live.map((feed) => ({ feed, status: "idle", text: "", trains: [], next: 0, fails: 0 }));
    for (const f of this.feeds) this.gate(f);
    this.playing = !this.reduced.matches;
    this.ui();
    const tick = (ms: number) => {
      this.frame(ms);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  /** Show trains on this network. */
  setNetwork(net: Network) {
    if (net === this.net) return;
    this.net = net;
    this.shown = buildPaths(net, this.geom);
    this.live = [];
    for (const f of this.feeds) this.adopt(f, f.trains);
    this.lastFrame = 0;
  }

  // ------------------------------------------------------------------- feeds
  private gate(f: FeedState) {
    if (!canRead(f.feed)) [f.status, f.text] = ["blocked", "This operator's server refuses requests from web pages. It works with your own key when you run the app on your computer (npm run dev)."];
    else if (f.feed.key_param && !storedKey(f.feed)) [f.status, f.text] = ["key", "Needs a free key from the operator. It is kept in this browser and sent only to them."];
    else [f.status, f.text, f.next, f.fails] = ["idle", "Connecting…", 0, 0];
  }

  private async poll(f: FeedState) {
    f.next = Infinity; // until this request settles
    try {
      const prev = new Map(f.trains.map((t) => [t.id, t]));
      let cur = await fetchFeed(f.feed, this.realPaths, prev);
      cur = this.keepIds(f.trains, cur);
      const now = Date.now();
      const { t } = localClock(this.meta.region.timezone, now);
      const plan = new Map(this.realPaths.map((p) => [p.line.id, trainsAt(p, t).length]));
      const c = learn(f.trains, cur, plan);
      if (c) {
        const k = this.learned ? 0.3 : 1;
        this.cond = { pace: this.cond.pace + k * (c.pace - this.cond.pace), service: this.cond.service + k * (c.service - this.cond.service) };
        this.learned = true;
      }
      f.trains = cur;
      f.fails = 0;
      f.status = "ok";
      f.text = cur.length ? `${cur.length} trains, updated ${clockText(t)}` : "Connected. No trains are reported right now.";
      f.next = now + pollMs(f.feed);
      this.adopt(f, cur);
    } catch (e) {
      f.fails++;
      f.status = "error";
      f.text = `No live data: ${(e as Error).message}.`;
      f.next = Date.now() + Math.min(10 * 60_000, 30_000 * 2 ** f.fails);
      if (f.trains.length && Date.now() - Math.max(...f.trains.map((t) => t.at)) > staleMs(pollMs(f.feed))) {
        f.trains = [];
        this.adopt(f, []);
      }
    }
    this.feedList();
  }

  /** Countdown feeds do not name trains: call the nearest train to where one should be by now the same train. */
  private keepIds(prev: LiveTrain[], cur: LiveTrain[]): LiveTrain[] {
    const free = prev.filter((t) => t.inferred);
    let n = 0;
    return cur.map((t) => {
      if (!t.inferred) return t;
      let best = -1;
      let gap = 240;
      free.forEach((p, i) => {
        if (p.lineId !== t.lineId || p.dir !== t.dir) return;
        const d = Math.abs(p.x + (t.at - p.at) / 1000 - t.x);
        if (d < gap) [best, gap] = [i, d];
      });
      const id = best >= 0 ? free.splice(best, 1)[0].id : `${t.id}:${t.at}:${n++}`;
      return { ...t, id };
    });
  }

  private adopt(f: FeedState, trains: LiveTrain[]) {
    const old = new Map(this.live.map((s) => [s.id, s]));
    this.live = this.live.filter((s) => !s.id.startsWith(`${f.feed.id}:`));
    for (const t of trains) {
      const path = this.shown.find((p) => p.line.existing && p.line.id === t.lineId);
      const real = this.realPaths.find((p) => p.line.id === t.lineId);
      if (!path || !real) continue;
      const here = place(real, t.dir, t.x);
      const q = project(path, here.lngLat);
      if (q.off > 300) continue; // this network no longer runs the line there
      const iA = path.line.stations.indexOf(real.line.stations[here.from]);
      const iB = path.line.stations.indexOf(real.line.stations[here.to]);
      const dir: Dir = iA >= 0 && iB >= 0 ? (iB > iA ? 1 : -1) : t.dir;
      const was = old.get(t.id);
      this.live.push({ id: t.id, path, dir, x: dir === 1 ? q.s : path.runS - q.s, at: t.at, drawn: was && was.path === path && was.dir === dir ? was.drawn : null, src: t, gap: pollMs(f.feed) });
    }
  }

  // ------------------------------------------------------------------ frames
  private frame(ms: number) {
    if (document.hidden || !this.net) return;
    const now = Date.now();
    if (this.mode === "live") for (const f of this.feeds) if ((f.status === "idle" || f.status === "ok" || f.status === "error") && now >= f.next) void this.poll(f);
    const dt = ms - this.lastFrame;
    const gap = this.reduced.matches ? 5000 : this.mode === "live" ? 400 : 66;
    if (this.lastFrame && dt < gap) return;
    if (this.mode === "sim" && this.playing && this.lastFrame) {
      this.simT += (Math.min(dt, 1000) / 1000) * this.speed;
      if (this.simT >= DAY_END + 1800) this.simT = DAY_START;
      const s = this.root.querySelector<HTMLInputElement>("#trTime");
      if (s && document.activeElement !== s) s.value = String(Math.round(this.simT / 60));
    }
    this.lastFrame = ms;
    if (this.mode === "off") return;
    const { feats, nLive, nSim, linesLive, t } = this.compose(now);
    this.M.setTrains(feats);
    if (ms - this.lastText > 900) {
      this.lastText = ms;
      this.caption(nLive, nSim, linesLive, t);
    }
  }

  private compose(now: number) {
    const clock = this.mode === "live" ? localClock(this.meta.region.timezone, now).t : this.simT;
    const useLive = this.mode === "live";
    const cond = useLive && this.adjust && this.learned ? this.cond : ON_PLAN;
    const feats: GeoJSON.Feature<GeoJSON.Point, TrainProps>[] = [];
    const st = new Map(this.net!.stations.map((s) => [s.id, s.name]));
    let nLive = 0;
    let nSim = 0;
    const linesLive = new Set<string>();
    const push = (p: LinePath, dir: Dir, x: number, src: "live" | "sim", extra: string) => {
      const q = place(p, dir, x);
      const end = p.line.stations[dir === 1 ? p.line.stations.length - 1 : 0];
      const next = p.line.stations[q.to];
      feats.push({
        type: "Feature",
        properties: { src, color: p.line.color, bearing: q.bearing, tip: `<b>${esc(p.line.name)}</b> to ${esc(st.get(end) ?? "")}<br>next stop ${esc(st.get(next) ?? "")}<br>${extra}` },
        geometry: { type: "Point", coordinates: q.lngLat },
      });
    };
    for (const p of this.shown) {
      const mine = useLive ? this.live.filter((s) => s.path === p && now - s.at < staleMs(s.gap)) : [];
      const h = headwayAt(p.line, clock);
      const simTip = h == null ? `<span class="muted">Simulated</span>` : `<span class="muted">Simulated: a train ${fmt.headway(h / cond.service)}${cond === ON_PLAN ? "" : ", adjusted to today's service"}</span>`;
      if (mine.length) {
        linesLive.add(p.line.id);
        const moving: Train[] = [];
        for (const s of mine) {
          const target = s.x + Math.min(guessS(s.gap), (now - s.at) / 1000) * (s.src.inferred ? 1 : this.cond.pace);
          // ease toward fresh reports instead of jumping; jump if it is far off
          s.drawn = s.drawn == null || Math.abs(target - s.drawn) > 240 ? target : s.drawn + (target - s.drawn) * 0.15;
          const x = Math.min(p.runS, Math.max(0, s.drawn));
          moving.push({ key: s.id, dir: s.dir, x });
          const late = s.src.delayS && s.src.delayS >= 60 ? `, ${Math.round(s.src.delayS / 60)} min late` : "";
          push(p, s.dir, x, "live", `<span class="muted">${s.src.inferred ? "Real train, placed from station countdowns" : "Real train, reported position"}${s.src.label ? ` (${esc(s.src.label)})` : ""}${late}</span>`);
          nLive++;
        }
        const real = this.real.lines.find((l) => l.id === p.line.id);
        const cov = real ? coverage(real, p) : null;
        if (cov && h != null && (cov[0] > 30 || cov[1] < p.runS - 30))
          for (const t of fillUncovered(p, moving, [Math.min(...cov), Math.max(...cov)], (h * 60) / cond.service)) {
            push(p, t.dir, t.x, "sim", `<span class="muted">Simulated beyond today's last stop, spaced from the real trains</span>`);
            nSim++;
          }
      } else
        for (const t of trainsAt(p, clock, cond)) {
          push(p, t.dir, t.x, "sim", simTip);
          nSim++;
        }
    }
    return { feats, nLive, nSim, linesLive: linesLive.size, t: clock };
  }

  // ---------------------------------------------------------------------- UI
  private caption(nLive: number, nSim: number, linesLive: number, t: number) {
    const clock = this.root.querySelector("#trClock")!;
    const out = this.root.querySelector("#trCount")!;
    const place = this.meta.region.name.replace(/ \(.*\)/, "");
    clock.textContent = this.mode === "live" ? `${clockText(t)} now` : clockText(t);
    clock.setAttribute("title", `Local time in ${place}`);
    if (!nLive && !nSim) {
      out.innerHTML = `No trains at this hour. The simulated day runs from ${clockText(DAY_START)} to midnight. <button type="button" class="link" id="trMorning">Show 8 am</button>`;
      out.querySelector("#trMorning")!.addEventListener("click", () => {
        this.simT = 8 * 3600;
        this.setMode("sim");
      });
      return;
    }
    const dot = (k: string) => `<svg class="tdot ${k}" viewBox="0 0 14 20" width="11" height="16" aria-hidden="true"><path d="M7 2l5 6v10H2V8z"/></svg>`;
    const parts = [];
    if (this.mode === "live" && this.feeds.length) parts.push(`<span>${dot("live")}<b>${nLive}</b> real${nLive ? ` on ${linesLive} line${linesLive === 1 ? "" : "s"}` : ""}</span>`);
    parts.push(`<span>${dot("sim")}<b>${nSim}</b> simulated</span>`);
    out.innerHTML = parts.join("");
    const note = this.root.querySelector("#trNote")!;
    note.textContent =
      this.mode !== "live" || !this.feeds.length ? `${this.mode === "live" ? "No live feed is used in this region. " : ""}Every train here is simulated from the network's running times and headways on a weekday.` : this.learned && this.adjust ? `Live lines are running ${Math.round(this.cond.service * 100)}% of the trains in the weekday timetable${Math.abs(this.cond.pace - 1) > 0.03 ? ` at ${Math.round(this.cond.pace * 100)}% of scheduled speed` : ""}. Simulated trains follow suit.` : "Lines without live data run to the weekday timetable.";
  }

  private setMode(m: Mode) {
    this.mode = m;
    this.lastFrame = 0;
    this.lastText = 0;
    if (m === "off") this.M.setTrains([]);
    this.ui();
    announce(m === "off" ? "Trains hidden" : m === "live" && this.feeds.length ? "Showing live and simulated trains" : "Showing simulated trains");
  }

  private ui() {
    const b = (m: Mode, t: string) => `<button type="button" data-m="${m}" aria-pressed="${this.mode === m}">${t}</button>`;
    const anyFeed = this.feeds.length > 0;
    this.root.innerHTML = `
      <div class="tr-row"><span class="tr-title">Trains</span>
        <div class="seg" role="group" aria-label="Which trains to show">${b("live", "Now")}${b("sim", "Any time")}${b("off", "Hide")}</div>
        ${this.mode === "off" ? "" : `<span id="trClock" class="tr-clock"></span>`}
      </div>
      ${
        this.mode === "sim"
          ? `<div class="tr-row"><button type="button" class="icon-btn small" id="trPlay" aria-label="${this.playing ? "Pause" : "Play"}">${this.playing ? "❚❚" : "►"}</button>
          <input id="trTime" type="range" min="${DAY_START / 60}" max="${DAY_END / 60}" step="1" value="${Math.round(this.simT / 60)}" aria-label="Time of day" />
          <label class="tr-speed"><span class="visually-hidden">Speed</span><select id="trSpeed">${[1, 10, 30, 120].map((s) => `<option value="${s}" ${s === this.speed ? "selected" : ""}>${s}×</option>`).join("")}</select></label></div>`
          : ""
      }
      ${this.mode === "off" ? "" : `<div id="trCount" class="tr-count"></div>`}
      ${
        this.mode === "off"
          ? ""
          : `<details class="tr-src"><summary>${this.mode === "live" && this.feeds.some((f) => f.status === "key") && this.feeds.every((f) => f.status === "key" || f.status === "blocked") ? "See real trains (needs a free key)" : "Where these positions come from"}</summary><p id="trNote" class="small muted"></p>
        ${this.mode === "live" && anyFeed ? `<label class="check small"><input type="checkbox" id="trAdjust" ${this.adjust ? "checked" : ""} /> Adjust simulated trains to today's real service</label><ul id="trFeeds"></ul>` : ""}</details>`
      }`;
    this.root.querySelectorAll<HTMLButtonElement>("[data-m]").forEach((x) => x.addEventListener("click", () => this.setMode(x.dataset.m as Mode)));
    this.root.querySelector("#trPlay")?.addEventListener("click", () => {
      this.playing = !this.playing;
      this.ui();
    });
    this.root.querySelector<HTMLInputElement>("#trTime")?.addEventListener("input", (e) => {
      this.simT = Number((e.target as HTMLInputElement).value) * 60;
      this.lastText = 0;
    });
    this.root.querySelector<HTMLSelectElement>("#trSpeed")?.addEventListener("change", (e) => (this.speed = Number((e.target as HTMLSelectElement).value)));
    this.root.querySelector<HTMLInputElement>("#trAdjust")?.addEventListener("change", (e) => (this.adjust = (e.target as HTMLInputElement).checked));
    this.feedList();
  }

  private feedList() {
    const ul = this.root.querySelector("#trFeeds");
    if (!ul || ul.contains(document.activeElement)) return; // do not pull a key field from under the visitor
    const covered = new Set(this.feeds.map((f) => f.feed.id_prefix));
    const rest = this.real.lines.filter((l) => ![...covered].some((p) => (p ? l.id.startsWith(p) : true))).map((l) => l.name);
    ul.innerHTML =
      this.feeds
        .map(
          (f, i) => `<li><span class="fdot ${f.status}"></span><div><b>${esc(f.feed.name)}</b> <span class="muted">${esc(f.text)}</span>${
            f.feed.key_param && !f.feed.public_key && canRead(f.feed)
              ? `<form data-i="${i}" class="row"><input type="password" autocomplete="off" aria-label="${esc(f.feed.name)} key" placeholder="${storedKey(f.feed) ? "Key saved" : "Paste your key"}" /><button class="btn" type="submit">${storedKey(f.feed) ? "Change" : "Use"}</button>${f.feed.key_url ? `<a href="${esc(f.feed.key_url)}" target="_blank" rel="noopener noreferrer">Get a key</a>` : ""}</form>`
              : ""
          }</div></li>`,
        )
        .join("") + (rest.length ? `<li><span class="fdot blocked"></span><div><b>${esc(rest.join(", "))}</b> <span class="muted">No public feed a web page can read. Simulated.</span></div></li>` : "");
    ul.querySelectorAll<HTMLFormElement>("form").forEach((fm) =>
      fm.addEventListener("submit", (e) => {
        e.preventDefault();
        const f = this.feeds[Number(fm.dataset.i)];
        storeKey(f.feed, fm.querySelector("input")!.value);
        (document.activeElement as HTMLElement | null)?.blur();
        for (const x of this.feeds) if (keyHost(x.feed) === keyHost(f.feed)) this.gate(x);
        this.feedList();
      }),
    );
  }
}
