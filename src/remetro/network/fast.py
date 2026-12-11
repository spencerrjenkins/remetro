"""Fused, multi-threaded kernels for the optimizer's inner loop (Numba, with NumPy fallback).

The objective for one candidate network needs, for ~1.2 M OD pairs,

    GC_od = min_{k} ZS[o, pos(egress_k(d))] + egress_gc[d, k]
    V_od  = v_static_od + β_gc · GC_od,   P_od = logistic(V_od)
    trips = Σ flow_od · P_od,   low = Σ flow_low_od · P_od,   td = Σ flow_td_od · P_od
    logsum = Σ flow_od · ln(1 + exp V_od)      (expected maximum utility; 0 without rail)

The logsum divided by |β_gc| is consumer surplus in generalized minutes
(de Jong et al. 2007), the welfare measure used as the design objective.

NumPy materialises five 1.2 M-element temporaries per k; this kernel does a single
parallel pass with no temporaries (≈ 5-10× faster on 8 cores).
"""

from __future__ import annotations

import numpy as np

try:
    from numba import njit, prange

    HAVE_NUMBA = True
except ImportError:  # pragma: no cover - fallback path is tested separately
    HAVE_NUMBA = False


# no 'ninf'/'nnan': the kernels rely on +inf meaning 'unreachable'
_FM = {"reassoc", "contract", "arcp", "nsz"}

if HAVE_NUMBA:

    @njit(parallel=True, fastmath=_FM, cache=True)
    def _od_trips(ZS, epos, egc, o, d, vstat, bgc, flow, flow_low, flow_td):
        n = o.shape[0]
        K = epos.shape[1]
        nchunk = 256
        step = (n + nchunk - 1) // nchunk
        part = np.zeros((nchunk, 4))
        for c in prange(nchunk):
            t = 0.0
            lo = 0.0
            ls = 0.0
            td = 0.0
            for i in range(c * step, min(n, (c + 1) * step)):
                oi = o[i]
                di = d[i]
                best = np.inf
                for k in range(K):
                    p = epos[di, k]
                    if p < 0:
                        break  # compacted tables: active slots come first
                    g = ZS[oi, p] + egc[di, k]
                    if g < best:
                        best = g
                if best < np.inf:
                    v = vstat[i] + bgc * best
                    ev = np.exp(-v)
                    pr = 1.0 / (1.0 + ev)
                    t += flow[i] * pr
                    lo += flow_low[i] * pr
                    td += flow_td[i] * pr
                    ls += flow[i] * (v + np.log1p(ev) if v > 0 else np.log1p(np.exp(v)))
            part[c, 0] = t
            part[c, 1] = lo
            part[c, 2] = ls
            part[c, 3] = td
        return part[:, 0].sum(), part[:, 1].sum(), part[:, 2].sum(), part[:, 3].sum()

    @njit(parallel=True, fastmath=_FM, cache=True)
    def _zone_to_station(apos, agc, T):
        Z, K = apos.shape
        A = T.shape[1]
        ZS = np.full((Z, A), np.inf, dtype=np.float32)
        for z in prange(Z):
            for k in range(K):
                p = apos[z, k]
                if p < 0:
                    break
                g = agc[z, k]
                for j in range(A):
                    c = g + T[p, j]
                    if c < ZS[z, j]:
                        ZS[z, j] = c
        return ZS


def od_trips(ZS, epos, egc, o, d, vstat, bgc, flow, flow_low, flow_td) -> tuple[float, float, float, float]:
    """(trips, low-wage trips, flow-weighted logsum, transit-dependent trips), unscaled."""
    if HAVE_NUMBA:
        return _od_trips(ZS, epos, egc, o, d, vstat, bgc, flow, flow_low, flow_td)
    A = ZS.shape[1]
    pp = np.where(epos < 0, A, epos)
    ZSpad = np.hstack([ZS, np.full((ZS.shape[0], 1), np.inf, dtype=np.float32)])
    gc = np.full(len(o), np.inf, dtype=np.float32)
    for k in range(pp.shape[1]):
        np.minimum(gc, ZSpad[o, pp[d, k]] + egc[d, k], out=gc)
    ok = np.isfinite(gc)
    v = np.zeros(len(o))
    v[ok] = vstat[ok] + bgc * gc[ok]
    p = np.where(ok, 1 / (1 + np.exp(-v)), 0.0)
    ls = np.where(ok, np.logaddexp(0.0, v), 0.0)
    return float(flow @ p), float(flow_low @ p), float(flow @ ls), float(flow_td @ p)


def zone_to_station_pos(apos, agc, T) -> np.ndarray:
    if HAVE_NUMBA:
        return _zone_to_station(apos, agc, T)
    Z, K = apos.shape
    A = T.shape[1]
    Tpad = np.vstack([T, np.full((1, A), np.inf, dtype=np.float32)])
    pp = np.where(apos < 0, A, apos)
    ZS = np.full((Z, A), np.inf, dtype=np.float32)
    for k in range(K):
        np.minimum(ZS, agc[:, k : k + 1] + Tpad[pp[:, k]], out=ZS)
    return ZS
