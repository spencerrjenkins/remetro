import "./style.css";
import { announce, esc, fmt, load, loadNetwork, type Meta, type Network, type Universe } from "./data";
import { lineChart, loadProfile, scatterLog, stripChart, tableView } from "./charts";
import { createMap, type MapApi, type ZoneLayer } from "./map";
import { Router } from "./router";
import { Sketch } from "./sketch";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const CAT = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)", "var(--s8)"];
const ALGO: Record<string, string> = { random: "Random", greedy: "Greedy", sa: "Sim. annealing", mmas: "MAX–MIN ant", ga: "Genetic", nsga2: "NSGA-II" };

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

// --------------------------------------------------------------------- boot
async function boot() {
  const saved = localStorage.getItem("remetro-theme") as "light" | "dark" | null;
  const theme = saved ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  if (saved) document.documentElement.dataset.theme = saved;
  const [meta, mapApi] = await Promise.all([load<Meta>("meta.json"), createMap("map", theme)]);
  M = mapApi;
  const params = new URLSearchParams(location.hash.slice(1));
  const ids = meta.networks.map((n) => n.id);
  const preferred = ["greenfield", "expansion_25B", "wmata_purple", "wmata"].find((x) => ids.includes(x)) ?? ids[0];
  const aId = params.get("a") && ids.includes(params.get("a")!) ? params.get("a")! : preferred;
  const bId = params.get("b") && ids.includes(params.get("b")!) ? params.get("b")! : aId === "wmata" ? null : "wmata";
  const [a, b] = await Promise.all([loadNetwork(aId), bId ? loadNetwork(bId) : Promise.resolve(null)]);
  S = { meta, a, b, zones: null, universe: null, tab: params.get("tab") ?? "overview", tripFrom: null, tripTo: null };
  fillPickers();
  sketch = new Sketch(M, () => S.universe, renderSketch);
  wire();
  M.showNetwork(a, b);
  selectTab(S.tab, false);
  render();
  load<GeoJSON.FeatureCollection>("zones.geojson").then((z) => {
    S.zones = z;
    applyZones();
  });
  layoutHeaderVar();
}

function fillPickers() {
  const groups: Record<string, string> = { baseline: "Existing / committed", expansion: "Expansion designs", greenfield: "Greenfield redesigns" };
  const opts = (withNone: boolean) =>
    (withNone ? `<option value="">— none —</option>` : "") +
    Object.entries(groups)
      .map(([k, label]) => {
        const ns = S.meta.networks.filter((n) => n.kind === k);
        return ns.length ? `<optgroup label="${label}">${ns.map((n) => `<option value="${n.id}">${esc(prettyName(n.id))}</option>`).join("")}</optgroup>` : "";
      })
      .join("");
  $<HTMLSelectElement>("netA").innerHTML = opts(false);
  $<HTMLSelectElement>("netB").innerHTML = opts(true);
  $<HTMLSelectElement>("netA").value = S.a.name;
  $<HTMLSelectElement>("netB").value = S.b?.name ?? "";
}

function prettyName(id: string): string {
  if (id === "wmata") return "Metrorail today";
  if (id === "wmata_purple") return "Metrorail + Purple Line (2027)";
  if (id === "greenfield") return "Greenfield redesign (same budget)";
  const m = id.match(/^expansion_(\d+)B$/);
  if (m) return `Expansion — $${m[1]}B budget`;
  return id;
}

function syncHash() {
  const p = new URLSearchParams({ a: S.a.name, ...(S.b ? { b: S.b.name } : {}), tab: S.tab });
  history.replaceState(null, "", `#${p}`);
}

// -------------------------------------------------------------------- wiring
function wire() {
  $<HTMLSelectElement>("netA").addEventListener("change", async (e) => {
    S.a = await loadNetwork((e.target as HTMLSelectElement).value);
    S.tripFrom = S.tripTo = null;
    M.setIsochrone(null);
    M.showNetwork(S.a, S.b);
    applyZones();
    render();
    announce(`Showing ${prettyName(S.a.name)}`);
  });
  $<HTMLSelectElement>("netB").addEventListener("change", async (e) => {
    const v = (e.target as HTMLSelectElement).value;
    S.b = v ? await loadNetwork(v) : null;
    M.showNetwork(S.a, S.b);
    applyZones();
    render();
    announce(v ? `Comparing with ${prettyName(v)}` : "Comparison cleared");
  });
  $<HTMLSelectElement>("zoneLayer").addEventListener("change", applyZones);
  $<HTMLInputElement>("showCandidates").addEventListener("change", async (e) => {
    const on = (e.target as HTMLInputElement).checked;
    if (on && !S.universe) S.universe = await load<Universe>("universe.json");
    M.setCandidates(on ? S.universe : null);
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
  window.addEventListener("resize", layoutHeaderVar);
}

function layoutHeaderVar() {
  document.documentElement.style.setProperty("--hdr", `${document.querySelector(".topbar")!.getBoundingClientRect().height}px`);
  M?.map.resize();
}

function selectTab(tab: string, focusPanel = false) {
  S.tab = tab;
  document.querySelectorAll<HTMLButtonElement>('[role="tab"]').forEach((t) => {
    const on = t.id === `tab-${tab}`;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
  });
  document.querySelectorAll<HTMLElement>('[role="tabpanel"]').forEach((p) => (p.hidden = p.id !== `pane-${tab}`));
  sketch.setActive(tab === "sketch");
  if (tab === "sketch" && !S.universe) {
    load<Universe>("universe.json").then((u) => {
      S.universe = u;
      M.setCandidates(u);
      $<HTMLInputElement>("showCandidates").checked = true;
      renderSketch();
    });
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

function renderPane(tab: string) {
  ({ overview: renderOverview, lines: renderLines, trip: renderTrip, sketch: renderSketch, opt: renderOpt, valid: renderValid, about: renderAbout } as Record<string, () => void>)[tab]?.();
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

function kpi(label: string, value: string, sub = "", d = ""): string {
  return `<div class="kpi"><div class="label">${label}</div><div class="value">${value}</div><div class="sub">${sub} ${d}</div></div>`;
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
  const el = $("pane-overview");
  el.innerHTML = `
    <h2>${esc(prettyName(S.a.name))}</h2>
    <p class="muted small">${design ? `Optimised by <b>${esc(ALGO[design.algorithm] ?? design.algorithm)}</b> (seed ${design.seed}) under a ${fmt.busd(design.budget_musd)} capital budget.` : esc(S.a.title)}${S.b ? ` Compared with <b>${esc(prettyName(S.b.name))}</b>.` : ""}</p>
    <div class="kpis">
      ${kpi("Weekday trips", fmt.k(a.weekday_trips), ci ? `90% CI ${fmt.k(ci[0])}–${fmt.k(ci[1])}` : "", delta(a.weekday_trips, b?.weekday_trips))}
      ${kpi(inc && !S.a.name.startsWith("greenfield") ? "New capital cost (P50)" : "Capital cost (P50)", fmt.busd(c?.capex_p50_musd), c?.capex_mc ? `P80 ${fmt.busd(c.capex_mc.raw.p80)}` : "", "")}
      ${kpi("Route length", `${fmt.int(c?.route_km)} km`, `${a.n_lines} lines · ${a.n_stations} stations`, delta(c?.route_km, b?.cost?.route_km, (x) => `${fmt.int(x)} km`))}
      ${kpi("Jobs within 45 min", fmt.k(acc.jobs_45min?.all), "avg. resident, rail + walk", delta(acc.jobs_45min?.all, bacc.jobs_45min?.all))}
      ${kpi("…for low-income residents", fmt.k(acc.jobs_45min?.low_income), "below 200% poverty line", delta(acc.jobs_45min?.low_income, bacc.jobs_45min?.low_income))}
      ${kpi("Transfers per trip", fmt.one(a.transfers_per_trip), "", delta(a.transfers_per_trip, b?.transfers_per_trip, (x) => x.toFixed(2), false))}
      ${kpi("Operating cost", fmt.busd(c?.om_musd_per_year), "per year (NTD unit cost)", delta(c?.om_musd_per_year, b?.cost?.om_musd_per_year, fmt.busd, false))}
      ${kpi("Cost per trip", fmt.usd(c?.usd_per_trip_full_cost), "whole system at replacement cost, annualised, + O&M", delta(c?.usd_per_trip_full_cost, b?.cost?.usd_per_trip_full_cost, fmt.usd, false))}
      ${inc ? kpi("Cost per new trip", inc.usd_per_new_trip ? fmt.usd(inc.usd_per_new_trip) : "—", `${fmt.k(inc.weekday_trips)} trips vs ${esc(prettyName(inc.comparator))}`, "") : ""}
    </div>
    <h3>Who gains access</h3>
    <table><thead><tr><th>Group</th><th class="num">Jobs ≤ 30 min</th><th class="num">≤ 45 min</th><th class="num">≤ 60 min</th></tr></thead><tbody>
      ${["all", "low_income", "minority", "zero_vehicle_hh"].map((g) => `<tr><td>${{ all: "All residents", low_income: "Low-income", minority: "People of colour", zero_vehicle_hh: "Zero-vehicle households" }[g]}</td>${[30, 45, 60].map((t) => `<td class="num">${fmt.k(acc[`jobs_${t}min`]?.[g])}</td>`).join("")}</tr>`).join("")}
    </tbody></table>
    <p class="small muted">Palma ratio (top 10% ÷ bottom 40% of residents by job access, 45 min): <b>${fmt.one(acc.palma_45min)}</b>${bacc.palma_45min ? ` vs ${fmt.one(bacc.palma_45min)}` : ""}. Lower is more equal.</p>
    <h3>Coverage (800 m of a station)</h3>
    <div class="kpis">
      ${kpi("Residents", fmt.pct(a.coverage?.pop_share), fmt.k(a.coverage?.pop), delta(a.coverage?.pop_share, b?.coverage?.pop_share, (x) => fmt.pct(x)))}
      ${kpi("Jobs", fmt.pct(a.coverage?.jobs_share), fmt.k(a.coverage?.jobs), delta(a.coverage?.jobs_share, b?.coverage?.jobs_share, (x) => fmt.pct(x)))}
    </div>
    ${c?.km_by_align ? `<h3>Alignment & cost</h3><table><tbody>${Object.entries(c.km_by_align).map(([k, v]) => `<tr><td>${{ tunnel: "Tunnel", elevated: "Elevated", at_grade: "At grade" }[k] ?? k}</td><td class="num">${fmt.one(v)} km</td></tr>`).join("")}
      <tr><td>Fleet</td><td class="num">${fmt.int(c.trains)} trains · ${fmt.int(c.cars)} cars</td></tr>
      ${c.capex_mc ? `<tr><td>With optimism-bias uplift (P50)</td><td class="num">${fmt.busd(c.capex_mc.with_optimism_bias_p50)}</td></tr>` : ""}</tbody></table>` : ""}
    <div class="callout">Ridership is modelled weekday station entries from a mode-choice model calibrated to ACS commuting and scaled to WMATA's FY2025 average weekday (438,000). Costs are AACE Class 5 concept estimates (−50%/+100%). See the <a href="#" data-tab="valid">Validation</a> and <a href="#" data-tab="about">About</a> tabs.</div>`;
  el.querySelectorAll<HTMLAnchorElement>("[data-tab]").forEach((x) => x.addEventListener("click", (e) => (e.preventDefault(), selectTab(x.dataset.tab!))));
}

// --------------------------------------------------------------------- lines
function renderLines() {
  const el = $("pane-lines");
  const names = new Map(S.a.stations.map((s) => [s.id, s.name]));
  const lines = [...S.a.lines].sort((x, y) => Number(x.existing) - Number(y.existing) || y.boardings - x.boardings);
  el.innerHTML = `<h2>Lines</h2><p class="muted small">Select a line to see its peak-hour load profile and stations. New lines are listed first.</p><div id="lineList"></div>`;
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
        if (ln.seg_load) {
          const pk = ln.seg_load.map((r) => r.map((v) => v * share));
          detail.appendChild(loadProfile(`${ln.name}: peak-hour load by segment`, nm, pk, ln.peak_hour_capacity, ln.color));
          detail.insertAdjacentHTML("beforeend", `<p class="chart-caption">Peak-hour riders per segment in each direction (bars) against the line's capacity (dashed, ${fmt.int(ln.peak_hour_capacity)} per hour per direction). Peak v/c ${fmt.pct(vc, 0)}.</p>`);
          detail.appendChild(tableView(["Segment", "Outbound", "Inbound"], nm.slice(0, -1).map((n, i) => [`${n} → ${nm[i + 1]}`, Math.round(pk[0][i]), Math.round(pk[1][i])])));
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
    <p class="muted small">Pick two stations (or click them on the map). Times include the expected wait (half the headway, max 10 min) and transfers; routes minimise generalised cost the same way the model does.</p>
    <datalist id="stationList">${st.map((s) => `<option value="${esc(s.name)}"></option>`).join("")}</datalist>
    <div class="field"><label for="tripFrom">From</label><input id="tripFrom" type="text" list="stationList" autocomplete="off" value="${esc(nameOf(S.tripFrom))}" /></div>
    <div class="field"><label for="tripTo">To</label><input id="tripTo" type="text" list="stationList" autocomplete="off" value="${esc(nameOf(S.tripTo))}" /></div>
    <div class="row"><button class="btn primary" id="tripGo">Plan trip</button><button class="btn" id="tripSwap" aria-label="Swap origin and destination">⇅ Swap</button></div>
    <div id="tripOut" aria-live="polite"></div>`;
  const byName = (v: string) => st.find((s) => s.name.toLowerCase() === v.trim().toLowerCase())?.id ?? null;
  const go = () => {
    S.tripFrom = byName($<HTMLInputElement>("tripFrom").value);
    S.tripTo = byName($<HTMLInputElement>("tripTo").value);
    showTrip();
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
    const s = S.a.stations.find((x) => x.id === S.tripFrom)!;
    if (!S.tripTo) M.flyToStation(s.lon, s.lat);
    const reach = [15, 30, 45].map((t) => [...times.values()].filter((v) => v <= t).length - 1);
    out.innerHTML = `<p class="small">Stations reachable from <b>${esc(nm(S.tripFrom))}</b>: ${reach.map((r, i) => `<b>${r}</b> within ${[15, 30, 45][i]} min`).join(", ")}. Map colours show travel time.</p>`;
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

// ---------------------------------------------------------------- optimisation
async function renderOpt() {
  const el = $("pane-opt");
  el.innerHTML = `<p class="muted">Loading…</p>`;
  const opt = await load<any>("optimization.json").catch(() => null);
  if (!opt?.runs?.length) {
    el.innerHTML = `<h2>Algorithms</h2><p>No optimisation results in this bundle.</p>`;
    return;
  }
  el.innerHTML = `<h2>How the designs were found</h2><p class="muted small">Every algorithm searched the same candidate route pool with the same budget of model evaluations and the same random seeds. Dots are independent runs; bars are medians. Differences are tested with Friedman and Holm-corrected Wilcoxon tests.</p><label class="picker"><span>Scenario</span><select id="optScen"></select></label><div id="optBody"></div>`;
  const scen = [...new Set(opt.runs.map((r: any) => r.scenario))] as string[];
  const sel = $<HTMLSelectElement>("optScen");
  sel.innerHTML = scen.map((s) => `<option value="${s}">${esc(prettyName(s))}</option>`).join("");
  sel.value = scen.includes(S.a.name) ? S.a.name : scen[0];
  const draw = () => {
    const sc = sel.value;
    const body = $("optBody");
    body.innerHTML = "";
    const runs = opt.runs.filter((r: any) => r.scenario === sc);
    const algos = Object.keys(ALGO).filter((a) => runs.some((r: any) => r.algorithm === a));
    body.appendChild(stripChart("Best design found per run", algos.map((a) => ({ label: ALGO[a], values: runs.filter((r: any) => r.algorithm === a).map((r: any) => r.trips) })), "weekday trips"));
    const cmp = opt.comparison?.[sc];
    if (cmp) {
      const pw = Object.fromEntries((cmp.pairwise_vs_best ?? []).map((p: any) => [p.vs, p]));
      body.insertAdjacentHTML(
        "beforeend",
        `<p class="chart-caption">Best median: <b>${esc(ALGO[cmp.best_algorithm] ?? cmp.best_algorithm)}</b>. ${cmp.friedman ? `Friedman χ² = ${cmp.friedman.statistic.toFixed(1)}, p = ${cmp.friedman.p.toPrecision(2)}.` : ""} n = ${cmp.n_seeds} seeds.</p>
        <table><thead><tr><th>Algorithm</th><th class="num">Median trips</th><th class="num">IQR</th><th class="num">Â₁₂</th><th class="num">p (Holm)</th></tr></thead><tbody>${algos
          .map((a) => {
            const s = cmp.summary[a];
            const p = pw[a];
            return `<tr><td>${ALGO[a]}</td><td class="num">${fmt.int(s?.median)}</td><td class="num">${fmt.int(s ? s.q3 - s.q1 : null)}</td><td class="num">${p ? p.A12.toFixed(2) : "—"}</td><td class="num">${p ? p.p_holm.toPrecision(2) : "best"}</td></tr>`;
          })
          .join("")}</tbody></table><p class="small muted">Â₁₂ = probability the best algorithm beats this one in a random pair of runs (0.5 = no difference).</p>`,
      );
    }
    const series = algos.map((a, i) => {
      const curves = runs.filter((r: any) => r.algorithm === a).map((r: any) => r.curve.filter((p: number[]) => p[1] === p[1]));
      const grid = Array.from({ length: 60 }, (_, k) => Math.round(1 + (k / 59) * (Math.max(...runs.map((r: any) => r.n_evals)) - 1)));
      const pts: [number, number][] = [];
      for (const g of grid) {
        const vals = curves.map((c: number[][]) => {
          let v = NaN;
          for (const p of c) if (p[0] <= g) v = p[1];
          return v;
        }).filter((v: number) => !isNaN(v)).sort((x: number, y: number) => x - y);
        if (vals.length) pts.push([g, vals[Math.floor(vals.length / 2)]]);
      }
      return { name: ALGO[a], color: CAT[i], pts };
    });
    body.appendChild(lineChart("Convergence (median best-so-far)", series, "evaluations", "weekday trips"));
    const front = opt.pareto?.[sc];
    if (front?.length) {
      const base = S.meta.networks.find((n) => n.id === "wmata");
      const marker = sc === "greenfield" && base?.capex_p50_musd ? { x: base.capex_p50_musd / 1000, y: base.weekday_trips ?? 0, label: "Metrorail today" } : undefined;
      body.appendChild(lineChart("Trade-off: ridership vs capital cost (Pareto front)", [{ name: "Pareto front", color: CAT[0], pts: front.map((p: any) => [p.capex_musd / 1000, p.trips]) }], "capital cost P50 ($B)", "weekday trips", { step: true, marker }));
      body.appendChild(tableView(["Capex ($B)", "Weekday trips", "Low-wage trips"], front.map((p: any) => [(p.capex_musd / 1000).toFixed(1), Math.round(p.trips), Math.round(p.low_wage_trips)])));
    }
  };
  sel.addEventListener("change", draw);
  draw();
}

// -------------------------------------------------------------------- validation
async function renderValid() {
  const el = $("pane-valid");
  const v = await load<any>("validation.json").catch(() => ({}));
  const f = S.meta.model.fit;
  const sv = f.station_validation?.excluding_airports ?? f.station_validation?.all ?? f.station_validation;
  el.innerHTML = `<h2>How well does the model fit?</h2>
    <p class="muted small">The mode-choice model is estimated on ACS 2020–24 tract commuting (Metrorail share) and checked on data it never saw: station entries and held-out counties.</p>
    <div class="kpis">
      ${kpi("Tract fit (weighted R²)", fmt.one(f.weighted_r2_in_sample), "in sample")}
      ${kpi("Held-out counties R²", fmt.one(f.weighted_r2_leave_one_county_out), "leave-one-county-out")}
      ${sv ? kpi("Station entries, Pearson r", sv.pearson_r?.toFixed(2) ?? "—", `${sv.n_stations} stations, airports excluded`) : ""}
      ${sv ? kpi("Median station error", fmt.pct(sv.median_abs_pct_error, 0), `${fmt.pct(sv.share_within_50pct, 0)} within ±50%`) : ""}
    </div><div id="valCharts"></div>
    <h3>Estimated coefficients</h3>
    <table><thead><tr><th>Term</th><th class="num">β</th><th class="num">bootstrap s.e.</th></tr></thead><tbody>${Object.entries(S.meta.model.beta).map(([k, b]) => `<tr><td>${esc(k)}</td><td class="num">${b.toFixed(3)}</td><td class="num">${(S.meta.model.beta_sd[k] ?? 0).toFixed(3)}</td></tr>`).join("")}</tbody></table>
    <p class="small muted">Value of in-vehicle time implied relative to the access/wait weights is fixed by design (walk & wait ×2, 10-min transfer penalty); β<sub>gc</sub> converts generalised minutes into utility.</p>`;
  const box = $("valCharts");
  if (v.station_entries?.length) {
    box.appendChild(scatterLog("Station entries: modelled vs observed", v.station_entries.map((r: any) => ({ x: r.modelled, y: r.observed, label: r.station })), "modelled", "observed (WMATA)"));
    box.insertAdjacentHTML("beforeend", `<p class="chart-caption">Each dot is a Metrorail station; dashed line = perfect agreement. Under-predicted stations are mostly federal/military worksites and airports, which commute data under-represent (see docs/VALIDATION.md).</p>`);
    box.appendChild(tableView(["Station", "Observed", "Modelled"], v.station_entries.map((r: any) => [r.station, Math.round(r.observed), Math.round(r.modelled)])));
  }
  if (v.runtime_fit) box.insertAdjacentHTML("beforeend", `<h3>Run-time model</h3><p class="small">Kinematic model fitted to ${v.runtime_fit.n_segments} GTFS segments: R² ${v.runtime_fit.r2?.toFixed(2)}, mean abs. error ${Math.round(v.runtime_fit.mae_s)} s.</p>`);
  if (v.alignment_classifier) box.insertAdjacentHTML("beforeend", `<h3>Alignment rule</h3><p class="small">Tunnel / elevated / at-grade rule calibrated on Metrorail's built alignments; cross-validated accuracy ${fmt.pct(v.alignment_classifier.cv_accuracy ?? v.alignment_classifier.cv_balanced_accuracy, 0)}.</p>`);
}

// ------------------------------------------------------------------------ about
function renderAbout() {
  const m = S.meta;
  $("pane-about").innerHTML = `<h2>About remetro</h2>
    <p>remetro designs and evaluates rail networks for the Washington region from open data. Designs are produced by six optimisation algorithms competing on equal terms, then evaluated with one consistent model chain: commute demand (LEHD LODES 2024) → generalised travel cost over the network → a mode-choice model calibrated to Census commuting → assignment, crowding, job access, equity and cost.</p>
    <h3>Read this before quoting a number</h3>
    <ul class="small">
      <li>These are <b>sketch-planning</b> results, not a forecast for a funded project. Capital costs are AACE Class 5 (−50%/+100%).</li>
      <li>The model represents weekday commuting; non-work and airport trips enter only through one system-wide scale factor.</li>
      <li>Hypothetical lines assume WMATA-like heavy rail, 6-minute peak headways unless optimised otherwise, and Metrorail-calibrated run times.</li>
      <li>Every assumption, with its source or sensitivity test, is listed in docs/METHODS.md and docs/VALIDATION.md.</li>
    </ul>
    <h3>Data sources</h3>
    <table><tbody>${m.sources.slice(0, 40).map((s) => `<tr><td class="small">${esc(s.description)}</td><td class="small">${esc(s.licence ?? "")}</td></tr>`).join("")}</tbody></table>
    <p class="small muted">Bundle generated ${esc(m.generated_utc)}. Basemap © OpenStreetMap contributors, OpenFreeMap.</p>`;
}

boot().catch((e) => {
  console.error(e);
  $("pane-overview").innerHTML = `<h2>Could not load data</h2><p>${esc(String(e))}</p><p class="small">Run <code>remetro export</code> to build the data bundle.</p>`;
});
