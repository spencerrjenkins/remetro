"""Generate ``outputs/<region>/tables/numbers.tex``: every number quoted in the paper, as LaTeX macros.

The paper never contains a hand-typed result; re-running the pipeline and
``remetro export`` updates every figure in the text.
"""

from __future__ import annotations

import json
import logging
import re

import pandas as pd
import yaml

from . import paths
from .config import Cfg

log = logging.getLogger(__name__)
ALGO = {
    "random": "random search",
    "greedy": "greedy",
    "sa": "simulated annealing",
    "alns": "ALNS",
    "mmas": "MMAS",
    "ga": "the genetic algorithm",
    "nsga2": "NSGA-II",
}
_WORDS = {
    **dict(enumerate("Zero One Two Three Four Five Six Seven Eight Nine Ten".split())),
    **{20: "Twenty", 25: "TwentyFive", 50: "Fifty", 100: "Hundred"},
}


def _words(n: str) -> str:
    """Digits have no place in a LaTeX macro name; an unlisted number is spelled digit by digit."""
    return _WORDS.get(int(n)) or "".join(_WORDS[int(d)] for d in n)


def _macro(name: str) -> str:
    """Scenario/network name → letters-only macro suffix (expansion_25B → ExpansionTwentyFiveB)."""
    name = re.sub(r"\d+", lambda m: _words(m.group()), name)
    return "".join(p[:1].upper() + p[1:] for p in re.split(r"[^A-Za-z]+", name) if p)


def _j(p):
    return json.loads(p.read_text()) if p.exists() else {}


def _k(x: float) -> str:
    return f"{x / 1000:,.0f}k" if abs(x) >= 1000 else f"{x:,.0f}"


def write_numbers(cfg: Cfg) -> dict[str, str]:
    m: dict[str, str] = {}
    od = _j(paths.PROCESSED / "od_stats.json")
    if od:
        m["NPairs"] = f"{od['pairs_bg'] / 1e6:.2f}\\,M"
        m["InterstateShare"] = f"{od.get('share_interstate_aux', 0) * 100:.0f}\\%"
        m["SupplementJobs"] = f"{od.get('supplement_jobs_added', 0):,.0f}"
    zf = paths.PROCESSED / "zones.parquet"
    if zf.exists():
        m["NZones"] = f"{len(pd.read_parquet(zf, columns=['bg'])):,}"
    u = paths.PROCESSED / "universe"
    if (u / "stations.parquet").exists():
        m["NCandStations"] = f"{len(pd.read_parquet(u / 'stations.parquet')):,}"
        m["NCandEdges"] = f"{len(pd.read_parquet(u / 'edges.parquet')):,}"
    v = paths.OUTPUTS / "validation"
    rt = _j(v / "runtime_fit.json")
    if rt:
        m["RuntimeRsq"] = f"{rt['r2']:.2f}"
        m["RuntimeMAE"] = f"{rt['mae_s']:.0f}"
    al = _j(v / "alignment_classifier.json")
    if al:
        m["AlignCV"] = f"{al['cv_accuracy_5fold']:.2f}"
    ch = _j(v / "choice_model.json")
    if ch:
        f = ch["fit"]
        m["ChoiceRsq"] = f"{f['weighted_r2_in_sample']:.2f}"
        m["ChoiceRsqLOCO"] = f"{f['weighted_r2_leave_one_county_out']:.2f}"
        m["BetaGC"] = f"{ch['beta']['gc']:.4f}"
        m["BetaGCsd"] = f"{ch['beta_boot_sd']['gc']:.4f}"
        m["Kappa"] = f"{ch['scale_trips']:.2f}"
        sv = f.get("station_validation", {}).get("all", {})
        if sv:
            m["StationR"] = f"{sv['pearson_r']:.2f}"
            m["StationRho"] = f"{sv['spearman_rho']:.2f}"
            m["StationMAPE"] = f"{sv['median_abs_pct_error'] * 100:.0f}\\%"
        tr = f.get("transfers", {})
        if tr:
            m["TransfersModel"] = f"{tr['modeled_transfers_per_trip']:.3f}"
            if tr.get("observed_transfers_per_trip") is not None:
                m["TransfersObs"] = f"{tr['observed_transfers_per_trip']:.2f}"
    cp = paths.REFERENCE / "cost_params.yaml"
    if cp.exists():
        c = yaml.safe_load(cp.read_text())
        m["OptBias"] = f"{c['optimism_bias']['p50'] * 100:.1f}\\%"
        m["NRefTunnel"] = str(c["per_km_detail"]["tunnel"]["n"])
        for a in ("tunnel", "elevated", "at_grade"):
            m[f"Unit{_macro(a)}"] = f"{c['per_km_musd'][a]['p50']:,.0f}"
    b = _j(paths.OUTPUTS / "benchmark.json")
    if b:
        m["KernelMs"] = f"{b['objective_fused_kernel_ms']:.0f}"
        m["EvalsPerSec"] = f"{b['evaluations_per_second_single_process']:.0f}"
    m["NEvals"] = f"{int(cfg.optimize['evaluations']):,}"
    m["NSeeds"] = str(len(cfg.optimize["seeds"]))

    runs_f = paths.OUTPUTS / "optimization" / "runs.parquet"
    if runs_f.exists():
        import pyarrow.parquet as pq

        cols = [c for c in ("scenario", "pool_size") if c in pq.read_schema(runs_f).names]
        runs = pd.read_parquet(runs_f, columns=cols)
        if "pool_size" in runs:
            ps = runs.groupby("scenario")["pool_size"].first()
            m["NPool"] = f"{int(ps.min()):,}" + (f"--{int(ps.max()):,}" if ps.max() != ps.min() else "")
    cmp = _j(paths.OUTPUTS / "optimization" / "comparison.json")
    for sc, r in cmp.items():
        if sc.startswith("_"):
            continue
        k = _macro(sc)
        m[f"BestAlgo{k}"] = ALGO.get(r["best_algorithm"], r["best_algorithm"])
        if "friedman" in r:
            p = r["friedman"]["p"]
            m[f"FriedmanP{k}"] = "<10^{-4}" if p < 1e-4 else f"={p:.3f}"

    s = paths.OUTPUTS / "evaluation" / "summary.csv"
    if s.exists():
        d = pd.read_csv(s).set_index("network")
        for n, r in d.iterrows():
            k = _macro(str(n))
            m[f"Trips{k}"] = f"{r['weekday_trips']:,.0f}"
            if pd.notna(r.get("trips_ci90_lo")):
                m[f"TripsCI{k}"] = f"{r['trips_ci90_lo']:,.0f}--{r['trips_ci90_hi']:,.0f}"
            m[f"Capex{k}"] = f"{r['capex_p50_busd']:,.1f}"
            m[f"CapexPEighty{k}"] = f"{r['capex_p80_busd']:,.1f}"
            m[f"RouteKm{k}"] = f"{r['route_km']:,.0f}"
            m[f"Jobs{k}"] = f"{r['jobs_45_all']:,.0f}"
            m[f"JobsLowInc{k}"] = f"{r['jobs_45_low_income']:,.0f}"
            m[f"Palma{k}"] = f"{r['palma_45']:.1f}"
            m[f"CostPerTripFull{k}"] = f"{r['usd_per_trip_full_cost']:,.0f}"
            if pd.notna(r.get("delta_trips")):
                m[f"DeltaTrips{k}"] = f"{r['delta_trips']:+,.0f}"
                m[f"DeltaTripsPct{k}"] = (
                    f"{r['delta_trips'] / d.at[r['comparator'], 'weekday_trips'] * 100:+.1f}\\%"
                )
            if pd.notna(r.get("usd_per_new_trip")):
                m[f"CostPerNewTrip{k}"] = f"{r['usd_per_new_trip']:,.0f}"
            if pd.notna(r.get("user_benefit_musd_yr")):
                m[f"Benefit{k}"] = f"{r['user_benefit_musd_yr']:,.0f}"
            if pd.notna(r.get("delta_benefit_musd_yr")):
                m[f"DeltaBenefit{k}"] = f"{r['delta_benefit_musd_yr']:+,.0f}"
            if pd.notna(r.get("bcr")):
                m[f"BCR{k}"] = f"{r['bcr']:.2f}"
            if pd.notna(r.get("cig_cost_per_project_boarding")):
                m[f"CigCost{k}"] = f"{r['cig_cost_per_project_boarding']:,.0f}"
            if pd.notna(r.get("below_sufficiency_45_all")):
                m[f"BelowSuff{k}"] = f"{r['below_sufficiency_45_all'] * 100:.1f}\\%"
                m[f"BelowSuffLowInc{k}"] = f"{r['below_sufficiency_45_low_income'] * 100:.1f}\\%"
        m["ResultsAbstract"] = _abstract(d, cfg)
    sens = _j(paths.OUTPUTS / "validation" / "sensitivity.json")
    if sens:
        rho = [
            x.get("spearman_rank_vs_base_benefit", x.get("spearman_rank_vs_base"))
            for c, x in sens.items()
            if c != "base" and x.get("spearman_rank_vs_base_benefit", x.get("spearman_rank_vs_base"))
        ]
        if rho:
            m["SensMinRho"] = f"{min(rho):.2f}"
        m["SensNCases"] = str(len(sens) - 1)
    odv = _j(v / "od_observed.json")
    if odv:
        m["ODPairR"] = f"{odv['pair_share_pearson_r']:.2f}"
        m["ODPairRho"] = f"{odv['pair_share_spearman_rho']:.2f}"
        m["ODCoincidence"] = f"{odv['trip_time']['coincidence_ratio']:.2f}"
        m["ODMeanObs"] = f"{odv['trip_time']['mean_min_observed']:.1f}"
        m["ODMeanModel"] = f"{odv['trip_time']['mean_min_model']:.1f}"
        m["ODTransfersObs"] = f"{odv['transfers_per_trip_observed_od_on_model_network']:.2f}"
    pf = _j(paths.OUTPUTS / "optimization" / "pareto.json")
    for sc, r in pf.items():
        if isinstance(r, dict) and r.get("share_of_ceiling_gain") is not None:
            m[f"CeilingShare{_macro(sc)}"] = f"{r['share_of_ceiling_gain'] * 100:.0f}\\%"
    bm = paths.BENCHMARKS / "utrp_summary.csv"
    if bm.exists():
        bd = pd.read_csv(bm)
        best = bd.loc[bd.groupby("instance")["gap_pct"].idxmin()]
        for _, r in best.iterrows():
            m[f"BenchGap{_macro(r['instance'])}"] = f"{r['gap_pct']:.1f}\\%"
            m[f"BenchAlgo{_macro(r['instance'])}"] = ALGO.get(r["algorithm"], r["algorithm"])
    out = paths.OUTPUTS / "tables"
    out.mkdir(parents=True, exist_ok=True)
    tex = ["% generated by remetro.report — do not edit"]
    tex += [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(m.items())]
    (out / "numbers.tex").write_text("\n".join(tex) + "\n")
    log.info("wrote %d paper macros", len(m))
    return m


def _abstract(d: pd.DataFrame, cfg: Cfg) -> str:
    """Headline results in the paper's framing: user benefit first, ridership second."""
    from .config import committed_key, existing_key

    ek, ck = existing_key(cfg), committed_key(cfg)
    metro = cfg.region.get("metro_name", "the existing system")
    nets = cfg["networks"]
    projects = [p["name"] for p in (nets.get("committed") or {}).get("projects", [])] if ck != ek else []
    base_name = (
        f"{metro} with the "
        + ", ".join(projects[:-1])
        + (" and " if len(projects) > 1 else "")
        + projects[-1]
        if projects
        else None
    )
    parts = []
    exp = [
        n
        for n in d.index
        if str(n).startswith("expansion")
        and not str(n).endswith("_tripsobj")
        and pd.notna(d.at[n, "delta_benefit_musd_yr"])
    ]
    if exp:
        n = max(exp, key=lambda x: float(d.at[x, "capex_p50_busd"]))
        r = d.loc[n]
        parts.append(
            f"The largest budget-constrained expansion (\\${r['capex_p50_busd']:.0f}\\,B P50) adds "
            f"\\${r['delta_benefit_musd_yr']:,.0f}\\,M a year in user benefit and "
            f"{_k(r['delta_trips'])} weekday trips to {base_name or metro}"
            + (f" (user-benefit BCR {r['bcr']:.2f}, rider benefits only)." if pd.notna(r.get("bcr")) else ".")
        )
    if "greenfield" in d.index and ek in d.index:
        g, w = d.loc["greenfield"], d.loc[ek]
        rel = g["user_benefit_musd_yr"] / w["user_benefit_musd_yr"] - 1
        parts.append(
            f"A network designed from scratch at {metro}'s replacement cost yields "
            f"{rel * 100:+.1f}\\% user benefit and {_k(g['weekday_trips'])} weekday trips against "
            f"{metro}'s {_k(w['weekday_trips'])}."
        )
    return " ".join(parts)
