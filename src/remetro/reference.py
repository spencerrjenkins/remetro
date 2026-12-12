"""Derive model parameters from the sourced reference data (reproducibly, not by hand).

Inputs (every value tied to a fetched URL; see data/reference/README.md):
  data/reference/capital_costs_reference.csv        Transit Costs Project + US agency project
                                                    costs (2025 $), shared by all US regions
  data/reference/<region>/operations_reference.yaml the region's ridership, NTD O&M and rolling
                                                    stock; its ``model_targets`` block states the
                                                    values the model uses (same schema everywhere)

Outputs (data/reference/<region>/):
  cost_params.yaml              unit costs used by remetro.cost (with provenance)
  calibration_targets.yaml      ridership scale target used by remetro.choice

Modes other than the design mode that are part of the existing network are priced by
their own reference class in every alignment cell with ≥2 distinct projects, else by the
design mode's value for that alignment (``per_km_musd_by_mode``).

Reference-class unit costs (Flyvbjerg 2006 'reference class forecasting'):
  US heavy-rail projects grouped by dominant alignment (≥80% of route-km in that
  class).  TCP per-km costs are *all-in* (civil, stations, systems, soft costs; rolling
  stock excluded), so the model adds rolling stock only — no separate station or
  soft-cost markup (that would double count).  The P50 is the median of the US class
  excluding New York City (whose costs the TCP attributes to NYC-specific labor,
  procurement and station over-design; Goldwyn et al. 2023); the P80/P50 ratio is
  taken from the log-dispersion of the *full* US class so the uncertainty band keeps
  the NYC tail.  A 'us_all' sensitivity uses the full class medians.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd
import yaml

from . import paths
from .config import design_mode

log = logging.getLogger(__name__)
Z80 = 0.8416


# Alignment class for reference projects whose composition is missing in the dataset
# (documented in docs/DATA.md; descriptions from the projects' FTA/agency profiles).
CLASS_OVERRIDES = {
    "HART": "elevated",  # Honolulu Skyline: fully elevated guideway
    "Silver Line": "at_grade",  # Dulles corridor median running, short aerial/tunnel sections
    "BART Silicon Valley Phase I": "at_grade",  # Berryessa: at-grade / trench on former UP ROW
}


def _class_of(r) -> str | None:
    for k, v in CLASS_OVERRIDES.items():
        if str(r["project"]).startswith(k):
            return v
    L = r["length_km"]
    if not L or not np.isfinite(L) or L <= 0:
        return None
    t = (r["tunnel_km"] if np.isfinite(r["tunnel_km"]) else 0) / L
    e = (r["elevated_km"] if np.isfinite(r["elevated_km"]) else 0) / L
    g = (r["at_grade_km"] if np.isfinite(r["at_grade_km"]) else 0) / L
    if t + e + g < 0.5:  # composition unknown
        return None
    if t >= 0.8:
        return "tunnel"
    if e >= 0.5:
        return "elevated"
    if t < 0.2:
        return "at_grade"
    return None


REF_MODE = {
    "heavy_rail": "heavy_rail",
    "light_rail": "light_rail",
    "commuter_rail": "commuter",
    "people_mover": "people_mover",
}


def unit_costs(mode: str = "heavy_rail") -> dict:
    d = pd.read_csv(paths.REFERENCE_SHARED / "capital_costs_reference.csv")
    yr = pd.to_numeric(d["year_start"], errors="coerce")
    hr = d[
        (d["country"] == "US")
        & (d["mode"] == REF_MODE.get(mode, mode))
        & d["cost_2025_musd_per_km"].notna()
        & (yr >= 2000)
    ].copy()
    # prefer TCP rows (rolling stock excluded by convention); fall back to agency rows only
    # for classes TCP lacks
    hr["is_tcp"] = hr["data_source"].str.contains("Transit Costs Project")
    hr["cls"] = hr.apply(_class_of, axis=1)
    hr["nyc"] = hr["city"].str.contains("New York")
    hr["family"] = hr["project"].str.split(" - ").str[0].str.strip()
    out, used = {}, {}
    for cls in ("tunnel", "elevated", "at_grade"):
        g = hr[(hr["cls"] == cls) & hr["is_tcp"]]
        if len(g) < 2:
            g = hr[hr["cls"] == cls]
        if mode != "heavy_rail" and g["family"].nunique() < 2:
            continue  # too thin: the caller falls back to the design mode's value
        v_all = g["cost_2025_musd_per_km"].to_numpy()
        v = g.loc[~g["nyc"], "cost_2025_musd_per_km"].to_numpy()
        p50 = float(np.median(v if len(v) else v_all))
        sigma = float(np.std(np.log(v_all), ddof=1)) if len(v_all) > 2 else 0.5
        sigma = max(sigma, 0.35)  # floor: AACE Class 5 accuracy (−50%/+100%) implies σ ≳ 0.35-0.4
        out[cls] = {
            "p50": round(p50, 1),
            "p80": round(p50 * float(np.exp(Z80 * sigma)), 1),
            "p50_us_all": round(float(np.median(v_all)), 1),
            "log_sd": round(sigma, 3),
            "n": int(len(v_all)),
            "n_excl_nyc": int(len(v)),
            "n_projects": int(g["family"].nunique()),
        }
        used[cls] = g[
            [
                "project",
                "city",
                "length_km",
                "tunnel_km",
                "elevated_km",
                "cost_2025_musd_per_km",
                "data_source",
            ]
        ].to_dict("records")
    return {"per_km_musd": out, "reference_projects": used}


def build_reference_params(cfg=None, force: bool = False) -> None:
    cp = paths.REFERENCE / "cost_params.yaml"
    ct = paths.REFERENCE / "calibration_targets.yaml"
    if cp.exists() and ct.exists() and not force:
        return
    ops = yaml.safe_load((paths.REFERENCE / "operations_reference.yaml").read_text())
    mt = ops["model_targets"]
    op = mt["operations"]["default"]
    # unit costs of the design mode; alignment cells with <2 projects take heavy rail's
    dm = design_mode(cfg) if cfg is not None else "heavy_rail"
    uc = unit_costs(dm)
    if dm != "heavy_rail":
        hr = unit_costs("heavy_rail")
        for c in ("tunnel", "elevated", "at_grade"):
            if c not in uc["per_km_musd"]:
                uc["per_km_musd"][c] = {**hr["per_km_musd"][c], "borrowed_from": "heavy_rail"}
                uc["reference_projects"][c] = hr["reference_projects"][c]
    pk = {c: uc["per_km_musd"][c] for c in ("tunnel", "elevated", "at_grade")}
    params = {
        "currency_year": 2025,
        "source": "derived by remetro.reference from data/reference/capital_costs_reference.csv (TCP CC BY-NC 4.0 + agency docs) and operations_reference.yaml",
        "per_km_musd": {c: {"p50": pk[c]["p50"], "p80": pk[c]["p80"]} for c in pk},
        "per_km_detail": pk,
        # TCP per-km costs include stations, systems and soft costs → no separate markups
        "per_station_musd": {c: {"p50": 0.0, "p80": 0.0} for c in pk},
        "soft_cost_share": 0.0,
        # ASSUMPTION: underwater segments cost the tunnel rate + 50% (immersed-tube / TBM under river);
        # no US reference project isolates this; sensitivity ±50%.
        "water_premium_musd_per_km": {
            "p50": round(0.5 * pk["tunnel"]["p50"], 1),
            "p80": round(0.5 * pk["tunnel"]["p80"], 1),
        },
        # design-mode rolling stock and O&M (operations_reference.yaml → model_targets)
        "car_musd": dict(op["car_musd"]),
        "cars_per_train": op["cars_per_train"],
        "spare_ratio": op.get("spare_ratio", 0.20),
        # Flyvbjerg, Holm & Buhl (2002) Table 1: rail cost overrun mean 44.7% (n=58); used as a
        # reported adjustment, never inside the optimizer.
        "optimism_bias": {"p50": 0.447, "p80": 0.447 * 1.4},
        "om_usd_per_vehicle_revenue_hour": op["om_usd_per_vehicle_revenue_hour"],
        # The fleet model assumes full-length trains at all hours; CostModel scales modeled
        # VRH so that the existing network reproduces the NTD total.
        "vrh_target_existing_network": op.get("vrh_target_existing_network"),
        "service_hours": {
            "weekday_peak": 6,
            "weekday_offpeak": 13,
            "weekdays": 255,
            "weekend_days": 110,
            "weekend_hours": 18,
        },
        "discount_rate": 0.07,
        "discount_rate_sensitivity": 0.031,
        "reference_projects": uc["reference_projects"],
    }
    # Other modes of the existing network: own fleet/O&M parameters and capital classes.
    modes = mt["operations"].get("modes") or {}
    if modes:
        params["modes"] = {m: dict(v) for m, v in modes.items()}
        by_mode, detail = {}, {}
        for m in modes:
            u = unit_costs(m)["per_km_musd"]
            by_mode[m] = {
                c: ({"p50": u[c]["p50"], "p80": u[c]["p80"]} if c in u else dict(params["per_km_musd"][c]))
                for c in ("tunnel", "elevated", "at_grade")
            }
            detail[m] = {
                c: (u[c] if c in u else "design-mode value (class has <2 projects)") for c in by_mode[m]
            }
        params["per_km_musd_by_mode"] = by_mode
        params["per_km_by_mode_detail"] = detail
    cp.write_text(yaml.safe_dump(params, sort_keys=False, allow_unicode=True))
    targets = {"rail_weekday": dict(mt["ridership"])}
    if mt.get("boardings_per_entry"):
        targets["boardings_per_entry"] = dict(mt["boardings_per_entry"])
    ct.write_text(yaml.safe_dump(targets, sort_keys=False))
    log.info("unit costs (M$/km, P50/P80): %s", {c: (pk[c]["p50"], pk[c]["p80"]) for c in pk})


def _walk(d, prefix=""):
    if isinstance(d, dict):
        for k, v in d.items():
            yield from _walk(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, d
