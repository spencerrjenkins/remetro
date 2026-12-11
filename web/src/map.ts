import maplibregl, { type GeoJSONSource, type Map as MLMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { Network, Universe } from "./data";
import { esc, fmt } from "./data";
import { hideTip, showTip } from "./charts";

const STYLE = { light: "https://tiles.openfreemap.org/styles/positron", dark: "https://tiles.openfreemap.org/styles/dark" };
const EMPTY: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };
// Fallback when the basemap server is unreachable: a plain background, so the network,
// zones and stations (all served from the local bundle) still render.
const blankStyle = (t: "light" | "dark") => ({
  version: 8 as const,
  sources: {},
  layers: [{ id: "bg", type: "background" as const, paint: { "background-color": t === "dark" ? "#0b0b0b" : "#f3f4f6" } }],
});



// single-hue sequential ramp (blue 100→700) and a blue↔red diverging ramp with gray midpoint
const SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
const DIV = ["#b3261e", "#ec4647", "#f4a3a3", "#d9d9d9", "#9dc8f7", "#338ced", "#1757ac"];

export type ZoneLayer = "none" | "density" | "acc45" | "accdelta" | "low_inc" | "minority" | "zero_veh";

export interface MapApi {
  map: MLMap;
  showNetwork(a: Network, b: Network | null): void;
  setZones(fc: GeoJSON.FeatureCollection, layer: ZoneLayer, aId: string, bId: string | null): void;
  setCandidates(u: Universe | null): void;
  setSketch(coords: [number, number][], nodes: { lon: number; lat: number; id: string }[]): void;
  setIsochrone(times: Map<string, number> | null): void;
  highlightLine(id: string | null): void;
  flyToStation(lon: number, lat: number): void;
  onStationClick(fn: (id: string) => void): void;
  onCandidateClick(fn: (id: string) => void): void;
  setTheme(t: "light" | "dark"): void;
}

/** Initial view of the region: its bounds (preferred) or centre; DC core when neither is known. */
export interface MapView {
  center?: [number, number] | null;
  bounds?: [[number, number], [number, number]] | null;
}
const DEFAULT_CENTER: [number, number] = [-77.03, 38.9];
const DEFAULT_ZOOM = 10.2;

export function createMap(container: string, theme: "light" | "dark", view: MapView = {}): Promise<MapApi> {
  const map = new maplibregl.Map({
    container,
    style: STYLE[theme],
    center: view.center ?? DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
    ...(view.bounds ? { bounds: view.bounds, fitBoundsOptions: { padding: 40, maxZoom: 12 } } : {}),
    minZoom: 7,
    maxZoom: 17,
    attributionControl: { compact: true },
    cooperativeGestures: false,
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "bottom-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
  map.keyboard.enable();

  let state: { a: Network | null; b: Network | null; zones: GeoJSON.FeatureCollection | null; zoneLayer: ZoneLayer; aId: string; bId: string | null; cand: Universe | null; sketch: [[number, number][], { lon: number; lat: number; id: string }[]]; iso: Map<string, number> | null; hl: string | null } = {
    a: null, b: null, zones: null, zoneLayer: "none", aId: "", bId: null, cand: null, sketch: [[], []], iso: null, hl: null,
  };
  const stationClick: ((id: string) => void)[] = [];
  const candClick: ((id: string) => void)[] = [];

  function addLayers() {
    const src = (id: string) => map.getSource(id) || map.addSource(id, { type: "geojson", data: EMPTY, promoteId: "id" } as any);
    ["zones", "netB", "netA", "stations", "cands", "sketch", "sketchNodes"].forEach(src);
    const firstLabel = map.getStyle().layers?.find((l) => l.type === "symbol")?.id;
    map.addLayer({ id: "zones-fill", type: "fill", source: "zones", paint: { "fill-color": ["coalesce", ["get", "_c"], "rgba(0,0,0,0)"], "fill-opacity": 0.62 } }, firstLabel);
    map.addLayer({ id: "netB", type: "line", source: "netB", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#888", "line-width": 3, "line-dasharray": [1.5, 1.5], "line-opacity": 0.8 } });
    map.addLayer({ id: "netA-case", type: "line", source: "netA", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": theme === "dark" ? "#000" : "#fff", "line-width": ["case", ["get", "existing"], 5, 7] } });
    map.addLayer({
      id: "netA", type: "line", source: "netA", layout: { "line-cap": "round", "line-join": "round" },
      paint: {
        "line-color": ["get", "color"],
        "line-width": ["case", ["boolean", ["feature-state", "hl"], false], 7, ["get", "existing"], 3, 4.5],
        "line-opacity": ["case", ["boolean", ["get", "dim"], false], 0.25, 1],
        "line-offset": ["get", "offset"],
      },
    });
    map.addLayer({ id: "cands", type: "circle", source: "cands", layout: { visibility: "visible" }, paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 1.5, 14, 4], "circle-color": "#8a8a8a", "circle-opacity": 0.7 } });
    map.addLayer({ id: "sketch", type: "line", source: "sketch", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#f47230", "line-width": 5 } });
    map.addLayer({ id: "sketchNodes", type: "circle", source: "sketchNodes", paint: { "circle-radius": 5, "circle-color": "#fff", "circle-stroke-color": "#f47230", "circle-stroke-width": 2.5 } });
    map.addLayer({
      id: "stations", type: "circle", source: "stations",
      paint: {
        "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, ["+", 2, ["*", 0.012, ["sqrt", ["get", "entries"]]]], 14, ["+", 5, ["*", 0.04, ["sqrt", ["get", "entries"]]]]],
        "circle-color": ["case", ["has", "tt"], ["interpolate", ["linear"], ["get", "tt"], 0, SEQ[6], 15, SEQ[5], 30, SEQ[3], 45, SEQ[1], 60, SEQ[0]], theme === "dark" ? "#191919" : "#ffffff"],
        "circle-stroke-color": theme === "dark" ? "#efefef" : "#191919",
        "circle-stroke-width": ["case", ["get", "new"], 2.5, 1.2],
      },
    });
    map.addLayer({
      id: "station-labels", type: "symbol", source: "stations", minzoom: 11.5,
      layout: { "text-field": ["get", "name"], "text-font": ["Noto Sans Regular"], "text-size": 11, "text-offset": [0, 1.1], "text-anchor": "top", "text-optional": true },
      paint: { "text-color": theme === "dark" ? "#efefef" : "#191919", "text-halo-color": theme === "dark" ? "#191919" : "#ffffff", "text-halo-width": 1.4 },
    });
    redraw();
  }

  function redraw() {
    if (!map.getSource("netA")) return;
    const { a, b } = state;
    if (a) {
      const newIds = new Set(a.lines.filter((l) => !l.existing).flatMap((l) => l.stations));
      // parallel offsets for lines sharing a segment so trunks stay legible
      const segCount = new Map<string, number>();
      const feats = a.lines.map((ln) => {
        let off = 0;
        const k = ln.stations.slice(0, 2).sort().join("|");
        const c = segCount.get(k) ?? 0;
        segCount.set(k, c + 1);
        off = c === 0 ? 0 : (c % 2 ? 1 : -1) * Math.ceil(c / 2) * 3;
        return { type: "Feature" as const, id: ln.id, properties: { id: ln.id, name: ln.name, color: ln.color, existing: ln.existing, offset: off, dim: state.hl !== null && state.hl !== ln.id }, geometry: { type: "LineString" as const, coordinates: ln.coords } };
      });
      (map.getSource("netA") as GeoJSONSource).setData({ type: "FeatureCollection", features: feats });
      (map.getSource("stations") as GeoJSONSource).setData({
        type: "FeatureCollection",
        features: a.stations.map((s) => ({ type: "Feature" as const, properties: { id: s.id, name: s.name, entries: s.entries, new: newIds.has(s.id) && s.kind === "candidate", ...(state.iso && isFinite(state.iso.get(s.id) ?? Infinity) ? { tt: state.iso.get(s.id) } : {}) }, geometry: { type: "Point" as const, coordinates: [s.lon, s.lat] } })),
      });
    }
    (map.getSource("netB") as GeoJSONSource).setData(b ? { type: "FeatureCollection", features: b.lines.map((ln) => ({ type: "Feature" as const, properties: { name: ln.name }, geometry: { type: "LineString" as const, coordinates: ln.coords } })) } : EMPTY);
    drawZones();
    const u = state.cand;
    (map.getSource("cands") as GeoJSONSource).setData(u ? { type: "FeatureCollection", features: u.stations.filter((s) => s.kind === "candidate").map((s) => ({ type: "Feature" as const, properties: { id: s.id, name: s.name }, geometry: { type: "Point" as const, coordinates: [s.lon, s.lat] } })) } : EMPTY);
    const [sc, sn] = state.sketch;
    (map.getSource("sketch") as GeoJSONSource).setData(sc.length > 1 ? { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: sc } } as any : EMPTY);
    (map.getSource("sketchNodes") as GeoJSONSource).setData({ type: "FeatureCollection", features: sn.map((s) => ({ type: "Feature" as const, properties: { id: s.id }, geometry: { type: "Point" as const, coordinates: [s.lon, s.lat] } })) });
  }

  function drawZones() {
    const src = map.getSource("zones") as GeoJSONSource | undefined;
    if (!src) return;
    const { zones, zoneLayer, aId, bId } = state;
    if (!zones || zoneLayer === "none") {
      src.setData(EMPTY);
      legend(null);
      return;
    }
    const val = (p: any): number | null => {
      switch (zoneLayer) {
        case "density": return p.area ? (p.pop + p.jobs) / p.area : null;
        case "acc45": return p[`acc45_${aId}`] ?? null;
        case "accdelta": return bId && p[`acc45_${aId}`] != null && p[`acc45_${bId}`] != null ? p[`acc45_${aId}`] - p[`acc45_${bId}`] : null;
        case "low_inc": return p.low_inc;
        case "minority": return p.minority;
        case "zero_veh": return p.zero_veh;
      }
      return null;
    };
    const vals = zones.features.map((f) => val(f.properties)).filter((v): v is number => v != null && isFinite(v)).sort((x, y) => x - y);
    if (!vals.length) {
      src.setData(EMPTY);
      legend(null);
      return;
    }
    const q = (p: number) => vals[Math.min(vals.length - 1, Math.floor(p * vals.length))];
    let breaks: number[];
    let ramp: string[];
    if (zoneLayer === "accdelta") {
      const m = Math.max(Math.abs(q(0.02)), Math.abs(q(0.98))) || 1;
      breaks = [-m, -m / 2, -m / 8, m / 8, m / 2, m].map((x) => +x.toFixed(0));
      ramp = DIV;
    } else {
      breaks = [0.15, 0.3, 0.45, 0.6, 0.75, 0.9].map(q);
      ramp = SEQ;
    }
    const color = (v: number | null) => {
      if (v == null || !isFinite(v)) return null;
      let i = 0;
      while (i < breaks.length && v > breaks[i]) i++;
      return ramp[i];
    };
    src.setData({ ...zones, features: zones.features.map((f) => ({ ...f, properties: { ...f.properties, _c: color(val(f.properties)) } })) });
    const fmtv = zoneLayer === "low_inc" || zoneLayer === "minority" || zoneLayer === "zero_veh" ? (x: number) => fmt.pct(x, 0) : fmt.k;
    const titles: Record<string, string> = { density: "Residents + jobs per km²", acc45: "Jobs reachable within 45 min", accdelta: "Change in jobs reachable (selected − comparison)", low_inc: "Share below 200% of poverty", minority: "Share people of color", zero_veh: "Share of households without a vehicle" };
    legend({ title: titles[zoneLayer], ramp, lo: fmtv(zoneLayer === "accdelta" ? breaks[0] : vals[0]), hi: fmtv(zoneLayer === "accdelta" ? breaks[breaks.length - 1] : vals[vals.length - 1]) });
  }

  function legend(l: { title: string; ramp: string[]; lo: string; hi: string } | null) {
    const el = document.getElementById("legend")!;
    el.innerHTML = l ? `<div>${esc(l.title)}</div><div class="ramp" style="background:linear-gradient(90deg,${l.ramp.join(",")})"></div><div class="ends"><span>${l.lo}</span><span>${l.hi}</span></div>` : "";
  }

  // ------------------------------------------------------------------ events
  map.on("mousemove", "stations", (e) => {
    map.getCanvas().style.cursor = "pointer";
    const p = e.features?.[0]?.properties as any;
    if (p) showTip(`<b>${esc(p.name)}</b><br>${fmt.int(p.entries)} weekday entries${p.tt != null ? `<br>${Math.round(p.tt)} min from selected station` : ""}`, e.originalEvent.clientX, e.originalEvent.clientY);
  });
  map.on("mouseleave", "stations", () => {
    map.getCanvas().style.cursor = "";
    hideTip();
  });
  map.on("mousemove", "netA", (e) => {
    if (map.queryRenderedFeatures(e.point, { layers: ["stations"] }).length) return;
    const p = e.features?.[0]?.properties as any;
    if (p) showTip(`<b>${esc(p.name)}</b>${p.existing ? " <span class='muted'>(existing)</span>" : ""}`, e.originalEvent.clientX, e.originalEvent.clientY);
  });
  map.on("mouseleave", "netA", hideTip);
  map.on("mousemove", "cands", (e) => {
    const p = e.features?.[0]?.properties as any;
    map.getCanvas().style.cursor = "pointer";
    if (p) showTip(`<b>${esc(p.name)}</b><br><span class="muted">candidate station</span>`, e.originalEvent.clientX, e.originalEvent.clientY);
  });
  map.on("mouseleave", "cands", () => {
    map.getCanvas().style.cursor = "";
    hideTip();
  });
  map.on("click", (e) => {
    const st = map.queryRenderedFeatures(e.point, { layers: ["stations", "cands"].filter((l) => map.getLayer(l)) });
    const f = st[0];
    if (!f) return;
    const id = (f.properties as any).id as string;
    if (f.layer.id === "cands") candClick.forEach((fn) => fn(id));
    else stationClick.forEach((fn) => fn(id));
  });

  map.on("style.load", addLayers);

  const api: MapApi = {
    map,
    showNetwork(a, b) {
      state = { ...state, a, b };
      redraw();
    },
    setZones(fc, layer, aId, bId) {
      state = { ...state, zones: fc, zoneLayer: layer, aId, bId };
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
      state.iso = times;
      redraw();
    },
    highlightLine(id) {
      state.hl = id;
      redraw();
    },
    flyToStation(lon, lat) {
      map.flyTo({ center: [lon, lat], zoom: Math.max(map.getZoom(), 12.5), essential: true, duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 900 });
    },
    onStationClick: (fn) => stationClick.push(fn),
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
