"""Fast network skims: station→station generalized cost and door-to-door times.

Performance design (v1 evaluated KDE densities point-by-point in Python and rebuilt
pyproj Transformers inside inner loops; a single evaluation took minutes):

* A network is compiled into a *line-expanded* sparse graph — one hub node per
  station, one node per (line, stop position) — so waits and transfers are edge
  costs and a single SciPy C-level Dijkstra call from all active stations returns the
  full station×station skim (~1-5 ms for a WMATA-sized network).
* Zone→station access costs are precomputed once per candidate universe
  (``AccessTable``); per network only array gathers remain.
* All heavy arrays are float32 and contiguous.

Generalized cost (minutes of in-vehicle-time equivalent)::

    GC = w_access·access + w_wait·wait₁ + IVT + Σ_transfers (w_wait·wait + walk + P_xfer) + w_access·egress
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

INF = np.float32(np.inf)


@dataclass
class Weights:
    w_access: float = 2.0  # walk/feeder minute relative to in-vehicle minute (Wardman 2004)
    w_wait: float = 2.0  # waiting minute (Wardman 2004; TCRP 95)
    transfer_penalty: float = 10.0  # minutes per transfer beyond wait/walk (Iseki & Taylor 2009 range 5-15)
    transfer_walk: float = 3.0
    wait_cap: float = 10.0


@dataclass
class CompiledNetwork:
    """A network mapped onto universe station indices."""

    n_universe: int
    lines: list[np.ndarray]  # universe station indices per line
    seg_min: list[np.ndarray]  # in-vehicle minutes per segment
    headway_min: np.ndarray  # peak headway per line
    links: list[tuple[int, int, float]] = field(
        default_factory=list
    )  # walking transfer links (a, b, minutes)
    existing: list[bool] = field(default_factory=list)  # per line: already built (sunk cost)
    names: list[str] = field(default_factory=list)
    modes: list[str] = field(default_factory=list)  # per line: technology (costs, fleet, O&M)

    def node_meta(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Per graph node: (station idx, line idx or -1 for hubs, position on line or -1)."""
        S = self.n_universe
        st = [np.arange(S)]
        li = [np.full(S, -1)]
        po = [np.full(S, -1)]
        for i, s in enumerate(self.lines):
            st.append(s)
            li.append(np.full(len(s), i))
            po.append(np.arange(len(s)))
        return np.concatenate(st), np.concatenate(li), np.concatenate(po)

    @property
    def active(self) -> np.ndarray:
        if not self.lines:
            return np.zeros(0, dtype=np.int64)
        return np.unique(np.concatenate(self.lines))


def _graph(net: CompiledNetwork, w: Weights, *, generalized: bool) -> tuple[csr_matrix, int]:
    S = net.n_universe
    rows, cols, vals = [], [], []
    node = S
    wait_w = w.w_wait if generalized else 1.0
    pen = (w.transfer_penalty if generalized else 0.0) + w.transfer_walk
    line_nodes: dict[int, list[int]] = {}
    for stops, seg, hw in zip(net.lines, net.seg_min, net.headway_min):
        n = len(stops)
        ids = np.arange(node, node + n)
        node += n
        wait = min(hw / 2.0, w.wait_cap)
        board = wait_w * wait + pen  # 'pen' is removed once for the first boarding below
        rows += [stops, ids, ids[:-1], ids[1:]]
        cols += [ids, stops, ids[1:], ids[:-1]]
        vals += [np.full(n, board), np.zeros(n), seg, seg]
        for s, nid in zip(stops.tolist(), ids.tolist()):
            line_nodes.setdefault(s, []).append(nid)
    # Walking transfer links can only be used after alighting (line node at a → hub b),
    # so a pure walk between two stations can never masquerade as a rail trip.
    wl = w.w_access if generalized else 1.0
    for a, b, m in net.links:
        for src, dst in ((a, b), (b, a)):
            ln = line_nodes.get(src, [])
            if ln:
                rows.append(np.array(ln))
                cols.append(np.full(len(ln), dst))
                vals.append(np.full(len(ln), m * wl))
    r = np.concatenate(rows)
    c = np.concatenate(cols)
    v = np.concatenate(vals).astype(np.float64)
    v[v == 0] = 1e-9  # csgraph treats explicit zeros as missing edges
    return csr_matrix((v, (r, c)), shape=(node, node)), pen


def station_skim(
    net: CompiledNetwork, w: Weights, *, generalized: bool = True, return_predecessors: bool = False
):
    """Return (active_idx, T) with T[i, j] = cost from active station i to active station j.

    Diagonal is +inf (a trip that boards and alights at the same station is not a rail trip).
    """
    act = net.active
    if len(act) == 0:
        return act, np.zeros((0, 0), dtype=np.float32)
    G, pen = _graph(net, w, generalized=generalized)
    if return_predecessors:
        D, P = dijkstra(G, directed=True, indices=act, return_predecessors=True)
    else:
        D = dijkstra(G, directed=True, indices=act)
    T = D[:, act] - pen  # remove the transfer penalty charged at first boarding
    T = T.astype(np.float32)
    np.fill_diagonal(T, INF)
    T[T < 0] = INF  # pure walking-link 'trips' are not rail trips
    if return_predecessors:
        return act, T, P, G
    return act, T


@dataclass
class AccessTable:
    """Precomputed zone↔station access for every universe station within range.

    idx[z, k]  universe station index of the k-th nearest candidate (−1 = none)
    gc[z, k]   weighted access cost (min); time[z, k] unweighted minutes
    Separate tables exist for the residential end (origins) and workplace end (destinations).
    """

    idx: np.ndarray
    gc: np.ndarray
    time: np.ndarray


def compact(acc: AccessTable, active_mask: np.ndarray, k: int) -> AccessTable:
    """Keep the k cheapest *active* stations per zone (rows of ``acc`` are sorted by cost).

    Shrinks every later gather from K_universe to k columns and guarantees that a zone
    whose nearest universe candidates are all inactive still sees the active stations
    behind them (up to K_universe away).
    """
    ok = (acc.idx >= 0) & active_mask[np.maximum(acc.idx, 0)]
    order = np.argsort(~ok, axis=1, kind="stable")[:, :k]  # active first, cost order preserved
    keep = np.take_along_axis(ok, order, 1)
    idx = np.where(keep, np.take_along_axis(acc.idx, order, 1), -1)
    gc = np.where(keep, np.take_along_axis(acc.gc, order, 1), INF).astype(np.float32)
    tm = np.where(keep, np.take_along_axis(acc.time, order, 1), INF).astype(np.float32)
    return AccessTable(np.ascontiguousarray(idx), np.ascontiguousarray(gc), np.ascontiguousarray(tm))


def zone_to_station(acc: AccessTable, act: np.ndarray, T: np.ndarray, n_universe: int) -> np.ndarray:
    """ZS[z, j] = min_k acc.gc[z,k] + T[pos(acc.idx[z,k]), j] for active j. Shape (Z, A)."""
    pos = np.full(n_universe + 1, -1, dtype=np.int64)
    pos[act] = np.arange(len(act))
    p = pos[acc.idx]  # (Z, K); -1 for inactive or padding (idx=-1 → pos[-1] == -1)
    Z, K = p.shape
    A = len(act)
    ZS = np.full((Z, A), INF, dtype=np.float32)
    Tpad = np.vstack([T, np.full((1, A), INF, dtype=np.float32)])  # row A = 'no station'
    pp = np.where(p < 0, A, p)
    for k in range(K):
        np.minimum(ZS, acc.gc[:, k : k + 1] + Tpad[pp[:, k]], out=ZS)
    return ZS


def zone_to_station_arg(
    acc: AccessTable, act: np.ndarray, T: np.ndarray, n_universe: int
) -> tuple[np.ndarray, np.ndarray]:
    """As :func:`zone_to_station`, also returning the arg-min access slot k (int8, Z × A)."""
    pos = np.full(n_universe + 1, -1, dtype=np.int64)
    pos[act] = np.arange(len(act))
    p = pos[acc.idx]
    Z, K = p.shape
    A = len(act)
    ZS = np.full((Z, A), INF, dtype=np.float32)
    arg = np.full((Z, A), -1, dtype=np.int8)
    Tpad = np.vstack([T, np.full((1, A), INF, dtype=np.float32)])
    pp = np.where(p < 0, A, p)
    for k in range(K):
        c = acc.gc[:, k : k + 1] + Tpad[pp[:, k]]
        better = c < ZS
        ZS[better] = c[better]
        arg[better] = k
    return ZS, arg


def od_cost_arg(
    ZS: np.ndarray, egr: AccessTable, act: np.ndarray, n_universe: int, o: np.ndarray, d: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """As :func:`od_cost`, also returning the chosen egress station's active position (−1 = none)."""
    pos = np.full(n_universe + 1, -1, dtype=np.int64)
    pos[act] = np.arange(len(act))
    A = len(act)
    pp = np.where(pos[egr.idx] < 0, A, pos[egr.idx])
    ZSpad = np.hstack([ZS, np.full((ZS.shape[0], 1), INF, dtype=np.float32)])
    out = np.full(len(o), INF, dtype=np.float32)
    best = np.full(len(o), -1, dtype=np.int64)
    for k in range(pp.shape[1]):
        col = pp[d, k]
        c = ZSpad[o, col] + egr.gc[d, k]
        b = c < out
        out[b] = c[b]
        best[b] = col[b]
    best[best == A] = -1
    return out, best


def od_cost(
    ZS: np.ndarray,
    egr: AccessTable,
    act: np.ndarray,
    n_universe: int,
    o: np.ndarray,
    d: np.ndarray,
    use_time: bool = False,
) -> np.ndarray:
    """Generalized cost for sparse OD pairs (o[i], d[i])."""
    pos = np.full(n_universe + 1, -1, dtype=np.int64)
    pos[act] = np.arange(len(act))
    A = len(act)
    p = pos[egr.idx]
    pp = np.where(p < 0, A, p)  # column A = inf
    ZSpad = np.hstack([ZS, np.full((ZS.shape[0], 1), INF, dtype=np.float32)])
    cost = egr.time if use_time else egr.gc
    out = np.full(len(o), INF, dtype=np.float32)
    for k in range(pp.shape[1]):
        np.minimum(out, ZSpad[o, pp[d, k]] + cost[d, k], out=out)
    return out
