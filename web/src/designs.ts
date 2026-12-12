// Plans tab: every network measured against the baseline the visitor chose.

import { barChart, figure, tableView } from "./charts";
import { indexIncrement } from "./compare";
import { esc, fmt, type NetIndex } from "./data";
import { $, CAT, change, ctx, prettyName, signed } from "./state";

type Row = { n: NetIndex; trips: number; benefit: number | null; capital: number | null; annualCost: number | null; bcr: number | null; jobs: number | null };

export function renderDesigns() {
  const { S } = ctx;
  const el = $("pane-designs");
  const base = S.meta.networks.find((n) => n.id === S.base.name)!;
  const crf = S.base.summary.cost?.crf ?? S.prop?.summary.cost?.crf ?? 0.07246;
  const row = (n: NetIndex): Row => ({ n, ...indexIncrement(base, n, S.meta, crf), jobs: n.jobs_45_all != null && base.jobs_45_all != null ? n.jobs_45_all - base.jobs_45_all : null });
  const main = S.meta.networks.filter((n) => n.id !== base.id && !n.id.endsWith("_tripsobj")).map(row);
  const scratch = (r: Row) => r.n.kind === "greenfield";
  const ratio = (r: Row) => (r.n.id === S.meta.roles.committed && base.id === S.meta.roles.existing ? null : r.bcr);

  el.innerHTML = `<h2>All plans against ${esc(prettyName(base.id))}</h2>
    <p class="small muted">Every plan measured against the baseline you chose, with one model. Pick a row to make it the proposal.</p>
    <table class="plans"><thead><tr><th>Plan</th><th class="num">Added trips</th><th class="num">Build cost</th><th class="num">Returned per $1</th></tr></thead><tbody>${main
      .map(
        (r) =>
          `<tr class="${r.n.id === S.prop?.name ? "on" : ""}"><td><button type="button" class="link" data-id="${esc(r.n.id)}">${esc(prettyName(r.n.id))}</button>${r.n.id === S.prop?.name ? ` <span class="badge">proposal</span>` : ""}</td><td class="num">${change(r.trips, fmt.k, 1)}</td><td class="num">${scratch(r) || base.kind === "greenfield" ? "n/a" : r.capital ? signed(r.capital, fmt.busd) : "already paid"}</td><td class="num">${ratio(r) == null ? "—" : `$${Math.max(0, ratio(r)!).toFixed(2)}`}</td></tr>`,
      )
      .join("")}</tbody></table>
    <p class="chart-caption">“Returned per $1” is value to riders over yearly cost, and leaves out benefits to everyone else. A start-from-scratch redesign ignores the railway that exists, so it has no building cost that compares with the others. It shows what the same money could do on an empty map.</p>
    <div class="seg" role="group" aria-label="Measure"><button type="button" data-m="benefit">Value to riders</button><button type="button" data-m="trips">Trips</button><button type="button" data-m="jobs">Job access</button></div>
    <div id="dsBars"></div><div id="dsAlt"></div>`;
  el.querySelectorAll<HTMLButtonElement>("[data-id]").forEach((b) => b.addEventListener("click", () => ctx.setPair(S.base.name, b.dataset.id!)));

  const ms: Record<string, { t: string; get: (r: Row) => number | null; f: (v: number) => string }> = {
    benefit: { t: "Added value to riders per year", get: (r) => r.benefit, f: fmt.busd },
    trips: { t: "Added weekday trips", get: (r) => r.trips, f: fmt.k },
    jobs: { t: "Added jobs within 45 minutes, average resident", get: (r) => r.jobs, f: fmt.k },
  };
  const draw = (k: string) => {
    const m = ms[k];
    const box = $("dsBars");
    box.innerHTML = "";
    box.appendChild(
      figure(
        barChart(m.t, main.map((r) => ({ label: prettyName(r.n.id), values: [m.get(r)] })), [{ name: m.t, color: CAT[0] }], { vfmt: m.f, highlight: S.prop ? prettyName(S.prop.name) : undefined }),
        `Change from ${esc(prettyName(base.id))}. Bars left of zero are losses.`,
        tableView(["Plan", m.t], main.map((r) => [prettyName(r.n.id), m.get(r) == null ? null : signed(m.get(r)!, m.f)])),
      ),
    );
    el.querySelectorAll<HTMLButtonElement>(".seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.m === k)));
  };
  el.querySelectorAll<HTMLButtonElement>(".seg button").forEach((b) => b.addEventListener("click", () => draw(b.dataset.m!)));
  draw("benefit");

  const alt = S.meta.networks.filter((n) => n.id.endsWith("_tripsobj") && n.id !== base.id).map((n) => ({ a: row(n), m: main.find((r) => r.n.id === n.id.replace(/_tripsobj$/, "")) }));
  const pairs = alt.filter((p): p is { a: Row; m: Row } => p.m != null);
  if (pairs.length)
    $("dsAlt").innerHTML = `<h3>Would aiming for the most riders change the plan?</h3><p class="small muted">The plans above seek the most value to riders. These seek the most riders for the same money.</p>
      <table><thead><tr><th>Budget</th><th class="num">Aim: value</th><th class="num">Aim: riders</th></tr></thead><tbody>${pairs
        .map((p) => {
          const c = (r: Row) => `${signed(r.trips, fmt.k)} trips<br><span class="muted">${r.benefit == null ? "" : `${signed(r.benefit, fmt.busd)}/yr`}</span>`;
          return `<tr><td>${esc(prettyName(p.m.n.id))}</td><td class="num">${c(p.m)}</td><td class="num"><button type="button" class="link" data-id="${esc(p.a.n.id)}">${c(p.a)}</button></td></tr>`;
        })
        .join("")}</tbody></table>${pairs.some((p) => p.a.trips < p.m.trips * 0.995) ? `<p class="chart-caption">Where aiming for riders finds <em>fewer</em> riders, the search fell short: it gets fewer attempts than the main one. The gap shows how far a plan can be from the best possible.</p>` : ""}`;
  $("dsAlt").querySelectorAll<HTMLButtonElement>("[data-id]").forEach((b) => b.addEventListener("click", () => ctx.setPair(S.base.name, b.dataset.id!)));
}
