// Method tab: how plans were found, how well the model matches reality, what it assumes.

import { barChart, figure, lineChart, scatterLog, stripChart, tableView, tornado } from "./charts";
import { defaultPair, MODE_NAME } from "./compare";
import { esc, fmt, load } from "./data";
import { grade, LIMITS, stationFit } from "./trust";
import { $, ALGO, CAT, ctx, errorCard, prettyName, skeleton } from "./state";

export const SECTIONS: Record<string, string> = { valid: "Can I trust it?", opt: "How plans are found", about: "Assumptions and data" };

export function renderMethod() {
  const { S } = ctx;
  const el = $("pane-method");
  el.innerHTML = `<h2>Behind the numbers</h2><div class="seg" role="group" aria-label="Section">${Object.entries(SECTIONS)
    .map(([k, t]) => `<button type="button" data-s="${k}" aria-pressed="${S.method === k}">${t}</button>`)
    .join("")}</div><div id="methodBody"></div>`;
  el.querySelectorAll<HTMLButtonElement>("[data-s]").forEach((b) => b.addEventListener("click", () => ctx.selectTab("method", b.dataset.s)));
  const body = $("methodBody");
  const sections: Record<string, (el: HTMLElement) => void | Promise<void>> = { opt: renderOpt, valid: renderValid, about: renderAbout };
  const run = async () => sections[S.method]?.(body);
  run().catch((e) => errorCard(body, e, renderMethod));
}

async function renderOpt(el: HTMLElement) {
  const { S } = ctx;
  el.innerHTML = skeleton();
  const opt = await load<any>("optimization.json").catch(() => null);
  if (!opt?.runs?.length) {
    el.innerHTML = `<p>No optimization results in this bundle.</p>`;
    return;
  }
  const primary: string = opt.comparison?._objective ?? opt.pareto?._objective ?? "user_benefit";
  const isBenefit = primary !== "trips";
  const unit = isBenefit ? "value to riders ($M/yr)" : "weekday trips";
  const vf = (v: number) => (isBenefit ? `${fmt.busd(v)}/yr` : `${fmt.int(v)} trips`);
  const runsAll = opt.runs.filter((r: any) => (r.objective ?? primary) === primary);
  el.innerHTML = `<p>Each plan is the best of many attempts. Seven search methods were given the same possible stations and corridors, the same budget of money, and the same number of tries, and asked for the most ${isBenefit ? "value to riders" : "trips"}. If different methods end up close together, the plan is probably near the best this model can find.</p><label class="picker"><span>Plan</span><select id="optScen"></select></label><div id="optBody"></div>`;
  const scen = [...new Set(runsAll.map((r: any) => r.scenario))] as string[];
  const sel = $<HTMLSelectElement>("optScen");
  sel.innerHTML = scen.map((s) => `<option value="${esc(s)}">${esc(prettyName(s))}</option>`).join("");
  const here = S.prop?.name ?? S.base.name;
  sel.value = scen.includes(here) ? here : scen[0];
  const draw = () => {
    const sc = sel.value;
    const body = $("optBody");
    body.innerHTML = "";
    const runs = runsAll.filter((r: any) => r.scenario === sc && r.feasible !== false);
    const algos = Object.keys(ALGO).filter((a) => runs.some((r: any) => r.algorithm === a));
    body.appendChild(stripChart("Best plan each attempt found", algos.map((a) => ({ label: ALGO[a], values: runs.filter((r: any) => r.algorithm === a).map((r: any) => r.value ?? r.trips) })), unit, vf));
    const cmp = opt.comparison?.[sc];
    if (cmp?.summary) {
      const pw = Object.fromEntries((cmp.pairwise_vs_best ?? []).map((p: any) => [p.vs, p]));
      body.insertAdjacentHTML(
        "beforeend",
        `<p class="chart-caption">Each dot is one of ${cmp.n_seeds} attempts by that method; the bar is its typical (median) result. Best typical result: <b>${esc(ALGO[cmp.best_algorithm] ?? cmp.best_algorithm)}</b>.</p>
        <details class="defs"><summary>Statistics</summary>${cmp.friedman ? `<p class="small muted">Do the methods differ at all? Friedman χ² = ${cmp.friedman.statistic.toFixed(1)}, p = ${cmp.friedman.p.toPrecision(2)}.</p>` : ""}<table><thead><tr><th>Method</th><th class="num">Median</th><th class="num">IQR</th><th class="num">Â₁₂</th><th class="num">p (Holm)</th></tr></thead><tbody>${algos
          .map((a) => {
            const s = cmp.summary[a];
            const p = pw[a];
            return `<tr><td>${ALGO[a]}</td><td class="num">${fmt.int(s?.median)}</td><td class="num">${fmt.int(s ? s.q3 - s.q1 : null)}</td><td class="num">${p ? p.A12.toFixed(2) : "—"}</td><td class="num">${p ? p.p_holm.toPrecision(2) : "best"}</td></tr>`;
          })
          .join("")}</tbody></table><p class="small muted">Â₁₂ = probability that the best algorithm beats this one in a random pair of runs (0.5 = no difference).</p></details>`,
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
    body.appendChild(figure(lineChart("How fast each method improves", series, "plans tried", unit, { yfmt: (v) => fmt.int(v) }), "Best plan found so far, middle attempt of each method. A flat end means more tries would add little."));
    const pf = opt.pareto?.[sc];
    const front = Array.isArray(pf) ? pf : pf?.points;
    if (front?.length) {
      const pts: [number, number][] = front.map((p: any) => [p.capex_musd / 1000, p.value ?? p.trips]);
      body.appendChild(
        figure(
          lineChart("What more money buys", [{ name: "Best plan at each price", color: CAT[0], pts }], "cost to build ($B)", unit, { step: true, yfmt: (v) => fmt.int(v), xfmt: (v) => fmt.one(v) }),
          `The best plan found at each price. Where the steps flatten, extra money buys little.${pf?.share_of_ceiling_gain != null ? ` This plan captures ${fmt.pct(pf.share_of_ceiling_gain, 0)} of the gain from building every candidate line at once.` : ""}`,
          tableView(["Capital ($B)", unit, "Weekday trips"], front.map((p: any) => [(p.capex_musd / 1000).toFixed(1), fmt.int(p.value ?? p.trips), Math.round(p.trips)])),
        ),
      );
    }
  };
  sel.addEventListener("change", draw);
  draw();
}

/** Legend-sized name of an observed-count source: the config label up to its first parenthesis/comma. */
function shortSource(s: string): string {
  const t = s.split(/[(,;]/)[0].trim();
  return t.length > 42 ? `${t.slice(0, 40)}…` : t || s;
}
async function renderValid(el: HTMLElement) {
  const { S } = ctx;
  el.innerHTML = skeleton();
  const v = await load<any>("validation.json").catch(() => ({}));
  const f = S.meta.model.fit ?? {};
  const sv = stationFit(f);
  const od = v.od_observed ?? v.od_2015;
  const region = S.meta.region;
  const odLabel: string = od ? region.validation_labels.od ?? od.source ?? "observed station-to-station trips" : "";
  const entryRows: any[] = Array.isArray(v.station_entries) ? v.station_entries : [];
  const measures = new Set(entryRows.map((r) => r.measure ?? "entries"));
  const countWord = measures.size === 1 && measures.has("boardings") ? "boardings" : measures.size > 1 ? "counts" : "entries";
  const blocks = String(f.cv_scheme ?? "").includes("block");
  const r2 = f.weighted_r2_leave_one_county_out;
  type Check = [string, string, number | null | undefined, string, [number, number], string];
  const checks: Check[] = [
    ["Where rail commuters live", `Predicts the share of commuters using rail in ${blocks ? "parts of the region" : "counties"} it has not seen.`, r2, `${fmt.pct(Math.max(0, r2 ?? NaN), 0)} of the variation explained`, LIMITS.commuters, "valid"],
    ["How busy each station is", `Compared with ${sv?.n_stations ?? ""} stations' observed ${countWord}, which the model never saw.`, sv?.pearson_r, sv ? `Correlation ${fmt.two(sv.pearson_r)}; a typical station is off by ${fmt.pct(sv.median_abs_pct_error, 0)}` : "", LIMITS.stations, "valid"],
    ...(od ? ([["Which stations people travel between", `Compared with ${fmt.int(od.n_pairs)} observed station pairs.`, od.pair_share_pearson_r, `Correlation ${fmt.two(od.pair_share_pearson_r)}`, LIMITS.od, "valid"]] as Check[]) : []),
    ...(v.runtime_fit ? ([["How long trains take", "Running times on new track come from a formula fitted to today's timetable.", v.runtime_fit.r2, `Typical error ${Math.round(v.runtime_fit.mae_s)} seconds per stop-to-stop run`, LIMITS.runtime, "valid"]] as Check[]) : []),
  ];
  const weak = checks.filter((c) => grade(c[2], c[4]) === "w").length;
  el.innerHTML = `<p>The model was fitted to where rail commuters live (Census 2020–24), then checked against things it was not shown.</p>
    ${weak ? `<p class="callout warn"><b>${weak === 1 ? "One check is" : `${weak} checks are`} weak in this region.</b> Treat ridership here as a rough ranking of plans, and do not read much into a single station or line.</p>` : ""}
    <table class="checks"><tbody>${checks
      .map((c) => {
        const k = grade(c[2], c[4]);
        const word = { g: "good", f: "fair", w: "weak", none: "not checked" }[k];
        return `<tr><td><b>${c[0]}</b><br><span class="small muted">${c[1]} ${c[3]}.</span></td><td><span class="grade ${k}">${word}</span></td></tr>`;
      })
      .join("")}</tbody></table>
    ${(f.sign_constrained ?? []).length ? `<p class="callout warn">Too few people here commute by rail to tell how ${f.sign_constrained.map((c: string) => ({ ln_jobdens_d: "the density of jobs at the destination", gc: "travel time" })[c] ?? c).join(" and ")} affects the choice of rail. The data pointed the wrong way, so that effect was set to zero.</p>` : ""}
    <div id="valCharts"></div>
    <details class="defs"><summary>Model coefficients and full statistics</summary>
    <table><tbody>
      <tr><td>Census-tract fit, weighted R²</td><td class="num">${fmt.two(f.weighted_r2_in_sample)}</td></tr>
      <tr><td>Same, held-out ${blocks ? "spatial blocks" : "counties"}</td><td class="num">${fmt.two(r2)}</td></tr>
      ${sv ? `<tr><td>Stations within ±50% of observed</td><td class="num">${fmt.pct(sv.share_within_50pct, 0)}</td></tr>` : ""}
      ${od ? `<tr><td>Overlap of trip-time distributions (100% = identical)</td><td class="num">${fmt.pct(od.trip_time?.coincidence_ratio, 0)}</td></tr><tr><td>Transfers per trip, model / observed trips on the same network</td><td class="num">${fmt.two(od.transfers_per_trip_model)} / ${fmt.two(od.transfers_per_trip_observed_od_on_model_network)}</td></tr>` : ""}
      <tr><td>Weekday trips per modeled rail commuter (scale factor)</td><td class="num">${fmt.one(S.meta.model.scale_trips)}</td></tr>
    </tbody></table>
    <table><thead><tr><th>Term</th><th class="num">β</th><th class="num">bootstrap s.e.</th></tr></thead><tbody>${Object.entries(S.meta.model.beta)
      .map(([k, b]) => `<tr><td>${esc(k)}</td><td class="num">${Number(b).toFixed(3)}</td><td class="num">${Number(S.meta.model.beta_sd[k] ?? 0).toFixed(3)}</td></tr>`)
      .join("")}</tbody></table>
    <p class="small muted">Walking and waiting minutes count double and each change of train adds 10 minutes (values from the literature).</p></details>`;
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
          "modeled riders",
          "observed riders",
          legend,
        ),
        `Each dot is a station. On the dashed line the model would be exactly right; above it, the station is busier than the model says.${sourceText ? ` Observed: ${esc(sourceText)}.` : ""}${
          multi ? ` Colors show the observed source: ${groups.map((g, i) => esc(groupName(g, i))).join("; ")}. Boardings include transfers between lines; entries count each trip once.` : ""
        }${
          region.id === "dc"
            ? " The model is too low mostly at federal and military worksites and airports, which commuting data miss."
            : region.id === "sandiego"
              ? " The model is too low at the border (San Ysidro), where most riders live in Mexico and are absent from U.S. commuting data."
              : " The model tends to be too low at airports, large special worksites and places people visit for other reasons than work."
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
        barChart("How long people ride: share of trips by travel time", od.bands.map((b: any) => ({ label: b.label, values: [b.observed, b.model] })), [
          { name: "Observed", color: CAT[0] },
          { name: "Model", color: CAT[1] },
        ], { vfmt: (x) => fmt.pct(x, 0) }),
        `Real trips (${esc(odLabel)}) against modeled trips. Average time on the train: observed ${fmt.one(od.trip_time?.mean_min_observed)} min, model ${fmt.one(od.trip_time?.mean_min_model)} min.${od.note ? ` ${esc(String(od.note).replace(/\.*$/, ""))}.` : ""}`,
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
      `<details class="defs"><summary>How many stations each neighborhood can choose from</summary><p class="small muted">With few choices the model gets transfers about right, but adding a line can then <i>lose</i> riders, which makes no sense. The model therefore considers up to 32 nearby stations.</p>
      <table><thead><tr><th class="num">Stations</th><th class="num">Station r</th><th class="num">Transfers / trip</th>${showAdd ? `<th class="num">Δ trips adding committed projects</th>` : ""}</tr></thead><tbody>${v.choice_set
        .map((r: any) => {
          const d = dAdd(r);
          return `<tr><td class="num">${r.k_active}</td><td class="num">${fmt.two(r.station_pearson_r)}</td><td class="num">${fmt.two(r.transfers_per_trip)}</td>${showAdd ? `<td class="num">${d == null ? "—" : `${d >= 0 ? "+" : ""}${fmt.int(d)}`}</td>` : ""}</tr>`;
        })
        .join("")}</tbody></table></details>`,
    );
  }
  if (v.sensitivity?.length) renderSensitivity(box, v.sensitivity);
  if (v.benchmarks?.length) {
    const rows = v.benchmarks.filter((r: any) => Number.isFinite(r.gap_pct));
    const insts = [...new Set(rows.map((r: any) => r.instance))] as string[];
    const algos = Object.keys(ALGO).filter((a) => rows.some((r: any) => r.algorithm === a));
    const best = insts.map((i) => rows.filter((r: any) => r.instance === i).sort((x: any, y: any) => x.gap_pct - y.gap_pct)[0]);
    box.insertAdjacentHTML("beforeend", `<h3>Do the search methods work on known problems?</h3>`);
    box.appendChild(
      figure(
        barChart("Distance from the best published answer (lower is better)", best.map((r: any) => ({ label: r.instance, values: [r.gap_pct / 100], note: `${ALGO[r.algorithm] ?? r.algorithm}: mean ${fmt.two(r.cp_mean)} min vs. best known ${fmt.two(r.best_known_cp)}` })), [{ name: "gap", color: CAT[0] }], { vfmt: (x) => fmt.pct(x, 1) }),
        "The same search code was run on standard test networks from the research literature (Mandl 1979; Mumford 2013), where the best known answers are published.",
        tableView(["Instance", ...algos.map((a) => ALGO[a])], insts.map((i) => [i, ...algos.map((a) => fmt.pct((rows.find((r: any) => r.instance === i && r.algorithm === a)?.gap_pct ?? NaN) / 100, 1))])),
      ),
    );
  }
  const al = v.alignment_classifier;
  if (al) box.insertAdjacentHTML("beforeend", `<p class="small muted">Tunnel, elevated or ground level is guessed from density and existing corridors. On today's track the guess is right ${fmt.pct(al.cv_accuracy_5fold ?? al.cv_accuracy, 0)} of the time (${al.n_segments ?? "—"} sections).</p>`);
}

const SENS: Record<string, string> = {
  "unit_costs=P80": "Higher construction costs",
  trip_length_calibrated: "Fitted to trip lengths too",
  no_worksite_supplement: "Without added federal worksites",
  worksite_supplement_incl_low_conf: "More federal worksites",
};
/** Readable names for the sensitivity cases written by remetro.sensitivity. */
export function sensLabel(c: string): string {
  if (SENS[c]) return SENS[c];
  const m = c.match(/^([a-z_]+)([=×])(.+)$/);
  if (!m) return c.replace(/_/g, " ");
  const [, k, , v] = m;
  const t: Record<string, string> = {
    feeder_max_km: `Reach stations from ${v} km away`,
    "feeder_penalties": `Getting to stations ×${v} as hard`,
    scale_target: `Riders scaled to ${v}`,
    station_choice_set_k: `Only ${v} stations to choose from`,
    transfer_penalty: `A transfer feels like ${v} min`,
    wait_weight: `Waiting counts ×${v}`,
    walk_circuity: `Walks ${v}× the straight line`,
  };
  return t[k] ?? c.replace(/_/g, " ");
}

function renderSensitivity(box: HTMLElement, rows: any[]) {
  const { S } = ctx;
  const measure = rows.some((r) => r.user_benefit_musd_yr != null) ? "user_benefit_musd_yr" : "weekday_trips";
  const has = (n?: string | null) => n != null && rows.some((r) => r.network === n);
  const base = S.meta.roles.committed;
  const scen = [S.prop?.name, defaultPair(S.meta).prop, ...S.meta.networks.filter((n) => n.kind === "expansion").map((n) => n.id)].find((n) => has(n) && n !== base && !n!.startsWith("greenfield"));
  if (!scen) return;
  const val = (c: string, n: string) => rows.find((r) => r.case === c && r.network === n)?.[measure];
  const gain = (c: string) => val(c, scen) - val(c, base);
  const g0 = gain("base");
  if (!Number.isFinite(g0) || g0 === 0) return;
  const cases = [...new Set(rows.map((r) => r.case))].filter((c) => c !== "base") as string[];
  const data = cases.map((c) => ({ label: sensLabel(c), pct: gain(c) / g0 - 1, tip: `${fmt.busd(gain(c))} a year instead of ${fmt.busd(g0)}` })).filter((d) => Number.isFinite(d.pct));
  box.insertAdjacentHTML("beforeend", `<h3>What if an assumption is wrong?</h3>`);
  box.appendChild(
    figure(
      tornado(`Change in the gain from: ${prettyName(scen)}`, data),
      `Each bar changes one assumption, runs the model again, and shows how much the plan's added value to riders over ${esc(prettyName(base))} moves. Long bars are the assumptions that matter. Construction costs change the price and not the gain, so that bar is zero.`,
      tableView(["Assumption", "Change in gain"], data.map((d) => [d.label, `${d.pct >= 0 ? "+" : "−"}${Math.abs(d.pct * 100).toFixed(1)}%`])),
    ),
  );
}

function renderAbout(el: HTMLElement) {
  const m = ctx.S.meta;
  const modes = [...new Set(m.networks.filter((n) => n.kind !== "baseline").map((n) => MODE_NAME[n.mode ?? ""] ?? ""))].filter(Boolean);
  el.innerHTML = `<p>remetro designs and tests rail networks for ${esc(m.region.name || "this region")} using open data only.</p>
    <h3>How a number is made</h3>
    <ol class="small steps">
      <li><b>Who travels where.</b> Home and work locations of every commuter, from U.S. Census records (LODES 2024).</li>
      <li><b>How long rail takes.</b> Walk or ride to a station, wait, ride, change trains, walk. Today's lines use their own timetables.</li>
      <li><b>Who chooses rail.</b> A statistical model fitted to how commuters in each Census tract travel now.</li>
      <li><b>Scaling up.</b> Modeled commuters are scaled so today's network carries the number of riders it really has.</li>
      <li><b>What it is worth and costs.</b> Riders' gains at the U.S. DOT value of time; costs from comparable U.S. projects.</li>
      <li><b>Which lines to draw.</b> Search methods try thousands of networks within a budget and keep the best.</li>
    </ol>
    <h3>Read this before quoting a number</h3>
    <ul class="small">
      <li>These are sketches for comparing ideas, not forecasts for a funded project. Costs could be half or double.</li>
      <li>Only commuting is modeled. Trips for other reasons enter through one scale factor for the whole region, so places people visit for fun, flights or errands are undervalued.</li>
      <li>New lines are ${esc(modes.join(" or ").toLowerCase() || "rail")}. The model picks stations and whether track is in tunnel, elevated or at ground level. It does not pick an exact route, so new track is drawn as straight lines between stations.</li>
      <li>Nobody has checked these routes for buildable land, station sites or local support.</li>
      <li>Every assumption, with its source or test, is in docs/METHODS.md and docs/VALIDATION.md.</li>
    </ul>
    <h3>Trains on the map</h3>
    <p class="small">Filled markers are real trains. White ones are simulated from each line's running times and headways, adjusted to how today's real service compares with the timetable. Live positions are only for display and never change a result.</p>
    <h3>Data sources</h3>
    <table><tbody>${m.sources.map((s) => `<tr><td class="small">${esc(s.description ?? "")}</td><td class="small">${esc(s.license ?? "")}</td></tr>`).join("")}</tbody></table>
    <p class="small muted">Data built ${esc(m.generated_utc.replace("T", " "))}. Basemap © OpenStreetMap contributors, OpenFreeMap.</p>`;
}
