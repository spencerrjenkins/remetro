// Overview: what the proposal does compared with the baseline, read from top to bottom:
// one paragraph, one table, who gains, what gets built, in what order.

import { dumbbell, figure, shareBar, tableView } from "./charts";
import { accessChange, ALIGN_NAME, kmByAlign, verdict } from "./compare";
import { esc, fmt, type Network, type Summary } from "./data";
import { weakChecks } from "./trust";
import { $, change, ctx, GROUPS, prettyName, shown } from "./state";

interface Row {
  label: string;
  /** plain-language definition */
  def: string;
  get: (s: Summary, n: Network) => number | null | undefined;
  f: (v: number) => string;
  /** +1 more is better for riders, −1 less is better, 0 neither (money, size) */
  good: 1 | -1 | 0;
  df?: (v: number) => string;
}
const perYear = (v: number) => `${fmt.busd(v)}/yr`;
const pts = (v: number) => `${(v * 100).toFixed(1)} pts`;
const ROWS: { head: string; rows: Row[] }[] = [
  {
    head: "Riders",
    rows: [
      { label: "Trips on a weekday", def: "Modeled rail trips on an average weekday. A trip with a transfer counts once. Scaled so that today's network matches observed ridership.", get: (s) => s.weekday_trips, f: fmt.k, good: 1 },
      { label: "Value to riders", def: "What the network is worth to its riders in a year compared with having no rail: time saved and better options, priced at the U.S. DOT value of travel time. Not fares, and not benefits to anyone else.", get: (s) => s.user_benefit?.musd_per_year, f: perYear, good: 1 },
    ],
  },
  {
    head: "Access",
    rows: [
      { label: "Jobs within 45 minutes", def: "Jobs the average resident can reach in 45 minutes door to door by rail, reached on foot or by a bus or car feeder, or by walking alone, including the wait. Bus-only trips are not counted.", get: (s) => s.accessibility?.jobs_45min?.all, f: fmt.k, good: 1 },
      { label: "Residents near a station", def: "Share of residents living within 800 m (about a 10-minute walk) of a station.", get: (s) => s.coverage?.pop_share, f: (v) => fmt.pct(v), good: 1, df: pts },
      { label: "Jobs near a station", def: "Share of jobs within 800 m of a station.", get: (s) => s.coverage?.jobs_share, f: (v) => fmt.pct(v), good: 1, df: pts },
    ],
  },
  {
    head: "Size",
    rows: [
      { label: "Stations", def: "Stations with service.", get: (_s, n) => new Set(n.lines.flatMap((l) => l.stations)).size, f: fmt.int, good: 0 },
      { label: "Length of track", def: "Route length in km. Track shared by several lines counts once.", get: (s) => s.cost?.route_km, f: (v) => `${fmt.int(v)} km`, good: 0 },
    ],
  },
];
const MONEY_DEFS: [string, string][] = [
  ["Cost to build", "Capital cost of new track, stations and trains in 2025 dollars: the middle estimate from comparable U.S. projects. Track that already exists, or is already under construction, costs nothing here."],
  ["Cost to run", "Operating and maintenance cost per year, from each operator's reported cost per vehicle-hour."],
  ["Returned per $1", "Value to riders divided by yearly cost (building cost spread over 50 years at 7% interest, plus running cost). It leaves out less road traffic, cleaner air and land value, so it ranks plans but does not by itself decide whether to build."],
  ["Cost per added trip", "The same yearly cost divided by added trips in a year."],
];

export function renderOverview() {
  const { S, M } = ctx;
  const el = $("pane-overview");
  const weak = weakChecks(ctx.S.meta);
  const { base, prop, inc, diff, meta } = S;
  const nb = prettyName(base.name);
  const cell = (r: Row, n: Network) => {
    const v = r.get(n.summary, n);
    return v == null ? "—" : r.f(v);
  };
  const body = ROWS.map(
    (g) =>
      `<tr class="grp"><th colspan="${prop ? 4 : 2}" scope="colgroup">${g.head}</th></tr>${g.rows
        .map((r) => {
          const b = r.get(base.summary, base);
          const p = prop && r.get(prop.summary, prop);
          return `<tr><th scope="row">${r.label}</th><td class="num">${cell(r, base)}</td>${prop ? `<td class="num">${cell(r, prop)}</td><td class="num">${b == null || p == null ? "—" : change(p - b, r.df ?? r.f, r.good)}</td>` : ""}</tr>`;
        })
        .join("")}`,
  ).join("");

  const c = prop?.summary.cost;
  const om = (n: Network) => n.summary.cost?.om_musd_per_year;
  const replacement = !!prop && (prop.name.startsWith("greenfield") || base.name.startsWith("greenfield"));
  const plan = (id: string) => id !== meta.roles.existing && id !== meta.roles.committed;
  const whole = (n: Network) => fmt.busd(n.summary.cost?.capex_full_replacement_musd);
  const built = (n: Network) => (replacement ? whole(n) : n.name === meta.roles.existing || n.name === meta.roles.committed ? "already paid" : fmt.busd(n.summary.cost?.capex_p50_musd));
  const money = prop
    ? `<tr class="grp"><th colspan="4" scope="colgroup">Money</th></tr>
      <tr><th scope="row">${replacement ? "Cost to build the whole system new" : "Cost to build"}</th><td class="num">${built(base)}</td><td class="num">${built(prop)}</td><td class="num">${inc!.sunk ? "already paid" : change(inc!.capital, fmt.busd, 0)}</td></tr>
      <tr><th scope="row">Cost to run</th><td class="num">${perYear(om(base) ?? NaN)}</td><td class="num">${perYear(om(prop) ?? NaN)}</td><td class="num">${change(inc!.om, perYear, 0)}</td></tr>
      ${inc!.dominates ? `<tr><th scope="row">Value for money</th><td></td><td></td><td class="num">gains at lower cost</td></tr>` : `<tr><th scope="row">Returned per $1</th><td></td><td></td><td class="num"><b>${inc!.bcr == null ? "—" : inc!.bcr < 0 ? "a loss" : `$${inc!.bcr.toFixed(2)}`}</b></td></tr>
      <tr><th scope="row">Cost per added trip</th><td></td><td></td><td class="num">${fmt.usd(inc!.usdPerTrip)}</td></tr>`}`
    : `<tr class="grp"><th colspan="2" scope="colgroup">Money</th></tr><tr><th scope="row">Cost to run</th><td class="num">${perYear(om(base) ?? NaN)}</td></tr><tr><th scope="row">Cost to build it all new today</th><td class="num">${whole(base)}</td></tr>`;

  el.innerHTML = `
    ${
      prop
        ? `<div class="pairhead"><div><span class="role">Baseline</span>${esc(nb)}</div><span aria-hidden="true">→</span><div><span class="role prop">Proposal</span>${esc(prettyName(prop.name))}</div></div>
      <p class="verdict">${esc(verdict(inc!, "the baseline", "the proposal", replacement))}</p>
      <p class="key small"><span>Change = proposal − baseline.</span> <span class="chg good">▲▼ better for riders</span> <span class="chg bad">▲▼ worse for riders</span> <span>Money and size have no color.</span></p>`
        : `<h2>${esc(nb)}</h2><p class="small muted">Showing the baseline alone. Pick a plan under “Compare with” to see what it would change.</p>`
    }
    ${weak ? `<p class="callout warn"><b>The model fits this region weakly</b> (${weak} of its checks). Use these figures to rank plans, not as forecasts: actual ridership could be far lower or higher. <a href="#" data-method="valid">See the checks</a></p>` : ""}
    <table class="cmp"><thead><tr><td></td><th scope="col" class="num">Baseline</th>${prop ? `<th scope="col" class="num">Proposal</th><th scope="col" class="num">Change</th>` : ""}</tr></thead><tbody>${body}${money}</tbody></table>
    <details class="defs"><summary>What these measures mean</summary><dl>${[...ROWS.flatMap((g) => g.rows.map((r) => [r.label, r.def] as [string, string])), ...MONEY_DEFS].map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join("")}</dl></details>
    ${inc?.notes.map((n) => `<p class="callout">${esc(n)}</p>`).join("") ?? ""}
    <div id="ovBuild"></div><div id="ovWho"></div><div id="ovOrder"></div>
    <details class="defs"><summary>How sure are these numbers?</summary>${confidence()}</details>`;

  // ------------------------------------------------------------- what gets built
  const net = shown();
  if (prop && diff.newSegs.size) {
    const km = kmByAlign(net, diff.newSegs, diff.track);
    const tot = Object.values(km).reduce((a, b) => a + b, 0);
    const shades: Record<string, string> = { tunnel: "var(--seq-3)", elevated: "var(--seq-2)", at_grade: "var(--seq-1)", unknown: "var(--axis)" };
    const box = $("ovBuild");
    const added = diff.lines.filter((l) => l.status === "added").length;
    const changed = diff.lines.filter((l) => l.status === "changed").length;
    box.innerHTML = `<h3>${plan(base.name) ? "What it builds that the baseline does not" : "What gets built"}</h3><p>${[`<b>${fmt.int(tot)} km</b> of ${plan(base.name) ? "track the baseline does not have" : "new track"}`, `<b>${diff.newStations.size}</b> new station${diff.newStations.size === 1 ? "" : "s"}`, added ? `<b>${added}</b> new line${added === 1 ? "" : "s"}` : "", changed ? `<b>${changed}</b> changed line${changed === 1 ? "" : "s"}` : ""].filter(Boolean).join(", ")}. <button type="button" class="link" id="zoomNew">Show on map</button></p>`;
    if (tot > 0)
      box.appendChild(
        shareBar(
          "How the new track is built",
          ["tunnel", "elevated", "at_grade", "unknown"].filter((k) => km[k]).map((k) => ({ name: `${ALIGN_NAME[k] ?? "Not recorded"}, ${fmt.one(km[k])} km`, share: km[k] / tot, color: shades[k] })),
        ),
      );
    if (km.tunnel) box.insertAdjacentHTML("beforeend", `<p class="chart-caption">Tunnels cost several times as much per km as track at ground level, so this mix drives the price.</p>`);
    $("zoomNew").addEventListener("click", () => {
      const ids = new Set([...diff.newSegs].flatMap((k) => k.split("#")[0].split("|")));
      M.fit(net.stations.filter((s) => ids.has(s.id)).map((s) => [s.lon, s.lat]));
    });
  }

  // ------------------------------------------------------------------ who gains
  const who = $("ovWho");
  const acc = (n: Network) => n.summary.accessibility ?? {};
  if (prop && acc(base).jobs_45min && acc(prop).jobs_45min) {
    who.innerHTML = `<h3>Who gains access to jobs</h3>`;
    const ch = S.zones && accessChange(S.zones, base.name, prop.name);
    if (ch)
      who.appendChild(
        shareBar("Residents whose reach of jobs in 45 minutes…", [
          { name: "grows by 1,000 jobs or more", share: ch.gain, color: "var(--good)", tip: `${fmt.k(ch.gain * ch.people)} people` },
          { name: "stays about the same", share: ch.same, color: "var(--axis)", tip: `${fmt.k(ch.same * ch.people)} people` },
          { name: "shrinks by 1,000 jobs or more", share: ch.lose, color: "var(--bad)", tip: `${fmt.k(ch.lose * ch.people)} people` },
        ]),
      );
    who.insertAdjacentHTML("beforeend", `<p class="chart-caption"><button type="button" class="link" id="showDelta">Show where on the map</button></p>`);
    $("showDelta").addEventListener("click", () => {
      const z = $<HTMLSelectElement>("zoneLayer");
      z.value = "accdelta";
      z.dispatchEvent(new Event("change"));
    });
    const groups = Object.keys(GROUPS).filter((g) => acc(base).jobs_45min[g] != null && acc(prop).jobs_45min[g] != null);
    who.appendChild(
      figure(
        dumbbell("Jobs the average resident can reach in 45 minutes", groups.map((g) => ({ label: GROUPS[g], from: acc(base).jobs_45min[g], to: acc(prop).jobs_45min[g] }))),
        "Households without a car score higher because they tend to live near stations already.",
        tableView(["Group", "Baseline", "Proposal"], groups.map((g) => [GROUPS[g], acc(base).jobs_45min[g], acc(prop).jobs_45min[g]])),
      ),
    );
    const below = (n: Network) => acc(n).share_below_sufficiency_45min;
    if (below(base) && below(prop)) {
      const std = acc(prop).sufficiency_jobs ?? 100000;
      who.appendChild(
        figure(
          dumbbell(`Share of residents who cannot reach ${fmt.k(std)} jobs in 45 minutes`, groups.map((g) => ({ label: GROUPS[g], from: below(base)[g], to: below(prop)[g] })), { vfmt: (v) => fmt.pct(v, 0), dfmt: pts, goodUp: false }),
          "Lower is better. An average can rise because well-served places get even better; this shows whether poorly served residents gain. The threshold is a choice, not a law.",
          tableView(["Group", "Baseline", "Proposal"], groups.map((g) => [GROUPS[g], fmt.pct(below(base)[g]), fmt.pct(below(prop)[g])])),
        ),
      );
    }
  }

  // --------------------------------------------------------- which line first
  const ph = prop?.summary.phasing;
  if (prop && ph && ph.length > 2 && prop.summary.incremental?.comparator === base.name) {
    const steps = ph.slice(1).map((s, i) => {
      const ln = prop.lines.find((l) => l.id === s.line);
      const cost = s.capex_musd - ph[i].capex_musd;
      const ub = s.benefit_musd_yr - ph[i].benefit_musd_yr;
      return { ln, name: ln?.name ?? s.name ?? s.line ?? "", cost, ub, trips: s.weekday_trips - ph[i].weekday_trips, per: cost > 0 ? ub / (cost / 1000) : 0 };
    });
    const mx = Math.max(...steps.map((s) => s.per), 1e-9);
    const box = $("ovOrder");
    box.innerHTML = `<h3>Which line to build first</h3><p class="small muted">Lines in order of value for money: each step is the line that adds the most value to riders per dollar, given what is already built. If only one gets built, it should be the first.</p>
      <table class="order"><thead><tr><th></th><th class="num">Cost</th><th class="num">Added trips</th><th>Value to riders per $1B</th></tr></thead><tbody>${steps
        .map((s, i) => `<tr><td><button type="button" class="link" data-line="${esc(s.ln?.id ?? "")}"><i class="sw" style="background:${s.ln?.color ?? "#888"}"></i>${i + 1}. ${esc(s.name)}</button></td><td class="num">${fmt.busd(s.cost)}</td><td class="num">${fmt.k(s.trips)}</td><td><span class="minibar"><i style="width:${Math.max(2, (s.per / mx) * 100)}%"></i></span> ${fmt.busd(s.per)}/yr</td></tr>`)
        .join("")}</tbody></table>`;
    box.querySelectorAll<HTMLButtonElement>("[data-line]").forEach((b) => b.addEventListener("click", () => ctx.selectLine(prop.lines.find((l) => l.id === b.dataset.line) ?? null, { card: true, fit: true })));
  }

  el.querySelectorAll<HTMLAnchorElement>("[data-method]").forEach((x) =>
    x.addEventListener("click", (e) => {
      e.preventDefault();
      ctx.selectTab("method", x.dataset.method);
    }),
  );

  function confidence(): string {
    const ci = (prop ?? base).summary.weekday_trips_ci90;
    const mc = c?.capex_mc;
    const cig = inc && prop?.summary.incremental?.comparator === base.name ? prop.summary.incremental.cig : null;
    return `<ul class="small">
      <li>These are sketch-level estimates for comparing plans, not forecasts for a funded project.</li>
      ${ci ? `<li>Trips: 90% range ${fmt.k(ci[0])}–${fmt.k(ci[1])} for ${prop ? "the proposal" : "this network"}. It reflects uncertainty in the estimated travel behavior only.</li>` : ""}
      ${mc && mc.raw.p80 > 0 && !replacement ? `<li>Cost to build: one chance in five that it exceeds ${fmt.busd(mc.raw.p80)}. If it overruns like past rail projects, the middle estimate becomes ${fmt.busd(mc.with_optimism_bias_p50)}.</li>` : ""}
      ${cig ? `<li>On federal New Starts terms, the new lines would carry ${fmt.k(cig.project_boardings_per_weekday)} boardings a weekday at ${fmt.usd(cig.annualized_cost_per_project_boarding_usd)} each. This follows the program's definitions but is not a federal rating.</li>` : ""}
      <li>The model is built on commuting. Trips to airports, events, shops and across the border enter only through one overall scale factor.</li>
      <li>See <a href="#" data-method="valid">how well the model matches reality here</a> and <a href="#" data-method="about">what it assumes</a>.</li></ul>`;
  }
}
