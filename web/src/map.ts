import maplibregl, { type ExpressionSpecification, type GeoJSONSource, type Map as MLMap, type MapGeoJSONFeature } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { hideTip, showTip } from "./charts";
import type { NetDiff } from "./compare";
import type { Line, Network, TrackGeometry, Universe } from "./data";
import { esc, fmt } from "./data";
import { goneFeatures, lineFeatures, PALETTE, routeCoords, type ColorBy } from "./maplines";

const STYLE = { light: "https://tiles.openfreemap.org/styles/positron", dark: "https://tiles.openfreemap.org/styles/dark" };
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };
// Fallback when the basemap server is unreachable: a plain background, so the network,
// zones and stations (all served from the local bundle) still render.
const blankStyle = (t: "light" | "dark") => ({
  version: 8 as const,
  sources: {},
  layers: [{ id: "bg", type: "background" as const, paint: { "background-color": t === "dark" ? "#0b0b0b" : "#f3f4f6" } }],
});

type Theme = "light" | "dark";
// single-hue ramp for amounts; the diverging ramp uses the app's worse ↔ better hues so that a
// colour means the same on the map as in the panel
const SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
const DIV = ["#a12d06", "#d9622f", "#f0ae8c", "#d9d9d9", "#8fcdbd", "#2f9f88", "#00604d"];
const INK = { light: { ink: "#191919", surface: "#ffffff", muted: "#5c5c5c" }, dark: { ink: "#efefef", surface: "#191919", muted: "#b0b0b0" } };

export type ZoneLayer = "none" | "density" | "acc45" | "accdelta" | "low_inc" | "minority" | "zero_veh";

export interface TrainProps {
  /** "live" or "sim" */
  src: "live" | "sim";
  color: string;
  bearing: number;
  tip: string;
}
export interface ShowArgs {
  base: Network;
  prop: Network | null;
  diff: NetDiff;
  geom: TrackGeometry;
}

export interface MapApi {
  map: MLMap;
  theme(): Theme;
  show(a: ShowArgs): void;
  setColorBy(by: ColorBy): void;
  setZones(fc: GeoJSON.FeatureCollection, layer: ZoneLayer, baseId: string, propId: string | null): void;
  setCandidates(u: Universe | null): void;
  setSketch(coords: [number, number][], nodes: { lon: number; lat: number; id: string }[]): void;
  setIsochrone(times: Map<string, number> | null): void;
  /** Highlight a line's whole route with minutes from its first station; null clears. */
  selectLine(net: Network | null, line: Line | null): void;
  setTrains(feats: GeoJSON.Feature<GeoJSON.Point, TrainProps>[]): void;
  flyToStation(lon: number, lat: number): void;
  fit(coords: [number, number][], animate?: boolean): void;
  onStationClick(fn: (id: string) => void): void;
  onLineClick(fn: (id: string | null) => void): void;
  onCandidateClick(fn: (id: string) => void): void;
  setTheme(t: Theme): void;
}

/** Initial view of the region: its bounds (preferred) or centre; DC core when neither is known. */
export interface MapView {
  center?: [number, number] | null;
  bounds?: [[number, number], [number, number]] | null;
}
const DEFAULT_CENTER: [number, number] = [-77.03, 38.9];
const DEFAULT_ZOOM = 10.2;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

export function createMap(container: string, theme: Theme, view: MapView = {}): Promise<MapApi> {
  const map = new maplibregl.Map({
    container,
    style: STYLE[theme],
    center: view.center ?? DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
    ...(view.bounds ? { bounds: view.bounds, fitBoundsOptions: { padding: 40, maxZoom: 12 } } : {}),
    minZoom: 6.5,
    maxZoom: 17,
    attributionControl: { compact: true },
    cooperativeGestures: false,
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "bottom-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
  map.keyboard.enable();

  const state = {
    show: null as ShowArgs | null,
    by: "line" as ColorBy,
    zones: null as GeoJSON.FeatureCollection | null,
    zoneLayer: "none" as ZoneLayer,
    baseId: "",
    propId: null as string | null,
    cand: null as Universe | null,
    sketch: [[], []] as [[number, number][], { lon: number; lat: number; id: string }[]],
    iso: null as Map<string, number> | null,
    sel: null as { net: Network; line: Line } | null,
    hover: null as string | null,
    trains: [] as GeoJSON.Feature<GeoJSON.Point, TrainProps>[],
  };
  const stationClick: ((id: string) => void)[] = [];
  const lineClick: ((id: string | null) => void)[] = [];
  const candClick: ((id: string) => void)[] = [];

  const px = (z9: number, z14: number, k?: ExpressionSpecification): ExpressionSpecification =>
    ["interpolate", ["linear"], ["zoom"], 8, k ? ["*", z9 * 0.7, k] : z9 * 0.7, 10, k ? ["*", z9, k] : z9, 14, k ? ["*", z14, k] : z14] as unknown as ExpressionSpecification;
  const W: ExpressionSpecification = ["*", ["get", "w"], ["case", ["get", "fresh"], 1.75, 1]];
  const OFF: ExpressionSpecification = ["get", "lane"];

  /** Train marker: a capsule with a pointed front, as a signed distance field so that one image
   *  serves as a filled (real) and an outlined (simulated) train. */
  function addTrainIcon() {
    if (map.hasImage("train")) return;
    const n = 64;
    const poly = [[32, 10], [43, 23], [43, 51], [21, 51], [21, 23]];
    const data = new Uint8ClampedArray(n * n * 4).fill(255);
    for (let y = 0; y < n; y++)
      for (let x = 0; x < n; x++) {
        let d = Infinity;
        let inside = false;
        poly.forEach(([ax, ay], i) => {
          const [bx, by] = poly[(i + 1) % poly.length];
          const t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)));
          d = Math.min(d, Math.hypot(x - ax - t * (bx - ax), y - ay - t * (by - ay)));
          if (ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax) inside = !inside;
        });
        data[(y * n + x) * 4 + 3] = 255 * (0.75 - ((inside ? -d : d) - 2) / 16);
      }
    map.addImage("train", { width: n, height: n, data }, { sdf: true, pixelRatio: 2 });
  }

  function addLayers() {
    const I = INK[theme];
    const round = { "line-cap": "round", "line-join": "round" } as const;
    const src = (id: string) => map.getSource(id) || map.addSource(id, { type: "geojson", data: EMPTY });
    ["zones", "gone", "lines", "labels", "ends", "sel", "selstops", "stations", "cands", "sketch", "sketchNodes", "trains"].forEach(src);
    const firstLabel = map.getStyle().layers?.find((l) => l.type === "symbol")?.id;
    map.addLayer({ id: "zones-fill", type: "fill", source: "zones", paint: { "fill-color": ["coalesce", ["get", "_c"], "rgba(0,0,0,0)"], "fill-opacity": 0.62 } }, firstLabel);
    map.addLayer({ id: "gone", type: "line", source: "gone", paint: { "line-color": PALETTE[theme].gone, "line-width": px(2, 4), "line-dasharray": [1.6, 1.4], "line-opacity": 0.75 } });
    // new track: a wide pale band under the line, so it is found at a glance in any colouring
    map.addLayer({ id: "fresh-band", type: "line", source: "lines", filter: ["get", "fresh"], layout: round, paint: { "line-color": ["get", "c"], "line-width": px(13, 26), "line-opacity": 0.24, "line-offset": px(3, 6.5, OFF) } });
    map.addLayer({ id: "lines-case", type: "line", source: "lines", layout: round, paint: { "line-color": I.surface, "line-width": px(4.2, 8, W), "line-offset": px(3, 6.5, OFF) } });
    map.addLayer({ id: "lines", type: "line", source: "lines", layout: round, paint: { "line-color": ["get", "c"], "line-width": px(2.5, 5.5, W), "line-offset": px(3, 6.5, OFF) } });
    map.addLayer({ id: "sel-case", type: "line", source: "sel", layout: round, paint: { "line-color": I.ink, "line-width": px(7.5, 13) } });
    map.addLayer({ id: "sel", type: "line", source: "sel", layout: round, paint: { "line-color": ["get", "color"], "line-width": px(5, 9.5) } });
    map.addLayer({ id: "cands", type: "circle", source: "cands", paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 1.5, 14, 4], "circle-color": "#8a8a8a", "circle-opacity": 0.75 } });
    map.addLayer({ id: "sketch", type: "line", source: "sketch", layout: round, paint: { "line-color": "#f47230", "line-width": 5 } });
    map.addLayer({ id: "sketchNodes", type: "circle", source: "sketchNodes", paint: { "circle-radius": 5, "circle-color": "#fff", "circle-stroke-color": "#f47230", "circle-stroke-width": 2.5 } });
    const R = (z8: number, z10: number, z14: number, k: number): ExpressionSpecification =>
      ["interpolate", ["linear"], ["zoom"], 8, z8, 10, ["+", z10, ["*", k, ["sqrt", ["get", "entries"]]]], 14, ["+", z14, ["*", k * 4, ["sqrt", ["get", "entries"]]]]] as unknown as ExpressionSpecification;
    map.addLayer({
      id: "stations",
      type: "circle",
      source: "stations",
      paint: {
        "circle-radius": R(0.9, 1.6, 4.5, 0.008),
        "circle-color": ["case", ["has", "tt"], ["interpolate", ["linear"], ["get", "tt"], 0, SEQ[6], 15, SEQ[5], 30, SEQ[3], 45, SEQ[1], 60, SEQ[0]], ["get", "gone"], "rgba(0,0,0,0)", I.surface],
        "circle-stroke-color": ["case", ["get", "fresh"], PALETTE[theme].fresh, ["get", "gone"], PALETTE[theme].gone, I.ink],
        "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 8, ["case", ["get", "fresh"], 1.6, 0.6], 11, ["case", ["get", "fresh"], 2.4, 1.1]],
      },
    });
    const tag = { "text-font": ["Noto Sans Bold"], "symbol-sort-key": ["case", ["get", "fresh"], 0, 1] } as any;
    const tagInk = { "text-color": I.ink, "text-halo-color": I.surface, "text-halo-width": 1.8 };
    map.addLayer({ id: "line-labels", type: "symbol", source: "labels", minzoom: 11, layout: { ...tag, "symbol-placement": "line", "symbol-spacing": 420, "text-field": ["get", "text"], "text-size": 11.5, "text-offset": [0, -1.05], "text-max-angle": 35 }, paint: tagInk });
    // name and frequency at both ends of every line, readable before zooming in
    map.addLayer({ id: "end-labels", type: "symbol", source: "ends", minzoom: 7.5, layout: { ...tag, "text-field": ["get", "text"], "text-size": 11, "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 0.7, "text-justify": "auto" }, paint: tagInk });
    const live: ExpressionSpecification = ["==", ["get", "src"], "live"];
    map.addLayer({
      id: "trains",
      type: "symbol",
      source: "trains",
      layout: { "icon-image": "train", "icon-size": ["interpolate", ["linear"], ["zoom"], 8, 0.26, 10, 0.4, 12, 0.65, 14, 1], "icon-rotate": ["get", "bearing"], "icon-rotation-alignment": "map", "icon-allow-overlap": true, "icon-ignore-placement": true, "symbol-sort-key": ["case", live, 1, 0] },
      paint: { "icon-color": ["case", live, ["get", "color"], I.surface], "icon-halo-color": ["case", live, I.ink, ["get", "color"]], "icon-halo-width": ["interpolate", ["linear"], ["zoom"], 8, 0.9, 12, 1.8] },
    });
    map.addLayer({
      id: "station-labels",
      type: "symbol",
      source: "stations",
      minzoom: 11.6,
      layout: { "text-field": ["get", "name"], "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.1], "text-anchor": "top", "text-optional": true, "symbol-sort-key": ["-", 0, ["get", "entries"]] },
      paint: { "text-color": I.ink, "text-halo-color": I.surface, "text-halo-width": 1.4 },
    });
    map.addLayer({ id: "sel-stops", type: "circle", source: "selstops", paint: { "circle-radius": ["case", ["get", "end"], 6, 3.6], "circle-color": I.surface, "circle-stroke-color": I.ink, "circle-stroke-width": ["case", ["get", "end"], 2.6, 1.4] } });
    map.addLayer({
      id: "sel-labels",
      type: "symbol",
      source: "selstops",
      layout: { "text-field": ["get", "text"], "text-font": ["case", ["get", "end"], ["literal", ["Noto Sans Bold"]], ["literal", ["Noto Sans Regular"]]], "text-size": ["case", ["get", "end"], 13, 11], "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 0.8, "text-justify": "auto", "symbol-sort-key": ["case", ["get", "end"], 0, 1] },
      paint: { "text-color": I.ink, "text-halo-color": I.surface, "text-halo-width": 1.8 },
    });
    addTrainIcon();
    redraw();
  }

  const set = (id: string, features: GeoJSON.Feature[]) => (map.getSource(id) as GeoJSONSource | undefined)?.setData({ type: "FeatureCollection", features });

  function redraw() {
    if (!map.getSource("lines")) return;
    const s = state.show;
    if (s) {
      const shown = s.prop ?? s.base;
      set("lines", lineFeatures(shown, s.diff, s.geom, state.by, PALETTE[theme]));
      set("gone", s.prop ? goneFeatures(s.base, s.diff, s.geom) : []);
      const fresh = new Set(s.diff.lines.filter((d) => d.status === "added").map((d) => d.prop));
      set(
        "labels",
        shown.lines.map((l) => ({ type: "Feature", properties: { lid: l.id, text: `${l.name} · ${fmt.headway(l.headway_peak_min)}`, fresh: fresh.has(l) }, geometry: { type: "LineString", coordinates: routeCoords(shown, l, s.geom) } })),
      );
      const at = new Map(shown.stations.map((x) => [x.id, [x.lon, x.lat]]));
      set(
        "ends",
        shown.lines.flatMap((l) => [l.stations[0], l.stations[l.stations.length - 1]].map((id) => ({ type: "Feature", properties: { text: `${l.name}\n${fmt.headway(l.headway_peak_min)}`, fresh: fresh.has(l) }, geometry: { type: "Point", coordinates: at.get(id)! } }) as GeoJSON.Feature)),
      );
      const was = new Map(s.base.stations.map((x) => [x.id, x.entries]));
      const onLine = new Set(shown.lines.flatMap((l) => l.stations));
      const pt = (x: { id: string; name: string; entries: number; lon: number; lat: number }, extra: object): GeoJSON.Feature => {
        const tt = state.iso?.get(x.id);
        return { type: "Feature", properties: { id: x.id, name: x.name, entries: x.entries, ...extra, ...(tt != null && isFinite(tt) ? { tt } : {}) }, geometry: { type: "Point", coordinates: [x.lon, x.lat] } };
      };
      const feats = shown.stations.filter((x) => onLine.has(x.id)).map((x) => pt(x, { fresh: s.diff.newStations.has(x.id), gone: false, was: s.prop ? (was.get(x.id) ?? null) : null }));
      if (s.prop) for (const x of s.base.stations) if (s.diff.goneStations.has(x.id)) feats.push(pt({ ...x, entries: 0 }, { fresh: false, gone: true, was: x.entries }));
      set("stations", feats);
    }
    drawSelection();
    drawZones();
    const u = state.cand;
    set("cands", u ? u.stations.filter((x) => x.kind === "candidate").map((x) => ({ type: "Feature", properties: { id: x.id, name: x.name }, geometry: { type: "Point", coordinates: [x.lon, x.lat] } })) : []);
    const [sc, sn] = state.sketch;
    set("sketch", sc.length > 1 ? [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: sc } }] : []);
    set("sketchNodes", sn.map((x) => ({ type: "Feature", properties: { id: x.id }, geometry: { type: "Point", coordinates: [x.lon, x.lat] } })));
    set("trains", state.trains);
  }

  function drawSelection() {
    if (!map.getSource("sel")) return;
    const { sel, show } = state;
    if (!sel || !show) {
      set("sel", []);
      set("selstops", []);
    } else {
      const { net, line } = sel;
      const st = new Map(net.stations.map((x) => [x.id, x]));
      set("sel", [{ type: "Feature", properties: { color: line.color }, geometry: { type: "LineString", coordinates: routeCoords(net, line, show.geom) } }]);
      let t = 0;
      set(
        "selstops",
        line.stations.map((id, i) => {
          if (i) t += line.seg_time_s[i - 1] ?? 120;
          const x = st.get(id)!;
          const end = i === 0 || i === line.stations.length - 1;
          return { type: "Feature", properties: { end, text: i === 0 ? x.name : `${x.name}\n${Math.round(t / 60)} min` }, geometry: { type: "Point", coordinates: [x.lon, x.lat] } };
        }),
      );
    }
    emphasize();
  }

  /** Fade everything but the hovered or selected line. */
  function emphasize() {
    if (!map.getLayer("lines")) return;
    const id = state.hover ?? state.sel?.line.id ?? null;
    const on: ExpressionSpecification = ["==", ["get", "lid"], id ?? ""];
    map.setPaintProperty("lines", "line-opacity", id ? ["case", on, 1, 0.3] : 1);
    map.setPaintProperty("fresh-band", "line-opacity", id ? ["case", on, 0.3, 0.06] : 0.24);
    const sel = state.sel != null;
    for (const l of ["station-labels", "line-labels", "end-labels"]) map.setLayoutProperty(l, "visibility", sel ? "none" : "visible");
    map.setPaintProperty("stations", "circle-opacity", sel ? 0.35 : 1);
    map.setPaintProperty("stations", "circle-stroke-opacity", sel ? 0.35 : 1);
  }

  function drawZones() {
    if (!map.getSource("zones")) return;
    const { zones, zoneLayer, baseId, propId } = state;
    if (!zones || zoneLayer === "none") {
      set("zones", []);
      legend(null);
      return;
    }
    const shown = propId ?? baseId;
    const val = (p: any): number | null => {
      switch (zoneLayer) {
        case "density":
          return p.area ? (p.pop + p.jobs) / p.area : null;
        case "acc45":
          return p[`acc45_${shown}`] ?? null;
        case "accdelta":
          return propId && p[`acc45_${baseId}`] != null && p[`acc45_${propId}`] != null ? p[`acc45_${propId}`] - p[`acc45_${baseId}`] : null;
        case "low_inc":
          return p.low_inc;
        case "minority":
          return p.minority;
        case "zero_veh":
          return p.zero_veh;
      }
      return null;
    };
    const vals = zones.features.map((f) => val(f.properties)).filter((v): v is number => v != null && isFinite(v)).sort((x, y) => x - y);
    if (!vals.length) {
      set("zones", []);
      legend(zoneLayer === "accdelta" ? { title: "Choose a proposal to see the change", ramp: [], lo: "", mid: "", hi: "" } : null);
      return;
    }
    const q = (p: number) => vals[Math.min(vals.length - 1, Math.floor(p * vals.length))];
    const diverging = zoneLayer === "accdelta";
    const m = Math.max(1000, Math.abs(q(0.02)), Math.abs(q(0.98)));
    const breaks = diverging ? [-m, -m / 2, -m / 8, m / 8, m / 2, m] : [0.15, 0.3, 0.45, 0.6, 0.75, 0.9].map(q);
    const ramp = diverging ? DIV : SEQ;
    const color = (v: number | null) => {
      if (v == null || !isFinite(v)) return null;
      let i = 0;
      while (i < breaks.length && v > breaks[i]) i++;
      // "no change" is left clear so the map shows where something happens
      return diverging && i === 3 ? null : ramp[i];
    };
    set("zones", zones.features.map((f) => ({ ...f, properties: { ...f.properties, _c: color(val(f.properties)) } })));
    const share = zoneLayer === "low_inc" || zoneLayer === "minority" || zoneLayer === "zero_veh";
    const f = share ? (x: number) => fmt.pct(x, 0) : fmt.k;
    const titles: Record<string, string> = {
      density: "Residents + jobs per km²",
      acc45: "Jobs reachable within 45 min by rail (reached on foot or by bus or car) or walking",
      accdelta: "Change in jobs reachable in 45 min (proposal − baseline)",
      low_inc: "Share of residents below twice the poverty line",
      minority: "Share of residents who are people of color",
      zero_veh: "Share of households without a vehicle",
    };
    legend({ title: titles[zoneLayer], ramp, lo: diverging ? `−${f(m)} worse` : f(vals[0]), mid: diverging ? "0" : "", hi: diverging ? `+${f(m)} better` : f(vals[vals.length - 1]) });
  }

  function legend(l: { title: string; ramp: string[]; lo: string; mid: string; hi: string } | null) {
    const el = document.getElementById("legend")!;
    el.innerHTML = l ? `<div>${esc(l.title)}</div>${l.ramp.length ? `<div class="ramp" style="background:linear-gradient(90deg,${l.ramp.join(",")})"></div><div class="ends"><span>${l.lo}</span><span>${l.mid}</span><span>${l.hi}</span></div>` : ""}` : "";
  }

  // ------------------------------------------------------------------ events
  const near = (p: { x: number; y: number }, r: number, layers: string[]): MapGeoJSONFeature[] =>
    map.queryRenderedFeatures([[p.x - r, p.y - r], [p.x + r, p.y + r]], { layers: layers.filter((l) => map.getLayer(l)) });

  const perHour = (h: number | null | undefined) => (h ? 60 / h : 0);
  function lineTip(ids: string[]): string {
    const net = state.show?.prop ?? state.show?.base;
    if (!net) return "";
    const ls = ids.map((id) => net.lines.find((l) => l.id === id)).filter((l): l is Line => l != null);
    const st = new Map(net.stations.map((x) => [x.id, x.name]));
    const diff = new Map(state.show!.diff.lines.filter((d) => d.prop).map((d) => [d.prop!.id, d.status]));
    const rows = ls.slice(0, 6).map((l) => {
      const s = diff.get(l.id);
      return `<div class="tip-line"><i style="background:${l.color}"></i><span><b>${esc(l.name)}</b>${s === "added" ? " <em>new</em>" : s === "changed" ? " <em>changed</em>" : ""}<br>${esc(st.get(l.stations[0]) ?? "")} – ${esc(st.get(l.stations[l.stations.length - 1]) ?? "")}<br><span class="muted">${fmt.headway(l.headway_peak_min)} at peak</span></span></div>`;
    });
    const sum = ls.reduce((a, l) => a + perHour(l.headway_peak_min), 0);
    return `${rows.join("")}${ls.length > 1 ? `<div class="muted">Together ${fmt.int(sum)} trains an hour each way at peak</div>` : ""}<div class="muted">Click for the whole route</div>`;
  }
  const uniq = (fs: MapGeoJSONFeature[]) => [...new Set(fs.map((f) => String((f.properties as any).lid)))];

  map.on("mousemove", (e) => {
    const { clientX: cx, clientY: cy } = e.originalEvent;
    const over = (cursor: string, html: string | null, hover: string | null = null) => {
      map.getCanvas().style.cursor = cursor;
      if (html) showTip(html, cx, cy);
      else hideTip();
      if (hover !== state.hover) {
        state.hover = hover;
        emphasize();
      }
    };
    const train = near(e.point, 5, ["trains"])[0];
    if (train) return over("default", (train.properties as any).tip);
    const st = near(e.point, 4, ["stations", "sel-stops"]).find((f) => f.layer.id === "stations");
    if (st) {
      const p = st.properties as any;
      const now = `${fmt.int(p.entries)} people enter on a weekday`;
      const change = p.was != null && !p.gone && Math.abs(p.entries - p.was) >= 10 ? `<br><span class="muted">${fmt.int(p.was)} in the baseline</span>` : "";
      return over("pointer", `<b>${esc(p.name)}</b>${p.fresh ? " <em>new station</em>" : p.gone ? " <em>not in the proposal</em>" : ""}<br>${p.gone ? `${fmt.int(p.was)} people enter on a weekday in the baseline` : now + change}${p.tt != null ? `<br>${Math.round(p.tt)} min from the station you chose` : ""}`);
    }
    const cand = near(e.point, 4, ["cands"])[0];
    if (cand) return over("pointer", `<b>${esc((cand.properties as any).name)}</b><br><span class="muted">possible station site</span>`);
    const ids = uniq(near(e.point, 4, ["lines"]));
    if (ids.length) return over("pointer", lineTip(ids), state.sel ? null : ids[0]);
    const gone = near(e.point, 4, ["gone"])[0];
    if (gone) return over("default", `<b>${esc((gone.properties as any).name)}</b><br>in the baseline, not in the proposal`);
    over("", null);
  });
  map.getCanvas().addEventListener("mouseleave", () => {
    hideTip();
    state.hover = null;
    emphasize();
  });
  let cycle: { at: string; i: number } = { at: "", i: 0 };
  map.on("click", (e) => {
    const r = matchMedia("(pointer: coarse)").matches ? 12 : 5;
    const pt = near(e.point, r, ["stations", "cands"])[0];
    if (pt) {
      hideTip();
      const id = String((pt.properties as any).id);
      (pt.layer.id === "cands" ? candClick : stationClick).forEach((fn) => fn(id));
      return;
    }
    const ids = uniq(near(e.point, r, ["lines"]));
    if (ids.length) hideTip();
    // several lines share this track: clicking again steps through them
    const key = ids.join(",");
    cycle = key && key === cycle.at ? { at: key, i: (cycle.i + 1) % ids.length } : { at: key, i: 0 };
    lineClick.forEach((fn) => fn(ids[cycle.i] ?? null));
  });

  map.on("style.load", addLayers);

  const api: MapApi = {
    map,
    theme: () => theme,
    show(a) {
      state.show = a;
      state.sel = null;
      state.hover = null;
      redraw();
    },
    setColorBy(by) {
      state.by = by;
      redraw();
    },
    setZones(fc, layer, baseId, propId) {
      Object.assign(state, { zones: fc, zoneLayer: layer, baseId, propId });
      drawZones();
    },
    setCandidates(u) {
      state.cand = u;
      redraw();
    },
    setSketch(coords, nodes) {
      state.sketch = [coords, nodes];
      redraw();
    },
    setIsochrone(times) {
      if (state.iso === times) return;
      state.iso = times;
      redraw();
    },
    selectLine(net, line) {
      state.sel = net && line ? { net, line } : null;
      state.hover = null;
      drawSelection();
    },
    setTrains(feats) {
      state.trains = feats;
      set("trains", feats);
    },
    flyToStation(lon, lat) {
      map.flyTo({ center: [lon, lat], zoom: Math.max(map.getZoom(), 12.5), essential: true, duration: still() ? 0 : 900 });
    },
    fit(coords, animate = true) {
      if (!coords.length) return;
      const b = coords.reduce((acc, c) => acc.extend(c), new maplibregl.LngLatBounds(coords[0], coords[0]));
      // keep clear of the overlays on the map's edges
      const wide = map.getContainer().clientWidth > 700;
      map.fitBounds(b, { padding: wide ? { top: 60, bottom: 110, left: 300, right: 60 } : { top: 90, bottom: Math.min(340, map.getContainer().clientHeight * 0.48), left: 30, right: 30 }, maxZoom: 13, duration: still() || !animate ? 0 : 900 });
    },
    onStationClick: (fn) => stationClick.push(fn),
    onLineClick: (fn) => lineClick.push(fn),
    onCandidateClick: (fn) => candClick.push(fn),
    setTheme(t) {
      theme = t;
      map.setStyle(STYLE[t]);
    },
  };
  // Never hang on an unreachable basemap: after an error or 8 s without a style, fall back.
  let styled = false;
  let fellBack = false;
  const fallback = () => {
    if (styled || fellBack) return;
    fellBack = true;
    console.warn("basemap unavailable; using a plain background");
    map.setStyle(blankStyle(theme));
    document.getElementById(container)?.dispatchEvent(new CustomEvent("basemap-fallback"));
  };
  map.on("error", (e) => {
    if (!styled) fallback();
    else console.warn("map:", e?.error?.message ?? e);
  });
  const timer = setTimeout(fallback, 8000);
  return new Promise((res) =>
    map.once("load", () => {
      styled = true;
      clearTimeout(timer);
      res(api);
    }),
  );
}
