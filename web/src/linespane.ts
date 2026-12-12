// Lines tab, and the card shown over the map when a line or station is picked.

import { figure, loadProfile, tableView } from "./charts";
import { MODE_NAME, type LineDiff, type Status } from "./compare";
import { esc, fmt, type Line, type Network } from "./data";
import { $, change, ctx, ends, shown, stationOf } from "./state";

const runMin = (l: Line) => l.seg_time_s.reduce((a, b) => a + b, 0) / 60;
const BADGE: Record<Status, string> = { added: "new line", changed: "changed", same: "", removed: "removed" };

function facts(l: Line): [string, string][] {
  const t = runMin(l);
  const out: [string, string][] = [
    ["At peak", `${fmt.headway(l.headway_peak_min)}`],
    ["Other times", `${fmt.headway(l.headway_offpeak_min)}`],
    ["End to end", `${Math.round(t)} min, ${fmt.one(l.km)} km`],
    ["Average speed", `${fmt.int(l.km / (t / 60 || 1))} km/h with stops`],
  ];
  if (l.max_vc != null && l.peak_hour_capacity > 0) out.push(["Busiest point", `${fmt.pct(l.max_vc, 0)} of peak-hour capacity`]);
  return out;
}

/** Every stop with minutes from the first station and the other lines that call there. */
export function stopStrip(l: Line, net: Network): string {
  let t = 0;
  const fresh = ctx.S.diff.newStations;
  return `<ol class="stops" style="--lc:${l.color}">${l.stations
    .map((id, i) => {
      if (i) t += (l.seg_time_s[i - 1] ?? 120) / 60;
      const others = net.lines.filter((o) => o !== l && o.stations.includes(id));
      return `<li><span class="t">${i ? `${Math.round(t)} min` : "start"}</span><button type="button" class="link" data-station="${esc(id)}">${esc(stationOf(id, net)?.name ?? id)}</button>${fresh.has(id) ? ` <span class="badge">new</span>` : ""} <span class="xfer">${others
        .slice(0, 8)
        .map((o) => `<i style="background:${o.color}" title="${esc(o.name)}"></i>`)
        .join("")}</span></li>`;
    })
    .join("")}</ol>`;
}

function lineDetail(d: LineDiff, net: Network): HTMLElement {
  const l = (d.prop ?? d.base)!;
  const box = document.createElement("div");
  box.className = "line-detail";
  box.innerHTML = `${d.changes.length ? `<p class="small"><b>What changes:</b> ${esc(d.changes.join("; "))}.</p>` : ""}<dl class="facts">${facts(l).map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join("")}</dl>`;
  const nm = l.stations.map((s) => stationOf(s, net)?.name ?? s);
  const share = Number(ctx.S.meta.assumptions.peak_hour_share) || 0.12;
  if (l.seg_load && l.peak_hour_capacity > 0) {
    const pk = l.seg_load.map((r) => r.map((v) => v * share));
    box.appendChild(
      figure(
        loadProfile("How full trains are along the line, peak hour", nm, pk, l.peak_hour_capacity, l.color),
        `Riders on each section in the peak hour, in each direction. The dashed lines mark what the trains can carry (${fmt.int(l.peak_hour_capacity)} an hour each way).`,
        tableView(["Section", `Toward ${nm[nm.length - 1]}`, `Toward ${nm[0]}`], nm.slice(0, -1).map((n, i) => [`${n} – ${nm[i + 1]}`, Math.round(pk[0][i] ?? 0), Math.round(pk[1][i] ?? 0)])),
      ),
    );
  }
  box.insertAdjacentHTML("beforeend", `<h4>Stops</h4><p class="small muted">Minutes are running time from the first stop. Dots are lines you can change to.</p>${stopStrip(l, net)}`);
  bindStations(box);
  return box;
}
const bindStations = (root: HTMLElement) => root.querySelectorAll<HTMLButtonElement>("[data-station]").forEach((b) => b.addEventListener("click", () => stationCard(b.dataset.station!, true)));

export function renderLines() {
  const { S } = ctx;
  const el = $("pane-lines");
  const net = shown();
  const groups: [Status, string, string][] = S.prop
    ? [
        ["added", "New lines", "Only in the proposal."],
        ["changed", "Changed lines", "In both, with a different route or frequency."],
        ["same", "Unchanged lines", "Same route and frequency. Their ridership can still change, because new lines feed them or take riders from them."],
        ["removed", "Lines the proposal gives up", "Only in the baseline. Dashed on the map."],
      ]
    : [["same", "Lines", ""]];
  el.innerHTML = `<h2>Lines</h2><p class="small muted">Boardings count every time someone gets on this line on a weekday, so a trip with one transfer is two boardings. Pick a line to see its whole route on the map.</p>`;
  for (const [status, title, sub] of groups) {
    const ds = S.diff.lines.filter((d) => d.status === status).sort((a, b) => (b.prop ?? b.base)!.boardings - (a.prop ?? a.base)!.boardings);
    if (!ds.length) continue;
    const sec = document.createElement("section");
    sec.innerHTML = `<h3>${title} (${ds.length})</h3>${sub ? `<p class="small muted">${sub}</p>` : ""}`;
    for (const d of ds) {
      const l = (d.prop ?? d.base)!;
      const n = d.prop ? net : S.base;
      const b = document.createElement("button");
      b.className = "line-item";
      b.type = "button";
      b.setAttribute("aria-expanded", "false");
      b.dataset.line = l.id;
      const delta = d.prop && d.base && S.prop ? change(d.prop.boardings - d.base.boardings, fmt.k, 0) : "";
      b.innerHTML = `<span class="swatch" style="background:${l.color}"></span><span><b>${esc(l.name)}</b><br><span class="small muted">${esc(ends(l, n))}<br>${esc(MODE_NAME[l.mode] ?? l.mode)} · ${fmt.headway(l.headway_peak_min)} at peak · ${fmt.one(l.km)} km</span></span><span class="small line-riders"><b>${fmt.k(l.boardings)}</b><br><span class="muted">boardings</span>${delta ? `<br>${delta}` : ""}</span>`;
      b.addEventListener("click", () => {
        const open = b.getAttribute("aria-expanded") !== "true";
        el.querySelectorAll(".line-item").forEach((x) => x.setAttribute("aria-expanded", "false"));
        el.querySelectorAll(".line-detail").forEach((x) => x.remove());
        b.setAttribute("aria-expanded", String(open));
        if (d.prop) ctx.selectLine(open ? l : null, { fit: open });
        if (open) b.after(lineDetail(d, n));
      });
      sec.appendChild(b);
    }
    el.appendChild(sec);
  }
}

/** Open a line in the Lines tab (from its card). */
export function openLine(id: string) {
  ctx.selectTab("lines");
  const b = $("pane-lines").querySelector<HTMLButtonElement>(`.line-item[data-line="${CSS.escape(id)}"]`);
  b?.click();
  b?.scrollIntoView({ block: "start" });
}

// ------------------------------------------------------------------- map cards
const card = () => $("mapCard");
export function closeCard() {
  card().hidden = true;
  card().innerHTML = "";
}
function openCard(html: string) {
  const c = card();
  c.innerHTML = `<button type="button" class="card-x" aria-label="Close">×</button>${html}`;
  c.hidden = false;
  c.scrollTop = 0;
  c.querySelector(".card-x")!.addEventListener("click", () => ctx.selectLine(null));
  bindStations(c);
}

export function lineCard(l: Line) {
  const net = shown().lines.includes(l) ? shown() : ctx.S.base;
  const d = ctx.S.diff.lines.find((x) => x.prop === l);
  const was = d?.base && ctx.S.prop ? d.base.boardings : null;
  openCard(`<h2><i class="sw" style="background:${l.color}"></i>${esc(l.name)} ${d && BADGE[d.status] && ctx.S.prop ? `<span class="badge">${BADGE[d.status]}</span>` : ""}</h2>
    <p class="small">${esc(ends(l, net))}<br><span class="muted">${esc(MODE_NAME[l.mode] ?? l.mode)}</span></p>
    ${d?.changes.length ? `<p class="small"><b>What changes:</b> ${esc(d.changes.join("; "))}.</p>` : ""}
    <dl class="facts">${facts(l).map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join("")}<dt>Weekday boardings</dt><dd>${fmt.k(l.boardings)}${was != null ? ` <span class="muted">(baseline ${fmt.k(was)})</span>` : ""}</dd></dl>
    <details><summary>All ${l.stations.length} stops</summary>${stopStrip(l, net)}</details>
    <button type="button" class="link" id="cardMore">Crowding and details</button>`);
  $("cardMore").addEventListener("click", () => openLine(l.id));
}

export function stationCard(id: string, fly = false) {
  const { S, M } = ctx;
  const net = stationOf(id) ? shown() : S.base;
  const s = stationOf(id, net);
  if (!s) return;
  ctx.selectLine(null);
  if (fly) M.flyToStation(s.lon, s.lat);
  const lines = net.lines.filter((l) => l.stations.includes(id));
  const b = S.prop ? S.base.stations.find((x) => x.id === id) : null;
  const fresh = S.diff.newStations.has(id);
  const gone = S.diff.goneStations.has(id);
  openCard(`<h2>${esc(s.name)} ${fresh ? `<span class="badge">new station</span>` : gone ? `<span class="badge">not in the proposal</span>` : ""}</h2>
    <p class="small"><b>${fmt.int(s.entries)}</b> people enter on a weekday${gone ? " in the baseline" : ""}${b && !gone ? ` <span class="muted">(baseline ${fmt.int(b.entries)})</span>` : ""}</p>
    <ul class="serving">${lines
      .map((l) => {
        const i = l.stations.indexOf(id);
        const to = [i < l.stations.length - 1 ? l.stations[l.stations.length - 1] : null, i > 0 ? l.stations[0] : null].filter((x): x is string => x != null).map((x) => stationOf(x, net)?.name ?? x);
        return `<li><button type="button" class="link" data-line="${esc(l.id)}"><i class="sw" style="background:${l.color}"></i>${esc(l.name)}</button> <span class="muted">to ${esc(to.join(" and "))}, ${fmt.headway(l.headway_peak_min)} at peak</span></li>`;
      })
      .join("")}</ul>
    ${gone ? "" : `<div class="row"><button type="button" class="btn" id="cardFrom">Trip from here</button><button type="button" class="btn" id="cardTo">Trip to here</button></div>`}`);
  card().querySelectorAll<HTMLButtonElement>("[data-line]").forEach((x) => x.addEventListener("click", () => ctx.selectLine(net.lines.find((l) => l.id === x.dataset.line) ?? null, { card: true, fit: true })));
  for (const [btn, k] of [["cardFrom", "tripFrom"], ["cardTo", "tripTo"]] as const)
    document.getElementById(btn)?.addEventListener("click", () => {
      S[k] = id;
      closeCard();
      ctx.selectTab("trip");
    });
}
