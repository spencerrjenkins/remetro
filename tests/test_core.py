"""Unit tests on synthetic inputs (no downloaded data required)."""

from __future__ import annotations

import numpy as np
import pytest

from remetro.geo import haversine_m, mercator_scale_factor, turn_angle_deg
from remetro.network.fast import HAVE_NUMBA, od_trips, zone_to_station_pos
from remetro.network.runtime import fit, run_time_s
from remetro.network.skim import (
    AccessTable,
    CompiledNetwork,
    Weights,
    compact,
    od_cost,
    station_skim,
    zone_to_station,
)


# ------------------------------------------------------------------ geometry
def test_mercator_inflation_at_dc():
    # v1 measured distances in EPSG:3857; at DC's latitude that inflates lengths ~29%
    assert mercator_scale_factor(38.9) == pytest.approx(1.2853, abs=1e-3)


def test_haversine_one_degree_latitude():
    assert haversine_m(-77.0, 38.0, -77.0, 39.0) == pytest.approx(111_195, rel=2e-3)


def test_turn_angle():
    a, b = np.array([0.0, 0.0]), np.array([1.0, 0.0])
    assert turn_angle_deg(a, b, np.array([2.0, 0.0])) == pytest.approx(180)
    assert turn_angle_deg(a, b, np.array([1.0, 1.0])) == pytest.approx(90)


# -------------------------------------------------------------- run-time model
def test_runtime_profiles():
    kw = dict(vmax_kmh=90, accel=1.0, decel=1.0, dwell_s=0, padding=1.0)
    v = 25.0
    d_crit = v * v  # v²/2 · (1/a + 1/d)
    # continuity at the triangular/trapezoidal switch
    assert run_time_s(d_crit - 1e-6, **kw) == pytest.approx(run_time_s(d_crit + 1e-6, **kw), rel=1e-6)
    # long segments approach cruise speed
    assert run_time_s(100_000, **kw) == pytest.approx(100_000 / v + v, rel=1e-9)
    # monotone in distance
    d = np.linspace(100, 5000, 50)
    assert np.all(np.diff(run_time_s(d, **kw)) > 0)


def test_runtime_fit_recovers_parameters():
    rng = np.random.default_rng(0)
    d = rng.uniform(600, 5000, 200)
    t = run_time_s(d, 80, 0.8, 0.8, 25, 1.0) + rng.normal(0, 2, d.size)
    r = fit(d, t)
    assert r["params"]["vmax_kmh"] == pytest.approx(80, rel=0.05)
    # acceleration and dwell trade off (weakly identified); predictions must still be exact
    assert r["params"]["accel"] == pytest.approx(0.8, rel=0.3)
    assert r["mae_s"] < 3
    assert r["r2"] > 0.99


# ---------------------------------------------------------------------- skims
def _two_lines() -> CompiledNetwork:
    # stations 0-1-2 on line A (2 min hops, headway 4) and 3-1-4 on line B (3 min hops, headway 10)
    return CompiledNetwork(
        n_universe=6,
        lines=[np.array([0, 1, 2]), np.array([3, 1, 4])],
        seg_min=[np.array([2.0, 2.0]), np.array([3.0, 3.0])],
        headway_min=np.array([4.0, 10.0]),
        links=[(2, 5, 4.0)],  # station 5 is not served by any line
    )


def test_skim_costs_and_transfer_penalty_once():
    w = Weights(w_access=2, w_wait=2, transfer_penalty=10, transfer_walk=3, wait_cap=10)
    act, T = station_skim(_two_lines(), w)
    pos = {s: i for i, s in enumerate(act)}
    # same line: 2·wait(2) + 4 min in-vehicle
    assert T[pos[0], pos[2]] == pytest.approx(2 * 2 + 4)
    # one transfer at 1: 2·2 + 2 + (2·5 + 10 + 3) + 3
    assert T[pos[0], pos[4]] == pytest.approx(4 + 2 + 23 + 3)
    assert np.all(np.isinf(np.diag(T)))


def test_walking_link_only_after_riding():
    w = Weights()
    net = _two_lines()
    act, T = station_skim(net, w)
    assert 5 not in act  # unserved station never becomes an origin or destination


def test_unweighted_skim_is_minutes():
    act, T = station_skim(_two_lines(), Weights(), generalized=False)
    pos = {s: i for i, s in enumerate(act)}
    # wait 2 + 4 riding (no penalty, unit weights)
    assert T[pos[0], pos[2]] == pytest.approx(6.0)


def _access(Z: int, S: int, K: int, rng) -> AccessTable:
    idx = np.stack([rng.permutation(S)[:K] for _ in range(Z)]).astype(np.int32)
    gc = np.sort(rng.uniform(1, 30, (Z, K)).astype(np.float32), axis=1)
    return AccessTable(idx, gc, gc / 2)


def test_compact_keeps_cheapest_active_in_order():
    rng = np.random.default_rng(1)
    acc = _access(50, 20, 8, rng)
    mask = np.zeros(20, bool)
    mask[rng.choice(20, 7, replace=False)] = True
    c = compact(acc, mask, 3)
    for z in range(50):
        want = [(i, g) for i, g in zip(acc.idx[z], acc.gc[z]) if mask[i]][:3]
        got = [(i, g) for i, g in zip(c.idx[z], c.gc[z]) if i >= 0]
        assert got == want


def test_fused_kernel_matches_numpy():
    rng = np.random.default_rng(2)
    Z, S, K, N = 40, 15, 4, 3000
    act = np.sort(rng.choice(S, 9, replace=False))
    A = len(act)
    T = rng.uniform(5, 60, (A, A)).astype(np.float32)
    np.fill_diagonal(T, np.inf)
    mask = np.zeros(S, bool)
    mask[act] = True
    orig = compact(_access(Z, S, 8, rng), mask, K)
    dest = compact(_access(Z, S, 8, rng), mask, K)
    o = rng.integers(0, Z, N)
    d = rng.integers(0, Z, N)
    gc = od_cost(zone_to_station(orig, act, T, S), dest, act, S, o, d)
    vstat = rng.normal(-3, 1, N)
    flow = rng.uniform(0, 10, N)
    low = flow * 0.3
    p = np.where(np.isfinite(gc), 1 / (1 + np.exp(-(vstat - 0.05 * np.where(np.isfinite(gc), gc, 0)))), 0)
    pos = np.full(S + 1, -1, dtype=np.int64)
    pos[act] = np.arange(A)
    ZS = zone_to_station_pos(pos[orig.idx], orig.gc, T)
    np.testing.assert_allclose(ZS, zone_to_station(orig, act, T, S), rtol=1e-6)
    td = flow * 0.1
    v = vstat - 0.05 * np.where(np.isfinite(gc), gc, 0)
    logsum = np.where(np.isfinite(gc), np.log1p(np.exp(v)), 0.0)
    tot, lo, ls, t_td = od_trips(ZS, pos[dest.idx], dest.gc, o, d, vstat, -0.05, flow, low, td)
    assert tot == pytest.approx(float(flow @ p), rel=1e-5)
    assert lo == pytest.approx(float(low @ p), rel=1e-5)
    assert ls == pytest.approx(float(flow @ logsum), rel=1e-5)
    assert t_td == pytest.approx(float(td @ p), rel=1e-5)
    # NumPy fallback agrees with the Numba kernel
    import remetro.network.fast as fast

    have, fast.HAVE_NUMBA = fast.HAVE_NUMBA, False
    try:
        ref = od_trips(ZS, pos[dest.idx], dest.gc, o, d, vstat, -0.05, flow, low, td)
    finally:
        fast.HAVE_NUMBA = have
    np.testing.assert_allclose([tot, lo, ls, t_td], ref, rtol=1e-5)


def test_logsum_is_stable_for_large_utilities():
    ZS = np.zeros((1, 1), dtype=np.float32)
    epos = np.zeros((1, 1), dtype=np.int64)
    egc = np.zeros((1, 1), dtype=np.float32)
    one = np.ones(2)
    _, _, ls, _ = od_trips(
        ZS, epos, egc, np.zeros(2, int), np.zeros(2, int), np.array([800.0, -800.0]), -0.05, one, one, one
    )
    assert ls == pytest.approx(800.0)


@pytest.mark.skipif(not HAVE_NUMBA, reason="numba not installed")
def test_kernel_handles_unreachable():
    ZS = np.full((2, 2), np.inf, dtype=np.float32)
    epos = np.array([[0, 1], [-1, -1]])
    egc = np.ones((2, 2), dtype=np.float32)
    tot, _, ls, _ = od_trips(
        ZS,
        epos,
        egc,
        np.array([0, 1]),
        np.array([0, 1]),
        np.zeros(2),
        -0.1,
        np.ones(2),
        np.ones(2),
        np.ones(2),
    )
    assert ls == 0.0
    assert tot == 0.0


# ------------------------------------------------------------- choice model
def test_choice_gradient_matches_finite_differences():
    from remetro.choice import Estimator

    rng = np.random.default_rng(3)
    est = Estimator.__new__(Estimator)
    N, nT = 4000, 40
    est.t = rng.integers(0, nT, N)
    est.f = rng.uniform(1, 20, N)
    est.X = np.column_stack(
        [
            np.ones(N),
            rng.uniform(10, 120, N),
            rng.normal(1.5, 0.7, N),
            rng.uniform(0, 0.5, N),
            rng.normal(1, 1, N),
        ]
    )
    est.access = rng.random(N) > 0.2
    est.nT = nT
    est.F = np.bincount(est.t, est.f, nT)
    est.n = rng.integers(200, 2000, nT).astype(float)
    est.y = np.floor(est.n * rng.uniform(0.01, 0.2, nT))
    est.valid = np.ones(nT, bool)
    beta = np.array([-2.0, -0.04, 0.5, 1.0, 0.3])
    _, g = est.nll(beta)
    num = np.zeros_like(beta)
    for k in range(5):
        e = np.zeros(5)
        e[k] = 1e-6
        num[k] = (est.nll(beta + e)[0] - est.nll(beta - e)[0]) / 2e-6
    np.testing.assert_allclose(g, num, rtol=1e-4, atol=1e-7)


def test_choice_fit_recovers_coefficients():
    from remetro.choice import Estimator

    rng = np.random.default_rng(4)
    est = Estimator.__new__(Estimator)
    N, nT = 60_000, 600
    est.t = rng.integers(0, nT, N)
    est.f = rng.uniform(1, 5, N)
    gc = rng.uniform(10, 120, N)
    est.X = np.column_stack(
        [np.ones(N), gc, np.log(rng.uniform(1, 30, N)), rng.uniform(0, 0.6, N), rng.normal(1, 1, N)]
    )
    est.access = np.ones(N, bool)
    est.nT = nT
    est.F = np.bincount(est.t, est.f, nT)
    true = np.array([-1.5, -0.05, 0.4, 1.5, 0.5])
    p = 1 / (1 + np.exp(-(est.X @ true)))
    share = np.bincount(est.t, est.f * p, nT) / est.F
    est.n = np.full(nT, 5000.0)
    est.y = rng.binomial(5000, share).astype(float)
    est.valid = np.ones(nT, bool)
    b = est.fit()
    assert b[1] == pytest.approx(true[1], abs=0.01)


# --------------------------------------------------------------- optimization
def test_a12_and_pareto():
    from remetro.optimize.algorithms import _nondominated_sort
    from remetro.optimize.experiment import a12

    assert a12(np.array([3, 4, 5]), np.array([0, 1, 2])) == 1.0
    assert a12(np.array([1, 2]), np.array([1, 2])) == 0.5
    F = np.array([[0, 0], [1, 1], [0, 2], [2, 0], [3, 3]])
    fronts = _nondominated_sort(F)
    assert set(fronts[0]) == {0}
    assert set(fronts[1]) == {1, 2, 3}
    assert set(fronts[2]) == {4}


def test_line_key_orientation_invariant():
    from remetro.optimize.problem import Line

    assert Line((1, 2, 3), 6.0).key() == Line((3, 2, 1), 6.0).key()
    assert Line((1, 2, 3), 6.0).key() != Line((1, 2, 3), 8.0).key()


def test_lognormal_p80():
    from remetro.cost import _lognormal

    x = _lognormal(100, 150, 200_000, np.random.default_rng(5))
    assert np.percentile(x, 50) == pytest.approx(100, rel=0.02)
    assert np.percentile(x, 80) == pytest.approx(150, rel=0.02)


def test_palma():
    from remetro.evaluate import palma

    v = np.arange(1, 11, dtype=float)
    w = np.ones(10)
    assert palma(v, w) == pytest.approx(10 / np.mean([1, 2, 3, 4]))


# ------------------------------------------------------------------ optimization rules
def test_deb_feasibility_rules():
    from remetro.optimize.problem import Problem, Result

    feas_lo = Result(100.0, 1.0, 0.0, True, 0.0, value=100.0)
    feas_hi = Result(200.0, 1.0, 0.0, True, 0.0, value=200.0)
    inf_small = Result(999.0, 1.0, 0.0, False, 0.1, value=999.0)
    inf_big = Result(999.0, 1.0, 0.0, False, 0.5, value=999.0)
    assert Problem.better(feas_lo, inf_small)  # any feasible beats any infeasible
    assert not Problem.better(inf_small, feas_lo)
    assert Problem.better(feas_hi, feas_lo)  # feasible: higher objective value wins
    assert Problem.better(inf_small, inf_big)  # infeasible: smaller violation wins


def test_evaluation_budget_is_hard_and_cache_is_free():
    from types import SimpleNamespace

    from remetro.model import Objective
    from remetro.optimize.problem import BudgetExhausted, Problem

    calls = []
    stub = SimpleNamespace(
        cache={},
        limit=2,
        n_evals=0,
        key=lambda sol: tuple(sol),
        U=SimpleNamespace(
            compile=lambda lines: lines,
            objective_fast=lambda net, p: calls.append(1) or Objective(1.0, 0.0, 1.0, 0.0),
        ),
        to_lines=lambda sol: sol,
        params=None,
        cost=SimpleNamespace(capex=lambda net: 5.0, om_musd=lambda net: 1.0),
        objective="user_benefit",
        usd_per_hour=20.0,
        days=300.0,
        budget_musd=10.0,
        tph_violation=lambda sol: 0.0,
        tph_cap=30.0,
        max_lines=9,
        on_eval=None,
    )
    Problem.evaluate(stub, ["a"])
    Problem.evaluate(stub, ["b"])
    Problem.evaluate(stub, ["a"])  # cached: does not count
    assert stub.n_evals == 2 and len(calls) == 2
    with pytest.raises(BudgetExhausted):
        Problem.evaluate(stub, ["c"])


# ------------------------------------------------------------------ UTRP benchmark
def _published_mandl_routes(title: str) -> list:
    from remetro.benchmarks.utrp import DATA
    from remetro.optimize.problem import Line

    lines = (DATA / "mandl" / "literature_solutions.txt").read_text().splitlines()
    i = lines.index(title)
    k = int(lines[i + 1])
    return [Line(tuple(int(x) - 1 for x in r.split("-"))) for r in lines[i + 2 : i + 2 + k]]


def test_utrp_evaluator_reproduces_published_mandl_solution():
    """Mumford (2013) reports C_p = 10.27 min and d0 = 95.38% for her best-passenger
    6-route Mandl network; our evaluator must reproduce both."""
    from remetro.benchmarks.utrp import UTRPProblem

    P = UTRPProblem.from_name("mandl")
    sol = _published_mandl_routes("Mumford (2013) 6 best passenger")
    r = P.evaluate(sol)
    assert r.feasible
    assert r.trips == pytest.approx(10.27, abs=0.005)
    assert P.transfer_shares(sol)["d0"] == pytest.approx(0.9538, abs=0.001)


def test_utrp_infeasible_when_routes_missing():
    from remetro.benchmarks.utrp import UTRPProblem

    P = UTRPProblem.from_name("mandl")
    sol = _published_mandl_routes("Mumford (2013) 6 best passenger")[:3]
    r = P.evaluate(sol)
    assert not r.feasible and r.violation >= 3


# ------------------------------------------------------ indicators (v2.0 additions)
def test_hypervolume_2d_matches_hand_computation():
    from remetro.optimize.indicators import hypervolume_2d, nondominated

    pts = [(10, 2), (15, 5), (12, 6), (5, 1)]  # (12, 6) is dominated by (15, 5)
    assert nondominated(np.array(pts, float)).tolist() == [[5, 1], [10, 2], [15, 5]]
    # ref (0, 10): strips [1,2)*5 + [2,5)*10 + [5,10)*15 = 5 + 30 + 75
    assert hypervolume_2d(pts, 0, 10) == pytest.approx(110)
    assert hypervolume_2d([(1, 20)], 0, 10) == 0.0  # beyond the budget
    assert hypervolume_2d([], 0, 10) == 0.0


def test_tld_moment_gradient_matches_finite_differences():
    """The trip-length moment's analytic gradient (choice.Estimator._tld) is exact."""
    from remetro.choice import Estimator

    rng = np.random.default_rng(1)
    n, k = 400, 5
    est = Estimator.__new__(Estimator)
    est.X = np.column_stack([np.ones(n), rng.uniform(5, 60, n), rng.normal(size=(n, k - 2))])
    est.f = rng.uniform(1, 10, n)
    est.access = np.ones(n, bool)
    est.set_tld(rng.integers(-1, 4, n), np.array([0.1, 0.3, 0.4, 0.2]), 1000.0)
    beta = np.array([0.2, -0.05, 0.3, -0.2, 0.1])

    def ll(b):
        v = est.X @ b
        return est._tld(1 / (1 + np.exp(-v)))

    _, g = ll(beta)
    eps = 1e-6
    num = [(ll(beta + eps * e)[0] - ll(beta - eps * e)[0]) / (2 * eps) for e in np.eye(k)]
    assert g == pytest.approx(num, rel=1e-4, abs=1e-6)


def test_increments_bcr_and_cig_measures():
    from remetro.evaluate import add_increments

    cfg = {"economics": {"annualization_factor": 300, "cig_transit_dependent_weight": 2.0}}

    class C(dict):
        def get(self, k, d=None):
            return dict.get(self, k, d)

    base = {
        "key": "base",
        "weekday_trips": 1000.0,
        "transit_dependent_trips": 100.0,
        "user_benefit": {"musd_per_year": 50.0},
        "lines": [{"id": "A", "boardings": 1000.0}],
        "cost": {"om_musd_per_year": 10.0, "capex_full_replacement_musd": 0.0},
    }
    rep = {
        "key": "expansion_x",
        "weekday_trips": 1500.0,
        "transit_dependent_trips": 300.0,
        "user_benefit": {"musd_per_year": 80.0},
        "lines": [{"id": "A", "boardings": 1100.0}, {"id": "N1", "boardings": 600.0}],
        "cost": {
            "om_musd_per_year": 15.0,
            "capex_p50_musd": 100.0,
            "crf": 0.1,
            "capex_full_replacement_musd": 0,
        },
    }
    add_increments(rep, base, C(cfg))
    inc = rep["incremental"]
    annual = 100 * 0.1 + 5  # M$/yr
    assert inc["annualized_cost_musd"] == pytest.approx(annual)
    assert inc["user_benefit_musd_per_year"] == pytest.approx(30)
    assert inc["bcr"] == pytest.approx(30 / annual)
    assert inc["usd_per_new_trip"] == pytest.approx(annual * 1e6 / (500 * 300))
    # only the new line counts as the project; TD share 300/1500 = 0.2 → weight 1 + 0.2
    assert inc["cig"]["project_boardings_per_weekday"] == 600
    assert inc["cig"]["weighted_project_boardings"] == pytest.approx(600 * 1.2)
    assert inc["dominates_comparator"] is False

    # A greenfield system cheaper than the comparator's replacement value and with more
    # benefit dominates it: no negative "ratios" are reported.
    base["cost"]["capex_full_replacement_musd"] = 1000.0
    g = dict(
        rep, key="greenfield", cost=dict(rep["cost"], capex_full_replacement_musd=900.0, om_musd_per_year=9.0)
    )
    add_increments(g, base, C(cfg))
    gi = g["incremental"]
    assert gi["annualized_cost_musd"] < 0 and gi["dominates_comparator"] is True
    assert gi["bcr"] is None and gi["usd_per_new_trip"] is None
    assert gi["cig"]["annualized_cost_per_project_boarding_usd"] is None


def test_od_aliases_cover_every_renamed_station():
    import yaml

    from remetro import paths

    ALIASES = yaml.safe_load((paths.ROOT / "data/reference/dc/od_station_aliases.yaml").read_text())
    assert ALIASES["White Flint"] == "North Bethesda"
    assert ALIASES["Prince George's Plaza"] == "Hyattsville Crossing"
    assert len(set(ALIASES.values())) == len(ALIASES)  # one-to-one


@pytest.mark.parametrize("algo", ["random", "greedy", "sa", "alns", "mmas", "ga", "nsga2"])
def test_every_algorithm_finds_a_feasible_utrp_route_set(algo):
    """Regression: MMAS once never repaired its constructions and returned no feasible set."""
    from remetro.benchmarks.utrp import _bench_task

    r = _bench_task("mumford0", algo, 11, 600)
    assert r["feasible"] and np.isfinite(r["cp"])


def test_new_lines_pay_for_their_own_trains():
    """A new line's rolling stock depends on its own headway, not on its share of running time."""
    from types import SimpleNamespace

    from remetro.cost import CostModel

    cm = CostModel.__new__(CostModel)  # only the fleet arithmetic is under test
    cfg = SimpleNamespace(design={"mode": "light_rail"}, service={"default_offpeak_headway_min": 15})
    cm.U = SimpleNamespace(cfg=cfg)
    cm.mode_params = {}
    hours = {
        "weekday_peak": 6,
        "weekday_offpeak": 13,
        "weekend_hours": 18,
        "weekdays": 255,
        "weekend_days": 110,
    }
    cm.p = {"cars_per_train": 3, "spare_ratio": 0.2, "car_musd": {"p50": 5.0}, "service_hours": hours}
    old, new = np.array([30.0]), np.array([20.0])  # one-way running minutes

    def net(headway):
        return SimpleNamespace(
            lines=[0, 1], seg_min=[old, new], headway_min=[15.0, headway], existing=[True, False]
        )

    cm.sunk = True
    # cycle = 2 x 20 x 1.1 = 44 min: 11 trains every 4 min, 4 every 12 min; a car costs 3 x 1.2 x 5
    assert cm._fleet_capex(net(4.0)) == pytest.approx(11 * 18.0)
    assert cm._fleet_capex(net(12.0)) == pytest.approx(4 * 18.0)
    cm.sunk = False  # replacement cost: the old line's 5 trains (66 / 15) are bought as well
    assert cm._fleet_capex(net(4.0)) == pytest.approx((5 + 11) * 18.0)


def test_resumed_runs_can_be_saved(tmp_path):
    """Rows loaded from the cache hold JSON text and new rows hold lists; both must save."""
    import json

    import pandas as pd

    from remetro.optimize.experiment import _save

    new = {"best": [[[1, 2], 4.0]], "curve": [[1, 2.0]], "front": [[1.0, 2.0, 3.0]]}
    cached = {k: json.dumps(v) for k, v in new.items()}
    _save([cached, new], tmp_path / "runs.parquet")
    out = pd.read_parquet(tmp_path / "runs.parquet")
    assert out.iloc[0].to_dict() == out.iloc[1].to_dict() == cached
