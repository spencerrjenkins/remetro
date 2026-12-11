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

    feas_lo = Result(100.0, 1.0, 0.0, True, 0.0)
    feas_hi = Result(200.0, 1.0, 0.0, True, 0.0)
    inf_small = Result(999.0, 1.0, 0.0, False, 0.1)
    inf_big = Result(999.0, 1.0, 0.0, False, 0.5)
    assert Problem.better(feas_lo, inf_small)  # any feasible beats any infeasible
    assert not Problem.better(inf_small, feas_lo)
    assert Problem.better(feas_hi, feas_lo)  # feasible: more trips wins
    assert Problem.better(inf_small, inf_big)  # infeasible: smaller violation wins


def test_evaluation_budget_is_hard_and_cache_is_free():
    from types import SimpleNamespace

    from remetro.optimize.problem import BudgetExhausted, Problem

    calls = []
    stub = SimpleNamespace(
        cache={},
        limit=2,
        n_evals=0,
        key=lambda sol: tuple(sol),
        U=SimpleNamespace(
            compile=lambda lines: lines, trips_fast=lambda net, p: (calls.append(1) or 1.0, 0.0)
        ),
        to_lines=lambda sol: sol,
        params=None,
        cost=SimpleNamespace(capex=lambda net: 5.0),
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
