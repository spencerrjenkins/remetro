"""Controlled optimisation experiments: scenarios × algorithms × seeds, in parallel.

Fairness controls (absent in v1, which compared a 20-line ~1,400 km design with
WMATA's 6-line 213 km network):
  * identical route pool, evaluation budget (unique evaluations), and seeds per algorithm
  * greenfield designs are budget-matched to the *modelled* replacement cost of WMATA,
    using the same cost model, and use the same line-length cap WMATA itself satisfies
  * results summarised by median/IQR; Friedman test across algorithms (blocks = seeds),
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
from ..config import Cfg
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
                "base": sc["expansion"]["base_network"],
                "budget_musd": float(b) * 1000,
            }
        )
    g = sc["greenfield"]
    specs.append(
        {
            "name": "greenfield",
            "kind": "greenfield",
            "baseline": g["baseline_network"],
            "budget_musd": None,
            "max_line_km": g["max_line_km"],
            "max_stations_per_line": g["max_stations_per_line"],
        }
    )
    return specs


def build_problem(cfg: Cfg, U: Universe, params: ChoiceParams, spec: dict) -> Problem:
    nets = paths.PROCESSED / "networks"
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


def _task(spec: dict, algo: str, seed: int, budget: int) -> dict:
    key = spec["name"]
    if key not in _W["problems"]:
        _W["problems"][key] = build_problem(_W["cfg"], _W["U"], _W["params"], dict(spec))
    P = _W["problems"][key]
    r = run_algorithm(P, algo, seed, budget)
    return {
        "scenario": key,
        "algorithm": algo,
        "seed": seed,
        "trips": r.result.trips,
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
        piv = g.pivot_table(index="seed", columns="algorithm", values="trips")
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
def run_experiments(cfg: Cfg, force: bool = False, workers: int | None = None, quick: bool = False) -> None:
    out = paths.OUTPUTS / "optimization"
    out.mkdir(parents=True, exist_ok=True)
    runs_f = out / "runs.parquet"
    budget = 400 if quick else int(cfg.optimize["evaluations"])
    seeds = list(cfg.optimize["seeds"])[: 2 if quick else None]
    algos = list(cfg.get("algorithms", ["random", "greedy", "sa", "mmas", "ga", "nsga2"]))
    specs = scenario_specs(cfg)
    done = pd.read_parquet(runs_f) if runs_f.exists() and not force else pd.DataFrame()
    have = (
        set(zip(done.get("scenario", []), done.get("algorithm", []), done.get("seed", [])))
        if len(done)
        else set()
    )
    tasks = [(s, a, sd) for s in specs for a in algos for sd in seeds if (s["name"], a, sd) not in have]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    log.info(
        "%d optimisation runs (%d cached), budget %d evaluations, %d workers",
        len(tasks),
        len(have),
        budget,
        workers,
    )
    rows = done.to_dict("records") if len(done) else []
    t0 = time.time()
    if tasks:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(dict(cfg), 1)) as ex:
            futs = {ex.submit(_task, s, a, sd, budget): (s["name"], a, sd) for s, a, sd in tasks}
            for i, f in enumerate(as_completed(futs), 1):
                r = f.result()
                rows.append(r)
                log.info(
                    "[%d/%d] %s %-6s seed %d: %.0f trips, $%.1fB, %d lines (%.0fs)",
                    i,
                    len(tasks),
                    r["scenario"],
                    r["algorithm"],
                    r["seed"],
                    r["trips"],
                    r["capex_musd"] / 1000,
                    r["n_lines"],
                    r["seconds"],
                )
                if i % 8 == 0 or i == len(tasks):
                    _save(rows, runs_f)
    runs = pd.DataFrame(rows)
    (out / "comparison.json").write_text(json.dumps(compare(runs), indent=1))
    _export_best(cfg, runs, specs)
    log.info("optimisation finished in %.0fs", time.time() - t0)


def _save(rows: list[dict], f) -> None:
    df = pd.DataFrame(rows)
    for c in ("best", "curve", "front"):
        df[c] = df[c].map(json.dumps) if c in df and not isinstance(df[c].iloc[0], str) else df.get(c)
    df.to_parquet(f, index=False)


def _export_best(cfg: Cfg, runs: pd.DataFrame, specs: list[dict]) -> None:
    """Best design per scenario (across algorithms and seeds) → network JSON for evaluation/web,
    plus each scenario's pooled Pareto front."""
    U = Universe(cfg)
    params = ChoiceParams.load()
    outn = paths.OUTPUTS / "networks"
    outn.mkdir(parents=True, exist_ok=True)
    fronts = {}
    for spec in specs:
        g = runs[(runs["scenario"] == spec["name"]) & runs["feasible"]]
        if g.empty:
            continue
        P = build_problem(cfg, U, params, dict(spec))
        row = g.loc[g["trips"].idxmax()]
        best = json.loads(row["best"]) if isinstance(row["best"], str) else row["best"]
        sol = [Line(tuple(s), float(h)) for s, h in best]
        from ..naming import name_network

        net = P.network_json(
            sol,
            f"remetro {spec['name']} ({row['algorithm']}, seed {row['seed']})",
            base=P.base_json if spec["kind"] == "expansion" else None,
        )
        net = name_network(cfg, net)
        net["design"] = {
            "scenario": spec["name"],
            "algorithm": row["algorithm"],
            "seed": int(row["seed"]),
            "budget_musd": float(P.budget_musd),
            "trips_model": float(row["trips"]),
        }
        (outn / f"{spec['name']}.json").write_text(json.dumps(net, indent=1))
        pts = []
        for fr in g["front"]:
            pts += json.loads(fr) if isinstance(fr, str) else list(fr)
        pts.sort(key=lambda p: (p[1], -p[0]))
        front, best_t = [], -1.0
        for t, c, lo in pts:
            if t > best_t:
                front.append({"trips": t, "capex_musd": c, "low_wage_trips": lo})
                best_t = t
        fronts[spec["name"]] = front
    (paths.OUTPUTS / "optimization" / "pareto.json").write_text(json.dumps(fronts, indent=1))
