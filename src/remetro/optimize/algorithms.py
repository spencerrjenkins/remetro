"""Optimizers for the route-set design problem, all under an identical evaluation budget.

* ``random``  — random feasible route sets (sanity baseline every method must beat)
* ``greedy``  — budget-constrained greedy: repeatedly add the sampled pool line with
                the best marginal trips per M$ (sampled candidate lists keep the budget equal)
* ``sa``      — simulated annealing over the neighborhood moves (add/remove/replace/
                extend/truncate/headway), geometric cooling, restart-free
* ``alns``    — adaptive large neighborhood search (Ropke & Pisinger 2006): adaptive
                roulette over destroy (random / related / shorten) and repair (greedy
                insertion / random insertion / extend / headway) operators, SA acceptance
* ``mmas``    — MAX–MIN Ant System (Stützle & Hoos 2000) over pool lines: ants pick
                lines ∝ τ^α η^β until the budget is exhausted; iteration-/global-best
                deposit with τ ∈ [τ_min, τ_max].  (v1's ACO deposited 1/(1+|F|) ≈ 0
                and therefore never learned.)
* ``ga``      — steady generational GA with Mumford (2013) route-set crossover (child
                inherits lines alternately from both parents), the same mutation moves,
                tournament selection, elitism and budget repair
* ``nsga2``   — NSGA-II (Deb et al. 2002) on (trips ↑, capex ↓) for the cost–ridership
                Pareto front; uses the same operators without the budget repair

Each returns ``Run`` with the best solution, its result, and the best-so-far curve
against the number of *unique* evaluations (cache hits are free for every method).
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

import numpy as np

from .problem import HEADWAYS, BudgetExhausted, Line, Problem, Result


@dataclass
class Run:
    algorithm: str
    seed: int
    best: list[Line]
    result: Result
    curve: list[tuple[int, float]] = field(default_factory=list)
    archive: list[tuple[float, float, float]] = field(default_factory=list)  # (value, capex, trips)
    seconds: float = 0.0
    n_evals: int = 0
    front: list[list[Line]] = field(default_factory=list)


class Tracker:
    """Installs a hard evaluation limit on the problem and records every evaluation."""

    def __init__(self, P: Problem, budget: int):
        self.P = P
        self.budget = budget
        P.cache = {}
        P.n_evals = 0
        P.limit = budget
        P.on_eval = self._record
        P.tracker = self
        self.best: list[Line] = []
        self.best_r: Result | None = None
        self.curve: list[tuple[int, float]] = []
        self.seen: list[tuple[list[Line], Result]] = []
        self.stale = 0
        self.best_r = P.evaluate([])

    def _record(self, sol, r: Result) -> None:
        self.seen.append((list(sol), r))
        if self.best_r is None or self.P.better(r, self.best_r):
            self.best, self.best_r = list(sol), r
            self.curve.append((self.P.n_evals, r.value if r.feasible else float("nan")))

    @property
    def used(self) -> int:
        return self.P.n_evals

    def done(self) -> bool:
        return self.used >= self.budget

    def eval(self, sol: list[Line]) -> Result:
        n0 = self.P.n_evals
        r = self.P.evaluate(sol)
        # Cache hits are free; an algorithm that only revisits known solutions would never
        # exhaust its budget, so end the run after a long streak of them.
        self.stale = 0 if self.P.n_evals > n0 else self.stale + 1
        if self.stale > 20 * self.budget:
            raise BudgetExhausted
        return r

    def pareto(self) -> list[tuple[list[Line], Result]]:
        """Non-dominated (trips ↑, capex ↓) among all evaluated solutions within 2× budget."""
        pts = [(s, r) for s, r in self.seen if r.capex <= 2 * self.P.budget_musd]
        pts.sort(key=lambda x: (x[1].capex, -x[1].value))
        front, best = [], -1.0
        for s, r in pts:
            if r.value > best:
                front.append((s, r))
                best = r.value
        return front


def _random_feasible(P: Problem, rng, max_tries: int = 30) -> list[Line]:
    """Random route set packed under the budget using standalone line costs (1 evaluation)."""
    target = int(rng.integers(1, P.max_lines + 1))
    order = rng.permutation(len(P.pool))
    sol: list[Line] = []
    spent = 0.0
    for j in order[: max_tries * target]:
        if len(sol) >= target:
            break
        if spent + P.pool_capex[j] <= P.budget_musd:
            s = P.pool[j]
            sol.append(Line(s if rng.random() < 0.5 else s[::-1], float(rng.choice(HEADWAYS))))
            spent += P.pool_capex[j]
    if sol and not P.evaluate(sol).feasible:  # shared-track capacity etc.
        sol = P.repair(sol, rng)
    return sol


# ---------------------------------------------------------------------- random
def random_search(P: Problem, seed: int, budget: int) -> Run:
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    while not T.done():
        T.eval(_random_feasible(P, rng))
    return Run("random", seed, T.best, T.best_r, T.curve)


# ---------------------------------------------------------------------- greedy
def greedy(P: Problem, seed: int, budget: int, sample: int = 40) -> Run:
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    sol: list[Line] = []
    cur = T.eval(sol)
    while not T.done() and len(sol) < P.max_lines:
        best, best_score = None, 0.0
        for _ in range(sample):
            if T.done():
                break
            cand = sol + [P.random_line(rng)]
            r = T.eval(cand)
            if not r.feasible:
                continue
            score = (r.value - cur.value) / max(r.capex - cur.capex, 1.0)
            if score > best_score:
                best, best_score = cand, score
        if best is None:
            break
        sol, cur = best, P.evaluate(best)
    # spend any remaining budget on first-improvement local search
    while not T.done():
        cand = P.mutate(sol, rng)
        r = T.eval(cand)
        if P.better(r, cur):
            sol, cur = cand, r
    return Run("greedy", seed, T.best, T.best_r, T.curve)


# ------------------------------------------------------------ simulated annealing
def simulated_annealing(P: Problem, seed: int, budget: int, t0: float = 0.05, t1: float = 0.0005) -> Run:
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    sol = _random_feasible(P, rng)
    cur = T.eval(sol)
    while not T.done():
        frac = T.used / budget
        temp = t0 * (t1 / t0) ** frac  # relative temperature (fraction of current trips)
        cand = P.mutate(sol, rng)
        r = T.eval(cand)
        if not r.feasible:
            cand = P.repair(cand, rng)
            r = T.eval(cand)
        if P.better(r, cur):
            sol, cur = cand, r
        elif r.feasible and cur.feasible:
            delta = (r.value - cur.value) / max(abs(cur.value), 1.0)
            if rng.random() < math.exp(delta / temp):
                sol, cur = cand, r
    return Run("sa", seed, T.best, T.best_r, T.curve)


# ------------------------------------------------------------------------ ALNS
def _destroy(P: Problem, sol: list[Line], op: int, rng) -> list[Line]:
    sol = list(sol)
    if not sol:
        return sol
    if op == 0:  # random removal of 1–2 lines
        for _ in range(min(len(sol), int(rng.integers(1, 3)))):
            sol.pop(int(rng.integers(len(sol))))
    elif op == 1:  # related removal: a line and every line sharing a station with it
        i = int(rng.integers(len(sol)))
        st = set(sol[i].stops)
        sol = [ln for j, ln in enumerate(sol) if j != i and not (st & set(ln.stops))]
    else:  # shorten one line by up to 3 stops at one end
        i = int(rng.integers(len(sol)))
        ln = sol[i]
        for _ in range(int(rng.integers(1, 4))):
            t = P.truncate(ln, rng)
            if t is None:
                break
            ln = t
        sol[i] = ln
    return sol


def _repair(P: Problem, T: Tracker, sol: list[Line], op: int, rng, k: int = 6) -> list[Line]:
    sol = list(sol)
    if op == 0 and len(sol) < P.max_lines:  # greedy insertion: best of k sampled pool lines
        best, best_r = None, None
        for _ in range(k):
            if T.done():
                break
            cand = sol + [P.random_line(rng)]
            r = T.eval(cand)
            if best_r is None or P.better(r, best_r):
                best, best_r = cand, r
        return best if best is not None else sol
    if op == 1 and len(sol) < P.max_lines:  # random insertion
        return sol + [P.random_line(rng)]
    if op == 2 and sol:  # extend one line by up to 3 stops
        i = int(rng.integers(len(sol)))
        ln = sol[i]
        for _ in range(int(rng.integers(1, 4))):
            e = P.extend(ln, rng)
            if e is None:
                break
            ln = e
        sol[i] = ln
        return sol
    if sol:  # retune one line's headway
        i = int(rng.integers(len(sol)))
        sol[i] = Line(sol[i].stops, float(rng.choice([h for h in HEADWAYS if h != sol[i].headway])))
    return sol


def alns(
    P: Problem,
    seed: int,
    budget: int,
    segment: int = 25,
    reaction: float = 0.1,
    scores: tuple[float, float, float] = (33.0, 9.0, 13.0),
    t0: float = 0.05,
    t1: float = 0.0005,
) -> Run:
    """Adaptive large neighborhood search (Ropke & Pisinger 2006): roulette-wheel choice of
    destroy/repair operators with weights adapted per segment from their success, and a
    simulated-annealing acceptance criterion with the same cooling schedule as ``sa``."""
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    nd, nr = 3, 4
    wd, wr = np.ones(nd), np.ones(nr)
    sd, sr = np.zeros(nd), np.zeros(nr)
    cd, cr = np.zeros(nd), np.zeros(nr)
    sol = _random_feasible(P, rng)
    cur = T.eval(sol)
    it = 0
    while not T.done():
        temp = t0 * (t1 / t0) ** (T.used / budget)
        d = int(rng.choice(nd, p=wd / wd.sum()))
        r_ = int(rng.choice(nr, p=wr / wr.sum()))
        cand = _repair(P, T, _destroy(P, sol, d, rng), r_, rng)
        if T.done():
            break
        r = T.eval(cand)
        if not r.feasible:
            cand = P.repair(cand, rng)
            r = T.eval(cand)
        gain = 0.0
        if T.best_r is not None and r is T.best_r:
            gain = scores[0]
        if P.better(r, cur):
            gain = max(gain, scores[1])
            sol, cur = cand, r
        elif r.feasible and cur.feasible:
            delta = (r.value - cur.value) / max(abs(cur.value), 1.0)
            if rng.random() < math.exp(delta / temp):
                gain = max(gain, scores[2])
                sol, cur = cand, r
        sd[d] += gain
        sr[r_] += gain
        cd[d] += 1
        cr[r_] += 1
        it += 1
        if it % segment == 0:
            for w, sc, c in ((wd, sd, cd), (wr, sr, cr)):
                m = c > 0
                w[m] = (1 - reaction) * w[m] + reaction * sc[m] / c[m]
                np.maximum(w, 0.05, out=w)
                sc[:] = 0
                c[:] = 0
    return Run("alns", seed, T.best, T.best_r, T.curve)


# ------------------------------------------------------------------------ MMAS
def mmas(
    P: Problem,
    seed: int,
    budget: int,
    ants: int = 10,
    alpha: float = 1.0,
    beta: float = 2.0,
    rho: float = 0.1,
    heuristic: np.ndarray | None = None,
) -> Run:
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    n = len(P.pool)
    eta = heuristic if heuristic is not None else np.ones(n)
    eta = np.maximum(eta / eta.max(), 1e-3)
    tau_max = 1.0
    tau = np.full(n, tau_max)
    gb, gb_r = [], P.evaluate([])
    while not T.done():
        it_best, it_r = None, None
        for _ in range(ants):
            if T.done():
                break
            avail = np.ones(n, bool)
            sol: list[Line] = []
            r = P.evaluate(sol)
            while len(sol) < P.max_lines and avail.any():
                w = np.where(avail, tau**alpha * eta**beta, 0)
                j = int(rng.choice(n, p=w / w.sum()))
                avail[j] = False
                cand = sol + [Line(P.pool[j], float(rng.choice(HEADWAYS)))]
                rc = T.eval(cand)
                if rc.feasible or (not r.feasible and P.better(rc, r)):  # Deb: less violation
                    sol, r = cand, rc
                elif rc.capex > P.budget_musd:
                    # budget reached: stop with probability ∝ how full the budget is
                    if rng.random() < r.capex / P.budget_musd:
                        break
                if T.done():
                    break
            if not r.feasible and not T.done():
                # same structural repair every other algorithm applies to its candidates
                # (UTRP: route count and node coverage).  Never triggers on the DC problem,
                # where construction only accepts feasible additions from a feasible start.
                cand = P.repair(sol, rng)
                rc = T.eval(cand)
                if P.better(rc, r):
                    sol, r = cand, rc
            if it_r is None or P.better(r, it_r):
                it_best, it_r = sol, r
        if it_best is None:
            break
        if P.better(it_r, gb_r):
            gb, gb_r = it_best, it_r
        # evaporation + deposit by iteration-best (alternating with global-best)
        tau *= 1 - rho
        dep_sol, dep_r = (gb, gb_r) if rng.random() < 0.3 else (it_best, it_r)
        if dep_r.feasible and dep_r.value > 0:
            idx = {j for j in (P.pool_id(ln.stops) for ln in dep_sol) if j is not None}
            for j in idx:
                tau[j] += rho * tau_max
        tau_min = (
            tau_max * (1 - 0.05 ** (1 / max(n, 1))) / ((n / 2 - 1) * 0.05 ** (1 / max(n, 1)))
            if n > 2
            else 0.01
        )
        np.clip(tau, tau_min, tau_max, out=tau)
    return Run("mmas", seed, T.best, T.best_r, T.curve)


# -------------------------------------------------------------------------- GA
def _crossover(a: list[Line], b: list[Line], rng, max_lines: int) -> list[Line]:
    """Mumford route-set crossover: alternate parents, preferring lines that add new stations."""
    pa, pb = list(a), list(b)
    child: list[Line] = []
    covered: set[int] = set()
    k = int(rng.integers(1, max_lines + 1))
    src = [pa, pb]
    turn = int(rng.integers(2))
    while len(child) < k and (pa or pb):
        par = src[turn] if src[turn] else src[1 - turn]
        j = int(np.argmax([len(set(ln.stops) - covered) for ln in par]))
        ln = par.pop(j)
        if ln.key() not in {c.key() for c in child}:
            child.append(ln)
            covered |= set(ln.stops)
        turn = 1 - turn
    return child


def genetic(
    P: Problem, seed: int, budget: int, pop_size: int = 30, pc: float = 0.9, pm: float = 0.5, elite: int = 2
) -> Run:
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    pop = [P.repair(_random_feasible(P, rng), rng) for _ in range(pop_size)]
    fit = [T.eval(s) for s in pop]

    def tournament() -> list[Line]:
        i, j = rng.integers(len(pop), size=2)
        return pop[i] if P.better(fit[i], fit[j]) else pop[j]

    while not T.done():
        order = sorted(
            range(len(pop)),
            key=lambda i: (not fit[i].feasible, -fit[i].value if fit[i].feasible else fit[i].violation),
        )
        new = [pop[i] for i in order[:elite]]
        while len(new) < pop_size and not T.done():
            c = (
                _crossover(tournament(), tournament(), rng, P.max_lines)
                if rng.random() < pc
                else list(tournament())
            )
            if rng.random() < pm:
                c = P.mutate(c, rng)
            c = P.repair(c, rng)
            new.append(c)
        pop = new
        fit = [T.eval(s) for s in pop]
    return Run("ga", seed, T.best, T.best_r, T.curve)


# ---------------------------------------------------------------------- NSGA-II
def _nondominated_sort(F: np.ndarray) -> list[np.ndarray]:
    """F: (n, m) objectives to *minimize*."""
    n = len(F)
    dom = (F[:, None, :] <= F[None, :, :]).all(-1) & (F[:, None, :] < F[None, :, :]).any(-1)
    count = dom.sum(0)
    fronts = []
    cur = np.where(count == 0)[0]
    while len(cur):
        fronts.append(cur)
        count = count - dom[cur].sum(0)
        count[np.concatenate(fronts)] = -1
        cur = np.where(count == 0)[0]
    assert sum(len(f) for f in fronts) == n
    return fronts


def _crowding(F: np.ndarray) -> np.ndarray:
    n, m = F.shape
    d = np.zeros(n)
    for k in range(m):
        o = np.argsort(F[:, k])
        d[o[[0, -1]]] = np.inf
        rngk = F[o[-1], k] - F[o[0], k] or 1.0
        d[o[1:-1]] += (F[o[2:], k] - F[o[:-2], k]) / rngk
    return d


def nsga2(P: Problem, seed: int, budget: int, pop_size: int = 40) -> Run:
    """Bi-objective (max trips, min capex) up to 2× the scenario budget."""
    rng = np.random.default_rng(seed)
    T = Tracker(P, budget)
    cap = 2 * P.budget_musd

    def objs(s):
        r = T.eval(s)
        pen = max(r.capex - cap, 0) * 1e3 + P.tph_violation(s) * 1e6
        return np.array([-r.value + pen, r.capex + pen])

    pop = [_random_feasible(P, rng) for _ in range(pop_size)]
    F = np.array([objs(s) for s in pop])
    while not T.done():
        fr = _nondominated_sort(F)
        rank = np.empty(len(pop), int)
        for i, f in enumerate(fr):
            rank[f] = i
        crowd = np.zeros(len(pop))
        for f in fr:
            crowd[f] = _crowding(F[f])

        def tour(pop=pop, rank=rank, crowd=crowd):
            i, j = rng.integers(len(pop), size=2)
            return pop[i] if (rank[i], -crowd[i]) < (rank[j], -crowd[j]) else pop[j]

        kids = []
        while len(kids) < pop_size and not T.done():
            c = _crossover(tour(), tour(), rng, P.max_lines)
            c = P.mutate(c, rng)
            kids.append(c)
        allp = pop + kids
        FA = np.vstack([F, np.array([objs(s) for s in kids])]) if kids else F
        nxt: list[int] = []
        for f in _nondominated_sort(FA):
            if len(nxt) + len(f) <= pop_size:
                nxt += f.tolist()
            else:
                c = _crowding(FA[f])
                nxt += f[np.argsort(-c)[: pop_size - len(nxt)]].tolist()
                break
        pop = [allp[i] for i in nxt]
        F = FA[nxt]
    return Run("nsga2", seed, T.best, T.best_r, T.curve)


ALGORITHMS = {
    "random": random_search,
    "greedy": greedy,
    "sa": simulated_annealing,
    "alns": alns,
    "mmas": mmas,
    "ga": genetic,
}


def run_algorithm(P: Problem, name: str, seed: int, budget: int, **kw) -> Run:
    """Run one algorithm under a hard budget of ``budget`` unique evaluations."""
    t = time.perf_counter()
    fn = nsga2 if name == "nsga2" else ALGORITHMS[name]
    try:
        r = fn(P, seed, budget, **kw)
    except BudgetExhausted:
        r = Run(name, seed, [], P.tracker.best_r)
    T = P.tracker
    r.best, r.result, r.curve = T.best, T.best_r, T.curve  # tracker sees every evaluation
    front = T.pareto()
    r.archive = [(f[1].value, f[1].capex, f[1].trips) for f in front]
    if name == "nsga2":
        r.front = [f[0] for f in front]
    r.seconds = time.perf_counter() - t
    r.n_evals = P.n_evals
    P.limit = None
    P.on_eval = None
    return r
