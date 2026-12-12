"""Real track geometry of existing segments, for maps and vehicle positions.

The model itself needs only stations, segment times and track lengths, so networks store
no shapes.  This module recovers the built alignment between consecutive stations from each
system's GTFS ``shapes.txt`` (and, for a committed project with a surveyed alignment, from
``networks.committed.projects[].alignment_geojson``) as one polyline per station pair.

New segments proposed by the optimizer have no entry: the model chooses stations and an
alignment *type*, not an exact route, so maps draw them straight.

Output ``data/processed/<region>/track_geometry.json``:
``{"A|B": [[lon, lat], ...]}`` with A < B (string order) and the line running A → B.
"""

from __future__ import annotations

import json
import logging
import zipfile

import numpy as np
import pandas as pd

from .. import paths
from ..config import Cfg, existing_key
from .baseline import _read, _route_selected

log = logging.getLogger(__name__)
TOL_M = 6.0  # Douglas–Peucker tolerance
MAX_OFF_M = 400.0  # a shape that passes farther than this from a station does not describe it


def seg_key(a: str, b: str) -> str:
    return f"{a}|{b}" if a < b else f"{b}|{a}"


def _project(line, pts: list[tuple[float, float]]) -> list[float] | None:
    """Monotone positions (m) of ``pts`` along ``line``.  Each point takes the nearest
    position at or after the previous one; loops and out-and-back shapes stay in order."""
    from shapely.geometry import Point
    from shapely.ops import substring

    pos, last = [], 0.0
    for p in pts:
        rest = substring(line, last, line.length) if last > 0 else line
        if rest.length == 0:
            return None
        d = rest.project(Point(p))
        if rest.interpolate(d).distance(Point(p)) > MAX_OFF_M:
            return None
        last += d
        pos.append(last)
    return pos


def _slice(line, p0: float, p1: float, inv) -> list[list[float]] | None:
    from shapely.ops import substring

    if p1 - p0 < 20:
        return None
    s = substring(line, p0, p1).simplify(TOL_M)
    lon, lat = inv.transform(*np.asarray(s.coords).T)
    return [[round(float(x), 5), round(float(y), 5)] for x, y in zip(lon, lat)]


def _system_geometry(cfg: Cfg, sysdef: dict, want: set[str], out: dict) -> None:
    from pyproj import Transformer
    from shapely.geometry import LineString

    from ..data.sources import gtfs_path

    z = zipfile.ZipFile(gtfs_path(sysdef["feed"]))
    if "shapes.txt" not in z.namelist():
        return
    fwd = Transformer.from_crs(4326, cfg.region["crs_metric"], always_xy=True)
    inv = Transformer.from_crs(cfg.region["crs_metric"], 4326, always_xy=True)
    prefix = sysdef.get("id_prefix", "")
    stops = _read(z, "stops.txt").set_index("stop_id")
    routes = _read(z, "routes.txt")
    routes = routes[routes.apply(_route_selected, axis=1, sysdef=sysdef)]
    trips = _read(z, "trips.txt")
    trips = trips[trips["route_id"].isin(set(routes["route_id"]))]
    if "shape_id" not in trips:
        return
    trips = trips.dropna(subset=["shape_id"])
    st = _read(z, "stop_times.txt")
    st = st[st["trip_id"].isin(set(trips["trip_id"]))]
    st = st.assign(seq=st["stop_sequence"].astype(int)).sort_values(["trip_id", "seq"])
    parent = stops["parent_station"].fillna("") if "parent_station" in stops else pd.Series("", stops.index)
    patt = st.groupby("trip_id")["stop_id"].agg(tuple).rename("stops")
    t = trips.set_index("trip_id").join(patt, how="inner")
    uses = t.groupby(["shape_id", "stops"]).size().sort_values(ascending=False)
    sh = _read(z, "shapes.txt")
    sh = sh[sh["shape_id"].isin(set(t["shape_id"]))]
    sh = sh.assign(seq=sh["shape_pt_sequence"].astype(int)).sort_values(["shape_id", "seq"])
    x, y = fwd.transform(sh["shape_pt_lon"].astype(float).to_numpy(), sh["shape_pt_lat"].astype(float).to_numpy())
    sh = sh.assign(x=x, y=y)
    shapes = {
        k: LineString(g[["x", "y"]].to_numpy()) for k, g in sh.groupby("shape_id") if len(g) > 1
    }
    for (sid, seq), _ in uses.items():  # most-used pattern first
        if sid not in shapes:
            continue
        ids = [prefix + (parent.get(s, "") or s) for s in seq]
        todo = [i for i in range(len(ids) - 1) if seg_key(ids[i], ids[i + 1]) in want]
        if not any(seg_key(ids[i], ids[i + 1]) not in out for i in todo):
            continue
        sx, sy = fwd.transform(
            stops.loc[list(seq), "stop_lon"].astype(float).to_numpy(),
            stops.loc[list(seq), "stop_lat"].astype(float).to_numpy(),
        )
        pos = _project(shapes[sid], list(zip(sx, sy)))
        if pos is None:
            continue
        for i in todo:
            k = seg_key(ids[i], ids[i + 1])
            if k in out or ids[i] == ids[i + 1]:
                continue
            c = _slice(shapes[sid], pos[i], pos[i + 1], inv)
            if c:
                out[k] = c if ids[i] < ids[i + 1] else c[::-1]


def _project_geometry(cfg: Cfg, project: dict, net: dict, out: dict) -> None:
    """Segments of a committed project that has a surveyed alignment (GeoJSON lines)."""
    from pyproj import Transformer
    from shapely.geometry import MultiLineString, Point, shape
    from shapely.ops import linemerge, transform, unary_union

    fwd = Transformer.from_crs(4326, cfg.region["crs_metric"], always_xy=True)
    inv = Transformer.from_crs(cfg.region["crs_metric"], 4326, always_xy=True)
    gj = json.loads(paths.resolve(project["alignment_geojson"]).read_text())
    geoms = [shape(f["geometry"]) for f in gj["features"] if f.get("geometry")]
    geoms = [g for g in geoms if g.geom_type in ("LineString", "MultiLineString")]
    m = linemerge(unary_union([transform(lambda a, b, c=None: fwd.transform(a, b), g) for g in geoms]))
    parts = list(m.geoms) if isinstance(m, MultiLineString) else [m]
    xy = {s["id"]: Point(fwd.transform(s["lon"], s["lat"])) for s in net["stations"]}
    for ln in net["lines"]:
        if ln["id"] != project["id"]:
            continue
        for a, b in zip(ln["stations"], ln["stations"][1:]):
            k = seg_key(a, b)
            near = [p for p in parts if p.distance(xy[a]) < MAX_OFF_M and p.distance(xy[b]) < MAX_OFF_M]
            if k in out or not near:
                continue
            p = min(near, key=lambda g: g.distance(xy[a]) + g.distance(xy[b]))
            pa, pb = p.project(xy[a]), p.project(xy[b])
            c = _slice(p, min(pa, pb), max(pa, pb), inv)
            if c:
                c = c if pa < pb else c[::-1]  # now a → b
                out[k] = c if a < b else c[::-1]


def build_geometry(cfg: Cfg, force: bool = False) -> dict[str, list[list[float]]]:
    f = paths.PROCESSED / "track_geometry.json"
    if f.exists() and not force:
        return json.loads(f.read_text())
    from ..config import committed_key

    nd = paths.PROCESSED / "networks"
    ex = json.loads((nd / f"{existing_key(cfg)}.json").read_text())
    want = {seg_key(a, b) for ln in ex["lines"] for a, b in zip(ln["stations"], ln["stations"][1:])}
    out: dict[str, list[list[float]]] = {}
    for sysdef in cfg["networks"]["existing"]["systems"]:
        if sysdef.get("feed"):
            _system_geometry(cfg, dict(sysdef), want, out)
    com = cfg["networks"].get("committed") or {}
    if com:
        net = json.loads((nd / f"{committed_key(cfg)}.json").read_text())
        for p in com.get("projects", []):
            if p.get("alignment_geojson"):
                _project_geometry(cfg, p, net, out)
    # a path much longer than the straight line is a projection error, not a railway
    st = {s["id"]: s for s in ex["stations"]}
    from ..geo import haversine_m

    for k in list(out):
        a, b = k.split("|")
        if a not in st or b not in st:
            continue
        c = np.asarray(out[k])
        length = float(haversine_m(c[:-1, 0], c[:-1, 1], c[1:, 0], c[1:, 1]).sum())
        crow = float(haversine_m(st[a]["lon"], st[a]["lat"], st[b]["lon"], st[b]["lat"]))
        if length > 3 * crow + 500:
            log.warning("geometry of %s dropped: %.0f m of track for %.0f m", k, length, crow)
            del out[k]
    miss = want - set(out)
    log.info("track geometry: %d of %d existing segments (missing: %s)", len(want) - len(miss), len(want), sorted(miss)[:8])
    f.write_text(json.dumps(out, separators=(",", ":")))
    return out
