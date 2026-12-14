"""Controlled optimization experiments: scenarios × algorithms × seeds, in parallel.

Fairness controls (absent in v1, which compared a 20-line ~1,400 km design with
WMATA's 6-line 213 km network):
  * identical route pool, evaluation budget (unique evaluations), and seeds per algorithm
  * greenfield designs are budget-matched to the *modeled* replacement cost of the
    existing network, using the same cost model, and use the same line-length cap the
    existing network itself satisfies
  * results summarized by median/IQR; Friedman test across algorithms (blocks = seeds),
    Holm-corrected Wilcoxon signed-rank tests against the best algorithm, and
    Vargha–Delaney Â12 effect sizes (Arcuri & Briand 2011)

Parallelism: one process per (scenario, algorithm, seed) task, each with a single
Numba thread (no oversubscription); every worker builds the Universe once.
"""

from __future__ import annotations

import json
import logging
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy import stats

from .. import paths
from ..config import Cfg, design_mode, resolve_network
from ..cost import CostModel
from ..model import ChoiceParams, Universe
from .algorithms import run_algorithm
from .problem import Line, Problem

log = logging.getLogger(__name__)

_W: dict = {}


# ------------------------------------------------------------------- scenarios
def scenario_specs(cfg: Cfg, U: Universe | None = None) -> list[dict]:
    sc = cfg.scenarios
    specs = []
    for b in sc["expansion"]["budgets_busd"]:
        specs.append(
            {
                "name": f"expansion_{int(b)}B",
                "kind": "expansion",
                "base": resolve_network(cfg, sc["expansion"]["base_network"]),
                "budget_musd": float(b) * 1000,
            }
        )
    # Expansions with another technology (design.alternatives), e.g. a metro in a light-rail region
    for alt in sc["expansion"].get("alternatives") or []:
        for b in alt["budgets_busd"]:
            specs.append(
                {
                    "name": f"expansion_{alt['id']}_{int(b)}B",
                    "kind": "expansion",
                    "mode": alt["mode"],
                    "base": resolve_network(cfg, alt.get("base_network", sc["expansion"]["base_network"])),
                    "budget_musd": float(b) * 1000,
                }
            )
    g = sc["greenfield"]
    baseline = resolve_network(cfg, g["baseline_network"])
    specs.append(
        {
            "name": "greenfield",
            "kind": "greenfield",
            "baseline": baseline,
            "budget_musd": None,
            "max_line_km": greenfield_max_line_km(cfg, baseline),
            "max_stations_per_line": g["max_stations_per_line"],
        }
    )
    return specs


def greenfield_max_line_km(cfg: Cfg, baseline: str) -> float:
    """``scenarios.greenfield.max_line_km``, or under ``auto`` the rule: the baseline
    network's longest line (track km), rounded up to the next 5 km."""
    v = cfg.scenarios["greenfield"]["max_line_km"]
    if v != "auto":
        return float(v)
    net = json.loads((paths.PROCESSED / "networks" / f"{baseline}.json").read_text())
    longest = max(sum(ln["track_m"]) for ln in net["lines"]) / 1000
    return float(5 * np.ceil(longest / 5))


def build_problem(cfg: Cfg, U: Universe, params: ChoiceParams, spec: dict) -> Problem:
    nets = paths.PROCESSED / "networks"
    if spec.get("mode", design_mode(cfg)) != design_mode(cfg):
        U = U.for_mode(spec["mode"])
        cfg = U.cfg.override("optimize.objective", cfg.optimize.get("objective", "user_benefit"))
    if spec["kind"] == "expansion":
        base = json.loads((nets / f"{spec['base']}.json").read_text())
        P = Problem(U, params, CostModel(U, sunk_existing=True), base["lines"], spec["budget_musd"], cfg)
    else:
        base = json.loads((nets / f"{spec['baseline']}.json").read_text())
        cm = CostModel(U, sunk_existing=False)
        budget = cm.capex(U.compile_json(base))
        cfg2 = cfg.override("design.max_line_km", spec["max_line_km"]).override(
            "design.max_stations_per_line", spec["max_stations_per_line"]
        )
        P = Problem(U, params, cm, [], budget, cfg2)
        spec["budget_musd"] = budget
    P.build_pool(seed=0)  # same pool for every algorithm and seed
    if spec["kind"] == "greenfield":  # the baseline's own lines are legitimate candidates too
        extra = []
        for ln in base["lines"]:
            s = tuple(U.id2i[x] for x in ln["stations"])
            if P._eids(s).size == len(s) - 1:
                extra.append(s if s[0] <= s[-1] else s[::-1])
        P.set_pool(sorted(set(P.pool) | set(extra)))
    P.base_json = base
    return P


# --------------------------------------------------------------------- workers
def _init(cfg_dict: dict, threads: int) -> None:
    try:
        import numba

        numba.set_num_threads(threads)
    except Exception:  # pragma: no cover
        pass
    cfg = Cfg(cfg_dict)
    _W["cfg"] = cfg
    _W["U"] = Universe(cfg)
    _W["params"] = ChoiceParams.load()
    _W["problems"] = {}


def _task(spec: dict, algo: str, seed: int, budget: int, objective: str) -> dict:
    key = (spec["name"], objective)
    if key not in _W["problems"]:
        cfg = _W["cfg"].override("optimize.objective", objective)
        _W["problems"][key] = build_problem(cfg, _W["U"], _W["params"], dict(spec))
    P = _W["problems"][key]
    r = run_algorithm(P, algo, seed, budget)
    return {
        "scenario": spec["name"],
        "objective": objective,
        "algorithm": algo,
        "seed": seed,
        "value": r.result.value,
        "trips": r.result.trips,
        "surplus_hours": r.result.surplus_hours,
        "om_musd": r.result.om_musd,
        "td_trips": r.result.td_trips,
        "capex_musd": r.result.capex,
        "low_wage_trips": r.result.low_wage,
        "feasible": r.result.feasible,
        "n_lines": len(r.best),
        "seconds": r.seconds,
        "n_evals": r.n_evals,
        "budget_musd": P.budget_musd,
        "pool_size": len(P.pool),
        "best": [[list(map(int, ln.stops)), ln.headway] for ln in r.best],
        "curve": r.curve,
        "front": r.archive,
    }


# ----------------------------------------------------------------------- stats
def a12(x: np.ndarray, y: np.ndarray) -> float:
    """Vargha–Delaney Â12: P(X > Y) + ½P(X = Y)."""
    gt = (x[:, None] > y[None, :]).sum()
    eq = (x[:, None] == y[None, :]).sum()
    return float((gt + 0.5 * eq) / (len(x) * len(y)))


def compare(runs: pd.DataFrame) -> dict:
    out = {}
    for sc, g in runs.groupby("scenario"):
        piv = g.pivot_table(index="seed", columns="algorithm", values="value")
        summ = {
            a: {
                "median": float(piv[a].median()),
                "q1": float(piv[a].quantile(0.25)),
                "q3": float(piv[a].quantile(0.75)),
                "best": float(piv[a].max()),
            }
            for a in piv
        }
        res: dict = {"summary": summ}
        if piv.shape[0] >= 3 and piv.shape[1] >= 3:
            fr = stats.friedmanchisquare(*[piv[a].to_numpy() for a in piv])
            res["friedman"] = {"statistic": float(fr.statistic), "p": float(fr.pvalue)}
        best = max(summ, key=lambda a: summ[a]["median"])
        pw = []
        for a in piv:
            if a == best:
                continue
            x, y = piv[best].to_numpy(), piv[a].to_numpy()
            try:
                p = float(stats.wilcoxon(x, y, zero_method="zsplit").pvalue)
            except ValueError:
                p = 1.0
            pw.append({"vs": a, "p_raw": p, "A12": a12(x, y)})
        # Holm–Bonferroni
        pw.sort(key=lambda r: r["p_raw"])
        m = len(pw)
        running = 0.0
        for i, r in enumerate(pw):
            running = max(running, min(1.0, (m - i) * r["p_raw"]))
            r["p_holm"] = running
        res["best_algorithm"] = best
        res["pairwise_vs_best"] = pw
        res["n_seeds"] = int(piv.shape[0])
        res["note"] = (
            "With n seeds the smallest attainable two-sided Wilcoxon p is 2/2^n; see docs/METHODS.md."
        )
        out[sc] = res
    return out


# ---------------------------------------------------------------------- driver
def _run_tasks(cfg: Cfg, tasks: list, budget: int, workers: int, rows: list, runs_f) -> None:
    if not tasks:
        return
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(dict(cfg), 1)) as ex:
        futs = {ex.submit(_task, s, a, sd, budget, ob): (s["name"], a, sd, ob) for s, a, sd, ob in tasks}
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            r["budget"] = budget
            rows.append(r)
            log.info(
                "[%d/%d] %s %-5s %-6s seed %3d: value %.1f, %.0f trips, $%.1fB, %d lines (%.0fs)",
                i,
                len(tasks),
                r["scenario"],
                r["objective"][:5],
                r["algorithm"],
                r["seed"],
                r["value"],
                r["trips"],
                r["capex_musd"] / 1000,
                r["n_lines"],
                r["seconds"],
            )
            if i % 8 == 0 or i == len(tasks):
                _save(rows, runs_f)


def run_experiments(cfg: Cfg, force: bool = False, workers: int | None = None, quick: bool = False) -> None:
    """Phase 1: every algorithm × seed × scenario under the primary objective.
    Phase 2 (objective sensitivity): each scenario re-optimized under the alternative
    objective with that scenario's best phase-1 algorithm."""
    out = paths.OUTPUTS / "optimization"
    out.mkdir(parents=True, exist_ok=True)
    runs_f = out / "runs.parquet"
    o = cfg.optimize
    budget = 400 if quick else int(o["evaluations"])
    seeds = list(o["seeds"])[: 2 if quick else None]
    algos = list(cfg.get("algorithms", ["random", "greedy", "sa", "alns", "mmas", "ga", "nsga2"]))
    primary = str(o.get("objective", "user_benefit"))
    alt = o.get("objective_sensitivity", {}) or {}
    specs = scenario_specs(cfg)
    done = pd.read_parquet(runs_f) if runs_f.exists() and not force else pd.DataFrame()
    if len(done) and "objective" not in done:
        done = pd.DataFrame()  # pre-objective cache format
    if len(done) and "budget" in done:
        # runs made with another evaluation budget (e.g. --quick) are not reused
        done = done[done["budget"].isna() | (done["budget"] == budget)]
    have = (
        set(zip(done["scenario"], done["algorithm"], done["seed"], done["objective"])) if len(done) else set()
    )
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    rows = done.to_dict("records") if len(done) else []
    t0 = time.time()
    tasks = [
        (s, a, sd, primary)
        for s in specs
        for a in algos
        for sd in seeds
        if (s["name"], a, sd, primary) not in have
    ]
    log.info(
        "phase 1: %d runs (%d cached), %d evaluations each, %d workers",
        len(tasks),
        len(have),
        budget,
        workers,
    )
    _run_tasks(cfg, tasks, budget, workers, rows, runs_f)
    runs = pd.DataFrame(rows)
    cmp = compare(runs[runs["objective"] == primary])
    if alt.get("objective"):
        n = 2 if quick else int(alt.get("n_seeds", 6))
        tasks = [
            (s, cmp[s["name"]]["best_algorithm"], sd, alt["objective"])
            for s in specs
            if s["name"] in cmp
            for sd in seeds[:n]
            if (s["name"], cmp[s["name"]]["best_algorithm"], sd, alt["objective"]) not in have
        ]
        log.info("phase 2 (objective = %s): %d runs", alt["objective"], len(tasks))
        _run_tasks(cfg, tasks, budget, workers, rows, runs_f)
        runs = pd.DataFrame(rows)
    _save(rows, runs_f)
    (out / "comparison.json").write_text(json.dumps(cmp | {"_objective": primary}, indent=1))
    _export_best(cfg, runs, specs, primary, alt.get("objective"))
    log.info("optimization finished in %.0fs", time.time() - t0)


def _save(rows: list[dict], f) -> None:
    df = pd.DataFrame(rows)
    for c in ("best", "curve", "front"):
        if c in df:  # cached rows are already JSON text; new rows are lists
            df[c] = df[c].map(lambda v: v if isinstance(v, str) else json.dumps(v))
    df.to_parquet(f, index=False)


def _export_best(cfg: Cfg, runs: pd.DataFrame, specs: list[dict], primary: str, alt: str | None) -> None:
    """Best design per scenario (across algorithms and seeds) → network JSON for evaluation/web,
    plus each scenario's pooled Pareto front under the primary objective.  Designs found under
    the alternative objective are exported as ``<scenario>_tripsobj`` (objective sensitivity)."""
    from ..naming import name_network
    from .indicators import ceiling, hypervolume_2d

    U = Universe(cfg)
    params = ChoiceParams.load()
    outn = paths.OUTPUTS / "networks"
    outn.mkdir(parents=True, exist_ok=True)
    for f in outn.glob("*.json"):  # stale designs from earlier configurations
        f.unlink()
    fronts = {}
    for spec in specs:
        for objective, suffix in ((primary, ""), (alt, "_tripsobj" if alt == "trips" else f"_{alt}obj")):
            if objective is None:
                continue
            g = runs[(runs["scenario"] == spec["name"]) & runs["feasible"] & (runs["objective"] == objective)]
            if g.empty:
                continue
            P = build_problem(cfg.override("optimize.objective", objective), U, params, dict(spec))
            row = g.loc[g["value"].idxmax()]
            best = json.loads(row["best"]) if isinstance(row["best"], str) else row["best"]
            sol = [Line(tuple(s), float(h)) for s, h in best]
            name = spec["name"] + suffix
            net = P.network_json(
                sol,
                f"remetro {name} ({row['algorithm']}, seed {row['seed']})",
                base=P.base_json if spec["kind"] == "expansion" else None,
            )
            net = name_network(cfg, net)
            net["design"] = {
                "scenario": spec["name"],
                "mode": P.cfg.design.get("mode", "heavy_rail"),
                "objective": objective,
                "algorithm": row["algorithm"],
                "seed": int(row["seed"]),
                "budget_musd": float(P.budget_musd),
                "objective_value": float(row["value"]),
                "trips_model": float(row["trips"]),
            }
            (outn / f"{name}.json").write_text(json.dumps(net, indent=1))
            if objective != primary:
                continue
            pts = []
            for fr in g["front"]:
                pts += json.loads(fr) if isinstance(fr, str) else list(fr)
            pts.sort(key=lambda p: (p[1], -p[0]))
            front, best_v = [], -np.inf
            for v, c, t in pts:
                if v > best_v:
                    front.append({"value": v, "capex_musd": c, "trips": t})
                    best_v = v
            # Reference corner: the do-minimum network's value and the capital budget.
            base = P.evaluate([])
            ref_v, ref_c = float(base.value), float(P.budget_musd)
            per_seed = [
                hypervolume_2d(
                    [(v, c) for v, c, _ in (json.loads(fr) if isinstance(fr, str) else fr)], ref_v, ref_c
                )
                for fr in g.loc[g["algorithm"] == "nsga2", "front"]
            ]
            ceil = ceiling(P)
            fronts[spec["name"]] = {
                "points": front,
                "reference": {"value": ref_v, "capex_musd": ref_c},
                "hypervolume": hypervolume_2d([(p["value"], p["capex_musd"]) for p in front], ref_v, ref_c),
                "hypervolume_nsga2_per_seed": per_seed,
                "do_minimum_value": ref_v,
                "best_value": float(row["value"]),
                "ceiling": ceil,
                "share_of_ceiling_gain": (float(row["value"]) - ref_v) / (ceil["value"] - ref_v)
                if ceil["value"] > ref_v
                else None,
            }
    (paths.OUTPUTS / "optimization" / "pareto.json").write_text(
        json.dumps({"_objective": primary} | fronts, indent=1)
    )
