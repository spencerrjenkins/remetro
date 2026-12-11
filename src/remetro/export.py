"""Exports: the static web-app data bundle, GTFS feeds of designed networks, and
paper tables/figures.

Web bundle (web/public/data/), all plain JSON so the app is a static site:
  meta.json                 region, scenarios, model summary, provenance
  networks/<name>.json      stations, lines (with geometry), evaluation results
  zones.geojson             block groups: demographics + jobs-within-45-min per network
  universe.json             candidate stations & segments (for the line sketcher)
  optimization.json         algorithm comparison, convergence, Pareto fronts
  validation.json           model fit and out-of-sample checks
"""

from __future__ import annotations

import json
import logging
import zipfile
from datetime import UTC, datetime

import pandas as pd

from . import paths
from .config import Cfg

log = logging.getLogger(__name__)


def _r(x, n=5):
    return round(float(x), n)


# ------------------------------------------------------------------------ networks
def _network_bundle(cfg: Cfg, name: str, net: dict, ev: dict | None, names: dict) -> dict:
    st = {s["id"]: s for s in net["stations"]}
    entries = (ev or {}).get("station_entries", {})
    stations = [
        {
            "id": s["id"],
            "name": names.get(s["id"], s["name"]),
            "lon": _r(s["lon"]),
            "lat": _r(s["lat"]),
            "kind": s.get("kind", "existing" if not s["id"].startswith("C") else "candidate"),
            "entries": round(entries.get(s["id"], 0.0)),
        }
        for s in net["stations"]
    ]
    ev_lines = {ln["id"]: ln for ln in (ev or {}).get("lines", [])}
    lines = []
    for ln in net["lines"]:
        e = ev_lines.get(ln["id"], {})
        lines.append(
            {
                "id": ln["id"],
                "name": ln.get("name", ln["id"]),
                "description": ln.get("description", ""),
                "color": ln.get("color", "#666666"),
                "existing": bool(ln.get("existing", False)),
                "mode": ln.get("mode", "heavy_rail"),
                "stations": ln["stations"],
                "coords": [[_r(st[s]["lon"]), _r(st[s]["lat"])] for s in ln["stations"]],
                "seg_time_s": [round(x, 1) for x in ln.get("seg_time_s", [])],
                "km": round(sum(ln.get("track_m", [])) / 1000, 2),
                "headway_peak_min": ln.get("headway_peak_min"),
                "headway_offpeak_min": ln.get("headway_offpeak_min"),
                "boardings": round(e.get("boardings", 0.0)),
                "peak_hour_max_load": round(e.get("peak_hour_max_load", 0.0)),
                "peak_hour_capacity": round(e.get("peak_hour_capacity", 0.0)),
                "max_vc": e.get("max_vc"),
                "seg_load": e.get("seg_load"),
            }
        )
    summary = {k: v for k, v in (ev or {}).items() if k not in ("station_entries", "lines")}
    return {
        "name": name,
        "title": net.get("name", name),
        "design": net.get("design"),
        "stations": stations,
        "lines": lines,
        "transfer_links": net.get("transfer_links", []),
        "summary": summary,
    }


def _zones_geojson(cfg: Cfg, nets: list[str]) -> dict:
    import geopandas as gpd

    shp = gpd.read_parquet(paths.PROCESSED / "zone_shapes.parquet")
    z = pd.read_parquet(paths.PROCESSED / "zones.parquet")
    z = z[z["design_area"]]
    acc_f = paths.OUTPUTS / "evaluation" / "access_by_zone.parquet"
    acc = pd.read_parquet(acc_f).set_index("bg") if acc_f.exists() else pd.DataFrame()
    shp = shp.merge(
        z[
            [
                "bg",
                "pop",
                "jobs",
                "area_km2",
                "share_low_income",
                "share_minority",
                "share_zero_vehicle",
                "median_hh_income",
            ]
        ],
        on="bg",
    )
    feats = []
    for r in shp.itertuples():
        props = {
            "bg": r.bg,
            "pop": int(r.pop),
            "jobs": int(r.jobs),
            "area": _r(r.area_km2, 3),
            "low_inc": _r(r.share_low_income, 3),
            "minority": _r(r.share_minority, 3),
            "zero_veh": _r(r.share_zero_vehicle, 3),
            "income": None if pd.isna(r.median_hh_income) else int(r.median_hh_income),
        }
        for n in nets:
            c = f"{n}_45"
            if c in acc.columns and r.bg in acc.index:
                props[f"acc45_{n}"] = int(acc.at[r.bg, c])
        geom = r.geometry.__geo_interface__
        feats.append({"type": "Feature", "properties": props, "geometry": _round_geom(geom)})
    return {"type": "FeatureCollection", "features": feats}


def _round_geom(g: dict, n: int = 5) -> dict:
    def rnd(c):
        if isinstance(c[0], (float, int)):
            return [round(c[0], n), round(c[1], n)]
        return [rnd(x) for x in c]

    return {"type": g["type"], "coordinates": rnd(g["coordinates"])}


def _universe(names: dict) -> dict:
    u = paths.PROCESSED / "universe"
    st = pd.read_parquet(u / "stations.parquet")
    e = pd.read_parquet(u / "edges.parquet")
    p = _cost_params()
    rate = {a: p["per_km_musd"][a]["p50"] for a in ("tunnel", "elevated", "at_grade")}
    return {
        "stations": [
            {"id": r.id, "name": names.get(r.id, r.name), "lon": _r(r.lon), "lat": _r(r.lat), "kind": r.kind}
            for r in st.itertuples()
        ],
        "edges": [
            {
                "u": int(r.u),
                "v": int(r.v),
                "km": round(r.track_m / 1000, 3),
                "time_s": round(r.time_s, 1),
                "align": r.align,
                "existing": bool(r.existing),
                "water_km": round(r.water_m / 1000, 3),
            }
            for r in e.itertuples()
        ],
        "unit_cost_musd_per_km": rate,
        "water_premium_musd_per_km": p["water_premium_musd_per_km"]["p50"],
    }


def _cost_params() -> dict:
    from .cost import load_params

    return load_params()


# ------------------------------------------------------------------------- GTFS
def network_to_gtfs(net: dict, out: zipfile.ZipFile, service_date: str = "20270105") -> None:
    """Frequency-based GTFS (stop_times + frequencies.txt) for a designed network.

    Lets designs be loaded into OpenTripPlanner / r5 / r5py for independent checks.
    """
    w = lambda name, df: out.writestr(name, df.to_csv(index=False))  # noqa: E731
    w(
        "agency.txt",
        pd.DataFrame(
            [
                {
                    "agency_id": "REMETRO",
                    "agency_name": "remetro design (hypothetical)",
                    "agency_url": "https://github.com/",
                    "agency_timezone": "America/New_York",
                }
            ]
        ),
    )
    w(
        "stops.txt",
        pd.DataFrame(
            [
                {"stop_id": s["id"], "stop_name": s["name"], "stop_lat": s["lat"], "stop_lon": s["lon"]}
                for s in net["stations"]
            ]
        ),
    )
    w(
        "calendar.txt",
        pd.DataFrame(
            [
                {
                    "service_id": "WKDY",
                    "monday": 1,
                    "tuesday": 1,
                    "wednesday": 1,
                    "thursday": 1,
                    "friday": 1,
                    "saturday": 0,
                    "sunday": 0,
                    "start_date": service_date,
                    "end_date": "20271231",
                }
            ]
        ),
    )
    routes, trips, times, freqs = [], [], [], []
    for ln in net["lines"]:
        routes.append(
            {
                "route_id": ln["id"],
                "agency_id": "REMETRO",
                "route_short_name": ln["id"],
                "route_long_name": ln.get("name", ln["id"]),
                "route_type": 1,
                "route_color": ln.get("color", "#666666").lstrip("#"),
            }
        )
        seg = ln.get("seg_time_s") or [120.0] * (len(ln["stations"]) - 1)
        for direction, (stops, segs) in enumerate([(ln["stations"], seg), (ln["stations"][::-1], seg[::-1])]):
            tid = f"{ln['id']}_{direction}"
            trips.append(
                {"route_id": ln["id"], "service_id": "WKDY", "trip_id": tid, "direction_id": direction}
            )
            t = 0.0
            for i, s in enumerate(stops):
                hh = int(5 * 3600 + t)
                ts = f"{hh // 3600:02d}:{hh % 3600 // 60:02d}:{hh % 60:02d}"
                times.append(
                    {
                        "trip_id": tid,
                        "arrival_time": ts,
                        "departure_time": ts,
                        "stop_id": s,
                        "stop_sequence": i + 1,
                        "timepoint": 0,
                    }
                )
                if i < len(segs):
                    t += segs[i]
            for start, end, hw in (
                ("05:00:00", "07:00:00", ln.get("headway_offpeak_min") or 10),
                ("07:00:00", "10:00:00", ln.get("headway_peak_min") or 6),
                ("10:00:00", "16:00:00", ln.get("headway_offpeak_min") or 10),
                ("16:00:00", "19:00:00", ln.get("headway_peak_min") or 6),
                ("19:00:00", "24:00:00", ln.get("headway_offpeak_min") or 10),
            ):
                freqs.append(
                    {
                        "trip_id": tid,
                        "start_time": start,
                        "end_time": end,
                        "headway_secs": int(round(hw * 60)),
                        "exact_times": 0,
                    }
                )
    w("routes.txt", pd.DataFrame(routes))
    w("trips.txt", pd.DataFrame(trips))
    w("stop_times.txt", pd.DataFrame(times))
    w("frequencies.txt", pd.DataFrame(freqs))


# --------------------------------------------------------------------------- main
def export_all(cfg: Cfg, force: bool = False) -> None:
    from .naming import station_names

    names = station_names(cfg)
    web = paths.WEB_DATA
    (web / "networks").mkdir(parents=True, exist_ok=True)
    nets: dict[str, dict] = {}
    for f in sorted((paths.PROCESSED / "networks").glob("*.json")) + sorted(
        (paths.OUTPUTS / "networks").glob("*.json")
    ):
        nets[f.stem] = json.loads(f.read_text())
    index = []
    for name, net in nets.items():
        evf = paths.OUTPUTS / "evaluation" / f"{name}.json"
        ev = json.loads(evf.read_text()) if evf.exists() else None
        b = _network_bundle(cfg, name, net, ev, names)
        (web / "networks" / f"{name}.json").write_text(json.dumps(b, separators=(",", ":")))
        s = b["summary"]
        index.append(
            {
                "id": name,
                "title": b["title"],
                "kind": "baseline"
                if name in ("wmata", "wmata_purple")
                else ("greenfield" if name.startswith("greenfield") else "expansion"),
                "weekday_trips": s.get("weekday_trips"),
                "capex_p50_musd": s.get("cost", {}).get("capex_p50_musd"),
                "route_km": s.get("cost", {}).get("route_km"),
                "user_benefit_musd_yr": s.get("user_benefit", {}).get("musd_per_year"),
                "capex_full_replacement_musd": s.get("cost", {}).get("capex_full_replacement_musd"),
                "om_musd_yr": s.get("cost", {}).get("om_musd_per_year"),
                "jobs_45_all": s.get("accessibility", {}).get("jobs_45min", {}).get("all"),
                "incremental": s.get("incremental"),
            }
        )
        gz = paths.OUTPUTS / "gtfs"
        gz.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(gz / f"{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            network_to_gtfs(
                {**net, "stations": [{**s, "name": names.get(s["id"], s["name"])} for s in net["stations"]]},
                z,
            )
    (web / "zones.geojson").write_text(json.dumps(_zones_geojson(cfg, list(nets)), separators=(",", ":")))
    (web / "universe.json").write_text(json.dumps(_universe(names), separators=(",", ":")))
    opt = {}
    for f in ("comparison.json", "pareto.json"):
        p = paths.OUTPUTS / "optimization" / f
        if p.exists():
            opt[f.removesuffix(".json")] = json.loads(p.read_text())
    runs_f = paths.OUTPUTS / "optimization" / "runs.parquet"
    if runs_f.exists():
        runs = pd.read_parquet(runs_f)
        opt["runs"] = (
            runs.drop(columns=["best", "front"], errors="ignore")
            .assign(curve=lambda d: d["curve"].map(lambda c: json.loads(c) if isinstance(c, str) else c))
            .to_dict("records")
        )
    (web / "optimization.json").write_text(json.dumps(opt, separators=(",", ":"), default=float))
    val = {}
    for f in ("choice_model.json", "runtime_fit.json", "alignment_classifier.json"):
        p = paths.OUTPUTS / "validation" / f
        if p.exists():
            val[f.removesuffix(".json")] = json.loads(p.read_text())
    vdir = paths.OUTPUTS / "validation"
    sv = vdir / "station_entries.csv"
    if sv.exists():
        val["station_entries"] = pd.read_csv(sv).to_dict("records")
    if (vdir / "od_2015.json").exists():
        val["od_2015"] = json.loads((vdir / "od_2015.json").read_text())
        pairs = pd.read_csv(vdir / "od_2015_pairs.csv")
        bands = [0, 10, 15, 20, 30, 40, 60, 1e9]
        pairs["band"] = pd.cut(pairs["rail_time_min"], bands, labels=False, right=True)
        g = pairs.groupby("band")[["observed_share", "model_share"]].sum()
        val["od_2015"]["bands"] = [
            {
                "label": (f"{bands[i]}–{bands[i + 1]:.0f} min" if bands[i + 1] < 1e8 else f"{bands[i]}+ min"),
                "observed": float(g["observed_share"].get(i, 0.0)),
                "model": float(g["model_share"].get(i, 0.0)),
            }
            for i in range(len(bands) - 1)
        ]
        val["od_2015"]["top_pairs"] = pairs.head(200).round(6).to_dict("records")
    if (vdir / "choice_set_selection.csv").exists():
        val["choice_set"] = pd.read_csv(vdir / "choice_set_selection.csv").to_dict("records")
    if (vdir / "sensitivity.csv").exists():
        val["sensitivity"] = pd.read_csv(vdir / "sensitivity.csv").to_dict("records")
    bdir = paths.OUTPUTS / "benchmarks"
    if (bdir / "utrp_summary.csv").exists():
        val["benchmarks"] = pd.read_csv(bdir / "utrp_summary.csv").to_dict("records")
    (web / "validation.json").write_text(json.dumps(val, separators=(",", ":"), default=float))
    choice = json.loads((paths.PROCESSED / "choice_params.json").read_text())
    meta = {
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "region": {"id": cfg.region["id"], "name": cfg.region.get("name", cfg.region["id"])},
        "networks": index,
        "model": {
            "beta": choice["beta"],
            "beta_sd": choice["beta_boot_sd"],
            "scale_trips": choice["scale_trips"],
            "fit": choice["fit"],
        },
        "assumptions": {
            "walk_speed_kmh": cfg.access["walk_speed_kmh"],
            "transfer_penalty_min": 10,
            "train_capacity_pax": cfg.service["train_capacity_pax"],
            "peak_hour_share": cfg.service["peak_hour_share"],
            "discount_rate": cfg.economics["discount_rate"],
        },
        "sources": _sources(),
    }
    (web / "meta.json").write_text(json.dumps(meta, indent=1, default=float))
    from .figures import make_figures

    make_figures(cfg)
    from .report import write_numbers

    write_numbers(cfg)
    log.info("exported %d networks to %s", len(nets), web)


def _sources() -> list[dict]:
    m = paths.MANIFEST
    if not m.exists():
        return []
    d = json.loads(m.read_text())
    items = d.get("files", d) if isinstance(d, dict) else d
    out = []
    seen = set()
    for _k, v in items.items() if isinstance(items, dict) else enumerate(items):
        lic = v.get("license") or v.get("license")
        desc = v.get("description", "")
        key = (desc.split(":")[0], lic)
        if key in seen:
            continue
        seen.add(key)
        out.append({"description": desc, "license": lic, "url": v.get("url")})
    return out
