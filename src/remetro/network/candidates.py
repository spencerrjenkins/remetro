"""Candidate station universe and candidate track segments.

v1 built its search space from a Gabriel graph over ~100k heterogeneous points
(census-block seeds selected by a quadrant recursion that took the *second*-best
row, plus every bus stop and POI), then contracted it with Louvain community
detection — which places nodes at community centroids (sometimes in rivers) and has
no transport meaning.  Here:

1. **Fixed stations**: every existing Metrorail and (committed) Purple Line station.
2. **Greenfield candidates**: block internal points chosen greedily by activity
   density (residents + jobs within 800 m) with a density-dependent minimum spacing
   (≈0.9 km in the core → 2 km in suburbs; Vuchic 2007), excluding water and
   security perimeters, inside the design jurisdictions only.
3. **Candidate segments**: the Gabriel graph of all stations (a planar proximity
   graph containing the minimum spanning tree), length-limited, plus every existing
   segment with its scheduled time.
4. **Alignment type** (tunnel / elevated / at-grade-in-corridor, with water-crossing
   length) from a transparent rule whose tunnel-density threshold is *calibrated
   against the actual WMATA alignment* (OpenStreetMap tunnel tags) and reported as
   a confusion matrix.  (v1 labelled each new segment with the type of whatever OSM
   way happened to be nearest, so all 80 generated lines came out as "street".)
"""

from __future__ import annotations

import json
import logging
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import Delaunay, cKDTree
from shapely import STRtree, linestrings, points
from shapely.ops import unary_union

from .. import paths
from ..config import Cfg
from ..geo import transformer
from .runtime import params_from_cfg, run_time_s

log = logging.getLogger(__name__)
ACT_RADIUS = 800.0


def activity_density(blocks: pd.DataFrame, xy: np.ndarray, radius: float = ACT_RADIUS) -> np.ndarray:
    """(residents + jobs) per km² within ``radius`` of each point (vectorised KD-tree sums)."""
    tree = cKDTree(blocks[["x", "y"]].to_numpy())
    w = (blocks["pop"] + blocks["jobs"]).to_numpy(dtype=float)
    nb = tree.query_ball_point(xy, r=radius, workers=-1)
    tot = np.fromiter((w[i].sum() for i in nb), dtype=float, count=len(nb))
    return tot / (np.pi * (radius / 1000) ** 2)


def _water(cfg: Cfg):
    y = cfg.data["tiger_year"]
    frames = []
    for geoid in cfg.region["all_counties"]:
        zp = paths.RAW / "tiger" / "areawater" / f"tl_{y}_{geoid}_areawater.zip"
        with zipfile.ZipFile(zp) as zf:
            shp = next(n for n in zf.namelist() if n.endswith(".shp"))
        frames.append(gpd.read_file(f"/vsizip/{zp}/{shp}", columns=["AWATER"], use_arrow=True))
    w = pd.concat(frames, ignore_index=True)
    w = gpd.GeoDataFrame(w, crs=frames[0].crs).to_crs(cfg.region["crs_metric"])
    w = w[w["AWATER"] > 20_000]  # ignore ponds/streams; keep rivers, lakes, reservoirs
    return w


def _osm_lines(cfg: Cfg) -> pd.DataFrame:
    """OSM rail/motorway ways as densified vertex arrays with tags (metric CRS)."""
    src = paths.RAW / "osm" / "corridors.json"
    data = json.loads(src.read_text())
    t = transformer("EPSG:4326", cfg.region["crs_metric"])
    rows = []
    for el in data.get("elements", []):
        if el.get("type") != "way" or "geometry" not in el:
            continue
        g = el["geometry"]
        lon = np.array([p["lon"] for p in g])
        lat = np.array([p["lat"] for p in g])
        x, y = t.transform(lon, lat)
        tags = el.get("tags", {})
        rows.append(
            {
                "x": np.asarray(x),
                "y": np.asarray(y),
                "railway": tags.get("railway", ""),
                "highway": tags.get("highway", ""),
                "tunnel": tags.get("tunnel", "no"),
                "bridge": tags.get("bridge", "no"),
                "layer": tags.get("layer", "0"),
                "name": tags.get("name", ""),
            }
        )
    return pd.DataFrame(rows)


def _densify(df: pd.DataFrame, step: float = 50.0) -> tuple[np.ndarray, np.ndarray]:
    """Return points every ~``step`` m along each way and the row index they belong to."""
    pts, owner = [], []
    for i, r in enumerate(df.itertuples()):
        xs, ys = r.x, r.y
        for k in range(len(xs) - 1):
            seg = np.hypot(xs[k + 1] - xs[k], ys[k + 1] - ys[k])
            n = max(1, int(seg // step))
            f = np.linspace(0, 1, n, endpoint=False)
            pts.append(np.column_stack([xs[k] + f * (xs[k + 1] - xs[k]), ys[k] + f * (ys[k + 1] - ys[k])]))
            owner.append(np.full(n, i))
    return np.vstack(pts), np.concatenate(owner)


def gabriel_edges(xy: np.ndarray) -> np.ndarray:
    """Gabriel graph edges via Delaunay + empty-diametral-circle test (O(n log n))."""
    tri = Delaunay(xy)
    e = np.vstack([tri.simplices[:, [0, 1]], tri.simplices[:, [1, 2]], tri.simplices[:, [0, 2]]])
    e = np.unique(np.sort(e, axis=1), axis=0)
    mid = (xy[e[:, 0]] + xy[e[:, 1]]) / 2
    r = np.linalg.norm(xy[e[:, 0]] - xy[e[:, 1]], axis=1) / 2
    d, _ = cKDTree(xy).query(mid, k=1, workers=-1)
    return e[d >= r * (1 - 1e-9)]


def _sample_edges(xy: np.ndarray, e: np.ndarray, step: float = 250.0):
    """Sample points along each edge; returns (points, edge_id)."""
    L = np.linalg.norm(xy[e[:, 1]] - xy[e[:, 0]], axis=1)
    n = np.maximum(2, np.ceil(L / step).astype(int) + 1)
    eid = np.repeat(np.arange(len(e)), n)
    f = np.concatenate([np.linspace(0, 1, k) for k in n])
    p = xy[e[eid, 0]] + f[:, None] * (xy[e[eid, 1]] - xy[e[eid, 0]])
    return p, eid


def build_candidates(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "universe"
    if (out / "stations.parquet").exists() and not force:
        log.info("candidates cached")
        return
    out.mkdir(parents=True, exist_ok=True)
    crs = cfg.region["crs_metric"]
    c = cfg.candidates
    to_m = transformer("EPSG:4326", crs)
    to_ll = transformer(crs, "EPSG:4326")
    blocks = pd.read_parquet(paths.INTERIM / "blocks.parquet")
    nets = {
        k: json.loads((paths.PROCESSED / "networks" / f"{k}.json").read_text()) for k in ("wmata_purple",)
    }
    base = nets["wmata_purple"]

    # ---- fixed stations
    fx = pd.DataFrame(base["stations"])
    fx["x"], fx["y"] = to_m.transform(fx["lon"].to_numpy(), fx["lat"].to_numpy())
    fx["kind"] = np.where(fx["id"].str.startswith("PL_"), "purple", "wmata")

    # ---- greenfield candidates
    water = _water(cfg)
    water_union = unary_union(water.geometry.values)
    restricted = []
    for z in cfg.region["restricted_zones"]:
        x, y = to_m.transform(z["lon"], z["lat"])
        restricted.append((x, y, z["radius_m"]))
    cand = blocks[blocks["design_area"] & ((blocks["pop"] + blocks["jobs"]) > 0)].copy()
    cand["dens"] = activity_density(blocks, cand[["x", "y"]].to_numpy())
    cand = cand[cand["dens"] >= c["density_floor_per_km2"]].sort_values("dens", ascending=False)
    # density-dependent spacing: log-linear between floor (suburb spacing) and core
    lo, hi = np.log(c["density_floor_per_km2"]), np.log(c["density_core_per_km2"])
    f = np.clip((np.log(cand["dens"].to_numpy()) - lo) / (hi - lo), 0, 1)
    spacing = c["min_spacing_suburb_m"] + f * (c["min_spacing_core_m"] - c["min_spacing_suburb_m"])
    cxy = cand[["x", "y"]].to_numpy()
    in_water = water_union.buffer(50).contains(points(cxy)) if len(cxy) else np.zeros(0, bool)
    accepted = [tuple(p) for p in fx[["x", "y"]].to_numpy()]
    acc_arr = np.array(accepted)
    chosen = []
    for i in range(len(cand)):
        if in_water[i]:
            continue
        x, y = cxy[i]
        if any((x - rx) ** 2 + (y - ry) ** 2 < rr**2 for rx, ry, rr in restricted):
            continue
        if np.min(np.hypot(acc_arr[:, 0] - x, acc_arr[:, 1] - y)) < spacing[i]:
            continue
        chosen.append(i)
        acc_arr = np.vstack([acc_arr, [x, y]])
        if len(chosen) >= c["max_candidates"]:
            break
    new = cand.iloc[chosen]
    lon, lat = to_ll.transform(new["x"].to_numpy(), new["y"].to_numpy())
    newst = pd.DataFrame(
        {
            "id": [f"C{i:04d}" for i in range(len(new))],
            "name": "",
            "lon": lon,
            "lat": lat,
            "x": new["x"].to_numpy(),
            "y": new["y"].to_numpy(),
            "kind": "candidate",
        }
    )
    st = pd.concat([fx[["id", "name", "lon", "lat", "x", "y", "kind"]], newst], ignore_index=True)
    xy = st[["x", "y"]].to_numpy()
    st["density"] = activity_density(blocks, xy)
    log.info("stations: %d fixed + %d greenfield candidates", len(fx), len(newst))

    # ---- candidate edges: Gabriel graph + existing segments
    e = gabriel_edges(xy)
    L = np.linalg.norm(xy[e[:, 0]] - xy[e[:, 1]], axis=1)
    e = e[(L >= c["min_edge_km"] * 1000) & (L <= c["max_edge_km"] * 1000)]
    id2i = {s: i for i, s in enumerate(st["id"])}
    existing = {}
    for ln in base["lines"]:
        ids = [id2i[s] for s in ln["stations"]]
        for a, b, t, tr in zip(ids[:-1], ids[1:], ln["seg_time_s"], ln["track_m"]):
            existing[(min(a, b), max(a, b))] = (t, tr, ln["mode"])
    allpairs = {tuple(p) for p in map(tuple, np.sort(e, axis=1))} | set(existing)
    e = np.array(sorted(allpairs))
    crow = np.linalg.norm(xy[e[:, 0]] - xy[e[:, 1]], axis=1)
    rt = json.loads((paths.PROCESSED / "runtime_params.json").read_text())
    circ = rt["circuity_track_over_crowfly"]
    track = crow * circ
    time_s = run_time_s(track, **params_from_cfg(cfg))
    is_exist = np.array([tuple(p) in existing for p in e])
    for k, p in enumerate(map(tuple, e)):
        if p in existing:
            time_s[k], track[k] = existing[p][0], existing[p][1]
    edges = pd.DataFrame(
        {"u": e[:, 0], "v": e[:, 1], "crow_m": crow, "track_m": track, "time_s": time_s, "existing": is_exist}
    )

    # ---- alignment classification
    edges = classify_alignment(cfg, st, edges, blocks, water)
    st.to_parquet(out / "stations.parquet", index=False)
    edges.to_parquet(out / "edges.parquet", index=False)
    build_access(cfg, st, K=int(cfg.access.get("k_universe", 32)))
    log.info(
        "edges: %d (%d existing); alignment mix (km): %s",
        len(edges),
        int(is_exist.sum()),
        edges.groupby("align")["track_m"].sum().div(1000).round(1).to_dict(),
    )


def classify_alignment(
    cfg: Cfg, st: pd.DataFrame, edges: pd.DataFrame, blocks: pd.DataFrame, water: gpd.GeoDataFrame
) -> pd.DataFrame:
    xy = st[["x", "y"]].to_numpy()
    e = edges[["u", "v"]].to_numpy()
    p, eid = _sample_edges(xy, e)
    dens = activity_density(blocks, p)
    edges["density_median"] = pd.Series(dens).groupby(eid).median().to_numpy()

    osm = _osm_lines(cfg)
    corr = osm[(osm["railway"] == "rail") | osm["highway"].isin(["motorway", "trunk"])]
    cp, _ = _densify(corr)
    dist_corr, _ = cKDTree(cp).query(p, k=1, workers=-1)
    edges["corridor_frac"] = pd.Series(dist_corr < 150).groupby(eid).mean().to_numpy()

    # Water crossing length (m) per edge
    segs = linestrings(np.stack([xy[e[:, 0]], xy[e[:, 1]]], axis=1))
    tree = STRtree(water.geometry.values)
    wlen = np.zeros(len(e))
    li, wi = tree.query(segs, predicate="intersects")
    for a, b in zip(li, wi):
        wlen[a] += segs[a].intersection(water.geometry.values[b]).length
    edges["water_m"] = wlen

    # Ground truth for existing WMATA segments: OSM subway ways' tunnel/bridge tags
    sub = osm[osm["railway"] == "subway"]
    sp, sown = _densify(sub, step=25)
    d_sub, i_sub = cKDTree(sp).query(p, k=1, workers=-1)
    tun = (sub["tunnel"].to_numpy() != "no")[sown[i_sub]]
    brg = (sub["bridge"].to_numpy() != "no")[sown[i_sub]]
    near = d_sub < 80
    lab = np.where(~near, "", np.where(tun, "tunnel", np.where(brg, "elevated", "at_grade")))
    truth = []
    for k in range(len(e)):
        labs = lab[eid == k]
        labs = labs[labs != ""]
        truth.append(pd.Series(labs).mode().iloc[0] if len(labs) else "")
    edges["align_truth"] = np.where(edges["existing"], truth, "")

    # Calibrate the rule on Metrorail heavy-rail segments ("revealed design practice")
    pl = st["kind"].to_numpy()
    is_pl = (pl[edges["u"]] == "purple") & (pl[edges["v"]] == "purple")
    wm = edges[edges["existing"] & (edges["align_truth"] != "") & ~is_pl]
    params, cv = fit_rule(wm)
    pred = rule(edges, *params)
    edges["align_model"] = pred
    edges["align"] = np.where(edges["align_truth"] != "", edges["align_truth"], pred)
    edges.loc[is_pl & edges["existing"], "align"] = "at_grade"  # Purple Line: at-grade light rail
    yhat = pd.Series(pred, index=edges.index)[wm.index]
    cm = pd.crosstab(wm["align_truth"], yhat, rownames=["truth"], colnames=["model"])
    km_true = wm.groupby("align_truth")["track_m"].sum() / 1000
    km_pred = wm.groupby(yhat)["track_m"].sum() / 1000
    val = {
        "rule": "tunnel if density>=hi or (density>=lo and corridor<phi); at_grade if corridor>=phi; else elevated",
        "params": {
            "density_hi_per_km2": params[0],
            "density_lo_per_km2": params[1],
            "corridor_phi": params[2],
        },
        "train_accuracy": float((wm["align_truth"].to_numpy() == yhat.to_numpy()).mean()),
        "cv_accuracy_5fold": cv,
        "n_segments": int(len(wm)),
        "confusion_rows_truth": {r: cm.loc[r].to_dict() for r in cm.index},
        "km_by_type_truth": km_true.round(1).to_dict(),
        "km_by_type_model": km_pred.round(1).to_dict(),
    }
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    (paths.OUTPUTS / "validation" / "alignment_classifier.json").write_text(
        json.dumps(val, indent=1, default=str)
    )
    log.info(
        "alignment classifier: params %s, train acc %.2f, 5-fold CV acc %.2f",
        params,
        val["train_accuracy"],
        cv,
    )
    return edges


def rule(edges: pd.DataFrame, hi: float, lo: float, phi: float) -> np.ndarray:
    d = edges["density_median"].to_numpy()
    corr = edges["corridor_frac"].to_numpy()
    tunnel = (d >= hi) | ((d >= lo) & (corr < phi))
    return np.where(tunnel, "tunnel", np.where(corr >= phi, "at_grade", "elevated"))


def _balanced_acc(y: np.ndarray, yhat: np.ndarray) -> float:
    return float(np.mean([np.mean(yhat[y == c] == c) for c in np.unique(y)]))


def fit_rule(wm: pd.DataFrame, seed: int = 0) -> tuple[tuple[float, float, float], float]:
    """Grid-search the 3 rule parameters (balanced accuracy); 5-fold CV accuracy reported."""
    qs = np.quantile(wm["density_median"], np.linspace(0.05, 0.95, 25))
    phis = np.linspace(0.2, 0.9, 15)
    grid = [(hi, lo, phi) for hi in qs for lo in qs if lo <= hi for phi in phis]

    def best_on(df):
        y = df["align_truth"].to_numpy()
        return max(grid, key=lambda g: _balanced_acc(y, rule(df, *g)))

    params = best_on(wm)
    rng = np.random.default_rng(seed)
    folds = rng.integers(0, 5, len(wm))
    hits = []
    for k in range(5):
        tr, te = wm[folds != k], wm[folds == k]
        if len(te) == 0:
            continue
        g = best_on(tr)
        hits.append(rule(te, *g) == te["align_truth"].to_numpy())
    return tuple(float(v) for v in params), float(np.concatenate(hits).mean())


# --------------------------------------------------------------------------- access
def compute_access(cfg: Cfg, st: pd.DataFrame, K: int = 32, zones: pd.DataFrame | None = None) -> dict:
    """Zone↔station access tables (precomputed once; see network.skim.AccessTable).

    Walk: crow-fly × circuity at walk speed, up to walk_max_km.
    Feeder (bus or park-and-ride): penalty + crow-fly × circuity at feeder speed,
    up to feeder_max_km.  The cheaper (generalised) option is used.
    """
    a = cfg.access
    z = pd.read_parquet(paths.PROCESSED / "zones.parquet") if zones is None else zones
    sxy = st[["x", "y"]].to_numpy()
    tree = cKDTree(sxy)
    from .skim import Weights

    w = Weights()
    res = {}
    for end, (cx, cy) in {"orig": ("x_res", "y_res"), "dest": ("x_job", "y_job")}.items():
        zxy = z[[cx, cy]].to_numpy()
        d, idx = tree.query(zxy, k=K, distance_upper_bound=a["feeder_max_km"] * 1000, workers=-1)
        valid = np.isfinite(d)
        walk_min = d * a["walk_circuity"] / (a["walk_speed_kmh"] * 1000 / 60)
        feed_min = d * a["feeder_circuity"] / (a["feeder_speed_kmh"] * 1000 / 60)
        can_walk = d <= a["walk_max_km"] * 1000
        # Home end: park-and-ride or bus feeder; work end: bus feeder only (higher penalty).
        pen = a["feeder_penalty_origin_min"] if end == "orig" else a["feeder_penalty_dest_min"]
        gc_walk = np.where(can_walk, w.w_access * walk_min, np.inf)
        gc_feed = pen + a["feeder_ivt_weight"] * feed_min
        gc = np.minimum(gc_walk, gc_feed)
        tm = np.where(
            gc_walk <= gc_feed, walk_min, feed_min + pen / 2
        )  # ~half the penalty is real waiting/walking time
        gc[~valid] = np.inf
        tm[~valid] = np.inf
        idx = np.where(valid, idx, -1)
        o = np.argsort(gc, axis=1, kind="stable")  # cheapest first (enables per-network compaction)
        idx, gc, tm = (np.take_along_axis(x, o, 1) for x in (idx, gc, tm))
        res[end] = (idx.astype(np.int32), gc.astype(np.float32), tm.astype(np.float32))
    return {f"{e}_{k}": v for e, t in res.items() for k, v in zip(("idx", "gc", "time"), t)}


def build_access(cfg: Cfg, st: pd.DataFrame, K: int = 32) -> None:
    """Compute and store the zone↔station access tables (see :func:`compute_access`)."""
    res = compute_access(cfg, st, K)
    np.savez_compressed(paths.PROCESSED / "universe" / "access.npz", **res)
