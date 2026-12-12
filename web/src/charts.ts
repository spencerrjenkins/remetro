// Dependency-free SVG charts with hover tooltips and table fallbacks.
// Conventions: thin marks, recessive grid, one axis, text in ink colors (never series colors).

import { esc, fmt } from "./data";

const NS = "http://www.w3.org/2000/svg";
const tip = () => document.getElementById("tooltip") as HTMLDivElement;

export function showTip(html: string, x: number, y: number): void {
  const t = tip();
  t.innerHTML = html;
  t.hidden = false;
  const r = t.getBoundingClientRect();
  const px = Math.min(window.innerWidth - r.width - 8, x + 14);
  const py = y + r.height + 18 > window.innerHeight ? y - r.height - 10 : y + 14;
  t.style.left = `${Math.max(8, px)}px`;
  t.style.top = `${py}px`;
}
export const hideTip = () => (tip().hidden = true);

function el<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number>, parent?: Element): SVGElementTagNameMap[K] {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  parent?.appendChild(e);
  return e;
}

interface Frame {
  svg: SVGSVGElement;
  x: (v: number) => number;
  y: (v: number) => number;
  W: number;
  H: number;
  m: { l: number; r: number; t: number; b: number };
}

function niceTicks(lo: number, hi: number, n = 4): number[] {
  if (!(hi > lo)) return [lo];
  const step0 = (hi - lo) / n;
  const p = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((s) => s >= step0) ?? step0;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

function frame(opts: { W?: number; H?: number; xr: [number, number]; yr: [number, number]; xlab?: string; ylab?: string; title: string; xfmt?: (v: number) => string; yfmt?: (v: number) => string; logx?: boolean; logy?: boolean; categorical?: string[] }): Frame {
  const W = opts.W ?? 400;
  const H = opts.H ?? 240;
  const m = { l: 52, r: 14, t: 26, b: opts.categorical ? 58 : 38 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": opts.title });
  el("title", {}, svg).textContent = opts.title;
  const tx = (v: number) => (opts.logx ? Math.log10(Math.max(v, 1e-9)) : v);
  const ty = (v: number) => (opts.logy ? Math.log10(Math.max(v, 1e-9)) : v);
  const [x0, x1] = opts.xr.map(tx);
  const [y0, y1] = opts.yr.map(ty);
  const x = (v: number) => m.l + ((tx(v) - x0) / (x1 - x0 || 1)) * (W - m.l - m.r);
  const y = (v: number) => H - m.b - ((ty(v) - y0) / (y1 - y0 || 1)) * (H - m.t - m.b);
  const t = el("text", { x: 0, y: 14, class: "title" }, svg);
  t.textContent = opts.title;
  const yt = opts.logy ? logTicks(opts.yr) : niceTicks(opts.yr[0], opts.yr[1]);
  for (const v of yt) {
    el("line", { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), class: "gridline" }, svg);
    const l = el("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, svg);
    l.textContent = (opts.yfmt ?? fmt.k)(v);
  }
  el("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, class: "axis" }, svg);
  if (!opts.categorical) {
    const xt = opts.logx ? logTicks(opts.xr) : niceTicks(opts.xr[0], opts.xr[1]);
    for (const v of xt) {
      const l = el("text", { x: x(v), y: H - m.b + 15, "text-anchor": "middle" }, svg);
      l.textContent = (opts.xfmt ?? fmt.k)(v);
    }
  }
  if (opts.xlab) el("text", { x: (m.l + W - m.r) / 2, y: H - 4, "text-anchor": "middle" }, svg).textContent = opts.xlab;
  if (opts.ylab) el("text", { x: -(m.t + H - m.b) / 2, y: 12, transform: "rotate(-90)", "text-anchor": "middle" }, svg).textContent = opts.ylab;
  return { svg, x, y, W, H, m };
}

function logTicks([lo, hi]: [number, number]): number[] {
  const out = [];
  for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) {
    const v = Math.pow(10, e);
    if (v >= lo * 0.999 && v <= hi * 1.001) out.push(v);
  }
  return out;
}

function hover(target: SVGElement, html: () => string): void {
  target.addEventListener("pointermove", (e) => showTip(html(), e.clientX, e.clientY));
  target.addEventListener("pointerleave", hideTip);
  target.addEventListener("focus", () => {
    const r = target.getBoundingClientRect();
    showTip(html(), r.right, r.top);
  });
  target.addEventListener("blur", hideTip);
}

export function tableView(headers: string[], rows: (string | number | null)[][]): HTMLDetailsElement {
  const d = document.createElement("details");
  d.className = "table-view";
  d.innerHTML = `<summary>Show as table</summary><table><thead><tr>${headers.map((h, i) => `<th${i ? ' class="num"' : ""}>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows
    .map((r) => `<tr>${r.map((c, i) => `<td${i ? ' class="num"' : ""}>${typeof c === "number" ? fmt.int(c) : c == null ? "—" : esc(c)}</td>`).join("")}</tr>`)
    .join("")}</tbody></table>`;
  return d;
}

// ------------------------------------------------------------ strip (dot) chart
export function stripChart(title: string, groups: { label: string; values: number[] }[], ylab: string, vfmt: (v: number) => string = (v) => `${fmt.int(v)} weekday trips`): SVGSVGElement {
  const all = groups.flatMap((g) => g.values);
  const lo = Math.min(...all);
  const hi = Math.max(...all);
  const pad = (hi - lo) * 0.1 || hi * 0.02;
  const f = frame({ title, xr: [-0.5, groups.length - 0.5], yr: [lo - pad, hi + pad], ylab, categorical: groups.map((g) => g.label), yfmt: (v) => fmt.k(v) });
  groups.forEach((g, i) => {
    const cx = f.x(i);
    const lab = el("text", { x: cx, y: f.H - f.m.b + 12, "text-anchor": "end", transform: `rotate(-35 ${cx} ${f.H - f.m.b + 12})` }, f.svg);
    lab.textContent = g.label;
    const sorted = [...g.values].sort((a, b) => a - b);
    const med = sorted[Math.floor(sorted.length / 2)];
    if (g.values.length) el("line", { x1: cx - 14, x2: cx + 14, y1: f.y(med), y2: f.y(med), stroke: "var(--ink)", "stroke-width": 2, "stroke-linecap": "round" }, f.svg);
    g.values.forEach((v, j) => {
      const c = el("circle", { cx: cx + (j - (g.values.length - 1) / 2) * 4, cy: f.y(v), r: 4, fill: "var(--s1)", stroke: "var(--surface)", "stroke-width": 2, tabindex: 0 }, f.svg);
      hover(c, () => `<b>${esc(g.label)}</b><br>${vfmt(v)}<br><span class="muted">median ${vfmt(med)}</span>`);
    });
  });
  return f.svg;
}

// ----------------------------------------------------------------- line chart
export function lineChart(
  title: string,
  series: { name: string; color: string; pts: [number, number][]; dash?: string }[],
  xlab: string,
  ylab: string,
  opts: { step?: boolean; marker?: { x: number; y: number; label: string }; yfmt?: (v: number) => string; xfmt?: (v: number) => string; yr?: [number, number]; xlog?: boolean } = {},
): SVGSVGElement {
  const xs = series.flatMap((s) => s.pts.map((p) => p[0])).concat(opts.marker ? [opts.marker.x] : []);
  const ys = series.flatMap((s) => s.pts.map((p) => p[1])).concat(opts.marker ? [opts.marker.y] : []);
  const ylo = Math.min(...ys);
  const yhi = Math.max(...ys);
  const pad = (yhi - ylo) * 0.08 || yhi * 0.02;
  const f = frame({ title, xr: [Math.min(...xs), Math.max(...xs)], yr: opts.yr ?? [ylo - pad, yhi + pad], xlab, ylab, yfmt: opts.yfmt, xfmt: opts.xfmt, logx: opts.xlog });
  for (const s of series) {
    if (!s.pts.length) continue;
    let d = `M${f.x(s.pts[0][0])},${f.y(s.pts[0][1])}`;
    for (let i = 1; i < s.pts.length; i++) d += opts.step ? `H${f.x(s.pts[i][0])}V${f.y(s.pts[i][1])}` : `L${f.x(s.pts[i][0])},${f.y(s.pts[i][1])}`;
    el("path", { d, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round", ...(s.dash ? { "stroke-dasharray": s.dash } : {}) }, f.svg);
    if (opts.step) for (const p of s.pts) el("circle", { cx: f.x(p[0]), cy: f.y(p[1]), r: 2.5, fill: s.color }, f.svg);
  }
  if (opts.marker) {
    const mk = opts.marker;
    el("rect", { x: f.x(mk.x) - 5, y: f.y(mk.y) - 5, width: 10, height: 10, rx: 2, fill: "var(--s2)", stroke: "var(--surface)", "stroke-width": 2 }, f.svg);
    el("text", { x: f.x(mk.x) + 9, y: f.y(mk.y) + 4, fill: "var(--ink)" }, f.svg).textContent = mk.label;
  }
  if (series.length > 1 && series.length <= 8) {
    // legend row (identity never color-alone: names are always listed)
    // items flow from the left edge and wrap onto extra rows above the title
    const pos: { x: number; row: number }[] = [];
    let lx = 0;
    let row = 0;
    for (const s of series) {
      const w = 24 + s.name.length * 6.6;
      if (lx > 0 && lx + w > f.W) {
        lx = 0;
        row++;
      }
      pos.push({ x: lx, row });
      lx += w;
    }
    const top = 16 * (row + 1);
    f.svg.setAttribute("viewBox", `0 -${top} ${f.W} ${f.H + top}`);
    series.forEach((s, j) => {
      const ly = -top + 8 + pos[j].row * 16;
      el("rect", { x: pos[j].x, y: ly - 4, width: 10, height: 3, rx: 1.5, fill: s.color }, f.svg);
      el("text", { x: pos[j].x + 13, y: ly }, f.svg).textContent = s.name;
    });
  }
  // crosshair
  const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W - f.m.l - f.m.r, height: f.H - f.m.t - f.m.b, class: "hit" }, f.svg);
  const vline = el("line", { y1: f.m.t, y2: f.H - f.m.b, stroke: "var(--axis)", "stroke-dasharray": "3 3", visibility: "hidden" }, f.svg);
  hit.addEventListener("pointermove", (e) => {
    const r = f.svg.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * f.W;
    let best: [number, number] | null = null;
    const rows: string[] = [];
    for (const s of series) {
      let pt: [number, number] | null = null;
      for (const p of s.pts) if (!pt || Math.abs(f.x(p[0]) - px) < Math.abs(f.x(pt[0]) - px)) pt = p;
      if (pt) {
        rows.push(`<span style="color:${s.color}">■</span> ${esc(s.name)}: <b>${(opts.yfmt ?? fmt.int)(pt[1])}</b>`);
        best = pt;
      }
    }
    if (!best) return;
    vline.setAttribute("x1", String(f.x(best[0])));
    vline.setAttribute("x2", String(f.x(best[0])));
    vline.setAttribute("visibility", "visible");
    showTip(`<b>${esc(xlab)} ${(opts.xfmt ?? fmt.k)(best[0])}</b><br>${rows.join("<br>")}`, e.clientX, e.clientY);
  });
  hit.addEventListener("pointerleave", () => {
    vline.setAttribute("visibility", "hidden");
    hideTip();
  });
  return f.svg;
}

// --------------------------------------------------------------- log scatter
export function scatterLog(
  title: string,
  pts: { x: number; y: number; label: string; color?: string; group?: string }[],
  xlab: string,
  ylab: string,
  legend: { name: string; color: string }[] = [],
): SVGSVGElement {
  const v = pts.flatMap((p) => [p.x, p.y]).filter((z) => z > 0);
  const lo = Math.pow(10, Math.floor(Math.log10(Math.min(...v))));
  const hi = Math.pow(10, Math.ceil(Math.log10(Math.max(...v))));
  const f = frame({ title, xr: [lo, hi], yr: [lo, hi], xlab, ylab, logx: true, logy: true, H: 280 });
  el("line", { x1: f.x(lo), y1: f.y(lo), x2: f.x(hi), y2: f.y(hi), stroke: "var(--axis)", "stroke-dasharray": "4 3" }, f.svg);
  for (const p of pts) {
    const c = el("circle", { cx: f.x(Math.max(p.x, lo)), cy: f.y(Math.max(p.y, lo)), r: 4, fill: p.color ?? "var(--s1)", "fill-opacity": 0.85, stroke: "var(--surface)", "stroke-width": 1.5, tabindex: 0 }, f.svg);
    hover(c, () => `<b>${esc(p.label)}</b>${p.group ? ` <span class="muted">${esc(p.group)}</span>` : ""}<br>observed ${fmt.int(p.y)}<br>modeled ${fmt.int(p.x)}<br>ratio ${(p.x / p.y).toFixed(2)}`);
  }
  if (legend.length > 1) {
    // legend row above the title, wrapping like lineChart's (names always listed, never color alone)
    const pos: { x: number; row: number }[] = [];
    let lx = 0;
    let row = 0;
    for (const s of legend) {
      const w = 24 + s.name.length * 6.6;
      if (lx > 0 && lx + w > f.W) {
        lx = 0;
        row++;
      }
      pos.push({ x: lx, row });
      lx += w;
    }
    const top = 16 * (row + 1);
    f.svg.setAttribute("viewBox", `0 -${top} ${f.W} ${f.H + top}`);
    legend.forEach((s, j) => {
      const ly = -top + 8 + pos[j].row * 16;
      el("circle", { cx: pos[j].x + 5, cy: ly - 3, r: 4, fill: s.color }, f.svg);
      el("text", { x: pos[j].x + 13, y: ly }, f.svg).textContent = s.name;
    });
  }
  return f.svg;
}

// ------------------------------------------------------------- load profile
export function loadProfile(title: string, names: string[], load: number[][], capacity: number, color: string): SVGSVGElement {
  const n = load[0]?.length ?? 0;
  const mx = Math.max(capacity, ...load[0], ...load[1]) * 1.3 || 1;
  const f = frame({ title, xr: [-0.5, n - 0.5], yr: [-mx, mx], H: 230, xfmt: () => "", yfmt: (v) => fmt.k(Math.abs(v)), ylab: "peak-hour riders" });
  const bw = Math.max(2, ((f.W - f.m.l - f.m.r) / Math.max(n, 1)) * 0.8);
  for (let i = 0; i < n; i++) {
    for (const [dir, sign] of [[0, 1], [1, -1]] as const) {
      const v = load[dir][i];
      const y0 = f.y(0);
      const y1 = f.y(sign * v);
      const r = el("rect", { x: f.x(i) - bw / 2, y: Math.min(y0, y1), width: bw, height: Math.max(1, Math.abs(y1 - y0)), rx: 2, fill: color, "fill-opacity": dir ? 0.55 : 1, tabindex: 0 }, f.svg);
      hover(r, () => `<b>${esc(names[dir ? i + 1 : i])} → ${esc(names[dir ? i : i + 1])}</b><br>${fmt.int(v)} riders in the peak hour<br><span class="muted">capacity ${fmt.int(capacity)} (${fmt.pct(v / capacity, 0)})</span>`);
    }
  }
  for (const s of [1, -1]) el("line", { x1: f.m.l, x2: f.W - f.m.r, y1: f.y(s * capacity), y2: f.y(s * capacity), stroke: "var(--s8)", "stroke-dasharray": "5 3", "stroke-width": 1.2 }, f.svg);
  el("text", { x: f.W - f.m.r, y: f.y(capacity) + 12, "text-anchor": "end" }, f.svg).textContent = "what trains can carry";
  el("text", { x: f.m.l + 4, y: f.m.t + 10 }, f.svg).textContent = `↑ toward ${names[names.length - 1]}`;
  el("text", { x: f.m.l + 4, y: f.H - f.m.b - 4 }, f.svg).textContent = `↓ toward ${names[0]}`;
  const cut = (s: string) => (s.length > 26 ? `${s.slice(0, 25)}…` : s);
  el("text", { x: f.m.l, y: f.H - f.m.b + 14 }, f.svg).textContent = cut(names[0]);
  el("text", { x: f.W - f.m.r, y: f.H - f.m.b + 14, "text-anchor": "end" }, f.svg).textContent = cut(names[names.length - 1]);
  return f.svg;
}

// ------------------------------------------------------ horizontal bar chart
/** Horizontal bars, one row per category; one or two series (grouped, with a legend).
 *  Bars start at zero (or at the most negative value) and carry a 2px surface gap. */
export function barChart(
  title: string,
  rows: { label: string; values: (number | null)[]; note?: string }[],
  series: { name: string; color: string }[],
  opts: { vfmt?: (v: number) => string; xlab?: string; highlight?: string; refLine?: { v: number; label: string } } = {},
): SVGSVGElement {
  const vfmt = opts.vfmt ?? fmt.k;
  const vals = rows.flatMap((r) => r.values).filter((v): v is number => v != null && Number.isFinite(v));
  const lo = Math.min(0, ...vals, opts.refLine?.v ?? 0);
  const hi = Math.max(0, ...vals, opts.refLine?.v ?? 0) || 1;
  const nS = series.length;
  const band = nS > 1 ? 30 : 22;
  const labW = Math.min(170, 12 + Math.max(...rows.map((r) => r.label.length)) * 6.2);
  const W = 400;
  // legend items flow left to right from the chart's left edge and wrap, so long
  // network names never run off the right side
  const legendPos: { x: number; row: number }[] = [];
  {
    let lx = 0;
    let row = 0;
    for (const s of series) {
      const w = 30 + s.name.length * 6.6;
      if (lx > 0 && lx + w > W) {
        lx = 0;
        row++;
      }
      legendPos.push({ x: lx, row });
      lx += w;
    }
  }
  const legendRows = nS > 1 ? Math.max(...legendPos.map((p) => p.row)) + 1 : 0;
  const legendH = legendRows * 16 + (legendRows ? 2 : 0);
  const H = 34 + legendH + rows.length * band + 26;
  const m = { l: labW, r: 52, t: 26 + legendH, b: 26 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": title });
  el("title", {}, svg).textContent = title;
  el("text", { x: 0, y: 14, class: "title" }, svg).textContent = title;
  const x = (v: number) => m.l + ((v - lo) / (hi - lo || 1)) * (W - m.l - m.r);
  for (const v of niceTicks(lo, hi, 4)) {
    el("line", { x1: x(v), x2: x(v), y1: m.t - 4, y2: H - m.b, class: "gridline" }, svg);
    el("text", { x: x(v), y: H - m.b + 14, "text-anchor": "middle" }, svg).textContent = vfmt(v);
  }
  if (opts.xlab) el("text", { x: (m.l + W - m.r) / 2, y: H - 2, "text-anchor": "middle" }, svg).textContent = opts.xlab;
  if (nS > 1) {
    series.forEach((s, j) => {
      const { x: lx, row } = legendPos[j];
      const ly = 22 + row * 16;
      el("rect", { x: lx, y: ly, width: 10, height: 10, rx: 2, fill: s.color }, svg);
      el("text", { x: lx + 14, y: ly + 9 }, svg).textContent = s.name;
    });
  }
  const bh = nS > 1 ? 10 : 12;
  rows.forEach((r, i) => {
    const y0 = m.t + i * band + 4;
    const t = el("text", { x: m.l - 8, y: y0 + (nS * (bh + 2)) / 2 + 3, "text-anchor": "end" }, svg);
    t.textContent = r.label;
    if (opts.highlight && r.label === opts.highlight) t.setAttribute("style", "fill:var(--ink);font-weight:600");
    const maxChars = Math.floor((labW - 12) / 5.8);
    if (r.label.length > maxChars) {
      t.textContent = `${r.label.slice(0, maxChars - 1)}…`;
      el("title", {}, t).textContent = r.label;
    }
    r.values.forEach((v, j) => {
      if (v == null || !Number.isFinite(v)) return;
      const xa = x(Math.min(0, v));
      const xb = x(Math.max(0, v));
      const y = y0 + j * (bh + 2);
      const rect = el("rect", { x: xa, y, width: Math.max(1, xb - xa), height: bh, rx: 3, fill: series[j].color, stroke: "var(--surface)", "stroke-width": 1, tabindex: 0 }, svg);
      hover(rect, () => `<b>${esc(r.label)}</b>${nS > 1 ? ` · ${esc(series[j].name)}` : ""}<br>${vfmt(v)}${r.note ? `<br><span class="muted">${esc(r.note)}</span>` : ""}`);
      if (nS === 1) el("text", { x: xb + 4, y: y + bh - 2, fill: "var(--ink)" }, svg).textContent = vfmt(v);
    });
  });
  el("line", { x1: x(0), x2: x(0), y1: m.t - 4, y2: H - m.b, class: "axis" }, svg);
  if (opts.refLine) {
    const rx = x(opts.refLine.v);
    el("line", { x1: rx, x2: rx, y1: m.t - 6, y2: H - m.b, stroke: "var(--ink-2)", "stroke-dasharray": "4 3" }, svg);
    el("text", { x: rx + 3, y: m.t - 8, fill: "var(--ink)" }, svg).textContent = opts.refLine.label;
  }
  return svg;
}

// ---------------------------------------------------------------- dumbbell
/** Baseline → proposal, one row per item: hollow dot = baseline, filled dot = proposal.
 *  The change is written at the end of the row; its colour says better or worse. */
export function dumbbell(
  title: string,
  rows: { label: string; from: number | null; to: number | null }[],
  opts: { vfmt?: (v: number) => string; dfmt?: (d: number) => string; goodUp?: boolean; names?: [string, string] } = {},
): SVGSVGElement {
  const vfmt = opts.vfmt ?? fmt.k;
  const dfmt = opts.dfmt ?? vfmt;
  const goodUp = opts.goodUp ?? true;
  const names = opts.names ?? ["Baseline", "Proposal"];
  const ok = rows.filter((r): r is { label: string; from: number; to: number } => Number.isFinite(r.from) && Number.isFinite(r.to));
  const W = 420;
  const band = 34;
  const m = { l: 8, r: 78, t: 44, b: 22 };
  const H = m.t + ok.length * band + m.b;
  const hi = Math.max(1e-9, ...ok.flatMap((r) => [r.from, r.to])) * 1.04;
  const x = (v: number) => m.l + (v / hi) * (W - m.l - m.r);
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": title });
  el("title", {}, svg).textContent = title;
  el("text", { x: 0, y: 13, class: "title" }, svg).textContent = title;
  el("circle", { cx: 6, cy: 28, r: 4.5, fill: "var(--surface)", stroke: "var(--ink-2)", "stroke-width": 2 }, svg);
  el("text", { x: 15, y: 32 }, svg).textContent = names[0];
  const x2 = 24 + names[0].length * 6.4;
  el("circle", { cx: x2 + 6, cy: 28, r: 5.5, fill: "var(--accent)" }, svg);
  el("text", { x: x2 + 16, y: 32 }, svg).textContent = names[1];
  for (const v of niceTicks(0, hi, 4)) {
    el("line", { x1: x(v), x2: x(v), y1: m.t, y2: H - m.b, class: "gridline" }, svg);
    el("text", { x: x(v), y: H - m.b + 14, "text-anchor": v === 0 ? "start" : "middle" }, svg).textContent = vfmt(v);
  }
  ok.forEach((r, i) => {
    const y = m.t + i * band + 22;
    el("text", { x: m.l, y: y - 10, style: "fill:var(--ink)" }, svg).textContent = r.label;
    el("line", { x1: m.l, x2: W - m.r, y1: y, y2: y, stroke: "var(--grid)" }, svg);
    el("line", { x1: x(r.from), x2: x(r.to), y1: y, y2: y, stroke: "var(--axis)", "stroke-width": 3, "stroke-linecap": "round" }, svg);
    el("circle", { cx: x(r.from), cy: y, r: 4.5, fill: "var(--surface)", stroke: "var(--ink-2)", "stroke-width": 2 }, svg);
    el("circle", { cx: x(r.to), cy: y, r: 5.5, fill: "var(--accent)", stroke: "var(--surface)", "stroke-width": 1.5 }, svg);
    const d = r.to - r.from;
    const flat = Math.abs(d) < hi * 1e-3;
    const good = d > 0 === goodUp;
    const t = el("text", { x: W - m.r + 8, y: y + 4, class: flat ? "" : good ? "chg-good" : "chg-bad" }, svg);
    t.textContent = flat ? "no change" : `${d > 0 ? "▲ +" : "▼ −"}${dfmt(Math.abs(d))}`;
    const hit = el("rect", { x: 0, y: y - 18, width: W, height: band - 2, fill: "transparent", tabindex: 0 }, svg);
    hover(hit, () => `<b>${esc(r.label)}</b><br>${esc(names[0])}: ${vfmt(r.from)}<br>${esc(names[1])}: ${vfmt(r.to)}`);
  });
  return svg;
}

// ------------------------------------------------------------ one whole in parts
/** A whole split into named parts, with the legend and figures underneath. */
export function shareBar(title: string, parts: { name: string; share: number; color: string; tip?: string }[]): HTMLElement {
  const d = document.createElement("div");
  d.className = "sharebar";
  const shown = parts.filter((p) => p.share > 0);
  d.innerHTML = `<div class="sb-title">${esc(title)}</div><div class="sb" role="img" aria-label="${esc(parts.map((p) => `${p.name} ${fmt.pct(p.share, 0)}`).join(", "))}">${shown.map((p, i) => `<i data-i="${i}" style="flex:${p.share};background:${p.color}"></i>`).join("")}</div><ul>${parts.map((p) => `<li><i style="background:${p.color}"></i>${esc(p.name)} <b>${p.share > 0 && p.share < 0.01 ? "under 1%" : fmt.pct(p.share, 0)}</b></li>`).join("")}</ul>`;
  d.querySelectorAll<HTMLElement>(".sb i").forEach((x) => {
    const p = shown[Number(x.dataset.i)];
    x.addEventListener("pointermove", (e) => showTip(`<b>${esc(p.name)}</b><br>${fmt.pct(p.share, 1)}${p.tip ? `<br><span class="muted">${esc(p.tip)}</span>` : ""}`, e.clientX, e.clientY));
    x.addEventListener("pointerleave", hideTip);
  });
  return d;
}

// -------------------------------------------------------------------- tornado
/** Percent change of one measure across sensitivity cases, sorted by magnitude.
 *  One hue: direction is shown by the side of the zero line, and neither side is good or bad. */
export function tornado(title: string, rows: { label: string; pct: number; tip?: string }[]): SVGSVGElement {
  const sorted = [...rows].filter((r) => Number.isFinite(r.pct)).sort((a, b) => Math.abs(b.pct) - Math.abs(a.pct));
  const mx = Math.max(0.05, ...sorted.map((r) => Math.abs(r.pct)));
  const W = 400;
  const band = 20;
  const labW = Math.min(170, 12 + Math.max(...sorted.map((r) => r.label.length), 6) * 6);
  const H = 40 + sorted.length * band + 24;
  const m = { l: labW, r: 44, t: 30, b: 24 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "chart", role: "img", "aria-label": title });
  el("title", {}, svg).textContent = title;
  el("text", { x: 0, y: 14, class: "title" }, svg).textContent = title;
  const x = (v: number) => m.l + ((v + mx) / (2 * mx)) * (W - m.l - m.r);
  for (const v of niceTicks(-mx, mx, 4)) {
    el("line", { x1: x(v), x2: x(v), y1: m.t - 4, y2: H - m.b, class: "gridline" }, svg);
    el("text", { x: x(v), y: H - m.b + 14, "text-anchor": "middle" }, svg).textContent = `${v > 0 ? "+" : ""}${Math.round(v * 100)}%`;
  }
  sorted.forEach((r, i) => {
    const y = m.t + i * band + 3;
    // labels longer than the gutter are shortened with an ellipsis; the full text stays
    // in a <title> (native tooltip) and in the table view
    const maxChars = Math.floor((labW - 12) / 5.6);
    const lt = el("text", { x: m.l - 8, y: y + 11, "text-anchor": "end" }, svg);
    lt.textContent = r.label.length > maxChars ? `${r.label.slice(0, maxChars - 1)}…` : r.label;
    if (r.label.length > maxChars) el("title", {}, lt).textContent = r.label;
    const xa = x(Math.min(0, r.pct));
    const xb = x(Math.max(0, r.pct));
    const rect = el("rect", { x: xa, y, width: Math.max(1, xb - xa), height: 14, rx: 3, fill: "var(--s1)", tabindex: 0 }, svg);
    hover(rect, () => `<b>${esc(r.label)}</b><br>${r.pct >= 0 ? "+" : ""}${(r.pct * 100).toFixed(1)}% vs. base case${r.tip ? `<br><span class="muted">${esc(r.tip)}</span>` : ""}`);
    el("text", { x: r.pct >= 0 ? xb + 4 : xa - 4, y: y + 11, "text-anchor": r.pct >= 0 ? "start" : "end", fill: "var(--ink)" }, svg).textContent = `${r.pct >= 0 ? "+" : "−"}${Math.abs(r.pct * 100).toFixed(0)}%`;
  });
  el("line", { x1: x(0), x2: x(0), y1: m.t - 6, y2: H - m.b, stroke: "var(--ink-2)", "stroke-width": 1.2 }, svg);
  return svg;
}

/** Wrap a chart with a caption and a table view in one figure element. */
export function figure(chart: SVGSVGElement, caption: string, table?: HTMLDetailsElement): HTMLElement {
  const fig = document.createElement("figure");
  fig.className = "fig";
  fig.appendChild(chart);
  const cap = document.createElement("figcaption");
  cap.className = "chart-caption";
  cap.innerHTML = caption;
  fig.appendChild(cap);
  if (table) fig.appendChild(table);
  return fig;
}
