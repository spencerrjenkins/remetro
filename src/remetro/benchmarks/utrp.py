"""Urban transit routing problem (UTRP) benchmarks: Mandl (1980) and Mumford (2013).

Purpose: show that remetro's optimizers, unchanged, are competitive with published
methods on the field's standard instances, so that the algorithm comparison on the
Washington instance is not an artifact of weak implementations.

``UTRPProblem`` exposes the interface the algorithms in ``optimize.algorithms`` use
(pool, evaluate, better, mutate, repair, ...).  Its objective is the standard passenger
cost C_p (mean travel time with a 5-minute penalty per transfer); C_o (total route time)
plays the role of "capex" for NSGA-II.  Instance data: data/benchmarks/utrp/README.md.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from .. import paths
from ..optimize.problem import BudgetExhausted, Line, Problem, Result

log = logging.getLogger(__name__)
DATA = paths.ROOT / "data" / "benchmarks" / "utrp"
TRANSFER_PENALTY_MIN = 5.0

# Mumford (2013); checked against github.com/AHolliday/transit_learning cfg/eval/*.yaml
INSTANCES = {
    "mandl": {"n_routes": 6, "min_len": 2, "max_len": 8},
    "mumford0": {"n_routes": 12, "min_len": 2, "max_len": 15},
    "mumford1": {"n_routes": 15, "min_len": 10, "max_len": 30},
    "mumford2": {"n_routes": 56, "min_len": 10, "max_len": 22},
    "mumford3": {"n_routes": 60, "min_len": 12, "max_len": 25},
}
# Best known C_p (mean of 10 seeds) as tabulated by Holliday, El-Geneidy & Dudek (2025),
# Transportmetrica B 13(1), doi:10.1080/21680566.2025.2561863.
BEST_KNOWN_CP = {"mandl": 10.18, "mumford0": 14.09, "mumford1": 21.69, "mumford2": 25.19, "mumford3": 27.96}


def load_instance(name: str, root: Path = DATA) -> tuple[np.ndarray, np.ndarray]:
    """(travel-time matrix with inf for no link, demand matrix), 0-indexed nodes."""
    d = root / name
    n = len(pd.read_csv(d / "nodes.txt"))
    links = pd.read_csv(d / "links.txt")
    dem = pd.read_csv(d / "demand.txt")
    tt = np.full((n, n), np.inf)
    tt[links["from"] - 1, links["to"] - 1] = links["travel_time"].astype(float)
    D = np.zeros((n, n))
    np.add.at(D, (dem["from"].to_numpy() - 1, dem["to"].to_numpy() - 1), dem["demand"].astype(float))
    np.fill_diagonal(D, 0.0)
    return tt, D


@dataclass
class UTRPProblem:
    name: str
    tt: np.ndarray
    demand: np.ndarray
    n_routes: int
    min_len: int
    max_len: int
    pool: list[tuple[int, ...]] = field(default_factory=list)
    cache: dict = field(default_factory=dict)
    n_evals: int = 0
    tracker: object = None
    on_eval: object = None
    limit: int | None = None

    better = staticmethod(Problem.better)

    def __post_init__(self):
        self.n = self.tt.shape[0]
        self.adj = [np.flatnonzero(np.isfinite(self.tt[i])).tolist() for i in range(self.n)]
        self.max_lines = self.n_routes
        self.budget_musd = float("inf")
        self.objective = "passenger_cost"
        self.total_demand = float(self.demand.sum())

    @classmethod
    def from_name(cls, name: str, **kw) -> UTRPProblem:
        tt, D = load_instance(name)
        return cls(name, tt, D, **INSTANCES[name], **kw)

    # ---------------------------------------------------------------- structure
    def route_time(self, stops) -> float:
        s = np.asarray(stops)
        return float(self.tt[s[:-1], s[1:]].sum())

    def line_ok(self, stops: tuple[int, ...]) -> bool:
        n = len(stops)
        if not (self.min_len <= n <= self.max_len) or len(set(stops)) != n:
            return False
        s = np.asarray(stops)
        return bool(np.all(np.isfinite(self.tt[s[:-1], s[1:]])))

    def tph_violation(self, sol) -> float:  # no track-capacity constraint in the UTRP
        return 0.0

    @staticmethod
    def key(sol: list[Line]) -> str:
        ks = sorted(ln.stops if ln.stops[0] <= ln.stops[-1] else ln.stops[::-1] for ln in sol)
        return hashlib.blake2b(repr(ks).encode(), digest_size=12).hexdigest()

    # ---------------------------------------------------------------- pool
    def build_pool(self, k_alt: int = 3, seed: int = 0) -> list[tuple[int, ...]]:
        """Edge-penalized k-shortest paths between every node pair (the same construction as
        the Washington pool).  Paths shorter than the instance's minimum route length are
        extended by seeded random walks at both ends (Mumford1–3 require 10–12+ stops)."""
        rng = np.random.default_rng(seed)
        n = self.n
        u, v = np.nonzero(np.isfinite(self.tt))
        w = self.tt[u, v]
        pen = np.ones(len(u))
        eidx = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(u, v))}
        pool: set[tuple[int, ...]] = set()
        for _ in range(k_alt):
            G = csr_matrix((w * pen, (u, v)), shape=(n, n))
            _, P = dijkstra(G, directed=True, return_predecessors=True)
            used = np.zeros(len(u), bool)
            for a in range(n):
                for b in range(a + 1, n):
                    path = [b]
                    while path[-1] != a and P[a, path[-1]] >= 0:
                        path.append(int(P[a, path[-1]]))
                    if path[-1] != a:
                        continue
                    t = tuple(path[::-1])
                    if len(t) < self.min_len:
                        t = self._grow(t, rng)
                    if t is not None and self.line_ok(t):
                        pool.add(t)
                    if t is not None:
                        for x, y in zip(t[:-1], t[1:]):
                            used[eidx[(x, y)]] = used[eidx[(y, x)]] = True
            pen[used] *= 1.6
        self.set_pool(sorted(pool))
        return self.pool

    def _grow(self, t: tuple[int, ...], rng, tries: int = 5) -> tuple[int, ...] | None:
        for _ in range(tries):
            s = list(t)
            while len(s) < self.min_len:
                end = int(rng.integers(2))
                tip = s[-1] if end else s[0]
                nb = [v for v in self.adj[tip] if v not in s]
                if not nb:
                    break
                v = nb[int(rng.integers(len(nb)))]
                s = s + [v] if end else [v] + s
            if len(s) >= self.min_len:
                return tuple(s) if s[0] <= s[-1] else tuple(s[::-1])
        return None

    def set_pool(self, pool) -> None:
        self.pool = [tuple(int(x) for x in p) for p in pool]
        self._pool_id = {p: i for i, p in enumerate(self.pool)} | {
            p[::-1]: i for i, p in enumerate(self.pool)
        }
        self.pool_capex = np.array([self.route_time(p) for p in self.pool])
        self._by_node: list[list[int]] = [[] for _ in range(self.n)]
        for i, p in enumerate(self.pool):
            for x in p:
                self._by_node[x].append(i)

    def pool_id(self, stops) -> int | None:
        return self._pool_id.get(tuple(stops))

    # ---------------------------------------------------------------- operators
    def random_line(self, rng) -> Line:
        s = self.pool[rng.integers(len(self.pool))]
        return Line(s if rng.random() < 0.5 else s[::-1])

    def extend(self, ln: Line, rng) -> Line | None:
        s = list(ln.stops)
        if rng.random() < 0.5:
            s = s[::-1]
        nb = [v for v in self.adj[s[-1]] if v not in s]
        rng.shuffle(nb)
        for v in nb:
            t = tuple(s + [v])
            if self.line_ok(t):
                return Line(t, ln.headway)
        return None

    def truncate(self, ln: Line, rng) -> Line | None:
        t = ln.stops[1:] if rng.random() < 0.5 else ln.stops[:-1]
        return Line(t, ln.headway) if self.line_ok(t) else None

    def mutate(self, sol: list[Line], rng) -> list[Line]:
        sol = list(sol)
        ops = ["add", "remove", "replace", "extend", "truncate"]
        for _ in range(10):
            op = ops[rng.integers(len(ops))]
            if op == "add" and len(sol) < self.max_lines:
                return sol + [self.random_line(rng)]
            if not sol:
                continue
            i = int(rng.integers(len(sol)))
            if op == "remove":
                return sol[:i] + sol[i + 1 :]
            if op == "replace":
                sol[i] = self.random_line(rng)
                return sol
            new = self.extend(sol[i], rng) if op == "extend" else self.truncate(sol[i], rng)
            if new is not None:
                sol[i] = new
                return sol
        return sol

    def repair(self, sol: list[Line], rng) -> list[Line]:
        """Structural repair (no evaluations): fix the route count, then cover missing nodes."""
        sol = list(sol)
        while len(sol) > self.n_routes:
            sol.pop(int(rng.integers(len(sol))))
        for _ in range(3 * self.n_routes):
            covered = set().union(*(ln.stops for ln in sol)) if sol else set()
            missing = [x for x in range(self.n) if x not in covered]
            if len(sol) >= self.n_routes and not missing:
                break
            if missing:
                x = missing[int(rng.integers(len(missing)))]
                cand = self._by_node[x]
                new = Line(self.pool[cand[int(rng.integers(len(cand)))]]) if cand else self.random_line(rng)
            else:
                new = self.random_line(rng)
            if len(sol) < self.n_routes:
                sol.append(new)
            else:
                sol[int(rng.integers(len(sol)))] = new
        return sol

    # ---------------------------------------------------------------- evaluation
    def costs(self, sol: list[Line]) -> tuple[np.ndarray, np.ndarray]:
        """(hub-to-hub generalized cost matrix, predecessor matrix, graph meta) for a route set."""
        n = self.n
        rows, cols, vals = [], [], []
        node = n
        route_of = []
        for ln in sol:
            s = np.asarray(ln.stops)
            ids = np.arange(node, node + len(s))
            node += len(s)
            route_of.append(ids)
            seg = self.tt[s[:-1], s[1:]]
            rows += [s, ids, ids[:-1], ids[1:]]
            cols += [ids, s, ids[1:], ids[:-1]]
            vals += [np.full(len(s), TRANSFER_PENALTY_MIN), np.full(len(s), 1e-9), seg, seg]
        G = csr_matrix(
            (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(node, node)
        )
        D, P = dijkstra(G, directed=True, indices=np.arange(n), return_predecessors=True)
        C = D[:, :n] - TRANSFER_PENALTY_MIN
        np.fill_diagonal(C, 0.0)
        return C, P

    def evaluate(self, sol: list[Line]) -> Result:
        k = self.key(sol)
        if k in self.cache:
            return self.cache[k]
        if self.limit is not None and self.n_evals >= self.limit:
            raise BudgetExhausted
        self.n_evals += 1
        co = sum(self.route_time(ln.stops) for ln in sol)
        viol = abs(len(sol) - self.n_routes)
        if sol:
            C, _ = self.costs(sol)
            unserved = float(self.demand[~np.isfinite(C)].sum()) / self.total_demand
            covered = len(set().union(*(ln.stops for ln in sol)))
            viol += unserved + (self.n - covered) / self.n
            cp = float((self.demand * np.where(np.isfinite(C), C, 0)).sum() / self.total_demand)
        else:
            viol += 1.0
            cp = np.inf
        feasible = viol <= 0
        value = -cp if feasible else -1e3 - 100 * viol
        r = Result(cp if feasible else np.nan, co, 0.0, feasible, viol, value)
        self.cache[k] = r
        if self.on_eval is not None:
            self.on_eval(sol, r)
        return r

    def transfer_shares(self, sol: list[Line]) -> dict[str, float]:
        """Shares of demand with 0, 1, 2 and ≥3 transfers (d0, d1, d2, d_un+) on min-cost paths."""
        C, P = self.costs(sol)
        n = self.n
        out = np.zeros(4)
        for i in range(n):
            for j in range(n):
                if i == j or self.demand[i, j] == 0 or not np.isfinite(C[i, j]):
                    continue
                b, x = 0, j
                while x != i and x >= 0:
                    q = P[i, x]
                    if q >= 0 and q < n <= x:  # hub → route node = boarding
                        b += 1
                    x = q
                out[min(b - 1, 3)] += self.demand[i, j]
        out /= self.total_demand
        return {"d0": out[0], "d1": out[1], "d2": out[2], "d3plus": out[3]}


# ------------------------------------------------------------------------- driver
def _bench_task(name: str, algo: str, seed: int, budget: int) -> dict:
    from ..optimize.algorithms import run_algorithm

    P = UTRPProblem.from_name(name)
    P.build_pool()
    t = time.perf_counter()
    r = run_algorithm(P, algo, seed, budget)
    cp = r.result.trips if r.result is not None and r.result.feasible else np.nan
    row = {
        "instance": name,
        "algorithm": algo,
        "seed": seed,
        "cp": cp,
        "co": r.result.capex if r.result is not None else np.nan,
        "feasible": bool(r.result is not None and r.result.feasible),
        "n_evals": r.n_evals,
        "pool_size": len(P.pool),
        "seconds": time.perf_counter() - t,
        "routes": [list(ln.stops) for ln in r.best],
    }
    if row["feasible"]:
        row |= P.transfer_shares(r.best)
    return row


def run_benchmarks(cfg, force: bool = False, workers: int | None = None, quick: bool = False) -> pd.DataFrame:
    import os
    from concurrent.futures import ProcessPoolExecutor, as_completed

    out = paths.BENCHMARKS  # region-independent (shared across regions)
    out.mkdir(parents=True, exist_ok=True)
    f = out / "utrp_runs.parquet"
    b = cfg.get("benchmark", {})
    budget = 500 if quick else int(b.get("evaluations", 10000))
    seeds = list(b.get("seeds", [11, 23, 37, 51, 73]))[: 1 if quick else None]
    insts = list(b.get("instances", list(INSTANCES)))[: 2 if quick else None]
    algos = list(cfg.get("algorithms", ["random", "greedy", "sa", "alns", "mmas", "ga", "nsga2"]))
    done = pd.read_parquet(f) if f.exists() and not force else pd.DataFrame()
    have = set(zip(done["instance"], done["algorithm"], done["seed"])) if len(done) else set()
    tasks = [(i, a, s) for i in insts for a in algos for s in seeds if (i, a, s) not in have]
    rows = done.to_dict("records") if len(done) else []
    log.info("UTRP benchmark: %d runs, %d evaluations each", len(tasks), budget)
    with ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        futs = [ex.submit(_bench_task, i, a, s, budget) for i, a, s in tasks]
        for k, fu in enumerate(as_completed(futs), 1):
            r = fu.result()
            rows.append(r)
            log.info(
                "[%d/%d] %s %-6s seed %d: C_p %.2f (%.0fs)",
                k,
                len(tasks),
                r["instance"],
                r["algorithm"],
                r["seed"],
                r["cp"],
                r["seconds"],
            )
    df = pd.DataFrame(rows)
    df.assign(routes=df["routes"].map(json.dumps)).to_parquet(f, index=False)
    summary = (
        df.groupby(["instance", "algorithm"])
        .agg(
            cp_mean=("cp", "mean"), cp_best=("cp", "min"), cp_sd=("cp", "std"), feasible=("feasible", "mean")
        )
        .reset_index()
    )
    summary["best_known_cp"] = summary["instance"].map(BEST_KNOWN_CP)
    summary["gap_pct"] = (summary["cp_mean"] / summary["best_known_cp"] - 1) * 100
    summary.to_csv(out / "utrp_summary.csv", index=False)
    (out / "utrp_meta.json").write_text(
        json.dumps(
            {
                "evaluations": budget,
                "seeds": seeds,
                "best_known_source": "Holliday et al. 2025, Transportmetrica B, doi:10.1080/21680566.2025.2561863",
            },
            indent=1,
        )
    )
    return summary
