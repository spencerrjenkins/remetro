import "./style.css";
import { announce, currentRegion, DataError, esc, fmt, initRegion, load, loadMeta, loadNetwork, regionFromHash, weightedCdf, type Meta, type NetIndex, type Network, type RegionIndex, type Roles, type Universe } from "./data";
import { barChart, figure, lineChart, loadProfile, scatter, scatterLog, stripChart, tableView, tornado } from "./charts";
import type { MapApi, MapView, ZoneLayer } from "./map";
import { Router } from "./router";
import { Sketch } from "./sketch";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const CAT = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)", "var(--s8)"];
const ALGO: Record<string, string> = { random: "Random", greedy: "Greedy", sa: "Sim. annealing", alns: "ALNS", mmas: "MAX–MIN ant", ga: "Genetic", nsga2: "NSGA-II" };
const TABS = ["overview", "compare", "lines", "trip", "sketch", "opt", "valid", "about"];
const GROUPS: Record<string, string> = { all: "All residents", low_income: "Low-income", minority: "People of color", zero_vehicle_hh: "Zero-vehicle households" };

interface State {
  meta: Meta;
  a: Network;
  b: Network | null;
  zones: GeoJSON.FeatureCollection | null;
  universe: Universe | null;
  tab: string;
  tripFrom: string | null;
  tripTo: string | null;
}
let S: State;
let M: MapApi;
let sketch: Sketch;
let loadToken = 0; // guards against out-of-order network loads
let regions: RegionIndex = { default: "dc", regions: [] };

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

const skeleton = () => `<div class="skeleton" aria-hidden="true"><i></i><i></i><i></i></div>`;

function errorCard(el: HTMLElement, e: unknown, retry?: () => void) {
  console.error(e);
  const msg = e instanceof Error ? e.message : String(e);
  el.innerHTML = `<div class="error-card" role="alert"><h2>Something went wrong here</h2><p class="small">${esc(msg)}</p>${
    e instanceof DataError ? `<p class="small muted">The data bundle may be incomplete. Rebuild it with <code>remetro export</code>.</p>` : ""
  }${retry ? `<button class="btn" type="button">Try again</button>` : ""}</div>`;
  el.querySelector("button")?.addEventListener("click", () => retry?.());
}

/** A no-op map so the panel keeps working when WebGL or MapLibre is unavailable. */
function nullMap(): MapApi {
  const noop = () => {};
  return {
    map: { resize: noop } as any,
    showNetwork: noop, setZones: noop, setCandidates: noop, setSketch: noop, setIsochrone: noop,
    highlightLine: noop, flyToStation: noop, onStationClick: noop, onCandidateClick: noop, setTheme: noop,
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
async function boot() {
  const saved = localStorage.getItem("remetro-theme") as "light" | "dark" | null;
  const theme = saved ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  if (saved) document.documentElement.dataset.theme = saved;
  $("pane-overview").innerHTML = skeleton();
  const { index, region } = await initRegion();
  regions = index;
  fillRegionPicker(region);
  showRegionName(index.regions.find((r) => r.id === region)?.name ?? "");
  const meta = await loadMeta();
  showRegionName(meta.region.name);
  M = await initMap(theme, { center: meta.region.center, bounds: meta.region.bounds });
  const params = new URLSearchParams(location.hash.slice(1));
  const ids = meta.networks.map((n) => n.id);
  const { existing, committed } = meta.roles;
  const preferred = ["expansion_25B", "greenfield", committed, existing].find((x) => ids.includes(x)) ?? ids[0];
  const aId = ids.includes(params.get("a") ?? "") ? params.get("a")! : preferred;
  const bWanted = params.has("b") ? params.get("b")! : defaultComparator(aId, ids, meta.roles);
  const bId = bWanted && ids.includes(bWanted) && bWanted !== aId ? bWanted : null;
  const [a, b] = await Promise.all([loadNetwork(aId), bId ? loadNetwork(bId).catch(() => null) : Promise.resolve(null)]);
  const tab = TABS.includes(params.get("tab") ?? "") ? params.get("tab")! : "overview";
  S = { meta, a, b, zones: null, universe: null, tab, tripFrom: null, tripTo: null };
  fillPickers();
  sketch = new Sketch(M, () => S.universe, renderSketch);
  wire();
  M.showNetwork(a, b);
  selectTab(S.tab, false);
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

/** The do-minimum each design is measured against (mirrors evaluate.comparator). */
function defaultComparator(id: string, ids: string[], roles: Roles): string | null {
  const c = id === roles.existing ? null : id === roles.committed || id.startsWith("greenfield") ? roles.existing : roles.committed;
  return c && c !== id && ids.includes(c) ? c : null;
}

/** Header region selector, shown only when the bundle has more than one region. */
function fillRegionPicker(region: string) {
  const wrap = $("regionPicker");
  const sel = $<HTMLSelectElement>("region");
  if (!wrap || !sel || regions.regions.length < 2) return;
  sel.innerHTML = regions.regions.map((r) => `<option value="${esc(r.id)}">${esc(r.name)}</option>`).join("");
  sel.value = region;
  wrap.hidden = false;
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
  const groups: Record<string, string> = { baseline: "Existing / committed", expansion: "Expansion designs", greenfield: "Greenfield redesigns" };
  const opts = (withNone: boolean) =>
    (withNone ? `<option value="">— none —</option>` : "") +
    Object.entries(groups)
      .map(([k, label]) => {
        const ns = S.meta.networks.filter((n) => n.kind === k);
        return ns.length ? `<optgroup label="${label}">${ns.map((n) => `<option value="${esc(n.id)}">${esc(prettyName(n.id))}</option>`).join("")}</optgroup>` : "";
      })
      .join("");
  $<HTMLSelectElement>("netA").innerHTML = opts(false);
  $<HTMLSelectElement>("netB").innerHTML = opts(true);
  $<HTMLSelectElement>("netA").value = S.a.name;
  $<HTMLSelectElement>("netB").value = S.b?.name ?? "";
}

function prettyName(id: string): string {
  const { roles, region, networks } = S.meta;
  if (id === roles.existing) return `${region.metro_name} today`;
  if (id === roles.committed) return networks.find((n) => n.id === id)?.title || `${region.metro_name} + committed projects`;
  const sfx = id.endsWith("_tripsobj") ? " (ridership objective)" : "";
  const core = id.replace(/_tripsobj$/, "");
  if (core === "greenfield") return `Greenfield redesign${sfx}`;
  const m = core.match(/^expansion_(\d+)B$/);
  if (m) return `Expansion — $${m[1]}B budget${sfx}`;
  return id;
}

function syncHash() {
  const p = new URLSearchParams(regions.regions.length > 1 ? { region: currentRegion() } : {});
  p.set("a", S.a.name);
  p.set("b", S.b?.name ?? "");
  p.set("tab", S.tab);
  history.replaceState(null, "", `#${p}`);
}

async function setNetworks(aId: string, bId: string | null) {
  const token = ++loadToken;
  const panel = $("panel");
  panel.setAttribute("aria-busy", "true");
  try {
    const [a, b] = await Promise.all([loadNetwork(aId), bId ? loadNetwork(bId) : Promise.resolve(null)]);
    if (token !== loadToken) return; // a newer selection superseded this one
    const changedA = a.name !== S.a.name;
    S.a = a;
    S.b = b;
    if (changedA) {
      S.tripFrom = S.tripTo = null;
      M.setIsochrone(null);
    }
    $<HTMLSelectElement>("netA").value = a.name;
    $<HTMLSelectElement>("netB").value = b?.name ?? "";
    M.showNetwork(S.a, S.b);
    applyZones();
    render();
    announce(b ? `Showing ${prettyName(a.name)} compared with ${prettyName(b.name)}` : `Showing ${prettyName(a.name)}`);
  } catch (e) {
    if (token !== loadToken) return;
    $<HTMLSelectElement>("netA").value = S.a.name;
    $<HTMLSelectElement>("netB").value = S.b?.name ?? "";
    toast(`Could not load that network: ${(e as Error).message}`, () => setNetworks(aId, bId));
  } finally {
    if (token === loadToken) panel.removeAttribute("aria-busy");
  }
}

// -------------------------------------------------------------------- wiring
function wire() {
  $<HTMLSelectElement>("netA").addEventListener("change", (e) => {
    const v = (e.target as HTMLSelectElement).value;
    const b = S.b?.name === v ? null : S.b?.name ?? null;
    setNetworks(v, b);
  });
  $<HTMLSelectElement>("netB").addEventListener("change", (e) => {
    const v = (e.target as HTMLSelectElement).value;
    setNetworks(S.a.name, v && v !== S.a.name ? v : null);
  });
  window.addEventListener("hashchange", () => {
    // another region: its bundle, networks and map view all differ, so start over
    const wanted = regionFromHash();
    if (wanted && wanted !== currentRegion() && regions.regions.some((r) => r.id === wanted)) return location.reload();
    const p = new URLSearchParams(location.hash.slice(1));
    const ids = S.meta.networks.map((n) => n.id);
    const a = p.get("a");
    const b = p.get("b") || null;
    if (a && ids.includes(a) && (a !== S.a.name || b !== (S.b?.name ?? null))) setNetworks(a, b && ids.includes(b) ? b : null);
    const t = p.get("tab");
    if (t && TABS.includes(t) && t !== S.tab) selectTab(t);
  });
  $<HTMLSelectElement>("zoneLayer").addEventListener("change", applyZones);
  $<HTMLInputElement>("showCandidates").addEventListener("change", async (e) => {
    const box = e.target as HTMLInputElement;
    try {
      if (box.checked && !S.universe) S.universe = await load<Universe>("universe.json");
      M.setCandidates(box.checked ? S.universe : null);
    } catch (err) {
      box.checked = false;
      toast(`Candidate stations unavailable: ${(err as Error).message}`);
    }
  });
  $("theme").addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("remetro-theme", next);
    M.setTheme(next);
  });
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
  M.onStationClick((id) => {
    if (S.tab === "sketch") return sketch.add(id);
    if (!S.tripFrom || (S.tripFrom && S.tripTo)) {
      S.tripFrom = id;
      S.tripTo = null;
    } else S.tripTo = id;
    if (S.tab !== "trip") selectTab("trip");
    else renderTrip();
  });
  M.onCandidateClick((id) => {
    if (S.tab === "sketch") sketch.add(id);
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
}

function layoutHeaderVar() {
  document.documentElement.style.setProperty("--hdr", `${document.querySelector(".topbar")!.getBoundingClientRect().height}px`);
  M?.map.resize();
}

function selectTab(tab: string, focusPanel = false) {
  if (!TABS.includes(tab)) tab = "overview";
  S.tab = tab;
  document.querySelectorAll<HTMLButtonElement>('[role="tab"]').forEach((t) => {
    const on = t.id === `tab-${tab}`;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
  });
  document.querySelectorAll<HTMLElement>('[role="tabpanel"]').forEach((p) => (p.hidden = p.id !== `pane-${tab}`));
  sketch.setActive(tab === "sketch");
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
  if (focusPanel) $("panel").focus();
}

function applyZones() {
  if (!S.zones) return;
  const layer = $<HTMLSelectElement>("zoneLayer").value as ZoneLayer;
  M.setZones(S.zones, layer, S.a.name, S.b?.name ?? null);
}

function render() {
  syncHash();
  renderPane(S.tab);
}

/** Error boundary: one failing pane never takes the app down. */
function renderPane(tab: string) {
  const fn = ({ overview: renderOverview, compare: renderCompare, lines: renderLines, trip: renderTrip, sketch: renderSketch, opt: renderOpt, valid: renderValid, about: renderAbout } as Record<string, () => void | Promise<void>>)[tab];
  const el = $(`pane-${tab}`);
  if (!fn || !el) return;
  try {
    const r = fn();
    if (r instanceof Promise) r.catch((e) => errorCard(el, e, () => renderPane(tab)));
  } catch (e) {
    errorCard(el, e, () => renderPane(tab));
  }
}

// ------------------------------------------------------------------ overview
function delta(a?: number | null, b?: number | null, f: (x: number) => string = fmt.k, goodUp = true): string {
  if (a == null || b == null || !isFinite(a) || !isFinite(b) || !S.b) return "";
  const d = a - b;
  if (Math.abs(d) < 1e-9) return `<span class="delta">±0</span>`;
  const up = d > 0;
  const good = up === goodUp;
  return `<span class="delta ${good ? "up" : "down"}" aria-label="${up ? "up" : "down"} ${f(Math.abs(d))} versus comparison">${up ? "▲" : "▼"} ${f(Math.abs(d))}</span>`;
}

function kpi(label: string, value: string, sub = "", d = "", cls = ""): string {
  return `<div class="kpi ${cls}"><div class="label">${label}</div><div class="value">${value}</div><div class="sub">${sub} ${d}</div></div>`;
}

/** Per-zone 45-minute job access for one network with population weights by group. */
function zoneAccess(netId: string): { acc: number[]; w: Record<string, number[]> } | null {
  if (!S.zones) return null;
  const key = `acc45_${netId}`;
  const feats = S.zones.features.filter((f) => f.properties && Number.isFinite(f.properties[key]));
  if (!feats.length) return null;
  const p = (f: GeoJSON.Feature, k: string) => Number(f.properties![k]) || 0;
  return {
    acc: feats.map((f) => p(f, key)),
    w: {
      all: feats.map((f) => p(f, "pop")),
      low_income: feats.map((f) => p(f, "pop") * p(f, "low_inc")),
      minority: feats.map((f) => p(f, "pop") * p(f, "minority")),
      zero_vehicle_hh: feats.map((f) => p(f, "pop") * p(f, "zero_veh")),
    },
  };
}

function renderOverview() {
  const a = S.a.summary;
  const b = S.b?.summary;
  const c = a.cost;
  const acc = a.accessibility ?? {};
  const bacc = b?.accessibility ?? {};
  const design = S.a.design;
  const inc = a.incremental;
  const ci = a.weekday_trips_ci90;
  const ub = a.user_benefit;
  const suff = acc.sufficiency_jobs as number | undefined;
  const el = $("pane-overview");
  const objective = design?.objective === "trips" ? "weekday ridership" : "annual user benefit";
  el.innerHTML = `
    <h2>${esc(prettyName(S.a.name))}</h2>
    <p class="muted small">${design ? `Found by <b>${esc(ALGO[design.algorithm] ?? design.algorithm)}</b> (seed ${design.seed}), maximizing ${objective} within a ${fmt.busd(design.budget_musd)} capital budget.` : esc(S.a.title)}${S.b ? ` Compared with <b>${esc(prettyName(S.b.name))}</b>.` : ""}</p>
    <div class="kpis">
      ${kpi("Weekday trips", fmt.k(a.weekday_trips), ci ? `90% CI ${fmt.k(ci[0])}–${fmt.k(ci[1])}` : "", delta(a.weekday_trips, b?.weekday_trips))}
      ${kpi("User benefit", fmt.musdYr(ub?.musd_per_year), "consumer surplus vs. no rail", delta(ub?.musd_per_year, b?.user_benefit?.musd_per_year, fmt.busd))}
      ${kpi(inc && !S.a.name.startsWith("greenfield") ? "New capital cost (P50)" : "Capital cost (P50)", fmt.busd(c?.capex_p50_musd), c?.capex_mc ? `P80 ${fmt.busd(c.capex_mc.raw.p80)}` : "")}
      ${kpi("Operating cost", fmt.musdYr(c?.om_musd_per_year), "calibrated to NTD 2025", delta(c?.om_musd_per_year, b?.cost?.om_musd_per_year, fmt.busd, false))}
      ${
        inc
          ? kpi(
              "Benefit–cost ratio",
              inc.dominates_comparator ? "Dominates" : inc.capital_sunk ? "n/a" : fmt.two(inc.bcr),
              inc.dominates_comparator
                ? `more benefit at lower cost than ${esc(prettyName(inc.comparator))}`
                : inc.capital_sunk
                  ? "committed project: capital already sunk"
                  : `user benefits only, vs. ${esc(prettyName(inc.comparator))}`,
            ) +
            kpi("Cost per new trip", fmt.usd(inc.usd_per_new_trip), `${fmt.k(inc.weekday_trips)} new weekday trips`)
          : ""
      }
      ${kpi("Jobs within 45 min", fmt.k(acc.jobs_45min?.all), "avg. resident, rail + walk", delta(acc.jobs_45min?.all, bacc.jobs_45min?.all))}
      ${kpi("Transfers per trip", fmt.two(a.transfers_per_trip), "model (see Validation)", delta(a.transfers_per_trip, b?.transfers_per_trip, (x) => x.toFixed(2), false))}
    </div>
    ${inc?.bcr != null && inc.bcr < 1 ? `<div class="callout">A benefit–cost ratio below 1 here counts <b>user benefits only</b> (time and cost savings to riders). It omits decongestion, emissions, safety, reliability and agglomeration benefits, which a full USDOT benefit–cost analysis would add. Use it to rank designs, not as a funding verdict.</div>` : ""}
    <div id="ovCharts"></div>
    <h3>Who gains access</h3>
    <table><thead><tr><th>Group</th><th class="num">Jobs ≤ 30 min</th><th class="num">≤ 45 min</th><th class="num">≤ 60 min</th></tr></thead><tbody>
      ${Object.keys(GROUPS).map((g) => `<tr><td>${GROUPS[g]}</td>${[30, 45, 60].map((t) => `<td class="num">${fmt.k(acc[`jobs_${t}min`]?.[g])}</td>`).join("")}</tr>`).join("")}
    </tbody></table>
    <p class="small muted">Palma ratio (top 10% ÷ bottom 40% of residents by job access, 45 min): <b>${fmt.one(acc.palma_45min)}</b>${bacc.palma_45min ? ` vs ${fmt.one(bacc.palma_45min)}` : ""}. Lower is more equal.</p>
    <h3>Coverage (800 m of a station)</h3>
    <div class="kpis">
      ${kpi("Residents", fmt.pct(a.coverage?.pop_share), fmt.k(a.coverage?.pop), delta(a.coverage?.pop_share, b?.coverage?.pop_share, (x) => fmt.pct(x)))}
      ${kpi("Jobs", fmt.pct(a.coverage?.jobs_share), fmt.k(a.coverage?.jobs), delta(a.coverage?.jobs_share, b?.coverage?.jobs_share, (x) => fmt.pct(x)))}
    </div>
    ${inc?.cig ? `<h3>Federal New Starts–style measures</h3><table><tbody>
      <tr><td>Weekday boardings on the new lines</td><td class="num">${fmt.k(inc.cig.project_boardings_per_weekday)}</td></tr>
      <tr><td>…with transit-dependent riders counted ×${inc.cig.transit_dependent_weight}</td><td class="num">${fmt.k(inc.cig.weighted_project_boardings)}</td></tr>
      <tr><td>Annualized cost per project boarding</td><td class="num">${fmt.usd(inc.cig.annualized_cost_per_project_boarding_usd)}</td></tr>
    </tbody></table><p class="small muted">These follow the definitions of FTA's Capital Investment Grants mobility and cost-effectiveness measures. They are not FTA ratings: boardings are an upper bound on linked trips.</p>` : ""}
    ${c?.km_by_align ? `<h3>Fleet & cost</h3><table><tbody>
      <tr><td>Fleet</td><td class="num">${fmt.int(c.trains)} trains · ${fmt.int(c.cars)} cars</td></tr>
      ${c.capex_mc ? `<tr><td>With optimism-bias uplift (P50)</td><td class="num">${fmt.busd(c.capex_mc.with_optimism_bias_p50)}</td></tr>` : ""}
      ${c.capex_full_replacement_musd ? `<tr><td>Whole system at replacement cost</td><td class="num">${fmt.busd(c.capex_full_replacement_musd)}</td></tr>` : ""}
      ${c.usd_per_trip_full_cost ? `<tr><td>Cost per trip (whole system, annualized + O&M)</td><td class="num">${fmt.usd(c.usd_per_trip_full_cost)}</td></tr>` : ""}</tbody></table>` : ""}
    <div class="callout">Ridership is modeled weekday station entries from a mode-choice model calibrated to ACS commuting and scaled to the observed average weekday ridership of the existing ${esc(S.meta.region.metro_name)} system<span id="scaleNote"></span>. Costs are AACE Class 5 concept estimates (−50%/+100%). See the <a href="#" data-tab="valid">Validation</a> and <a href="#" data-tab="about">About</a> tabs.</div>`;
  // the scale target lives in validation.json (choice_model.scale_source); fill it in when available
  load<any>("validation.json")
    .then((v) => {
      const src = v?.choice_model?.scale_source;
      const n = Number(src?.weekday_entries);
      const note = document.getElementById("scaleNote");
      if (note && Number.isFinite(n) && n > 0) note.textContent = ` (${fmt.int(n)}${src.period ? `, ${src.period}` : ""})`;
    })
    .catch(() => {});
  el.querySelectorAll<HTMLAnchorElement>("[data-tab]").forEach((x) => x.addEventListener("click", (e) => (e.preventDefault(), selectTab(x.dataset.tab!))));
  const box = $("ovCharts");

  // phasing: which line to build first
  const ph = a.phasing;
  if (ph && ph.length > 1) {
    const b0 = ph[0].benefit_musd_yr;
    const c0 = ph[0].capex_musd;
    const pts: [number, number][] = ph.map((s) => [(s.capex_musd - c0) / 1000, s.benefit_musd_yr - b0]);
    const names = new Map(S.a.lines.map((l) => [l.id, l.name]));
    box.appendChild(
      figure(
        lineChart("Added user benefit as lines are built in sequence", [{ name: "Cumulative", color: CAT[0], pts }], "cumulative new capital ($B)", "added benefit ($M/yr)", {
          step: true,
          yfmt: (v) => fmt.int(v),
          xfmt: (v) => fmt.one(v),
        }),
        `Each step adds the line with the most added annual user benefit per dollar of capital, starting from ${esc(prettyName(a.incremental?.comparator ?? "the committed network"))}. A steep first step means an early, partial build captures much of the design's value.`,
        tableView(
          ["Stage", "Line", "Cumulative capital", "Added benefit ($M/yr)", "Weekday trips"],
          ph.map((s) => [String(s.stage), s.line ? names.get(s.line) ?? s.line : "committed network", fmt.busd(s.capex_musd - c0), fmt.int(s.benefit_musd_yr - b0), Math.round(s.weekday_trips)]),
        ),
      ),
    );
  }

  // access distribution (population-weighted CDF of jobs reachable in 45 min)
  const za = zoneAccess(S.a.name);
  if (za) {
    const zb = S.b ? zoneAccess(S.b.name) : null;
    const hi = Math.max(...za.acc, ...(zb?.acc ?? [])) || 1;
    const xs = Array.from({ length: 80 }, (_, i) => Math.pow(10, 3 + (Math.log10(hi) - 3) * (i / 79)));
    const cdfA = weightedCdf(za.acc, za.w.all, xs);
    const series = [{ name: prettyName(S.a.name), color: CAT[0], pts: xs.map((x, i) => [x, cdfA[i]] as [number, number]) }];
    if (zb) {
      const cdfB = weightedCdf(zb.acc, zb.w.all, xs);
      series.push({ name: prettyName(S.b!.name), color: CAT[1], pts: xs.map((x, i) => [x, cdfB[i]] as [number, number]) });
    }
    box.appendChild(
      figure(
        lineChart("Share of residents reaching at most N jobs within 45 minutes", series, "jobs reachable in 45 min", "share of residents", {
          xlog: true,
          yr: [0, 1],
          yfmt: (v) => fmt.pct(v, 0),
          xfmt: fmt.k,
        }),
        `A curve further right means more residents reach more jobs. ${suff ? `The sufficiency standard used below is ${fmt.k(suff)} jobs.` : ""}`,
      ),
    );
  }

  // sufficiency: share of each group below the access standard
  const sa = acc.share_below_sufficiency_45min as Record<string, number> | undefined;
  if (sa) {
    const sb = bacc.share_below_sufficiency_45min as Record<string, number> | undefined;
    const groups = Object.keys(GROUPS).filter((g) => g in sa);
    const series = [{ name: prettyName(S.a.name), color: CAT[0] }, ...(sb ? [{ name: prettyName(S.b!.name), color: CAT[1] }] : [])];
    box.appendChild(
      figure(
        barChart(
          `Residents below ${fmt.k(suff)} jobs in 45 minutes, by group`,
          groups.map((g) => ({ label: GROUPS[g], values: [sa[g], ...(sb ? [sb[g] ?? null] : [])] })),
          series,
          { vfmt: (v) => fmt.pct(v, 0) },
        ),
        "Sufficiency view of equity: the share of each group that falls short of a minimum access standard (lower is better). The standard is a normative choice; the 30- and 60-minute versions are in the evaluation files.",
        tableView(["Group", ...series.map((s) => s.name)], groups.map((g) => [GROUPS[g], fmt.pct(sa[g]), ...(sb ? [fmt.pct(sb[g])] : [])])),
      ),
    );
  }

  // capital by alignment
  if (c?.km_by_align) {
    const lab: Record<string, string> = { tunnel: "Tunnel", elevated: "Elevated", at_grade: "At grade" };
    const rows = Object.entries(c.km_by_align).map(([k, v]) => ({ label: lab[k] ?? k, values: [v] }));
    box.appendChild(figure(barChart("Route length by alignment type", rows, [{ name: "km", color: CAT[0] }], { vfmt: (v) => `${fmt.one(v)} km` }), "Tunnels cost several times more per km than elevated or at-grade track, so the alignment mix drives the capital cost."));
  }
}

// ------------------------------------------------------------------- compare
function renderCompare() {
  const el = $("pane-compare");
  const nets = S.meta.networks.filter((n) => !n.id.endsWith("_tripsobj"));
  const alt = S.meta.networks.filter((n) => n.id.endsWith("_tripsobj"));
  el.innerHTML = `<h2>All networks side by side</h2>
    <p class="muted small">Every network evaluated with the same model. ${
      S.meta.roles.committed !== S.meta.roles.existing
        ? `Expansion designs are measured against the committed network (${esc(prettyName(S.meta.roles.committed))}); greenfield redesigns against ${esc(prettyName(S.meta.roles.existing))}.`
        : `Expansion designs and greenfield redesigns are measured against ${esc(prettyName(S.meta.roles.existing))}.`
    }</p>
    <div class="seg" role="group" aria-label="Measure"><button type="button" data-m="benefit" aria-pressed="true">User benefit</button><button type="button" data-m="trips" aria-pressed="false">Weekday trips</button><button type="button" data-m="access" aria-pressed="false">Job access</button></div>
    <div id="cmpBars"></div><div id="cmpScatter"></div><div id="cmpAlt"></div>`;
  const measures: Record<string, { label: string; get: (n: NetIndex) => number | null | undefined; f: (v: number) => string }> = {
    benefit: { label: "Annual user benefit ($M/yr)", get: (n) => n.user_benefit_musd_yr, f: (v) => fmt.busd(v) },
    trips: { label: "Weekday trips", get: (n) => n.weekday_trips, f: fmt.k },
    access: { label: "Jobs reachable in 45 min (avg. resident)", get: (n) => n.jobs_45_all, f: fmt.k },
  };
  const draw = (m: string) => {
    const ms = measures[m];
    const rows = nets.map((n) => ({ label: prettyName(n.id), values: [ms.get(n) ?? null], note: n.incremental?.comparator ? `vs. ${prettyName(n.incremental.comparator)}: ${n.incremental.weekday_trips >= 0 ? "+" : ""}${fmt.k(n.incremental.weekday_trips)} trips` : undefined }));
    const box = $("cmpBars");
    box.innerHTML = "";
    box.appendChild(
      figure(
        barChart(`${ms.label}, by network`, rows, [{ name: ms.label, color: CAT[0] }], { vfmt: ms.f, highlight: prettyName(S.a.name) }),
        "The network shown on the map is in bold.",
        tableView(["Network", ms.label], nets.map((n) => [prettyName(n.id), ms.f(ms.get(n) ?? NaN)])),
      ),
    );
    el.querySelectorAll<HTMLButtonElement>(".seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.m === m)));
  };
  el.querySelectorAll<HTMLButtonElement>(".seg button").forEach((b) => b.addEventListener("click", () => draw(b.dataset.m!)));
  draw("benefit");

  // added benefit vs added cost (the value-for-money view)
  const inc = nets.filter((n) => n.incremental && Number.isFinite(n.incremental.user_benefit_musd_per_year ?? NaN));
  if (inc.length) {
    const pts = inc.map((n, i) => ({
      x: n.incremental!.annualized_cost_musd,
      y: n.incremental!.user_benefit_musd_per_year!,
      label: n.id === S.meta.roles.committed && n.id !== S.meta.roles.existing ? "Committed projects" : prettyName(n.id).replace("Expansion — ", ""),
      color: CAT[i % CAT.length],
      tip: `<b>${esc(prettyName(n.id))}</b><br>annualized cost ${fmt.musdYr(n.incremental!.annualized_cost_musd)}<br>added benefit ${fmt.musdYr(n.incremental!.user_benefit_musd_per_year)}<br>BCR ${n.incremental!.dominates_comparator ? "dominates" : fmt.two(n.incremental!.bcr)} · vs. ${esc(prettyName(n.incremental!.comparator))}`,
    }));
    $("cmpScatter").appendChild(
      figure(
        scatter("Added annual user benefit vs. added annualized cost", pts, "annualized capital + O&M ($M/yr)", "added user benefit ($M/yr)", { xfmt: (v) => fmt.int(v), yfmt: (v) => fmt.int(v), diagonal: true }),
        "Each point compares a network with its do-minimum. Points above the dashed line have user benefits exceeding costs (BCR > 1); user benefits only.",
        tableView(
          ["Network", "Added cost ($M/yr)", "Added benefit ($M/yr)", "BCR", "New weekday trips", "$/new trip"],
          inc.map((n) => [prettyName(n.id), fmt.int(n.incremental!.annualized_cost_musd), fmt.int(n.incremental!.user_benefit_musd_per_year), fmt.two(n.incremental!.bcr), Math.round(n.incremental!.weekday_trips), fmt.usd(n.incremental!.usd_per_new_trip)]),
        ),
      ),
    );
  }
  if (alt.length) {
    const pairs = alt
      .map((n) => ({ alt: n, main: nets.find((m) => m.id === n.id.replace(/_tripsobj$/, "")) }))
      .filter((p) => p.main);
    $("cmpAlt").innerHTML = `<h3>Does the objective matter?</h3><p class="small muted">The same scenarios re-optimized to maximize weekday ridership instead of user benefit (objective sensitivity).</p>
      <table><thead><tr><th>Scenario</th><th class="num">Benefit-optimized</th><th class="num">Ridership-optimized</th></tr></thead><tbody>${pairs
        .map(
          (p) =>
            `<tr><td>${esc(prettyName(p.main!.id))}</td><td class="num">${fmt.k(p.main!.weekday_trips)} trips<br><span class="muted">${fmt.musdYr(p.main!.user_benefit_musd_yr)}</span></td><td class="num">${fmt.k(p.alt.weekday_trips)} trips<br><span class="muted">${fmt.musdYr(p.alt.user_benefit_musd_yr)}</span></td></tr>`,
        )
        .join("")}</tbody></table>`;
  }
}

// --------------------------------------------------------------------- lines
function renderLines() {
  const el = $("pane-lines");
  const names = new Map(S.a.stations.map((s) => [s.id, s.name]));
  const lines = [...S.a.lines].sort((x, y) => Number(x.existing) - Number(y.existing) || y.boardings - x.boardings);
  el.innerHTML = `<h2>Lines</h2><div id="lineChart"></div><p class="muted small">Select a line to see its peak-hour load profile and stations. New lines are listed first.</p><div id="lineList"></div>`;
  if (lines.length) {
    const byB = [...S.a.lines].sort((x, y) => y.boardings - x.boardings);
    $("lineChart").appendChild(
      figure(
        barChart("Weekday boardings by line", byB.map((l) => ({ label: l.name, values: [l.boardings], note: `${l.existing ? "existing" : "new"} · ${fmt.one(l.km)} km` })), [{ name: "Boardings", color: CAT[0] }]),
        "Boardings include transfers, so they sum to more than station entries.",
      ),
    );
  }
  const list = $("lineList");
  for (const ln of lines) {
    const vc = ln.max_vc ?? 0;
    const btn = document.createElement("button");
    btn.className = "line-item";
    btn.setAttribute("aria-expanded", "false");
    btn.innerHTML = `<span class="swatch" style="background:${ln.color}"></span>
      <span><b>${esc(ln.name)}</b> ${ln.existing ? '<span class="badge">existing</span>' : '<span class="badge">new</span>'}<br><span class="small muted">${esc(ln.description || `${names.get(ln.stations[0])} – ${names.get(ln.stations.at(-1)!)}`)} · ${fmt.one(ln.km)} km · every ${fmt.one(ln.headway_peak_min)} min</span>
      <div class="bar" title="Peak load / capacity"><i class="${vc > 1 ? "crit" : vc > 0.85 ? "warn" : ""}" style="width:${Math.min(100, vc * 100)}%"></i></div></span>
      <span class="small" style="text-align:right"><b>${fmt.k(ln.boardings)}</b><br><span class="muted">boardings</span></span>`;
    const detail = document.createElement("div");
    detail.className = "line-detail";
    detail.hidden = true;
    btn.addEventListener("click", () => {
      const open = btn.getAttribute("aria-expanded") !== "true";
      list.querySelectorAll(".line-item").forEach((b) => b.setAttribute("aria-expanded", "false"));
      list.querySelectorAll<HTMLElement>(".line-detail").forEach((d) => (d.hidden = true));
      btn.setAttribute("aria-expanded", String(open));
      detail.hidden = !open;
      M.highlightLine(open ? ln.id : null);
      if (open && !detail.childElementCount) {
        const nm = ln.stations.map((s) => names.get(s) ?? s);
        const share = S.meta.assumptions.peak_hour_share ?? 0.12;
        if (ln.seg_load && ln.peak_hour_capacity > 0) {
          const pk = ln.seg_load.map((r) => r.map((v) => v * share));
          detail.appendChild(loadProfile(`${ln.name}: peak-hour load by segment`, nm, pk, ln.peak_hour_capacity, ln.color));
          detail.insertAdjacentHTML("beforeend", `<p class="chart-caption">Peak-hour riders per segment in each direction (bars) against the line's capacity (dashed, ${fmt.int(ln.peak_hour_capacity)} per hour per direction). Peak v/c ${fmt.pct(vc, 0)}.</p>`);
          detail.appendChild(tableView(["Segment", "Outbound", "Inbound"], nm.slice(0, -1).map((n, i) => [`${n} → ${nm[i + 1]}`, Math.round(pk[0][i] ?? 0), Math.round(pk[1][i] ?? 0)])));
        }
        detail.insertAdjacentHTML("beforeend", `<h3>Stations</h3><ol class="small">${nm.map((n, i) => `<li>${esc(n)} <span class="muted">${fmt.k(S.a.stations.find((s) => s.id === ln.stations[i])?.entries)} entries</span></li>`).join("")}</ol>`);
      }
    });
    list.append(btn, detail);
  }
}

// ---------------------------------------------------------------------- trip
let router: Router | null = null;
let routerFor = "";
function renderTrip() {
  if (routerFor !== S.a.name) {
    router = new Router(S.a);
    routerFor = S.a.name;
  }
  const el = $("pane-trip");
  const st = [...S.a.stations].sort((x, y) => x.name.localeCompare(y.name));
  const nameOf = (id: string | null) => (id ? S.a.stations.find((s) => s.id === id)?.name ?? "" : "");
  el.innerHTML = `<h2>Plan a trip</h2>
    <p class="muted small">Pick two stations (or click them on the map). Times include the expected wait (half the headway, max 10 min) and transfers; routes minimize generalized cost the same way the model does.</p>
    <datalist id="stationList">${st.map((s) => `<option value="${esc(s.name)}"></option>`).join("")}</datalist>
    <div class="field"><label for="tripFrom">From</label><input id="tripFrom" type="text" list="stationList" autocomplete="off" value="${esc(nameOf(S.tripFrom))}" /></div>
    <div class="field"><label for="tripTo">To</label><input id="tripTo" type="text" list="stationList" autocomplete="off" value="${esc(nameOf(S.tripTo))}" /></div>
    <div class="row"><button class="btn primary" id="tripGo">Plan trip</button><button class="btn" id="tripSwap" aria-label="Swap origin and destination">⇅ Swap</button></div>
    <div id="tripOut" aria-live="polite"></div>`;
  const byName = (v: string) => st.find((s) => s.name.toLowerCase() === v.trim().toLowerCase())?.id ?? null;
  const go = () => {
    const fromTxt = $<HTMLInputElement>("tripFrom").value;
    const toTxt = $<HTMLInputElement>("tripTo").value;
    S.tripFrom = byName(fromTxt);
    S.tripTo = byName(toTxt);
    showTrip();
    const bad = [fromTxt && !S.tripFrom ? fromTxt : "", toTxt && !S.tripTo ? toTxt : ""].filter(Boolean);
    if (bad.length) $("tripOut").insertAdjacentHTML("afterbegin", `<p class="small" role="alert">No station named “${esc(bad[0])}” on this network. Pick one from the list.</p>`);
  };
  $("tripGo").addEventListener("click", go);
  $("tripSwap").addEventListener("click", () => {
    [S.tripFrom, S.tripTo] = [S.tripTo, S.tripFrom];
    renderTrip();
  });
  ["tripFrom", "tripTo"].forEach((id) => $(id).addEventListener("change", go));
  showTrip();
}

function showTrip() {
  const out = $("tripOut");
  if (!router) return;
  const nm = (id: string) => S.a.stations.find((s) => s.id === id)?.name ?? id;
  if (S.tripFrom) {
    const times = router.timesFrom(S.tripFrom);
    M.setIsochrone(times);
    const s = S.a.stations.find((x) => x.id === S.tripFrom);
    if (s && !S.tripTo) M.flyToStation(s.lon, s.lat);
    const reach = [15, 30, 45].map((t) => [...times.values()].filter((v) => v <= t).length - 1);
    out.innerHTML = `<p class="small">Stations reachable from <b>${esc(nm(S.tripFrom))}</b>: ${reach.map((r, i) => `<b>${r}</b> within ${[15, 30, 45][i]} min`).join(", ")}. Map colors show travel time.</p>`;
  } else {
    M.setIsochrone(null);
    out.innerHTML = "";
  }
  if (!S.tripFrom || !S.tripTo) return;
  const j = router.plan(S.tripFrom, S.tripTo);
  if (!j) {
    out.insertAdjacentHTML("beforeend", `<p>No rail route between these stations on this network.</p>`);
    return;
  }
  out.insertAdjacentHTML(
    "beforeend",
    `<h3>${Math.round(j.minutes)} min · ${j.transfers} transfer${j.transfers === 1 ? "" : "s"}</h3><ol class="itinerary">${j.legs
      .map((l) =>
        l.kind === "ride"
          ? `<li><span class="dot" style="background:${l.color}"></span><span><b>${esc(l.line!)}</b> from ${esc(nm(l.from))} to ${esc(nm(l.to))}<br><span class="small muted">wait ~${Math.round(l.wait ?? 0)} min · ${l.stops} stop${l.stops === 1 ? "" : "s"} · ${Math.round(l.minutes)} min</span></span></li>`
          : `<li><span class="dot" style="background:var(--axis)"></span><span>Walk to ${esc(nm(l.to))}<br><span class="small muted">${Math.round(l.minutes)} min</span></span></li>`,
      )
      .join("")}</ol>`,
  );
  announce(`Trip planned: ${Math.round(j.minutes)} minutes with ${j.transfers} transfers`);
}

// -------------------------------------------------------------------- sketch
function renderSketch() {
  if (S.tab !== "sketch") return;
  $("pane-sketch").innerHTML = sketch.html();
  sketch.bind($("pane-sketch"));
}

// ---------------------------------------------------------------- optimization
async function renderOpt() {
  const el = $("pane-opt");
  el.innerHTML = skeleton();
  const opt = await load<any>("optimization.json").catch(() => null);
  if (!opt?.runs?.length) {
    el.innerHTML = `<h2>Algorithms</h2><p>No optimization results in this bundle.</p>`;
    return;
  }
  const primary: string = opt.comparison?._objective ?? opt.pareto?._objective ?? "user_benefit";
  const isBenefit = primary !== "trips";
  const unit = isBenefit ? "annual user benefit ($M/yr)" : "weekday trips";
  const vf = (v: number) => (isBenefit ? `${fmt.busd(v)}/yr` : `${fmt.int(v)} trips`);
  const runsAll = opt.runs.filter((r: any) => (r.objective ?? primary) === primary);
  el.innerHTML = `<h2>How the designs were found</h2><p class="muted small">Seven algorithms searched the same candidate route pool with the same budget of model evaluations and the same random seeds, maximizing ${esc(unit)} within the capital budget. Dots are independent runs; bars are medians. Differences are tested with Friedman and Holm-corrected Wilcoxon tests.</p><label class="picker"><span>Scenario</span><select id="optScen"></select></label><div id="optBody"></div>`;
  const scen = [...new Set(runsAll.map((r: any) => r.scenario))] as string[];
  const sel = $<HTMLSelectElement>("optScen");
  sel.innerHTML = scen.map((s) => `<option value="${esc(s)}">${esc(prettyName(s))}</option>`).join("");
  sel.value = scen.includes(S.a.name) ? S.a.name : scen[0];
  const draw = () => {
    const sc = sel.value;
    const body = $("optBody");
    body.innerHTML = "";
    const runs = runsAll.filter((r: any) => r.scenario === sc && r.feasible !== false);
    const algos = Object.keys(ALGO).filter((a) => runs.some((r: any) => r.algorithm === a));
    body.appendChild(stripChart("Best design found per run", algos.map((a) => ({ label: ALGO[a], values: runs.filter((r: any) => r.algorithm === a).map((r: any) => r.value ?? r.trips) })), unit, vf));
    const cmp = opt.comparison?.[sc];
    if (cmp?.summary) {
      const pw = Object.fromEntries((cmp.pairwise_vs_best ?? []).map((p: any) => [p.vs, p]));
      body.insertAdjacentHTML(
        "beforeend",
        `<p class="chart-caption">Best median: <b>${esc(ALGO[cmp.best_algorithm] ?? cmp.best_algorithm)}</b>. ${cmp.friedman ? `Friedman χ² = ${cmp.friedman.statistic.toFixed(1)}, p = ${cmp.friedman.p.toPrecision(2)}.` : ""} n = ${cmp.n_seeds} seeds.</p>
        <table><thead><tr><th>Algorithm</th><th class="num">Median</th><th class="num">IQR</th><th class="num">Â₁₂</th><th class="num">p (Holm)</th></tr></thead><tbody>${algos
          .map((a) => {
            const s = cmp.summary[a];
            const p = pw[a];
            return `<tr><td>${ALGO[a]}</td><td class="num">${fmt.int(s?.median)}</td><td class="num">${fmt.int(s ? s.q3 - s.q1 : null)}</td><td class="num">${p ? p.A12.toFixed(2) : "—"}</td><td class="num">${p ? p.p_holm.toPrecision(2) : "best"}</td></tr>`;
          })
          .join("")}</tbody></table><p class="small muted">Â₁₂ = probability that the best algorithm beats this one in a random pair of runs (0.5 = no difference).</p>`,
      );
    }
    const nmax = Math.max(...runs.map((r: any) => r.n_evals ?? 0), 1);
    const grid = Array.from({ length: 60 }, (_, k) => Math.round(1 + (k / 59) * (nmax - 1)));
    const series = algos.map((a, i) => {
      const curves = runs.filter((r: any) => r.algorithm === a).map((r: any) => (r.curve ?? []).filter((p: number[]) => p[1] === p[1]));
      const pts: [number, number][] = [];
      for (const g of grid) {
        const vals = curves
          .map((c: number[][]) => {
            let v = NaN;
            for (const p of c) if (p[0] <= g) v = p[1];
            return v;
          })
          .filter((v: number) => !isNaN(v))
          .sort((x: number, y: number) => x - y);
        if (vals.length) pts.push([g, vals[Math.floor(vals.length / 2)]]);
      }
      return { name: ALGO[a], color: CAT[i], pts };
    });
    body.appendChild(figure(lineChart("Convergence (median best-so-far)", series, "evaluations", unit, { yfmt: (v) => fmt.int(v) }), "Median over seeds of the best feasible design found so far."));
    const pf = opt.pareto?.[sc];
    const front = Array.isArray(pf) ? pf : pf?.points;
    if (front?.length) {
      const pts: [number, number][] = front.map((p: any) => [p.capex_musd / 1000, p.value ?? p.trips]);
      body.appendChild(
        figure(
          lineChart(`Trade-off: ${unit} vs. capital cost (Pareto front)`, [{ name: "Pareto front", color: CAT[0], pts }], "capital cost P50 ($B)", unit, { step: true, yfmt: (v) => fmt.int(v), xfmt: (v) => fmt.one(v) }),
          pf?.hypervolume != null
            ? `Hypervolume ${fmt.int(pf.hypervolume)} ($M/yr × $M) against the do-minimum (${fmt.int(pf.do_minimum_value)}) and the budget. The best design captures ${fmt.pct(pf.share_of_ceiling_gain, 0)} of the gain of an unconstrained network containing every candidate line (${fmt.int(pf.ceiling?.value)}), a reference point, not a proven bound.`
            : "Pooled non-dominated designs from all runs.",
          tableView(["Capital ($B)", unit, "Weekday trips"], front.map((p: any) => [(p.capex_musd / 1000).toFixed(1), fmt.int(p.value ?? p.trips), Math.round(p.trips)])),
        ),
      );
    }
  };
  sel.addEventListener("change", draw);
  draw();
}

// -------------------------------------------------------------------- validation
/** Legend-sized name of an observed-count source: the config label up to its first parenthesis/comma. */
function shortSource(s: string): string {
  const t = s.split(/[(,;]/)[0].trim();
  return t.length > 42 ? `${t.slice(0, 40)}…` : t || s;
}
const SENS_LABEL: Record<string, string> = {};
async function renderValid() {
  const el = $("pane-valid");
  el.innerHTML = skeleton();
  const v = await load<any>("validation.json").catch(() => ({}));
  const f = S.meta.model.fit ?? {};
  const svx = f.station_validation?.excluding_pattern ?? f.station_validation?.excluding_airports;
  const sv = svx ?? f.station_validation?.all ?? f.station_validation;
  const od = v.od_observed ?? v.od_2015;
  const region = S.meta.region;
  const odLabel: string = od ? region.validation_labels.od ?? od.source ?? "observed station-to-station trips" : "";
  const entryRows: any[] = Array.isArray(v.station_entries) ? v.station_entries : [];
  const measures = new Set(entryRows.map((r) => r.measure ?? "entries"));
  const countWord = measures.size === 1 && measures.has("boardings") ? "boardings" : measures.size > 1 ? "counts" : "entries";
  el.innerHTML = `<h2>How well does the model fit?</h2>
    <p class="muted small">The mode-choice model is estimated on ACS 2020–24 tract commuting (${esc(region.metro_name)} share) and checked against data it was not fitted to: held-out counties, observed station ${countWord}${od ? " and observed station-to-station trips" : ""}.</p>
    <div class="kpis">
      ${kpi("Tract fit (weighted R²)", fmt.two(f.weighted_r2_in_sample), "in sample")}
      ${kpi("Held-out counties R²", fmt.two(f.weighted_r2_leave_one_county_out), "leave-one-county-out")}
      ${sv ? kpi(`Station ${countWord}, Pearson r`, fmt.two(sv.pearson_r), `${sv.n_stations} stations${svx ? ", airports excluded" : ""}`) : ""}
      ${sv ? kpi("Median station error", fmt.pct(sv.median_abs_pct_error, 0), `${fmt.pct(sv.share_within_50pct, 0)} within ±50%`) : ""}
      ${od ? kpi("Station-pair flows, r", fmt.two(od.pair_share_pearson_r), `${fmt.int(od.n_pairs)} observed pairs`) : ""}
      ${od ? kpi("Trip-time distribution overlap", fmt.pct(od.trip_time?.coincidence_ratio, 0), "coincidence ratio (100% = identical)") : ""}
      ${od ? kpi("Transfers per trip", fmt.two(od.transfers_per_trip_model), `observed OD on same network: ${fmt.two(od.transfers_per_trip_observed_od_on_model_network)}`, "", "wide") : ""}
    </div><div id="valCharts"></div>
    <h3>Estimated coefficients</h3>
    <table><thead><tr><th>Term</th><th class="num">β</th><th class="num">bootstrap s.e.</th></tr></thead><tbody>${Object.entries(S.meta.model.beta)
      .map(([k, b]) => `<tr><td>${esc(k)}</td><td class="num">${Number(b).toFixed(3)}</td><td class="num">${Number(S.meta.model.beta_sd[k] ?? 0).toFixed(3)}</td></tr>`)
      .join("")}</tbody></table>
    <p class="small muted">Walk and wait minutes are weighted ×2 and each transfer adds a 10-minute penalty (literature values); β<sub>gc</sub> converts generalized minutes into utility.</p>`;
  const box = $("valCharts");
  if (entryRows.length) {
    const rows = entryRows.filter((r: any) => r.observed > 0 && (r.modelled ?? r.modeled) > 0);
    // one colour per observed source (e.g. BART entries, Caltrain boardings) when there are several
    const groupOf = (r: any): string => String(r.source ?? r.system ?? "");
    const groups = [...new Set(rows.map(groupOf))].filter(Boolean);
    const multi = groups.length > 1;
    const labels = region.validation_labels.station_counts;
    const groupName = (g: string, i: number): string => {
      const r = rows.find((x: any) => groupOf(x) === g);
      // the source column is already the config label; fall back to the system id
      return g || labels[i] || String(r?.system ?? "observed");
    };
    const color = (g: string) => CAT[Math.max(0, groups.indexOf(g)) % CAT.length];
    const legend = multi ? groups.map((g, i) => ({ name: shortSource(groupName(g, i)), color: color(g) })) : [];
    const sourceText = multi ? "" : groups[0] || labels[0] || "";
    box.appendChild(
      figure(
        scatterLog(
          `Station ${countWord}: modeled vs. observed`,
          rows.map((r: any) => ({ x: r.modelled ?? r.modeled, y: r.observed, label: r.station, ...(multi ? { color: color(groupOf(r)), group: shortSource(groupOf(r)) } : {}) })),
          "modeled",
          "observed",
          legend,
        ),
        `Each dot is a station; the dashed line is perfect agreement.${sourceText ? ` Observed: ${esc(sourceText)}.` : ""}${
          multi ? ` Colors show the observed source: ${groups.map((g, i) => esc(groupName(g, i))).join("; ")}. Boardings include transfers between lines; entries count each trip once.` : ""
        }${
          region.id === "dc"
            ? " Under-predicted stations are mostly federal/military worksites and airports, which commute data under-represent."
            : " Stations serving airports, large special-purpose worksites or non-commute trips are under-represented by commute data and tend to be under-predicted."
        }`,
        tableView(
          multi ? ["Station", "Source", "Observed", "Modeled"] : ["Station", "Observed", "Modeled"],
          rows.map((r: any) => [r.station, ...(multi ? [shortSource(groupOf(r))] : []), Math.round(r.observed), Math.round(r.modelled ?? r.modeled)]),
        ),
      ),
    );
  }
  if (od?.bands?.length) {
    box.appendChild(
      figure(
        barChart("Share of rail trips by station-to-station travel time", od.bands.map((b: any) => ({ label: b.label, values: [b.observed, b.model] })), [
          { name: "Observed", color: CAT[0] },
          { name: "Model", color: CAT[1] },
        ], { vfmt: (x) => fmt.pct(x, 0) }),
        `Observed station-to-station trips (${esc(odLabel)}) vs. the model's station-to-station demand on the same network, both as shares. Mean rail time: observed ${fmt.one(od.trip_time?.mean_min_observed)} min, model ${fmt.one(od.trip_time?.mean_min_model)} min.${od.note ? ` ${esc(String(od.note))}.` : ""}`,
        tableView(["Travel time", "Observed", "Model"], od.bands.map((b: any) => [b.label, fmt.pct(b.observed), fmt.pct(b.model)])),
      ),
    );
  }
  if (od?.top_pairs?.length) {
    const tp = od.top_pairs.slice(0, 150).filter((p: any) => p.observed_share > 0 && p.model_share > 0);
    box.appendChild(
      figure(
        scatterLog("Busiest station pairs: model vs. observed share", tp.map((p: any) => ({ x: p.model_share * 1e4, y: p.observed_share * 1e4, label: `${p.station_a} ↔ ${p.station_b}` })), "model (per 10,000 trips)", "observed (per 10,000 trips)"),
        "The 150 busiest observed station pairs (both directions combined). Pairs were never used in estimation.",
      ),
    );
  }
  if (v.choice_set?.length) {
    const dAdd = (r: any): number | null => {
      const x = r.delta_trips_adding_committed ?? r.delta_trips_adding_purple_line;
      return typeof x === "number" && Number.isFinite(x) ? x : null;
    };
    const showAdd = v.choice_set.some((r: any) => dAdd(r) != null);
    box.insertAdjacentHTML(
      "beforeend",
      `<h3>Station choice set</h3><p class="small muted">How many nearby stations each neighborhood may use. Smaller sets reproduce transfers better but make adding a line <i>lose</i> riders, a sign of model artefacts; the model keeps 32.</p>
      <table><thead><tr><th class="num">Stations</th><th class="num">Station r</th><th class="num">Transfers / trip</th>${showAdd ? `<th class="num">Δ trips adding committed projects</th>` : ""}</tr></thead><tbody>${v.choice_set
        .map((r: any) => {
          const d = dAdd(r);
          return `<tr><td class="num">${r.k_active}</td><td class="num">${fmt.two(r.station_pearson_r)}</td><td class="num">${fmt.two(r.transfers_per_trip)}</td>${showAdd ? `<td class="num">${d == null ? "—" : `${d >= 0 ? "+" : ""}${fmt.int(d)}`}</td>` : ""}</tr>`;
        })
        .join("")}</tbody></table>`,
    );
  }
  if (v.sensitivity?.length) renderSensitivity(box, v.sensitivity);
  if (v.benchmarks?.length) {
    const rows = v.benchmarks.filter((r: any) => Number.isFinite(r.gap_pct));
    const insts = [...new Set(rows.map((r: any) => r.instance))] as string[];
    const algos = Object.keys(ALGO).filter((a) => rows.some((r: any) => r.algorithm === a));
    const best = insts.map((i) => rows.filter((r: any) => r.instance === i).sort((x: any, y: any) => x.gap_pct - y.gap_pct)[0]);
    box.insertAdjacentHTML("beforeend", `<h3>Optimizer benchmark</h3>`);
    box.appendChild(
      figure(
        barChart("Gap to best published solution, best algorithm per instance", best.map((r: any) => ({ label: r.instance, values: [r.gap_pct / 100], note: `${ALGO[r.algorithm] ?? r.algorithm}: mean ${fmt.two(r.cp_mean)} min vs. best known ${fmt.two(r.best_known_cp)}` })), [{ name: "gap", color: CAT[0] }], { vfmt: (x) => fmt.pct(x, 1) }),
        "Standard route-network benchmarks (Mandl 1979; Mumford 2013), passenger cost C<sub>p</sub> (mean travel time + 5 min per transfer). The same algorithm code runs here and on this region's problem; gaps show how close it gets to the best published routes.",
        tableView(["Instance", ...algos.map((a) => ALGO[a])], insts.map((i) => [i, ...algos.map((a) => fmt.pct((rows.find((r: any) => r.instance === i && r.algorithm === a)?.gap_pct ?? NaN) / 100, 1))])),
      ),
    );
  }
  if (v.runtime_fit) box.insertAdjacentHTML("beforeend", `<h3>Run-time model</h3><p class="small">Kinematic model fitted to ${v.runtime_fit.n_segments} GTFS segments: R² ${fmt.two(v.runtime_fit.r2)}, mean abs. error ${Math.round(v.runtime_fit.mae_s)} s.</p>`);
  if (v.alignment_classifier) box.insertAdjacentHTML("beforeend", `<h3>Alignment rule</h3><p class="small">Tunnel / elevated / at-grade rule calibrated on the existing design-mode network's built alignments; 5-fold cross-validated accuracy ${fmt.pct(v.alignment_classifier.cv_accuracy_5fold ?? v.alignment_classifier.cv_accuracy, 0)} on ${v.alignment_classifier.n_segments ?? "—"} segments.</p>`);
}

function renderSensitivity(box: HTMLElement, rows: any[]) {
  const measure = rows.some((r) => r.user_benefit_musd_yr != null) ? "user_benefit_musd_yr" : "weekday_trips";
  const scen = ["expansion_25B", "expansion_10B", "expansion_50B"].find((n) => rows.some((r) => r.network === n));
  if (!scen) return;
  const val = (c: string, n: string) => rows.find((r) => r.case === c && r.network === n)?.[measure];
  const gain = (c: string) => val(c, scen) - val(c, S.meta.roles.committed);
  const g0 = gain("base");
  if (!Number.isFinite(g0) || g0 === 0) return;
  const cases = [...new Set(rows.map((r) => r.case))].filter((c) => c !== "base") as string[];
  const data = cases.map((c) => ({ label: SENS_LABEL[c] ?? c.replace(/_/g, " "), pct: gain(c) / g0 - 1, tip: `gain ${fmt.int(gain(c))} vs. base ${fmt.int(g0)}` })).filter((d) => Number.isFinite(d.pct));
  box.insertAdjacentHTML("beforeend", `<h3>Sensitivity</h3>`);
  box.appendChild(
    figure(
      tornado(`${prettyName(scen).replace("Expansion — ", "")} design: change in added ${measure === "weekday_trips" ? "trips" : "benefit"}`, data),
      "Each bar re-runs the model with one assumption changed (re-estimating the choice model where the assumption affects behavior) and shows how the design's gain over the committed network moves relative to the base case.",
      tableView(["Case", "Change vs. base"], data.map((d) => [d.label, `${d.pct >= 0 ? "+" : ""}${(d.pct * 100).toFixed(1)}%`])),
    ),
  );
}

// ------------------------------------------------------------------------ about
function renderAbout() {
  const m = S.meta;
  $("pane-about").innerHTML = `<h2>About remetro</h2>
    <p>remetro designs and evaluates rail networks for ${esc(m.region.name || "this region")} from open data. Designs come from seven optimization algorithms competing on equal terms (benchmarked on standard route-network instances), then are evaluated with one consistent model chain: commute demand (LEHD LODES 2024) → generalized travel cost over the network → a mode-choice model calibrated to Census commuting → assignment, crowding, user benefit, job access, equity and cost.</p>
    <h3>Read this before quoting a number</h3>
    <ul class="small">
      <li>These are <b>sketch-planning</b> results, not a forecast for a funded project. Capital costs are AACE Class 5 (−50%/+100%).</li>
      <li>The model represents weekday commuting; non-work and airport trips enter only through one system-wide scale factor.</li>
      <li>Benefit–cost ratios count user benefits only; see the Overview note.</li>
      <li>Hypothetical lines assume heavy rail with run times calibrated to the existing heavy-rail network; parallel services on shared track are not credited with combined frequency.</li>
      <li>Every assumption, with its source or sensitivity test, is listed in docs/METHODS.md and docs/VALIDATION.md.</li>
    </ul>
    <h3>Data sources</h3>
    <table><tbody>${m.sources.slice(0, 60).map((s) => `<tr><td class="small">${esc(s.description ?? "")}</td><td class="small">${esc(s.license ?? "")}</td></tr>`).join("")}</tbody></table>
    <p class="small muted">Bundle generated ${esc(m.generated_utc)}. Basemap © OpenStreetMap contributors, OpenFreeMap.</p>`;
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
