"""The network design problem: decision space, constraints and objectives.

Decision variables
    A route set: up to ``max_lines`` new lines, each a simple path in the candidate
    station graph plus a peak headway from ``HEADWAYS``.  Lines already built (in the
    expansion scenario) are fixed and their cost is sunk.

Constraints (hard; checked by :meth:`Problem.feasible`)
    * length 8–45 km, ≤ 40 stations, no repeated station (simple path)
    * every interior turn ≥ ``min_turn_angle_deg`` (no hairpins)
    * track capacity: Σ trains/h over every shared segment ≤ ``track_capacity_tph`` (or the
      existing load, where existing service alone already exceeds it, e.g. a light-rail trunk)
    * track sharing (``design.share_track``): under ``same_mode`` new lines may run only on
      candidate segments and on existing segments of the design mode; a line made entirely
      of one existing line's other-mode segments (the line itself, or a part of it) is
      allowed in the greenfield pool, since it reproduces that line
    * capital cost (P50, incl. fleet and soft costs) ≤ budget

Objectives
    f1 = modeled weekday rail trips (maximize)
    f2 = capital cost P50 (minimize; a constraint in single-objective runs)
    f3 = low-wage-worker rail commuters (reported; equity objective for NSGA-II runs)

Feasible-first comparison (Deb 2000): a feasible solution beats any infeasible one;
infeasible ones are ranked by budget violation.

Route pool
    Candidate lines are generated once per scenario, independent of the optimizer and
    seed (so all algorithms search the same space): shortest run-time paths between
    terminal pairs sampled ∝ activity × activity, diversified with the iterative
    edge-penalty k-shortest-path method (cf. Mumford 2013 route generation;
    Ceder & Wilson 1986), filtered by the design constraints.  Operators may also
    extend/truncate lines beyond the pool.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from ..config import Cfg
from ..cost import CostModel
from ..geo import turn_angle_deg
from ..model import ChoiceParams, Universe

log = logging.getLogger(__name__)
HEADWAYS = (4.0, 6.0, 8.0, 10.0, 12.0)


@dataclass(frozen=True)
class Line:
    stops: tuple[int, ...]
    headway: float = 6.0

    def key(self) -> tuple:
        s = self.stops if self.stops[0] <= self.stops[-1] else self.stops[::-1]
        return (s, self.headway)


@dataclass
class BudgetExhausted(Exception):
    pass


@dataclass
class Result:
    trips: float
    capex: float
    low_wage: float
    feasible: bool
    violation: float
    value: float = 0.0  # the objective being maximized (see Problem.objective)
    surplus_hours: float = 0.0  # weekday consumer surplus vs. no rail, generalized hours
    om_musd: float = 0.0  # annual O&M of the whole network
    td_trips: float = 0.0  # trips by transit-dependent commuters


@dataclass
class Problem:
    U: Universe
    params: ChoiceParams
    cost: CostModel
    fixed: list[dict]  # already-built lines (network JSON line dicts)
    budget_musd: float
    cfg: Cfg
    pool: list[tuple[int, ...]] = field(default_factory=list)
    cache: dict = field(default_factory=dict)
    n_evals: int = 0
    tracker: object = None
    on_eval: object = None  # callback(sol, result) — best-so-far tracking
    limit: int | None = None  # hard cap on unique evaluations (equal budgets across algorithms)

    def __post_init__(self):
        d = self.cfg.design
        self.max_lines = int(d["max_lines"])
        self.min_km, self.max_km = float(d["min_line_km"]), float(d["max_line_km"])
        self.min_turn = float(d["min_turn_angle_deg"])
        self.max_stations = int(d["max_stations_per_line"])
        self.tph_cap = float(self.cfg.service["track_capacity_tph"])
        e = self.U.edges
        S = self.U.S
        self.adj: list[list[int]] = [[] for _ in range(S)]
        for u, v in zip(e["u"].to_numpy(), e["v"].to_numpy()):
            self.adj[u].append(int(v))
            self.adj[v].append(int(u))
        self.edge_km = e["track_m"].to_numpy() / 1000
        dm = self.cfg.design.get("mode", "heavy_rail")
        share = self.cfg.design.get("share_track", "any")
        emode = e["mode"].to_numpy() if "mode" in e else np.full(len(e), dm)
        exist = e["existing"].to_numpy(bool)
        # buildable: new lines may use the edge; foreign: an existing other-mode edge
        self.foreign = exist & (emode != dm) if share == "same_mode" else np.zeros(len(e), bool)
        self.edge_line = e["line"].to_numpy() if "line" in e else np.full(len(e), "")
        if self.foreign.any():
            fset = set(np.where(self.foreign)[0].tolist())
            self.adj = [[v for v in nb if self._eid(u, v) not in fset] for u, nb in enumerate(self.adj)]
        self.fixed_tph = self._fixed_tph()
        self.tph_limit = np.maximum(self.tph_cap, self.fixed_tph)
        self.fixed_compiled = self.U.compile(self.fixed) if self.fixed else None
        # Objective (configs: optimize.objective), maximized subject to the capital budget:
        #   user_benefit — annual consumer surplus from the logit logsum (de Jong et al. 2007),
        #                  valued at the USDOT value of time, M$/yr.
        #   trips        — modeled weekday station entries (FTA-style ridership; sensitivity).
        #   net_benefit  — user_benefit minus annual O&M.  Degenerate here: commute user benefits
        #                  (~$7/trip) are below rail O&M (~$13/trip), so "build nothing" wins.
        self.objective = str(self.cfg.optimize.get("objective", "user_benefit"))
        econ = self.cfg.get("economics", {})
        self.usd_per_hour = float(econ.get("value_of_time_usd_per_hour", 20.10))
        self.days = float(econ.get("annualization_factor", 300))

    # ------------------------------------------------------------- structure
    def _fixed_tph(self) -> np.ndarray:
        tph = np.zeros(len(self.U.edges))
        for ln in self.fixed:
            s = np.array([self.U.id2i[x] for x in ln["stations"]])
            for eid in self._eids(s):
                tph[eid] += 60 / float(ln["headway_peak_min"])
        return tph

    def _eid(self, u: int, v: int) -> int:
        k = self.U.edge_index.get(min(u, v) * self.U.S + max(u, v))
        return -1 if k is None else int(k)

    def _eids(self, s) -> np.ndarray:
        s = np.asarray(s, dtype=np.int64)
        u = np.minimum(s[:-1], s[1:])
        v = np.maximum(s[:-1], s[1:])
        idx = self.U.edge_index.reindex(u * self.U.S + v).to_numpy()
        return idx[~np.isnan(idx)].astype(np.int64)

    def line_km(self, stops) -> float:
        return float(self.edge_km[self._eids(stops)].sum())

    def line_ok(self, stops: tuple[int, ...]) -> bool:
        n = len(stops)
        if n < 2 or n > self.max_stations or len(set(stops)) != n:
            return False
        eids = self._eids(stops)
        if len(eids) != n - 1:  # every hop must be a candidate edge
            return False
        f = self.foreign[eids]
        if f.any() and not (f.all() and len(set(self.edge_line[eids])) == 1):
            return False  # mixes technologies, or joins two other-mode lines
        km = self.line_km(stops)
        if not (self.min_km <= km <= self.max_km):
            return False
        xy = self.U.xy
        return all(
            turn_angle_deg(xy[stops[i - 1]], xy[stops[i]], xy[stops[i + 1]]) >= self.min_turn
            for i in range(1, n - 1)
        )

    def tph_violation(self, sol: list[Line]) -> float:
        tph = self.fixed_tph.copy()
        for ln in sol:
            np.add.at(tph, self._eids(ln.stops), 60 / ln.headway)
        return float(np.maximum(tph - self.tph_limit, 0).sum())

    # ------------------------------------------------------------ evaluation
    def to_lines(self, sol: list[Line]) -> list[dict]:
        out = [dict(ln) for ln in self.fixed]
        for i, ln in enumerate(sol):
            out.append(
                {
                    "id": f"N{i + 1}",
                    "stations": list(ln.stops),
                    "headway_peak_min": ln.headway,
                    "existing": False,
                }
            )
        return out

    @staticmethod
    def key(sol: list[Line]) -> str:
        return hashlib.blake2b(repr(sorted(ln.key() for ln in sol)).encode(), digest_size=12).hexdigest()

    def evaluate(self, sol: list[Line]) -> Result:
        k = self.key(sol)
        if k in self.cache:
            return self.cache[k]
        if self.limit is not None and self.n_evals >= self.limit:
            raise BudgetExhausted
        self.n_evals += 1
        net = self.U.compile(self.to_lines(sol))
        ob = self.U.objective_fast(net, self.params)
        capex = self.cost.capex(net)
        om = self.cost.om_musd(net)
        viol = (
            max(capex - self.budget_musd, 0.0) / max(self.budget_musd, 1.0)
            + self.tph_violation(sol) / self.tph_cap
            + max(len(sol) - self.max_lines, 0)
        )
        benefit = ob.surplus_hours * self.usd_per_hour * self.days / 1e6
        if self.objective == "trips":
            value = ob.trips
        elif self.objective == "net_benefit":
            value = benefit - om
        else:
            value = benefit
        r = Result(ob.trips, capex, ob.low_wage, viol <= 0, viol, value, ob.surplus_hours, om, ob.td_trips)
        self.cache[k] = r
        if self.on_eval is not None:
            self.on_eval(sol, r)
        return r

    @staticmethod
    def better(a: Result, b: Result) -> bool:
        """Deb's feasibility rules."""
        if a.feasible != b.feasible:
            return a.feasible
        if not a.feasible:
            return a.violation < b.violation
        return a.value > b.value

    # ------------------------------------------------------------ route pool
    def build_pool(self, n_pairs: int = 1200, k_alt: int = 3, seed: int = 0) -> list[tuple[int, ...]]:
        rng = np.random.default_rng(seed)
        U = self.U
        e = U.edges
        S = U.S
        w = e["time_s"].to_numpy().astype(float)
        w = np.where(self.foreign, np.inf, w)  # the route pool never crosses another technology's track
        dens = U.stations["density"].to_numpy().astype(float)
        weight = np.maximum(dens, 1.0) ** 0.75  # activity-weighted terminals, tempered for spatial diversity
        weight /= weight.sum()
        xy = U.xy
        pool: set[tuple[int, ...]] = set()
        pairs = []
        tries = 0
        while len(pairs) < n_pairs and tries < n_pairs * 50:
            tries += 1
            a, b = rng.choice(S, 2, replace=False, p=weight)
            if self.min_km * 1000 <= np.hypot(*(xy[a] - xy[b])) <= self.max_km * 1000 / 1.15:
                pairs.append((int(a), int(b)))
        src = np.unique([p[0] for p in pairs])
        pen = np.ones(len(e))
        ok = np.isfinite(w)
        for _ in range(k_alt):
            G = csr_matrix(
                (
                    np.r_[(w * pen)[ok], (w * pen)[ok]],
                    (
                        np.r_[e["u"].to_numpy()[ok], e["v"].to_numpy()[ok]],
                        np.r_[e["v"].to_numpy()[ok], e["u"].to_numpy()[ok]],
                    ),
                ),
                shape=(S, S),
            )
            _, P = dijkstra(G, directed=True, indices=src, return_predecessors=True)
            row = {s: i for i, s in enumerate(src)}
            for a, b in pairs:
                path = [b]
                pr = P[row[a]]
                while path[-1] != a and pr[path[-1]] >= 0:
                    path.append(int(pr[path[-1]]))
                if path[-1] != a:
                    continue
                t = tuple(path[::-1])
                if self.line_ok(t):
                    pool.add(t if t[0] <= t[-1] else t[::-1])
                pen[self._eids(t)] *= 1.6  # diversify the next alternative (edge-penalty k-SP)
        self.set_pool(sorted(pool))
        log.info("route pool: %d feasible lines from %d terminal pairs", len(self.pool), len(pairs))
        return self.pool

    def set_pool(self, pool: list[tuple[int, ...]]) -> None:
        self.pool = [tuple(int(x) for x in p) for p in pool]
        self._pool_id = {p: i for i, p in enumerate(self.pool)}
        self._pool_id.update({p[::-1]: i for i, p in enumerate(self.pool)})
        # standalone capital cost of each pool line (cheap, deterministic constraint function;
        # not counted against the evaluation budget, which counts ridership evaluations)
        base = self.cost.capex(self.fixed_compiled) if self.fixed_compiled else 0.0
        self.pool_capex = np.array(
            [self.cost.capex(self.U.compile(self.to_lines([Line(p)]))) - base for p in self.pool]
        )

    def pool_id(self, stops: tuple[int, ...]) -> int | None:
        return self._pool_id.get(tuple(stops))

    # ------------------------------------------------------------- operators
    def random_line(self, rng: np.random.Generator) -> Line:
        s = self.pool[rng.integers(len(self.pool))]
        return Line(s if rng.random() < 0.5 else s[::-1], float(rng.choice(HEADWAYS)))

    def extend(self, ln: Line, rng: np.random.Generator) -> Line | None:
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

    def truncate(self, ln: Line, rng: np.random.Generator) -> Line | None:
        t = ln.stops[1:] if rng.random() < 0.5 else ln.stops[:-1]
        return Line(t, ln.headway) if self.line_ok(t) else None

    def mutate(self, sol: list[Line], rng: np.random.Generator) -> list[Line]:
        """One random neighborhood move; always returns a structurally valid route set."""
        sol = list(sol)
        ops = ["add", "remove", "replace", "extend", "truncate", "headway"]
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
            if op == "headway":
                sol[i] = Line(sol[i].stops, float(rng.choice([h for h in HEADWAYS if h != sol[i].headway])))
                return sol
            new = self.extend(sol[i], rng) if op == "extend" else self.truncate(sol[i], rng)
            if new is not None:
                sol[i] = new
                return sol
        return sol

    def repair(self, sol: list[Line], rng: np.random.Generator) -> list[Line]:
        """Drop/thin lines until the route set fits the budget and track capacity."""
        sol = list(sol)[: self.max_lines]
        for _ in range(4 * self.max_lines):
            r = self.evaluate(sol)
            if r.feasible or not sol:
                return sol
            i = int(rng.integers(len(sol)))
            if rng.random() < 0.5 and sol[i].headway < HEADWAYS[-1]:
                sol[i] = Line(sol[i].stops, HEADWAYS[HEADWAYS.index(sol[i].headway) + 1])
            else:
                sol = sol[:i] + sol[i + 1 :]
        return sol

    def network_json(self, sol: list[Line], name: str, base: dict | None = None) -> dict:
        """Network JSON (same schema as baselines) for export and full evaluation."""
        U = self.U
        st = U.stations
        lines = [dict(ln) for ln in self.fixed]
        palette = [
            "#e6194b",
            "#3cb44b",
            "#4363d8",
            "#f58231",
            "#911eb4",
            "#46f0f0",
            "#f032e6",
            "#9a6324",
            "#008080",
            "#800000",
        ]
        for i, ln in enumerate(sol):
            ids = [str(st["id"].iat[s]) for s in ln.stops]
            seg = U.seg_minutes(np.array(ln.stops)) * 60
            eids = self._eids(ln.stops)
            lines.append(
                {
                    "id": f"N{i + 1}",
                    "name": f"Line N{i + 1}",
                    "color": palette[i % len(palette)],
                    "stations": ids,
                    "seg_time_s": seg.round(1).tolist(),
                    "track_m": (self.edge_km[eids] * 1000).round(1).tolist(),
                    "headway_peak_min": ln.headway,
                    "headway_offpeak_min": max(
                        ln.headway, float(self.cfg.service["default_offpeak_headway_min"])
                    ),
                    "existing": False,
                    "mode": self.cfg.design.get("mode", "heavy_rail"),
                }
            )
        used = {s for ln in lines for s in ln["stations"]}
        stations = [
            {
                "id": str(r.id),
                "name": str(r.name),
                "lon": float(r.lon),
                "lat": float(r.lat),
                "kind": str(r.kind),
            }
            for r in st.itertuples()
            if str(r.id) in used
        ]
        out = {"name": name, "stations": stations, "lines": lines}
        if base and base.get("transfer_links"):
            out["transfer_links"] = base["transfer_links"]
        return out
