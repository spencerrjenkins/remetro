import "./style.css";
import { diffNetworks, increment, pairFromHash, sortPlans, splitTrack } from "./compare";
import { announce, currentRegion, DataError, esc, initRegion, load, loadGeometry, loadMeta, loadNetwork, regionFromHash, type Line, type Network, type RegionIndex, type Universe } from "./data";
import { renderDesigns } from "./designs";
import { closeCard, lineCard, renderLines, stationCard } from "./linespane";
import type { MapApi, MapView, ZoneLayer } from "./map";
import { HEADWAY_CLASSES, PALETTE, RIDER_BREAKS, type ColorBy } from "./maplines";
import { renderMethod, SECTIONS } from "./method";
import { renderOverview } from "./overview";
import { Sketch } from "./sketch";
import { $, ctx, errorCard, prettyName, shown, skeleton, type State } from "./state";
import { Trains } from "./trains";
import { renderTrip, tripPick } from "./trip";

const PANES: Record<string, () => void> = { overview: renderOverview, lines: renderLines, trip: renderTrip, designs: renderDesigns, sketch: renderSketch, method: renderMethod };
/** tab names in links made before the panel was reorganized */
const OLD_TABS: Record<string, [string, string?]> = { compare: ["designs"], opt: ["method", "opt"], valid: ["method", "valid"], about: ["method", "about"] };

let S: State;
let M: MapApi;
let sketch: Sketch;
let trains: Trains | null = null;
let loadToken = 0; // guards against out-of-order network loads
let regions: RegionIndex = { default: "dc", regions: [] };

const netSel = () => $<HTMLSelectElement>("netBase");
const propSel = () => $<HTMLSelectElement>("netProp");
const theme = (): "light" | "dark" => (document.documentElement.dataset.theme as "light" | "dark" | undefined) ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

// ------------------------------------------------------------ resilience helpers
function toast(msg: string, retry?: () => void) {
  const t = $("toast");
  t.innerHTML = `${esc(msg)}${retry ? `<button type="button">Retry</button>` : ""}`;
  t.hidden = false;
  t.querySelector("button")?.addEventListener("click", () => {
    t.hidden = true;
    retry?.();
  });
  clearTimeout((toast as any)._t);
  (toast as any)._t = setTimeout(() => (t.hidden = true), 8000);
}

/** A no-op map so the panel keeps working when WebGL or MapLibre is unavailable. */
function nullMap(): MapApi {
  const noop = () => {};
  return {
    map: { resize: noop } as any,
    theme,
    show: noop, setColorBy: noop, setZones: noop, setCandidates: noop, setSketch: noop, setIsochrone: noop, selectLine: noop, setTrains: noop,
    flyToStation: noop, fit: noop, onStationClick: noop, onLineClick: noop, onCandidateClick: noop, setTheme: noop,
  };
}

/** True when the browser can create a WebGL context (MapLibre needs one). */
function webglAvailable(): boolean {
  try {
    const c = document.createElement("canvas");
    return Boolean(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

async function initMap(theme: "light" | "dark", view: MapView): Promise<MapApi> {
  const notice = $("mapNotice");
  if (!webglAvailable()) {
    notice.hidden = false;
    notice.className = "map-notice fatal";
    notice.innerHTML = `<div><b>The map needs WebGL, which this browser has turned off.</b><br><span class="small muted">Every chart and table in the panel still works.</span></div>`;
    return nullMap();
  }
  $("map").addEventListener("basemap-fallback", () => {
    notice.hidden = false;
    notice.textContent = "Basemap tiles could not be loaded; showing the network on a plain background.";
  });
  try {
    // MapLibre is most of the bundle: load it as its own chunk so the panel is not blocked
    const { createMap } = await import("./map");
    return await createMap("map", theme, view);
  } catch (e) {
    console.error(e);
    notice.hidden = false;
    notice.className = "map-notice fatal";
    notice.textContent = "The map could not start. The panel still works.";
    return nullMap();
  }
}

// --------------------------------------------------------------------- boot
function tabFromHash(p: URLSearchParams): [string, string] {
  const t = p.get("tab") ?? "overview";
  const [tab, sec] = OLD_TABS[t] ?? [t in PANES ? t : "overview", p.get("section") ?? undefined];
  return [tab, sec && sec in SECTIONS ? sec : "valid"];
}

async function boot() {
  const saved = localStorage.getItem("remetro-theme") as "light" | "dark" | null;
  if (saved) document.documentElement.dataset.theme = saved;
  $("pane-overview").innerHTML = skeleton();
  const { index, region } = await initRegion();
  regions = index;
  fillRegionPicker(region);
  showRegionName(index.regions.find((r) => r.id === region)?.name ?? "");
  const meta = await loadMeta();
  sortPlans(meta);
  showRegionName(meta.region.name);
  const params = new URLSearchParams(location.hash.slice(1));
  const pair = pairFromHash(params, meta);
  const [map, geom, base, prop, real] = await Promise.all([
    initMap(theme(), { center: meta.region.center, bounds: meta.region.bounds }),
    // without surveyed track, lines are drawn straight between stations
    loadGeometry().catch(() => ({})),
    loadNetwork(pair.base),
    pair.prop ? loadNetwork(pair.prop).catch(() => null) : null,
    loadNetwork(meta.roles.existing).catch(() => null),
  ]);
  M = map;
  const [tab, method] = tabFromHash(params);
  S = { meta, base, prop, diff: diffNetworks(base, prop, splitTrack(meta)), inc: prop && increment(base, prop, meta), geom, zones: null, universe: null, tab, method, tripFrom: null, tripTo: null };
  Object.assign(ctx, { S, M, setPair, selectTab, selectLine });
  fillPickers();
  sketch = new Sketch(M, () => S.universe, renderSketch);
  if (real) trains = new Trains(M, $("trains"), meta, real, geom);
  wire();
  showPair();
  fitNetwork();
  selectTab(S.tab);
  load<GeoJSON.FeatureCollection>("zones.geojson")
    .then((z) => {
      if (!z || !Array.isArray(z.features)) throw new DataError("not a FeatureCollection", "zones.geojson");
      S.zones = z;
      applyZones();
      if (S.tab === "overview") renderPane("overview");
    })
    .catch((e) => toast(`Neighborhood layer unavailable: ${e.message ?? e}`));
  layoutHeaderVar();
}

/** Header region selector, shown only when the bundle has more than one region. */
function fillRegionPicker(region: string) {
  const wrap = $("regionPicker");
  const sel = $<HTMLSelectElement>("region");
  if (!wrap || !sel || regions.regions.length < 2) return;
  sel.innerHTML = regions.regions.map((r) => `<option value="${esc(r.id)}">${esc(r.name)}</option>`).join("");
  sel.value = region;
  wrap.hidden = false;
  document.querySelector<HTMLElement>(".brand-sub")!.hidden = true;
  sel.addEventListener("change", () => {
    // network ids differ between regions: start the new region from its defaults
    const p = new URLSearchParams({ region: sel.value });
    if (S?.tab) p.set("tab", S.tab);
    history.replaceState(null, "", `#${p}`);
    location.reload();
  });
}

function showRegionName(name: string) {
  const sub = document.querySelector(".brand-sub");
  if (sub && name) sub.textContent = name;
  if (name) document.title = `remetro — ${name}`;
}

function fillPickers() {
  const groups: Record<string, string> = { baseline: "Today and under way", expansion: "Expansion plans", greenfield: "Start from scratch" };
  const main = (id: string) => !id.endsWith("_tripsobj");
  const opts = Object.entries(groups)
    .flatMap(([k, label]) => [
      [label, S.meta.networks.filter((n) => n.kind === k && main(n.id))] as const,
      ...(k === "greenfield" ? [["Plans that aim for most riders", S.meta.networks.filter((n) => !main(n.id))] as const] : []),
    ])
    .filter(([, ns]) => ns.length)
    .map(([label, ns]) => `<optgroup label="${label}">${ns.map((n) => `<option value="${esc(n.id)}">${esc(prettyName(n.id))}</option>`).join("")}</optgroup>`)
    .join("");
  netSel().innerHTML = opts;
  propSel().innerHTML = `<option value="">Nothing (baseline alone)</option>${opts}`;
}

function syncPickers() {
  netSel().value = S.base.name;
  propSel().value = S.prop?.name ?? "";
  for (const o of propSel().options) o.disabled = o.value === S.base.name;
  $<HTMLButtonElement>("swap").disabled = !S.prop;
}

function syncHash() {
  const p = new URLSearchParams(regions.regions.length > 1 ? { region: currentRegion() } : {});
  p.set("base", S.base.name);
  p.set("with", S.prop?.name ?? "");
  p.set("tab", S.tab);
  if (S.tab === "method") p.set("section", S.method);
  history.replaceState(null, "", `#${p}`);
}

/** Open on the railway itself, with every new station in view. */
function fitNetwork() {
  const core = S.prop && S.diff.newStations.size ? shown() : S.base;
  const xs = core.stations.filter((s) => core.lines.some((l) => l.stations.includes(s.id)));
  // a few far-flung commuter stations should not shrink everything else
  const q = (v: number[], p: number) => [...v].sort((a, b) => a - b)[Math.round(p * (v.length - 1))];
  const [w, e, s, n] = [q(xs.map((x) => x.lon), 0.02), q(xs.map((x) => x.lon), 0.98), q(xs.map((x) => x.lat), 0.02), q(xs.map((x) => x.lat), 0.98)];
  const fresh = xs.filter((x) => S.diff.newStations.has(x.id)).map((x) => [x.lon, x.lat] as [number, number]);
  M.fit([[w, s], [e, n], ...fresh], false);
}

/** Put the current pair on the map. */
function showPair() {
  syncPickers();
  closeCard();
  M.show({ base: S.base, prop: S.prop, diff: S.diff, geom: S.geom });
  trains?.setNetwork(shown());
  const delta = [...$<HTMLSelectElement>("zoneLayer").options].find((o) => o.value === "accdelta")!;
  delta.disabled = !S.prop;
  const z = $<HTMLSelectElement>("zoneLayer");
  if (!S.prop && z.value === "accdelta") z.value = "none";
  const by = $<HTMLSelectElement>("colorBy");
  by.querySelector<HTMLOptionElement>('[value="change"]')!.disabled = !S.prop;
  if (!S.prop && by.value === "change") {
    by.value = "line";
    M.setColorBy("line");
  }
  lineKey();
  applyZones();
}

async function setPair(baseId: string, propId: string | null) {
  if (propId === baseId) propId = null;
  const token = ++loadToken;
  const panel = $("panel");
  panel.setAttribute("aria-busy", "true");
  try {
    const [base, prop] = await Promise.all([loadNetwork(baseId), propId ? loadNetwork(propId) : Promise.resolve(null)]);
    if (token !== loadToken) return; // a newer selection superseded this one
    Object.assign(S, { base, prop, diff: diffNetworks(base, prop, splitTrack(S.meta)), inc: prop && increment(base, prop, S.meta) });
    M.setIsochrone(null);
    showPair();
    syncHash();
    renderPane(S.tab);
    announce(prop ? `Comparing ${prettyName(prop.name)} with the baseline, ${prettyName(base.name)}` : `Showing ${prettyName(base.name)}`);
  } catch (e) {
    if (token !== loadToken) return;
    syncPickers();
    toast(`Could not load that network: ${(e as Error).message}`, () => setPair(baseId, propId));
  } finally {
    if (token === loadToken) panel.removeAttribute("aria-busy");
  }
}

function selectLine(line: Line | null, opts: { card?: boolean; fit?: boolean } = {}) {
  const net: Network = line && !shown().lines.includes(line) ? S.base : shown();
  M.selectLine(line ? net : null, line);
  if (!line || !opts.card) closeCard();
  else lineCard(line);
  if (line && opts.fit) {
    const on = new Set(line.stations);
    M.fit(net.stations.filter((s) => on.has(s.id)).map((s) => [s.lon, s.lat]));
  }
}

/** What the lines on the map mean, for the current colouring and pair. */
function lineKey() {
  const by = $<HTMLSelectElement>("colorBy").value as ColorBy;
  const pal = PALETTE[theme()];
  const line = (c: string, cls = "") => `<i class="lk ${cls}" style="--c:${c}"></i>`;
  const row = (sw: string, t: string) => `<li>${sw}<span>${t}</span></li>`;
  const rows: string[] = [];
  if (by === "line") rows.push(row(line("var(--ink-2)"), "Each line in its own color, labeled with its peak frequency"));
  if (by === "change") rows.push(row(line(pal.same), "In both networks"));
  if (by === "headway") HEADWAY_CLASSES.forEach((c, i) => rows.push(row(line(pal.ramp[i]), c.label)));
  const n = RIDER_BREAKS.length;
  if (by === "riders") for (let i = 0; i <= n; i++) rows.push(row(line(pal.ramp[i], `w${i}`), i === 0 ? `under ${RIDER_BREAKS[0].toLocaleString("en-US")} riders a day` : i === n ? `${RIDER_BREAKS[n - 1].toLocaleString("en-US")} or more` : `${RIDER_BREAKS[i - 1].toLocaleString("en-US")}–${RIDER_BREAKS[i].toLocaleString("en-US")}`));
  if (S.prop && S.diff.newSegs.size) rows.push(row(line(by === "change" ? pal.fresh : "var(--ink-2)", "fresh"), "New track in the proposal"));
  if (S.prop && S.diff.goneSegs.size) rows.push(row(line(pal.gone, "gone"), "Only in the baseline"));
  if (S.prop && S.diff.newStations.size) rows.push(row(`<i class="sk" style="--c:${pal.fresh}"></i>`, "New station"));
  $("lineKey").innerHTML = `<p class="small">On the map: <b>${esc(prettyName(shown().name))}</b></p><ul>${rows.join("")}</ul>`;
}

// -------------------------------------------------------------------- wiring
function wire() {
  netSel().addEventListener("change", () => {
    const v = netSel().value;
    // choosing the current proposal as the baseline trades places with it
    void setPair(v, S.prop?.name === v ? S.base.name : (S.prop?.name ?? null));
  });
  propSel().addEventListener("change", () => void setPair(S.base.name, propSel().value || null));
  $("swap").addEventListener("click", () => S.prop && void setPair(S.prop.name, S.base.name));
  window.addEventListener("hashchange", () => {
    // another region: its bundle, networks and map view all differ, so start over
    const wanted = regionFromHash();
    if (wanted && wanted !== currentRegion() && regions.regions.some((r) => r.id === wanted)) return location.reload();
    const p = new URLSearchParams(location.hash.slice(1));
    const { base, prop } = pairFromHash(p, S.meta);
    if (base !== S.base.name || prop !== (S.prop?.name ?? null)) void setPair(base, prop);
    const [tab, sec] = tabFromHash(p);
    if (tab !== S.tab || (tab === "method" && sec !== S.method)) selectTab(tab, sec);
  });
  $<HTMLSelectElement>("zoneLayer").addEventListener("change", applyZones);
  $<HTMLSelectElement>("colorBy").addEventListener("change", (e) => {
    M.setColorBy((e.target as HTMLSelectElement).value as ColorBy);
    lineKey();
  });
  $<HTMLInputElement>("showCandidates").addEventListener("change", async (e) => {
    const box = e.target as HTMLInputElement;
    try {
      if (box.checked && !S.universe) S.universe = await load<Universe>("universe.json");
      M.setCandidates(box.checked ? S.universe : null);
    } catch (err) {
      box.checked = false;
      toast(`Possible station sites unavailable: ${(err as Error).message}`);
    }
  });
  const retheme = () => {
    M.setTheme(theme());
    lineKey();
  };
  $("theme").addEventListener("click", () => {
    const next = theme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("remetro-theme", next);
    retheme();
  });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => !document.documentElement.dataset.theme && retheme());
  // tabs with arrow-key navigation (WAI-ARIA tabs pattern)
  const tabs = [...document.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => selectTab(t.id.replace("tab-", "")));
    t.addEventListener("keydown", (e) => {
      const k = e.key;
      if (k !== "ArrowRight" && k !== "ArrowLeft" && k !== "Home" && k !== "End") return;
      e.preventDefault();
      const j = k === "Home" ? 0 : k === "End" ? tabs.length - 1 : (i + (k === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tabs[j].focus();
      selectTab(tabs[j].id.replace("tab-", ""));
    });
  });
  M.onStationClick((id) => (S.tab === "sketch" ? sketch.add(id) : S.tab === "trip" ? tripPick(id) : stationCard(id)));
  M.onLineClick((id) => {
    if (S.tab === "sketch") return;
    const l = shown().lines.find((x) => x.id === id) ?? null;
    selectLine(l, { card: true });
  });
  M.onCandidateClick((id) => {
    if (S.tab === "sketch") sketch.add(id);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("mapCard").hidden) selectLine(null);
  });
  // mobile bottom sheet
  const panel = $("panel");
  const handle = $("sheetHandle");
  handle.addEventListener("click", () => {
    const exp = !panel.classList.contains("expanded");
    panel.classList.toggle("expanded", exp);
    panel.classList.remove("collapsed");
    handle.setAttribute("aria-expanded", String(exp));
  });
  let y0: number | null = null;
  handle.addEventListener("pointerdown", (e) => {
    y0 = e.clientY;
    handle.setPointerCapture(e.pointerId);
  });
  handle.addEventListener("pointerup", (e) => {
    if (y0 == null) return;
    const dy = e.clientY - y0;
    y0 = null;
    if (Math.abs(dy) < 20) return;
    panel.classList.toggle("expanded", dy < 0 && !panel.classList.contains("collapsed"));
    panel.classList.toggle("collapsed", dy > 0 && !panel.classList.contains("expanded"));
    if (dy < 0 && panel.classList.contains("collapsed")) panel.classList.remove("collapsed");
    if (dy > 0 && panel.classList.contains("expanded")) panel.classList.remove("expanded");
    handle.setAttribute("aria-expanded", String(panel.classList.contains("expanded")));
  });
  let rz = 0;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(rz);
    rz = requestAnimationFrame(layoutHeaderVar);
  });
  // small screens start with the map controls folded away
  if (matchMedia("(max-width: 820px)").matches) $<HTMLDetailsElement>("mapCtl").open = false;
}

function layoutHeaderVar() {
  document.documentElement.style.setProperty("--hdr", `${document.querySelector(".topbar")!.getBoundingClientRect().height}px`);
  M?.map.resize();
}

function selectTab(tab: string, method?: string) {
  if (!(tab in PANES)) tab = "overview";
  S.tab = tab;
  if (method) S.method = method;
  document.querySelectorAll<HTMLButtonElement>('[role="tab"]').forEach((t) => {
    const on = t.id === `tab-${tab}`;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    if (on) t.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
  document.querySelectorAll<HTMLElement>('[role="tabpanel"]').forEach((p) => (p.hidden = p.id !== `pane-${tab}`));
  document.querySelector(".panes")!.scrollTop = 0;
  sketch.setActive(tab === "sketch");
  if (tab === "sketch") selectLine(null);
  if (tab === "sketch" && !S.universe) {
    load<Universe>("universe.json")
      .then((u) => {
        S.universe = u;
        M.setCandidates(u);
        $<HTMLInputElement>("showCandidates").checked = true;
        renderSketch();
      })
      .catch((e) => errorCard($("pane-sketch"), e, () => selectTab("sketch")));
  }
  if (tab !== "trip") M.setIsochrone(null);
  renderPane(tab);
  syncHash();
}

function applyZones() {
  if (S.zones) M.setZones(S.zones, $<HTMLSelectElement>("zoneLayer").value as ZoneLayer, S.base.name, S.prop?.name ?? null);
}

/** Error boundary: one failing pane never takes the app down. */
function renderPane(tab: string) {
  const el = $(`pane-${tab}`);
  try {
    PANES[tab]();
  } catch (e) {
    errorCard(el, e, () => renderPane(tab));
  }
}

function renderSketch() {
  if (S.tab !== "sketch") return;
  $("pane-sketch").innerHTML = sketch.html();
  sketch.bind($("pane-sketch"));
}

window.addEventListener("unhandledrejection", (e) => {
  console.error(e.reason);
  toast(`Unexpected error: ${e.reason?.message ?? e.reason}`);
});

boot().catch((e) => {
  console.error(e);
  const el = $("pane-overview");
  errorCard(el, e, () => location.reload());
  el.insertAdjacentHTML("beforeend", `<p class="small">If you are running locally, build the data bundle with <code>remetro export</code> and reload.</p>`);
});
