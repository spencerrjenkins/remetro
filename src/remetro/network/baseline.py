"""Baseline networks built from authoritative schedules, not hand-drawn shapefiles.

The *existing* network is the union of the region's rail systems
(``networks.existing.systems`` in the region config), each parsed from its GTFS feed:

* routes selected by GTFS ``route_type`` and optional include/exclude patterns (e.g.
  heritage streetcars, event-only services, bus bridges are excluded by rule);
* one representative weekday (Tue–Thu with the most scheduled trips on those routes;
  services from ``calendar.txt`` and ``calendar_dates.txt`` both honored);
* per route: the longest stop pattern used by ≥10% of its trips in one direction;
  directional route pairs (a route per direction, as BART publishes them) are merged;
* scheduled station-to-station times (medians over trips), track lengths from
  ``shape_dist_traveled`` (unit detected from the feed, see :func:`detect_distance_unit`)
  or, where absent, by projecting stops onto ``shapes.txt``;
* AM-peak (7–9) and midday (10–15) headways at the pattern's middle station.

Systems are merged with walking transfer links between stations of different systems
within 400 m.  *Committed* projects (``networks.committed.projects``: under construction
and fully funded) are added as new lines or as extensions of existing lines, with run
times from the kinematic model.

Output network JSON format (shared by evaluator, optimizer and web export)::

    {"name", "stations": [{"id","name","lon","lat","system"}],
     "lines": [{"id","name","color","stations":[ids], "seg_time_s":[...], "track_m":[...],
                "headway_peak_min", "headway_offpeak_min", "existing": bool, "mode", "system"}],
     "transfer_links": [{"a","b","walk_m"}]}
"""

from __future__ import annotations

import copy
import io
import json
import logging
import re
import zipfile
from collections import Counter

import numpy as np
import pandas as pd

from .. import paths
from ..config import Cfg, committed_key, existing_key
from ..geo import haversine_m

log = logging.getLogger(__name__)
MILE = 1609.344
UNITS = {"m": 1.0, "km": 1000.0, "mi": MILE, "ft": 0.3048}
DEFAULT_COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#7F7F7F", "#8C564B"]


def _read(z: zipfile.ZipFile, name: str) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(z.read(name)), dtype=str, skipinitialspace=True)


def _to_s(t: pd.Series) -> np.ndarray:
    hms = t.str.strip().str.split(":", expand=True).astype(int)
    return (hms[0] * 3600 + hms[1] * 60 + hms[2]).to_numpy()


# ------------------------------------------------------------------ calendar
def active_services(z: zipfile.ZipFile, date: str) -> set[str]:
    """Service ids active on ``date`` (YYYYMMDD) from calendar.txt and calendar_dates.txt."""
    names = z.namelist()
    act: set[str] = set()
    if "calendar.txt" in names:
        c = _read(z, "calendar.txt")
        dow = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][
            pd.Timestamp(date).dayofweek
        ]
        on = (c[dow].str.strip() == "1") & (c["start_date"] <= date) & (c["end_date"] >= date)
        act |= set(c.loc[on, "service_id"])
    if "calendar_dates.txt" in names:
        cd = _read(z, "calendar_dates.txt")
        d = cd[cd["date"] == date]
        act |= set(d.loc[d["exception_type"].str.strip() == "1", "service_id"])
        act -= set(d.loc[d["exception_type"].str.strip() == "2", "service_id"])
    return act


def _candidate_dates(z: zipfile.ZipFile) -> list[str]:
    names = z.namelist()
    dates: set[str] = set()
    if "calendar.txt" in names:
        c = _read(z, "calendar.txt")
        lo, hi = c["start_date"].min(), c["end_date"].max()
        dates |= {d.strftime("%Y%m%d") for d in pd.date_range(lo, min(hi, str(int(lo) + 20000)), freq="D")}
    if "calendar_dates.txt" in names:
        cd = _read(z, "calendar_dates.txt")
        dates |= set(cd.loc[cd["exception_type"].str.strip() == "1", "date"])
    return sorted(d for d in dates if pd.Timestamp(d).dayofweek in (1, 2, 3))


def representative_weekday(z: zipfile.ZipFile, trips: pd.DataFrame) -> str:
    """The Tue–Thu date with the most scheduled trips of ``trips`` (earliest on ties).

    For a feed published only as calendar_dates (as WMATA's), every service is a
    date-specific add, so this picks the same day as 'most active services'."""
    per_service = trips.groupby("service_id").size()
    best, best_n = None, -1
    for d in _candidate_dates(z):
        n = int(per_service.reindex(list(active_services(z, d))).fillna(0).sum())
        if n > best_n:
            best, best_n = d, n
    if best is None:
        raise ValueError("feed has no Tuesday-Thursday service")
    return best


# ------------------------------------------------------------------ distances
def detect_distance_unit(track_raw: np.ndarray, crow_m: np.ndarray) -> str:
    """Unit of ``shape_dist_traveled``: the one that puts the median track/crow-fly ratio of
    consecutive stops closest to 1.1 (on a log scale).  GTFS leaves the unit to the
    producer: WMATA and Muni publish miles, Caltrain and SMART metres."""
    ok = (crow_m > 100) & np.isfinite(track_raw) & (track_raw > 0)
    if not ok.any():
        return "m"
    r = np.median(track_raw[ok] / crow_m[ok])
    return min(UNITS, key=lambda u: abs(np.log(r * UNITS[u] / 1.1)))


def _shape_distances(
    z: zipfile.ZipFile, st: pd.DataFrame, xy: pd.DataFrame, trips: pd.DataFrame
) -> pd.Series:
    """Distance along the trip's shape (m) of every stop time, by monotone projection of
    the stop onto the shape polyline.  Used when shape_dist_traveled is missing."""
    from ..geo import transformer

    sh = _read(z, "shapes.txt")
    sh["lat"] = sh["shape_pt_lat"].astype(float)
    sh["lon"] = sh["shape_pt_lon"].astype(float)
    sh["seq"] = sh["shape_pt_sequence"].astype(int)
    sh = sh.sort_values(["shape_id", "seq"])
    lon0, lat0 = float(sh["lon"].mean()), float(sh["lat"].mean())
    from ..geo import utm_crs_for

    tr = transformer("EPSG:4326", utm_crs_for(lon0, lat0))
    sh["x"], sh["y"] = tr.transform(sh["lon"].to_numpy(), sh["lat"].to_numpy())
    shapes = {}
    for sid, g in sh.groupby("shape_id"):
        p = g[["x", "y"]].to_numpy()
        # densify to ≤25 m so a vertex is always near the projection
        pts = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            n = max(1, int(np.hypot(*(b - a)) // 25))
            f = np.linspace(0, 1, n + 1)[1:]
            pts.append(a + f[:, None] * (b - a))
        q = np.vstack([pts[0][None], *pts[1:]])
        cum = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        shapes[sid] = (q, cum)
    sx, sy = tr.transform(xy["stop_lon"].astype(float).to_numpy(), xy["stop_lat"].astype(float).to_numpy())
    sxy = dict(zip(xy.index, zip(sx, sy)))
    shape_of = trips.set_index("trip_id")["shape_id"]
    out = pd.Series(np.nan, index=st.index)
    cache: dict = {}
    for tid, g in st.groupby("trip_id", sort=False):
        sid = shape_of.get(tid)
        if sid not in shapes:
            continue
        key = (sid, tuple(g["stop_id"]))
        if key not in cache:
            q, cum = shapes[sid]
            d, last = [], 0
            for s in g["stop_id"]:
                x, y = sxy[s]
                dd = np.hypot(q[last:, 0] - x, q[last:, 1] - y)
                k = last + int(np.argmin(dd))
                d.append(cum[k])
                last = k
            cache[key] = d
        out.loc[g.index] = cache[key]
    return out


# ------------------------------------------------------------------ systems
def _route_selected(r: pd.Series, sysdef: dict) -> bool:
    if str(r.get("route_type", "")).strip() not in {str(t) for t in sysdef.get("route_types", [1])}:
        return False
    text = " | ".join(str(r.get(c, "")) for c in ("route_id", "route_short_name", "route_long_name"))
    inc = sysdef.get("routes_include")
    if inc and not re.search(inc, text):
        return False
    exc = sysdef.get("routes_exclude")
    return not (exc and re.search(exc, text))


def _mode_of(r: pd.Series, sysdef: dict) -> str:
    text = " | ".join(str(r.get(c, "")) for c in ("route_id", "route_short_name", "route_long_name"))
    for pat, mode in (sysdef.get("mode_overrides") or {}).items():
        if re.search(pat, text):
            return mode
    return sysdef.get("mode", "heavy_rail")


def _line_name(r: pd.Series, sysdef: dict) -> str:
    tmpl = sysdef.get("line_name", "{route_long_name} Line")
    vals = {
        k: ("" if pd.isna(r.get(k)) else str(r.get(k)))
        for k in ("route_id", "route_short_name", "route_long_name")
    }
    name = tmpl.format(**vals).strip()
    for pat, rep in (sysdef.get("line_name_replace") or {}).items():
        name = re.sub(pat, rep, name)
    return name.strip() or vals["route_id"]


def parse_system(cfg: Cfg, sysdef: dict) -> tuple[dict, pd.DataFrame]:
    """Parse one rail system from its GTFS feed (see module docstring)."""
    from ..data.sources import gtfs_path

    prefix = sysdef.get("id_prefix", "")
    z = zipfile.ZipFile(gtfs_path(sysdef["feed"]))
    stops = _read(z, "stops.txt")
    routes = _read(z, "routes.txt")
    routes = routes[routes.apply(_route_selected, axis=1, sysdef=sysdef)]
    if routes.empty:
        raise ValueError(f"system {sysdef['id']}: no routes selected")
    trips = _read(z, "trips.txt")
    trips = trips[trips["route_id"].isin(set(routes["route_id"]))]
    day = representative_weekday(z, trips)
    trips = trips[trips["service_id"].isin(active_services(z, day))]
    if "direction_id" not in trips:
        trips["direction_id"] = "0"
    trips["direction_id"] = trips["direction_id"].fillna("0").str.strip()
    parent = (
        stops.set_index("stop_id")["parent_station"] if "parent_station" in stops else pd.Series(dtype=str)
    )
    parent = parent.fillna("")
    st = _read(z, "stop_times.txt")
    st = st[st["trip_id"].isin(set(trips["trip_id"]))].copy()
    st["station"] = st["stop_id"].map(parent).fillna("")
    st.loc[st["station"] == "", "station"] = st["stop_id"]
    st["seq"] = st["stop_sequence"].astype(int)
    st["arr"] = _to_s(st["arrival_time"])
    st["dep"] = _to_s(st["departure_time"])
    st = st.sort_values(["trip_id", "seq"])
    sxy = stops.set_index("stop_id")[["stop_lon", "stop_lat", "stop_name"]]

    # Track distance along each trip (m)
    unit = sysdef.get("distance_unit", "auto")
    sdt = (
        pd.to_numeric(st.get("shape_dist_traveled"), errors="coerce") if "shape_dist_traveled" in st else None
    )
    have_sdt = sdt is not None and sdt.notna().mean() > 0.9
    if have_sdt:
        if unit == "auto":
            nxt_s = st.groupby("trip_id")["stop_id"].shift(-1)
            m = nxt_s.notna()
            a, b = st.loc[m, "stop_id"], nxt_s[m]
            crow = haversine_m(
                sxy.loc[a, "stop_lon"].astype(float).values,
                sxy.loc[a, "stop_lat"].astype(float).values,
                sxy.loc[b, "stop_lon"].astype(float).values,
                sxy.loc[b, "stop_lat"].astype(float).values,
            )
            d = (sdt.groupby(st["trip_id"]).shift(-1) - sdt)[m].to_numpy()
            unit = detect_distance_unit(d, crow)
        st["dist_m"] = sdt * UNITS[unit]
        dist_source = f"shape_dist_traveled ({unit})"
    elif "shapes.txt" in z.namelist() and "shape_id" in trips:
        st["dist_m"] = _shape_distances(z, st, sxy, trips)
        dist_source = "projection onto shapes.txt"
    else:
        st["dist_m"] = np.nan
        dist_source = "crow-fly × 1.1 (no shapes)"
    st = st.merge(trips[["trip_id", "route_id", "direction_id"]], on="trip_id")
    # Consecutive calls at the same station (e.g. two platforms of BART's SFO station) are one
    # call: first arrival, last departure.
    st = st.sort_values(["trip_id", "seq"]).reset_index(drop=True)
    run = ((st["station"] != st["station"].shift()) | (st["trip_id"] != st["trip_id"].shift())).cumsum()
    if run.max() < len(st):
        last_dep = st.groupby(run)["dep"].transform("last")
        st["dep"] = last_dep
        st = st[~run.duplicated()].reset_index(drop=True)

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
    )
    seg = seg[seg["b"].notna() & seg["sched_s"].notna()]
    seg = seg[seg["a"] != seg["b"]]
    seg["key"] = [tuple(sorted(p)) for p in zip(seg["a"], seg["b"])]
    # Scheduled time incl. dwell at the departure station (GTFS times are often
    # minute-rounded, so medians over many trips are used).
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
    a = np.array([k[0] for k in seg_tab["key"]])
    b = np.array([k[1] for k in seg_tab["key"]])
    seg_tab["a"], seg_tab["b"] = a, b
    seg_tab["crow_m"] = haversine_m(
        sxy.loc[a, "stop_lon"].astype(float).values,
        sxy.loc[a, "stop_lat"].astype(float).values,
        sxy.loc[b, "stop_lon"].astype(float).values,
        sxy.loc[b, "stop_lat"].astype(float).values,
    )
    bad = ~np.isfinite(seg_tab["track_m"]) | (seg_tab["track_m"] < 0.8 * seg_tab["crow_m"])
    seg_tab.loc[bad, "track_m"] = seg_tab.loc[bad, "crow_m"] * 1.1
    seg_tab = seg_tab.drop(columns="key")
    seg_lookup = {tuple(sorted((r.a, r.b))): r for r in seg_tab.itertuples()}

    # Line stop patterns and headways
    patt = st.groupby("trip_id").agg(
        stations=("station", tuple),
        route=("route_id", "first"),
        direction=("direction_id", "first"),
    )
    route_meta = routes.set_index("route_id")
    lines = []
    for k, (route, g) in enumerate(patt.groupby("route")):
        g0 = g[g["direction"] == "0"]
        if g0.empty:
            g0 = g
        counts = Counter(g0["stations"])
        total = sum(counts.values())
        # longest pattern used by >= 10% of trips (excludes rare deadhead/short patterns)
        frequent = [p for p, c in counts.items() if c >= 0.10 * total]
        pattern = max(frequent, key=len)
        if len(pattern) < 2:
            continue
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

        segs = [seg_lookup[tuple(sorted(p))] for p in zip(pattern[:-1], pattern[1:])]
        meta = route_meta.loc[route]
        col = meta.get("route_color") if "route_color" in meta else None
        col = str(col).strip() if isinstance(col, str) and str(col).strip() else None
        ln = {
            "id": f"{prefix}{route}",
            "name": _line_name(meta, sysdef),
            "color": "#" + col if col else DEFAULT_COLORS[k % len(DEFAULT_COLORS)],
            "stations": [f"{prefix}{s}" for s in pattern],
            "seg_time_s": [float(s.sched_s) for s in segs],
            "track_m": [float(s.track_m) for s in segs],
            "headway_peak_min": headway(7, 9),
            "headway_offpeak_min": headway(10, 15),
            "existing": True,
            "mode": _mode_of(meta, sysdef),
        }
        if prefix or len(cfg["networks"]["existing"]["systems"]) > 1:
            ln["system"] = sysdef["id"]
        if ln["headway_peak_min"] is None:  # no peak trips at the middle station: off-peak-only service
            log.info("%s %s: no AM-peak service at its middle station; skipped", sysdef["id"], ln["name"])
            continue
        lines.append(ln)
    lines = merge_directional(lines)
    used = {s for ln in lines for s in ln["stations"]}
    stns = []
    for sid, r in sxy.iterrows():
        pid = f"{prefix}{sid}"
        if pid in used:
            s = {
                "id": pid,
                "name": str(r["stop_name"]).strip(),
                "lon": float(r["stop_lon"]),
                "lat": float(r["stop_lat"]),
            }
            if prefix or len(cfg["networks"]["existing"]["systems"]) > 1:
                s["system"] = sysdef["id"]
            stns.append(s)
    for c in ("a", "b"):
        seg_tab[c] = prefix + seg_tab[c].astype(str)
    seg_tab["system"] = sysdef["id"]
    mode_of_route = {f"{prefix}{r}": _mode_of(route_meta.loc[r], sysdef) for r in route_meta.index}
    seg_tab["mode"] = [
        mode_of_route.get(f"{prefix}{r.split(',')[0]}", sysdef.get("mode")) for r in seg_tab["routes"]
    ]
    net = {
        "name": f"{sysdef.get('name', sysdef['id'])} (GTFS {day})",
        "gtfs_service_date": day,
        "distance_source": dist_source,
        "stations": stns,
        "lines": lines,
    }
    log.info(
        "%s: %d stations, %d lines, GTFS day %s, distances from %s",
        sysdef["id"],
        len(stns),
        len(lines),
        day,
        dist_source,
    )
    return net, seg_tab


def merge_directional(lines: list[dict]) -> list[dict]:
    """Merge lines whose stop pattern is the reverse of (or equal to) another's.

    Some agencies publish one route per direction (BART: 'Yellow-N', 'Yellow-S').  Kept as
    two lines they would double the fleet and O&M of the service while giving riders no
    shorter wait (each line node has its own wait), so the pair becomes one line."""
    out: list[dict] = []
    seen: dict[tuple, int] = {}
    for ln in lines:
        s = tuple(ln["stations"])
        key = min(s, s[::-1])
        if key in seen:
            kept = out[seen[key]]
            kept.setdefault("merged_routes", [kept["id"]]).append(ln["id"])
            kept["name"] = _common_name(kept["name"], ln["name"])
            continue
        seen[key] = len(out)
        out.append(ln)
    return out


def _common_name(a: str, b: str) -> str:
    """'Yellow-S Line' + 'Yellow-N Line' → 'Yellow Line'."""
    ta, tb = a.split(), b.split()
    if len(ta) == len(tb):
        parts = []
        for x, y in zip(ta, tb):
            if x == y:
                parts.append(x)
            else:
                pre = re.sub(r"[-\s]*[NSEW]B?$|[-\s]*(North|South|East|West)bound$", "", x)
                parts.append(
                    pre if pre == re.sub(r"[-\s]*[NSEW]B?$|[-\s]*(North|South|East|West)bound$", "", y) else x
                )
        return " ".join(parts)
    return a


# ------------------------------------------------------------------ committed projects
def _project_kinematics(cfg: Cfg, proj: dict) -> dict:
    from .runtime import params_from_cfg

    k = proj.get("kinematics", "fitted")
    if k == "fitted":  # the design-mode fit (the project is built to the existing system's standard)
        return params_from_cfg(cfg)
    if isinstance(k, str) and k.startswith("fitted:"):  # another mode's fit, e.g. fitted:light_rail
        fit = json.loads((paths.PROCESSED / "runtime_params.json").read_text())
        return fit["by_mode"][k.split(":", 1)[1]]["params"]
    return {
        "vmax_kmh": k["vmax_kmh"],
        "accel": k["accel"],
        "decel": k.get("decel", k["accel"]),
        "dwell_s": k["dwell_s"],
        "padding": k.get("padding", 1.0),
    }


def _project_stations(cfg: Cfg, proj: dict):
    """Ordered (name, lon, lat, chainage_m) of a project's stations."""
    import geopandas as gpd

    crs = cfg.region["crs_metric"]
    if "stations_geojson" in proj:
        stn = gpd.read_file(paths.resolve(proj["stations_geojson"])).to_crs(crs)
        names = stn[proj.get("station_name_field", "name")].astype(str).str.strip().tolist()
    else:
        df = pd.DataFrame(proj["stations"])
        stn = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=4326).to_crs(crs)
        names = df["name"].astype(str).tolist()
    if "alignment_geojson" in proj:
        from shapely.ops import linemerge, unary_union

        al = gpd.read_file(paths.resolve(proj["alignment_geojson"])).to_crs(crs)
        line = linemerge(unary_union(al.geometry.values))
        if line.geom_type == "MultiLineString":  # keep the longest connected piece
            line = max(line.geoms, key=lambda g: g.length)
        stn["m"] = [line.project(p) for p in stn.geometry]
        stn["name_"] = names
        stn = stn.sort_values("m")
        names = stn["name_"].tolist()
        chain = stn["m"].to_numpy()
    else:  # listed in order; track = crow-fly × the existing system's fitted circuity
        xy = np.column_stack([stn.geometry.x, stn.geometry.y])
        circ = float(proj.get("circuity", _fitted_circuity()))
        chain = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T) * circ)]
    ll = stn.to_crs(4326)
    return names, ll.geometry.x.to_numpy(), ll.geometry.y.to_numpy(), chain


def _fitted_circuity() -> float:
    f = paths.PROCESSED / "runtime_params.json"
    return json.loads(f.read_text()).get("circuity_track_over_crowfly", 1.1) if f.exists() else 1.1


def project_new_line(cfg: Cfg, proj: dict) -> dict:
    """A committed project that is a new line (e.g. the Purple Line)."""
    from .runtime import run_time_s

    names, lon, lat, chain = _project_stations(cfg, proj)
    d = np.diff(chain)
    t = run_time_s(d, **_project_kinematics(cfg, proj))
    pre = proj.get("id_prefix", f"{proj['id']}_")
    stations = [
        {"id": f"{pre}{i:02d}", "name": n, "lon": float(x), "lat": float(y)}
        for i, (n, x, y) in enumerate(zip(names, lon, lat))
    ]
    return {
        "name": f"{proj['name']} (committed)",
        "stations": stations,
        "lines": [
            {
                "id": proj["id"],
                "name": proj["name"],
                "color": proj.get("color", "#7A2D8F"),
                "stations": [s["id"] for s in stations],
                "seg_time_s": [float(x) for x in t],
                "track_m": [float(x) for x in d],
                "headway_peak_min": proj["headway_peak_min"],
                "headway_offpeak_min": proj.get("headway_offpeak_min", proj["headway_peak_min"]),
                "existing": True,
                "mode": proj.get("mode", cfg.design.get("mode", "heavy_rail")),
            }
        ],
    }


def apply_extension(cfg: Cfg, net: dict, proj: dict) -> dict:
    """A committed project that extends existing lines beyond one of their terminals
    (e.g. BART Silicon Valley Phase II beyond Berryessa)."""
    from .runtime import run_time_s

    net = copy.deepcopy(net)
    names, lon, lat, chain = _project_stations(cfg, proj)
    pre = proj.get("id_prefix", f"{proj['id']}_")
    new = [
        {
            "id": f"{pre}{i:02d}",
            "name": n,
            "lon": float(x),
            "lat": float(y),
            "system": proj.get("system", proj["id"]),
        }
        for i, (n, x, y) in enumerate(zip(names, lon, lat))
    ]
    term = proj["from_station"]
    st0 = next((s for s in net["stations"] if s["id"] == term), None)
    if st0 is None:
        raise ValueError(f"project {proj['id']}: from_station {term} is not a station of the network")
    first = haversine_m(st0["lon"], st0["lat"], new[0]["lon"], new[0]["lat"]) * float(
        proj.get("circuity", _fitted_circuity())
    )
    d = np.r_[first, np.diff(chain)]
    t = run_time_s(d, **_project_kinematics(cfg, proj))
    ids = [s["id"] for s in new]
    n_ext = 0
    pat = re.compile(proj["extends_lines"])
    for ln in net["lines"]:
        if not (pat.search(ln["id"]) or pat.search(ln.get("name", ""))):
            continue
        if ln["stations"][-1] == term:
            ln["stations"] += ids
            ln["seg_time_s"] += [float(x) for x in t]
            ln["track_m"] += [float(x) for x in d]
        elif ln["stations"][0] == term:
            ln["stations"] = ids[::-1] + ln["stations"]
            ln["seg_time_s"] = [float(x) for x in t[::-1]] + ln["seg_time_s"]
            ln["track_m"] = [float(x) for x in d[::-1]] + ln["track_m"]
        else:
            continue
        ln.setdefault("extended_by", []).append(proj["id"])
        n_ext += 1
    if n_ext == 0:
        raise ValueError(f"project {proj['id']}: no line ends at {term}")
    net["stations"] += new
    log.info("%s: extended %d lines by %d stations (%.1f km)", proj["id"], n_ext, len(new), d.sum() / 1000)
    return net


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


def build_existing(cfg: Cfg) -> tuple[dict, pd.DataFrame]:
    systems = cfg["networks"]["existing"]["systems"]
    parsed = [parse_system(cfg, s) for s in systems]
    if len(parsed) == 1:
        net, seg = parsed[0]
        if cfg["networks"]["existing"].get("name"):
            net["name"] = cfg["networks"]["existing"]["name"]
        return net, seg
    name = cfg["networks"]["existing"].get("name", cfg.region.get("metro_name", "existing rail"))
    net = merge_networks(name, *[p[0] for p in parsed])
    net["gtfs_service_dates"] = {s["id"]: p[0]["gtfs_service_date"] for s, p in zip(systems, parsed)}
    return net, pd.concat([p[1] for p in parsed], ignore_index=True)


def build_committed(cfg: Cfg, existing: dict) -> dict | None:
    c = cfg["networks"].get("committed") or {}
    if not c.get("projects"):
        return None
    net = existing
    new_lines = []
    for proj in c["projects"]:
        if proj.get("kind", "new_line") == "extension":
            net = apply_extension(cfg, net, proj)
        else:
            new_lines.append(project_new_line(cfg, proj))
    name = c.get("name", f"{cfg.region.get('metro_name')} + committed projects")
    if new_lines:
        return merge_networks(name, net, *new_lines)
    out = copy.deepcopy(net)
    out["name"] = name
    return out


def build_baselines(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "networks"
    out.mkdir(parents=True, exist_ok=True)
    ek, ck = existing_key(cfg), committed_key(cfg)
    if (out / f"{ek}.json").exists() and (ck == ek or (out / f"{ck}.json").exists()) and not force:
        log.info("baselines cached")
        return
    net, seg = build_existing(cfg)
    seg.to_parquet(paths.PROCESSED / "existing_segments.parquet", index=False)
    (out / f"{ek}.json").write_text(json.dumps(net, indent=1))
    # Committed projects use the run-time model fitted to the existing system.
    from .runtime import calibrate_runtime

    calibrate_runtime(cfg, force=force)
    com = build_committed(cfg, net)
    if com is not None:
        (out / f"{ck}.json").write_text(json.dumps(com, indent=1))
    log.info(
        "%s: %d stations, %d lines, %.1f route-km; headways %s",
        ek,
        len(net["stations"]),
        len(net["lines"]),
        seg["track_m"].sum() / 1000,
        {ln["id"]: ln["headway_peak_min"] for ln in net["lines"]},
    )
