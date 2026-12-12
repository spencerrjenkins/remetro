// Trip tab: the same journey on the baseline and on the proposal, side by side.

import { announce, esc, fmt, type Network } from "./data";
import { Router, type Journey } from "./router";
import { $, ctx, prettyName, shown, stationOf } from "./state";

const routers = new WeakMap<Network, Router>();
const router = (n: Network) => {
  if (!routers.has(n)) routers.set(n, new Router(n));
  return routers.get(n)!;
};

export function renderTrip() {
  const { S } = ctx;
  const el = $("pane-trip");
  const all = new Map<string, string>();
  for (const n of [S.base, S.prop]) if (n) for (const s of n.stations) if (n.lines.some((l) => l.stations.includes(s.id))) all.set(s.id, s.name);
  // two systems may each have a station of the same name: tell them apart
  const count = new Map<string, number>();
  for (const n of all.values()) count.set(n, (count.get(n) ?? 0) + 1);
  const label = (id: string) => {
    const n = all.get(id) ?? "";
    if ((count.get(n) ?? 0) < 2) return n;
    const net = [shown(), S.base].find((x) => x.lines.some((l) => l.stations.includes(id)));
    return `${n} (${net?.lines.find((l) => l.stations.includes(id))?.name ?? id})`;
  };
  const opts = [...all.keys()].map((id) => ({ id, name: label(id) })).sort((a, b) => a.name.localeCompare(b.name));
  for (const k of ["tripFrom", "tripTo"] as const) if (S[k] && !all.has(S[k]!)) S[k] = null;
  el.innerHTML = `<h2>Compare a trip</h2>
    <p class="muted small">Pick two stations here or on the map. Times are for a weekday peak and include waiting (half the time between trains, at most 10 minutes) and changing trains.</p>
    <datalist id="stationList">${opts.map((s) => `<option value="${esc(s.name)}"></option>`).join("")}</datalist>
    <div class="field"><label for="tripFrom">From</label><input id="tripFrom" type="text" list="stationList" autocomplete="off" value="${esc(S.tripFrom ? label(S.tripFrom) : "")}" /></div>
    <div class="field"><label for="tripTo">To</label><input id="tripTo" type="text" list="stationList" autocomplete="off" value="${esc(S.tripTo ? label(S.tripTo) : "")}" /></div>
    <div class="row"><button class="btn" id="tripSwap" type="button">⇅ Swap</button><button class="btn" id="tripClear" type="button">Clear</button></div>
    <div id="tripOut" aria-live="polite"></div>`;
  const byName = (v: string) => opts.find((s) => s.name.toLowerCase() === v.trim().toLowerCase())?.id ?? null;
  const go = () => {
    const txt = [$<HTMLInputElement>("tripFrom").value, $<HTMLInputElement>("tripTo").value];
    [S.tripFrom, S.tripTo] = txt.map(byName);
    show();
    const bad = txt.find((t) => t && !byName(t));
    if (bad) $("tripOut").insertAdjacentHTML("afterbegin", `<p class="small" role="alert">There is no station called “${esc(bad)}”. Pick one from the list.</p>`);
  };
  $("tripSwap").addEventListener("click", () => {
    [S.tripFrom, S.tripTo] = [S.tripTo, S.tripFrom];
    renderTrip();
  });
  $("tripClear").addEventListener("click", () => {
    S.tripFrom = S.tripTo = null;
    renderTrip();
  });
  ["tripFrom", "tripTo"].forEach((id) => $(id).addEventListener("change", go));
  show();
}

let framed = ""; // the trip the map was last moved to
const serves = (n: Network, id: string) => n.lines.some((l) => l.stations.includes(id));

function itinerary(j: Journey, n: Network): string {
  const nm = (id: string) => esc(stationOf(id, n)?.name ?? id);
  return `<ol class="itinerary">${j.legs
    .map((l) =>
      l.kind === "ride"
        ? `<li><span class="dot" style="background:${l.color}"></span><span><b>${esc(l.line!)}</b> to ${nm(l.to)}<br><span class="small muted">wait ${Math.round(l.wait ?? 0)} min, ride ${Math.round(l.minutes)} min, ${l.stops} stop${l.stops === 1 ? "" : "s"}</span></span></li>`
        : `<li><span class="dot" style="background:var(--axis)"></span><span>Walk to ${nm(l.to)}<br><span class="small muted">${Math.round(l.minutes)} min</span></span></li>`,
    )
    .join("")}</ol>`;
}

function show() {
  const { S, M } = ctx;
  const out = $("tripOut");
  const net = shown();
  const { tripFrom: a, tripTo: b } = S;
  const start = a ?? b;
  if (!start) {
    M.setIsochrone(null);
    out.innerHTML = "";
    return;
  }
  const name = (id: string) => esc(stationOf(id, net)?.name ?? stationOf(id, S.base)?.name ?? id);
  const times = serves(net, start) ? router(net).timesFrom(start) : null;
  M.setIsochrone(times);
  const within = (n: Network, t: number) => (serves(n, start) ? [...router(n).timesFrom(start).values()].filter((v) => v <= t).length - 1 : 0);
  if (!a || !b) {
    const s = stationOf(start, net) ?? stationOf(start, S.base);
    if (s) M.flyToStation(s.lon, s.lat);
    out.innerHTML = `<h3>Stations within reach of ${name(start)}</h3><table><thead><tr><td></td>${[15, 30, 45].map((t) => `<th class="num" scope="col">${t} min</th>`).join("")}</tr></thead><tbody>${[S.base, S.prop]
      .filter((n): n is Network => n != null)
      .map((n, i) => `<tr><th scope="row">${S.prop ? (i ? "Proposal" : "Baseline") : "Baseline"}</th>${[15, 30, 45].map((t) => `<td class="num">${serves(n, start) ? within(n, t) : "—"}</td>`).join("")}</tr>`)
      .join("")}</tbody></table><p class="small muted">Darker station dots on the map are quicker to reach.</p>`;
    return;
  }
  if (a === b) {
    out.innerHTML = `<p>Pick two different stations.</p>`;
    return;
  }
  const plan = (n: Network) => (serves(n, a) && serves(n, b) ? router(n).plan(a, b) : null);
  const why = (n: Network, role: string) => {
    const miss = [a, b].filter((x) => !serves(n, x));
    return miss.length ? `${miss.map(name).join(" and ")} ${miss.length > 1 ? "are" : "is"} not on the ${role}.` : `No rail route on the ${role}.`;
  };
  const jb = plan(S.base);
  const jp = S.prop ? plan(S.prop) : null;
  const stops = new Set([jb, jp].flatMap((j) => j?.legs.flatMap((l) => [l.from, l.to]) ?? [a, b]));
  const key = `${a}|${b}|${net.name}`;
  if (key !== framed) M.fit([...stops].map((id) => stationOf(id, net) ?? stationOf(id, S.base)).filter((s) => s != null).map((s) => [s.lon, s.lat]));
  framed = key;
  const block = (n: Network, role: string, j: Journey | null) =>
    `<section class="tripcol"><h3><span class="role ${role === "proposal" ? "prop" : ""}">${role === "proposal" ? "Proposal" : "Baseline"}</span> ${esc(prettyName(n.name))}</h3>${j ? `<p class="big">${Math.round(j.minutes)} min <span class="small muted">${j.transfers ? `${j.transfers} change${j.transfers > 1 ? "s" : ""}` : "no change of train"}</span></p>${itinerary(j, n)}` : `<p class="small muted">${why(n, role)}</p>`}</section>`;
  let head = "";
  if (S.prop && jb && jp) {
    const d = Math.round(jp.minutes) - Math.round(jb.minutes);
    head = d === 0 ? `The proposal makes no difference to this trip.` : `<span class="chg ${d < 0 ? "good" : "bad"}">${d < 0 ? "▼" : "▲"} ${Math.abs(d)} min ${d < 0 ? "faster" : "slower"}</span> with the proposal.`;
  } else if (S.prop && jp) head = `<span class="chg good">This trip becomes possible by rail</span> with the proposal.`;
  else if (S.prop && jb) head = `<span class="chg bad">This trip is no longer possible by rail</span> with the proposal.`;
  out.innerHTML = `${head ? `<p class="verdict">${head}</p>` : ""}${block(S.base, "baseline", jb)}${S.prop ? block(S.prop, "proposal", jp) : ""}`;
  announce(jp ? `${fmt.int(jp.minutes)} minutes on the proposal` : jb ? `${fmt.int(jb.minutes)} minutes on the baseline` : "No rail route");
}

/** A station clicked while this tab is open fills the next empty end of the trip. */
export function tripPick(id: string) {
  const { S } = ctx;
  if (!S.tripFrom || S.tripTo) {
    S.tripFrom = id;
    S.tripTo = null;
  } else S.tripTo = id;
  renderTrip();
}
