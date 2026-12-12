"""One-at-a-time sensitivity analysis of every flagged ASSUMPTION.

For each perturbed case the *whole* behavioral chain is re-run, not just the last
step:
  access tables (if access parameters change) → baseline GC → re-estimated choice
  coefficients (same MLE as `choice.py`, without bootstrap) → re-fitted scale κ →
  objective for every scenario network (baseline, expansions, greenfield).
So a different transfer penalty, for example, is met by a correspondingly
re-estimated β_gc, as an analyst would have to do.  Cost-only cases reuse the
behavioral model.

The question asked is whether the *conclusions* are robust: the ranking of designs,
the sign and rough size of each design's gain over its baseline, and the
greenfield-vs-existing comparison.  Output: outputs/<region>/validation/sensitivity.csv
and sensitivity.json.
"""

from __future__ import annotations

import json
import logging
import time

import numpy as np
import pandas as pd
from scipy import stats

from . import paths
from .config import Cfg, network_mode
from .model import ChoiceParams, Universe
from .network.skim import Weights

log = logging.getLogger(__name__)


def _cases(cfg: Cfg) -> list[dict]:
    """The one-at-a-time cases.  Region-dependent: worksite-supplement cases only where a
    supplement is configured; the alternative ridership target from
    ``sensitivity.scale_target_alt``; feeder ranges from the profile, minus the chosen one."""
    from .network.candidates import feeder_max_km

    a = cfg.access
    cases = [
        {"case": "base"},
        {"case": "transfer_penalty=5", "weights": {"transfer_penalty": 5.0}},
        {"case": "transfer_penalty=15", "weights": {"transfer_penalty": 15.0}},
        {"case": "wait_weight=1.5", "weights": {"w_wait": 1.5}},
        {"case": "walk_circuity=1.15", "access": {"walk_circuity": 1.15}},
        {"case": "walk_circuity=1.45", "access": {"walk_circuity": 1.45}},
        {
            "case": "feeder_penalties×0.5",
            "access": {
                "feeder_penalty_origin_min": a["feeder_penalty_origin_min"] * 0.5,
                "feeder_penalty_dest_min": a["feeder_penalty_dest_min"] * 0.5,
            },
        },
        {
            "case": "feeder_penalties×1.5",
            "access": {
                "feeder_penalty_origin_min": a["feeder_penalty_origin_min"] * 1.5,
                "feeder_penalty_dest_min": a["feeder_penalty_dest_min"] * 1.5,
            },
        },
    ]
    if cfg.data.get("worksite_supplement"):
        cases += [
            {"case": "no_worksite_supplement", "supplement": None},
            {"case": "worksite_supplement_incl_low_conf", "supplement": "low"},
        ]
    alt = (cfg.get("sensitivity") or {}).get("scale_target_alt")
    if alt:
        cases.append({"case": f"scale_target={alt['label']}", "scale_target": float(alt["value"])})
    cases += [
        {"case": "station_choice_set_k=2", "cfg": {"access.k_active": 2}},
        {"case": "trip_length_calibrated", "cfg": {"choice.tld_n_eff": 200_000}},
    ]
    chosen = feeder_max_km(cfg)
    for km in a.get("feeder_profile_km", [15, 25, 40, 60]):
        if abs(float(km) - chosen) > 1e-9:
            cases.append({"case": f"feeder_max_km={float(km):g}", "access": {"feeder_max_km": float(km)}})
    cases.append({"case": "unit_costs=P80", "cost": "p80"})
    return cases


def _networks() -> dict[str, dict]:
    nets = {}
    for d in (paths.PROCESSED / "networks", paths.OUTPUTS / "networks"):
        if d.exists():
            for f in sorted(d.glob("*.json")):
                nets[f.stem] = json.loads(f.read_text())
    return nets


def _od_variant(cfg: Cfg, supplement: str | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Re-aggregate demand with a different worksite-supplement setting (in memory)."""
    from .demand import read_lodes_od, supplement_worksites

    zones = pd.read_parquet(paths.PROCESSED / "zones.parquet")
    zones["jobs"] = zones.get("jobs_lodes", zones["jobs"])
    idx = pd.Series(np.arange(len(zones), dtype=np.int32), index=zones["bg"])
    od = read_lodes_od(cfg)
    od["o"] = od["h_geocode"].str.slice(0, 12).map(idx)
    od["d"] = od["w_geocode"].str.slice(0, 12).map(idx)
    od = od.dropna(subset=["o", "d"])
    agg = (
        od.groupby(["o", "d"], sort=True)
        .agg(jobs=("S000", "sum"), jobs_lowwage=("SE01", "sum"))
        .reset_index()
    )
    agg[["o", "d"]] = agg[["o", "d"]].astype(np.int32)
    if supplement is not None:
        agg, _ = supplement_worksites(
            cfg.override("data.worksite_supplement_min_confidence", supplement), zones, agg, write=False
        )
    else:
        zones["jobs_supplement"] = 0.0
    agg[["jobs", "jobs_lowwage"]] = agg[["jobs", "jobs_lowwage"]].astype(np.float32)
    return agg, zones


def run_sensitivity(cfg: Cfg, force: bool = False) -> pd.DataFrame:
    from .choice import Estimator, ridership_reference
    from .config import existing_key, is_replacement
    from .cost import CostModel, load_params
    from .network.candidates import compute_access

    out = paths.OUTPUTS / "validation" / "sensitivity.csv"
    if out.exists() and not force:
        return pd.read_csv(out)
    nets = _networks()
    from .choice import rail_tracts

    tracts = rail_tracts(cfg)
    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    ek = existing_key(cfg)
    target = (ridership_reference() or {}).get("weekday_entries", 1.0)
    base_params = ChoiceParams.load()
    econ = cfg.get("economics", {})
    vot = float(econ.get("value_of_time_usd_per_hour", 20.10))
    days = float(econ.get("annualization_factor", 300))
    rows = []
    for case in _cases(cfg):
        t0 = time.perf_counter()
        c = cfg
        for k, v in case.get("access", {}).items():
            c = c.override(f"access.{k}", v)
        for k, v in case.get("cfg", {}).items():
            c = c.override(k, v)
        w = Weights(
            wait_cap=c.service["wait_cap_min"],
            transfer_walk=c.service["transfer_walk_min"],
            **case.get("weights", {}),
        )
        od = zones = None
        if "supplement" in case:
            od, zones = _od_variant(c, case["supplement"])
        access = compute_access(c, st, int(c.access.get("k_universe", 32))) if "access" in case else None
        U = Universe(c, w, access=access, od=od, zones=zones)
        behavioral = any(k in case for k in ("access", "weights", "supplement", "cfg"))
        if (
            behavioral
            and "choice.tld_n_eff" in case.get("cfg", {})
            and not ((c.get("validation") or {}).get("od"))
        ):
            log.info("sensitivity %s skipped: no observed OD for the trip-length moment", case["case"])
            continue
        if behavioral:
            gc = U.od_gc(U.compile_json(nets[ek]))
            est = Estimator(U, gc, tracts)
            n_eff = float(c.get("choice", {}).get("tld_n_eff", 0) or 0)
            if n_eff > 0:  # trip-length-calibrated variant (docs/VALIDATION.md §5)
                from .odvalidation import tld_moment

                band, q = tld_moment(U, U.compile_json(nets[ek]))
                est.set_tld(band[est.mask], q, n_eff)
            beta = est.fit(x0=base_params.beta.copy())
            kappa = target / float(U.flow @ U.rail_prob(gc, beta))
            params = ChoiceParams(beta, kappa)
        else:
            params = ChoiceParams(base_params.beta.copy(), base_params.scale_trips)
            if "scale_target" in case:
                params.scale_trips *= case["scale_target"] / target
        cp = load_params()
        if case.get("cost") == "p80":

            def _p80(node):
                if isinstance(node, dict):
                    if "p50" in node and "p80" in node:
                        node["p50"] = node["p80"]
                    for v in node.values():
                        _p80(v)

            for grp in (
                "per_km_musd",
                "water_premium_musd_per_km",
                "car_musd",
                "per_km_musd_by_mode",
                "modes",
            ):
                if grp in cp:
                    _p80(cp[grp])
        for name, nj in nets.items():
            Um = U.for_mode(network_mode(cfg, nj))
            net = Um.compile_json(nj)
            ob = Um.objective_fast(net, params)
            trips, low = ob.trips, ob.low_wage
            capex = CostModel(Um, cp, sunk_existing=not is_replacement(cfg, name)).capex(net)
            rows.append(
                {
                    "case": case["case"],
                    "network": name,
                    "weekday_trips": trips,
                    "low_wage_trips": low,
                    "user_benefit_musd_yr": ob.surplus_hours * vot * days / 1e6,
                    "capex_musd": capex,
                    "beta_gc": float(params.beta[1]),
                    "kappa": params.scale_trips,
                }
            )
        log.info(
            "sensitivity %-34s done in %.1fs (β_gc %.4f, κ %.2f)",
            case["case"],
            time.perf_counter() - t0,
            params.beta[1],
            params.scale_trips,
        )
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    (paths.OUTPUTS / "validation" / "sensitivity.json").write_text(json.dumps(summarize(df, cfg), indent=1))
    return df


def summarize(df: pd.DataFrame, cfg: Cfg) -> dict:
    """Robustness of conclusions per case: design ranking and gains over the comparator,
    for both the primary measure (annual user benefit) and weekday trips."""
    from .config import comparator, existing_key

    ek = existing_key(cfg)
    res = {}
    measures = [m for m in ("user_benefit_musd_yr", "weekday_trips") if m in df]
    for case, g in df.groupby("case", sort=False):
        r: dict = {}
        for m in measures:
            base = df[df["case"] == "base"].set_index("network")[m]
            t = g.set_index("network")[m]
            tag = "benefit" if m.startswith("user") else "trips"
            r[f"spearman_rank_vs_base_{tag}"] = (
                float(stats.spearmanr(base.reindex(t.index), t).statistic) if len(t) > 2 else None
            )
            for n in t.index:
                cmp_ = comparator(cfg, n) if n.startswith("expansion") else None
                if cmp_ and cmp_ in t:
                    r[f"{n}_{tag}_gain"] = float(t[n] - t[cmp_])
                    r[f"{n}_{tag}_gain_base"] = float(base.get(n, np.nan) - base.get(cmp_, np.nan))
            if "greenfield" in t and ek in t:
                r[f"greenfield_over_{ek}_{tag}"] = float(t["greenfield"] / t[ek])
        res[case] = r
    return res
