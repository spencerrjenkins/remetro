"""Baseline networks built from authoritative schedules, not hand-drawn shapefiles.

* WMATA Metrorail: stations, line stop patterns, scheduled segment run times, track
  lengths (GTFS ``shape_dist_traveled``) and AM-peak / midday headways from the
  current GTFS feed (a representative weekday).
* Maryland Purple Line (under construction, a *committed* project): stations ordered
  along the alignment from the v1 shapefile; run times from the kinematic model with
  light-rail parameters (ASSUMPTION, documented in docs/METHODS.md).

Output network JSON format (shared by evaluator, optimizer and web export)::

    {"name", "stations": [{"id","name","lon","lat"}],
     "lines": [{"id","name","color","stations":[ids], "seg_time_s":[...], "track_m":[...],
                "headway_peak_min", "headway_offpeak_min", "existing": bool, "mode"}]}
"""

from __future__ import annotations

import io
import json
import logging
import zipfile
from collections import Counter

import numpy as np
import pandas as pd

from .. import paths
from ..config import Cfg
from ..geo import haversine_m

log = logging.getLogger(__name__)
MILE = 1609.344


def _read(z: zipfile.ZipFile, name: str) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(z.read(name)), dtype=str)


def _to_s(t: pd.Series) -> np.ndarray:
    hms = t.str.split(":", expand=True).astype(int)
    return (hms[0] * 3600 + hms[1] * 60 + hms[2]).to_numpy()


def _representative_weekday(z: zipfile.ZipFile) -> str:
    names = z.namelist()
    if "calendar_dates.txt" in names:
        cd = _read(z, "calendar_dates.txt")
        dates = sorted(cd.loc[cd["exception_type"] == "1", "date"].unique())
        weekdays = [d for d in dates if pd.Timestamp(d).dayofweek in (1, 2, 3)]
        # the weekday with the most active services (avoid holidays)
        counts = cd[cd["date"].isin(weekdays) & (cd["exception_type"] == "1")].groupby("date").size()
        return str(counts.idxmax())
    raise ValueError("feed without calendar_dates not supported here")


def parse_wmata(cfg: Cfg) -> tuple[dict, pd.DataFrame]:
    z = zipfile.ZipFile(paths.RAW / "gtfs" / "wmata_rail.zip")
    stops = _read(z, "stops.txt")
    routes = _read(z, "routes.txt")
    trips = _read(z, "trips.txt")
    st = _read(z, "stop_times.txt")
    cd = _read(z, "calendar_dates.txt")
    day = _representative_weekday(z)
    services = set(cd.loc[(cd["date"] == day) & (cd["exception_type"] == "1"), "service_id"])
    trips = trips[trips["service_id"].isin(services)]
    parent = stops.set_index("stop_id")["parent_station"].fillna("")
    stations = stops[stops["location_type"] == "1"].copy()
    st = st[st["trip_id"].isin(set(trips["trip_id"]))].copy()
    st["station"] = st["stop_id"].map(parent)
    st.loc[st["station"] == "", "station"] = st["stop_id"]
    st["seq"] = st["stop_sequence"].astype(int)
    st["arr"] = _to_s(st["arrival_time"])
    st["dep"] = _to_s(st["departure_time"])
    st["dist_m"] = st["shape_dist_traveled"].astype(float) * MILE
    st = st.sort_values(["trip_id", "seq"])
    st = st.merge(trips[["trip_id", "route_id", "direction_id"]], on="trip_id")

    # Segment table: consecutive station pairs within trips
    nxt = st.groupby("trip_id").shift(-1)
    seg = pd.DataFrame(
        {
            "a": st["station"],
            "b": nxt["station"],
            "sched_s": nxt["arr"] - st["dep"] + (st["dep"] - st["arr"]).clip(lower=0),
            "track_m": nxt["dist_m"] - st["dist_m"],
            "route": st["route_id"],
        }
    ).dropna()
    seg["key"] = [tuple(sorted(p)) for p in zip(seg["a"], seg["b"])]
    # Scheduled time incl. dwell at the departure station (GTFS times are minute-rounded
    # for WMATA, so medians over many trips are used).
    seg_tab = (
        seg.groupby("key")
        .agg(
            sched_s=("sched_s", "median"),
            track_m=("track_m", "median"),
            n=("sched_s", "size"),
            routes=("route", lambda r: ",".join(sorted(set(r)))),
        )
        .reset_index()
    )
    xy = stations.set_index("stop_id")[["stop_lon", "stop_lat"]].astype(float)
    a = np.array([k[0] for k in seg_tab["key"]])
    b = np.array([k[1] for k in seg_tab["key"]])
    seg_tab["a"], seg_tab["b"] = a, b
    seg_tab["crow_m"] = haversine_m(
        xy.loc[a, "stop_lon"].values,
        xy.loc[a, "stop_lat"].values,
        xy.loc[b, "stop_lon"].values,
        xy.loc[b, "stop_lat"].values,
    )
    seg_tab = seg_tab.drop(columns="key")

    # Line stop patterns and headways
    patt = st.groupby("trip_id").agg(
        stations=("station", tuple),
        route=("route_id", "first"),
        direction=("direction_id", "first"),
        t0=("dep", "first"),
    )
    route_meta = routes.set_index("route_id")
    lines = []
    for route, g in patt.groupby("route"):
        g0 = g[g["direction"] == "0"]
        if g0.empty:
            g0 = g
        counts = Counter(g0["stations"])
        total = sum(counts.values())
        # longest pattern used by >= 10% of trips (excludes rare deadhead/short patterns)
        frequent = [p for p, c in counts.items() if c >= 0.10 * total]
        pattern = max(frequent, key=len)
        # headway at the busiest point: trips serving the pattern's middle station
        mid = pattern[len(pattern) // 2]
        times = st[
            (st["route_id"] == route)
            & (st["direction_id"] == g0["direction"].iloc[0])
            & (st["station"] == mid)
        ]["dep"].to_numpy()

        def headway(t0, t1, times=times):
            n = int(((times >= t0 * 3600) & (times < t1 * 3600)).sum())
            return round((t1 - t0) * 60 / n, 2) if n else None

        seg_lookup = {tuple(sorted((r.a, r.b))): r for r in seg_tab.itertuples()}
        segs = [seg_lookup[tuple(sorted(p))] for p in zip(pattern[:-1], pattern[1:])]
        meta = route_meta.loc[route]
        lines.append(
            {
                "id": route,
                "name": f"{meta['route_long_name']} Line",
                "color": "#" + meta["route_color"],
                "stations": list(pattern),
                "seg_time_s": [float(s.sched_s) for s in segs],
                "track_m": [float(s.track_m) for s in segs],
                "headway_peak_min": headway(7, 9),
                "headway_offpeak_min": headway(10, 15),
                "existing": True,
                "mode": "heavy_rail",
            }
        )
    used = {s for ln in lines for s in ln["stations"]}
    stns = [
        {"id": r.stop_id, "name": r.stop_name, "lon": float(r.stop_lon), "lat": float(r.stop_lat)}
        for r in stations.itertuples()
        if r.stop_id in used
    ]
    net = {
        "name": "WMATA Metrorail (GTFS " + day + ")",
        "gtfs_service_date": day,
        "stations": stns,
        "lines": lines,
    }
    return net, seg_tab


def parse_purple_line(cfg: Cfg) -> dict:
    import geopandas as gpd
    from shapely.ops import linemerge, unary_union

    from .runtime import run_time_s

    crs = cfg.region["crs_metric"]
    al = gpd.read_file(paths.LEGACY / "purple_line_alignment.geojson").to_crs(crs)
    stn = gpd.read_file(paths.LEGACY / "purple_line_stations.geojson").to_crs(crs)
    line = linemerge(unary_union(al.geometry.values))
    if line.geom_type == "MultiLineString":  # keep the longest connected piece
        line = max(line.geoms, key=lambda g: g.length)
    stn["m"] = [line.project(p) for p in stn.geometry]
    stn = stn.sort_values("m")
    d = np.diff(stn["m"].to_numpy())
    # Light-rail with street-running sections (ASSUMPTION; see docs/METHODS.md):
    t = run_time_s(d, vmax_kmh=72, accel=1.0, decel=1.0, dwell_s=25, padding=1.25)
    ll = stn.to_crs(4326)
    stations = [
        {"id": f"PL_{i:02d}", "name": str(n).strip(), "lon": float(p.x), "lat": float(p.y)}
        for i, (n, p) in enumerate(zip(ll["Name"], ll.geometry))
    ]
    return {
        "name": "Purple Line (committed)",
        "stations": stations,
        "lines": [
            {
                "id": "PURPLE",
                "name": "Purple Line",
                "color": "#7A2D8F",
                "stations": [s["id"] for s in stations],
                "seg_time_s": [float(x) for x in t],
                "track_m": [float(x) for x in d],
                "headway_peak_min": 7.5,
                "headway_offpeak_min": 10.0,
                "existing": True,
                "mode": "light_rail",
            }
        ],
    }


def merge_networks(name: str, *nets: dict, transfer_radius_m: float = 400.0) -> dict:
    """Union of networks; stations of different networks within ``transfer_radius_m``
    are recorded as walking transfer links (e.g. Purple Line ↔ Metrorail)."""
    stations, lines, links = [], [], []
    for n in nets:
        stations += n["stations"]
        lines += n["lines"]
    lon = np.array([s["lon"] for s in stations])
    lat = np.array([s["lat"] for s in stations])
    for i in range(len(stations)):
        d = haversine_m(lon[i], lat[i], lon, lat)
        for j in np.where((d < transfer_radius_m) & (np.arange(len(stations)) > i))[0]:
            links.append({"a": stations[i]["id"], "b": stations[int(j)]["id"], "walk_m": float(d[j])})
    return {"name": name, "stations": stations, "lines": lines, "transfer_links": links}


def build_baselines(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "networks"
    out.mkdir(parents=True, exist_ok=True)
    if (out / "wmata.json").exists() and not force:
        log.info("baselines cached")
        return
    wmata, seg = parse_wmata(cfg)
    seg.to_parquet(paths.PROCESSED / "wmata_segments.parquet", index=False)
    (out / "wmata.json").write_text(json.dumps(wmata, indent=1))
    if (paths.LEGACY / "purple_line_alignment.geojson").exists():  # DC-specific committed project
        pl = parse_purple_line(cfg)
        (out / "wmata_purple.json").write_text(
            json.dumps(merge_networks("WMATA + Purple Line (2027 committed)", wmata, pl), indent=1)
        )
    log.info(
        "WMATA: %d stations, %d lines, %.1f route-km; headways %s",
        len(wmata["stations"]),
        len(wmata["lines"]),
        seg["track_m"].sum() / 1000,
        {ln["id"]: ln["headway_peak_min"] for ln in wmata["lines"]},
    )
