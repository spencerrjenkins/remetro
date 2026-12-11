"""One-at-a-time sensitivity analysis of every flagged ASSUMPTION.

For each perturbed case the *whole* behavioural chain is re-run, not just the last
step:
  access tables (if access parameters change) → baseline GC → re-estimated choice
  coefficients (same MLE as `choice.py`, without bootstrap) → re-fitted scale κ →
  objective for every scenario network (baseline, expansions, greenfield).
So a different transfer penalty, for example, is met by a correspondingly
re-estimated β_gc, as an analyst would have to do.  Cost-only cases reuse the
behavioural model.

The question asked is whether the *conclusions* are robust: the ranking of designs,
the sign and rough size of each design's gain over its baseline, and the
greenfield-vs-Metrorail comparison.  Output: outputs/validation/sensitivity.csv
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
from .config import Cfg
from .model import ChoiceParams, Universe
from .network.skim import Weights

log = logging.getLogger(__name__)


def _cases(cfg: Cfg) -> list[dict]:
    a = cfg.access
    return [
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
        {"case": "no_worksite_supplement", "supplement": None},
        {"case": "worksite_supplement_incl_low_conf", "supplement": "low"},
        {"case": "scale_target=FY2019 (610k)", "scale_target": 610_000},
        {"case": "station_choice_set_k=2", "cfg": {"access.k_active": 2}},
        {"case": "unit_costs=P80", "cost": "p80"},
    ]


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
    from .choice import Estimator, _wmata_reference
    from .cost import CostModel, load_params
    from .network.candidates import compute_access

    out = paths.OUTPUTS / "validation" / "sensitivity.csv"
    if out.exists() and not force:
        return pd.read_csv(out)
    nets = _networks()
    tracts = pd.read_parquet(paths.PROCESSED / "tract_modes.parquet")
    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    target = (_wmata_reference() or {}).get("weekday_entries", 1.0)
    base_params = ChoiceParams.load()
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
        behavioural = any(k in case for k in ("access", "weights", "supplement", "cfg"))
        if behavioural:
            gc = U.od_gc(U.compile_json(nets["wmata"]))
            est = Estimator(U, gc, tracts)
            beta = est.fit(x0=base_params.beta.copy())
            kappa = target / float(U.flow @ U.rail_prob(gc, beta))
            params = ChoiceParams(beta, kappa)
        else:
            params = ChoiceParams(base_params.beta.copy(), base_params.scale_trips)
            if "scale_target" in case:
                params.scale_trips *= case["scale_target"] / target
        cp = load_params()
        if case.get("cost") == "p80":
            for grp in ("per_km_musd", "water_premium_musd_per_km", "car_musd"):
                node = cp[grp]
                if "p50" in node:
                    node["p50"] = node["p80"]
                else:
                    for v in node.values():
                        v["p50"] = v["p80"]
        for name, nj in nets.items():
            net = U.compile_json(nj)
            trips, low = U.trips_fast(net, params)
            greenfield = name in ("wmata",) or name.startswith("greenfield")
            capex = CostModel(U, cp, sunk_existing=not greenfield).capex(net)
            rows.append(
                {
                    "case": case["case"],
                    "network": name,
                    "weekday_trips": trips,
                    "low_wage_trips": low,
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
    (paths.OUTPUTS / "validation" / "sensitivity.json").write_text(json.dumps(summarise(df), indent=1))
    return df


def summarise(df: pd.DataFrame) -> dict:
    """Robustness of conclusions: design ranking and gains vs baseline, per case."""
    base = df[df["case"] == "base"].set_index("network")["weekday_trips"]
    res = {}
    for case, g in df.groupby("case", sort=False):
        t = g.set_index("network")["weekday_trips"]
        r = {
            "spearman_rank_vs_base": float(stats.spearmanr(base.reindex(t.index), t).statistic)
            if len(t) > 2
            else None
        }
        if "wmata_purple" in t:
            for n in t.index:
                if n.startswith("expansion"):
                    r[f"{n}_gain"] = float(t[n] - t["wmata_purple"])
                    r[f"{n}_gain_base"] = float(base.get(n, np.nan) - base.get("wmata_purple", np.nan))
        if "greenfield" in t and "wmata" in t:
            r["greenfield_over_wmata"] = float(t["greenfield"] / t["wmata"])
        res[case] = r
    return res
