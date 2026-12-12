"""The evaluation core shared by calibration, optimization and reporting.

``Universe`` holds everything that does not change between candidate networks
(zones, OD flows, candidate stations/segments, access tables, mode-choice
covariates) as contiguous NumPy arrays, so that evaluating a network is:

    compile lines → 1 sparse Dijkstra → 2 array gathers → logistic → sum

which takes tens of milliseconds (v1: minutes per evaluation).
"""

from __future__ import annotations

import copy
import json
import logging
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from . import paths
from .config import Cfg, with_mode
from .network.runtime import params_from_cfg, run_time_s
from .network.skim import (
    INF,
    AccessTable,
    CompiledNetwork,
    Weights,
    compact,
    od_cost,
    station_skim,
    zone_to_station,
)

log = logging.getLogger(__name__)

COVARIATES = ["asc", "gc", "ln_dist", "zero_veh", "ln_jobdens_d"]


@dataclass
class Objective:
    """Network-level measures from the fused kernel (weekday, scaled to station entries)."""

    trips: float  # modeled weekday station entries
    low_wage: float  # ... by low-wage (LODES SE01) commuters
    surplus_hours: float  # consumer surplus vs. no rail, generalized hours per weekday
    td_trips: float  # ... by transit-dependent (zero-vehicle-household) commuters


@dataclass
class ChoiceParams:
    beta: np.ndarray  # aligned with COVARIATES
    scale_trips: float = 1.0  # weekday station entries per modeled rail commuter

    @classmethod
    def load(cls) -> ChoiceParams:
        d = json.loads((paths.PROCESSED / "choice_params.json").read_text())
        return cls(beta=np.array([d["beta"][c] for c in COVARIATES]), scale_trips=d.get("scale_trips", 1.0))


class Universe:
    def __init__(
        self,
        cfg: Cfg,
        weights: Weights | None = None,
        *,
        access: dict | None = None,
        od: pd.DataFrame | None = None,
        zones: pd.DataFrame | None = None,
    ):
        """``access``/``od`` override the stored tables (used by the sensitivity analysis)."""
        self.cfg = cfg
        self.w = weights or Weights(
            wait_cap=cfg.service["wait_cap_min"], transfer_walk=cfg.service["transfer_walk_min"]
        )
        u = paths.PROCESSED / "universe"
        self.stations = pd.read_parquet(u / "stations.parquet")
        self.edges = pd.read_parquet(u / "edges.parquet")
        self.S = len(self.stations)
        self.id2i = {s: i for i, s in enumerate(self.stations["id"])}
        self.xy = self.stations[["x", "y"]].to_numpy()
        ekey = self.edges["u"].to_numpy() * self.S + self.edges["v"].to_numpy()
        self.edge_index = pd.Series(np.arange(len(self.edges)), index=ekey)
        acc = access if access is not None else np.load(u / "access.npz")
        self.orig = AccessTable(acc["orig_idx"], acc["orig_gc"], acc["orig_time"])
        self.dest = AccessTable(acc["dest_idx"], acc["dest_gc"], acc["dest_time"])
        self.zones = zones if zones is not None else pd.read_parquet(paths.PROCESSED / "zones.parquet")
        od = od if od is not None else pd.read_parquet(paths.PROCESSED / "od_bg.parquet")
        self.o = od["o"].to_numpy(np.int64)
        self.d = od["d"].to_numpy(np.int64)
        self.flow = od["jobs"].to_numpy(np.float64)
        self.flow_low = od["jobs_lowwage"].to_numpy(np.float64)
        self.rt = params_from_cfg(cfg)
        self.links = self._transfer_links()

    def for_mode(self, mode: str) -> Universe:
        """This universe with new segments built as ``mode`` (run times, alignment, design
        rules; see ``config.with_mode``).  Demand and access arrays are shared, not copied."""
        if mode == self.cfg.design.get("mode", "heavy_rail"):
            return self
        out = copy.copy(self)
        out.cfg = with_mode(self.cfg, mode)
        e = self.edges.copy()
        new = ~e["existing"].to_numpy(bool)
        e.loc[new, "mode"] = mode
        for c in ("align", "time_s"):
            e[c] = e[f"{c}__{mode}"]
        out.edges = e
        out.rt = params_from_cfg(out.cfg)
        return out

    # ------------------------------------------------------------------ covariates
    @cached_property
    def X(self) -> np.ndarray:
        """Non-network covariates per OD pair (N × 5, 'gc' column filled per network)."""
        z = self.zones
        dx = z["x_res"].to_numpy()[self.o] - z["x_job"].to_numpy()[self.d]
        dy = z["y_res"].to_numpy()[self.o] - z["y_job"].to_numpy()[self.d]
        dist_km = np.maximum(np.hypot(dx, dy) / 1000, 0.5)
        jobdens = (z["jobs"] / z["area_km2"].clip(lower=0.05)).to_numpy()[self.d]
        X = np.empty((len(self.o), len(COVARIATES)), dtype=np.float64)
        X[:, 0] = 1.0
        X[:, 1] = 0.0
        X[:, 2] = np.log(dist_km)
        X[:, 3] = z["share_zero_vehicle"].to_numpy()[self.o]
        X[:, 4] = np.log1p(jobdens / 1000.0)
        return X

    @cached_property
    def dist_km(self) -> np.ndarray:
        return np.exp(self.X[:, 2])

    def _transfer_links(self, radius: float = 400.0) -> list[tuple[int, int, float]]:
        tree = cKDTree(self.xy)
        pairs = tree.query_pairs(radius, output_type="ndarray")
        a = self.cfg.access
        speed = a["walk_speed_kmh"] * 1000 / 60
        return [
            (int(i), int(j), float(np.hypot(*(self.xy[i] - self.xy[j])) * a["walk_circuity"] / speed))
            for i, j in pairs
        ]

    # ------------------------------------------------------------------- compile
    def seg_minutes(self, stops: np.ndarray) -> np.ndarray:
        u = np.minimum(stops[:-1], stops[1:])
        v = np.maximum(stops[:-1], stops[1:])
        idx = self.edge_index.reindex(u * self.S + v).to_numpy()
        out = np.empty(len(u))
        ok = ~np.isnan(idx)
        out[ok] = self.edges["time_s"].to_numpy()[idx[ok].astype(int)] / 60
        if (~ok).any():  # off-graph segment (e.g. user-drawn): kinematic estimate
            d = np.hypot(*(self.xy[u[~ok]] - self.xy[v[~ok]]).T) * 1.06
            out[~ok] = run_time_s(d, **self.rt) / 60
        return out

    def compile(self, lines: list[dict]) -> CompiledNetwork:
        """lines: [{"stations": [universe idx or station ids], "headway_peak_min": float, ...}]"""
        st, seg, hw, ex, nm, md = [], [], [], [], [], []
        dm = self.cfg.design.get("mode", "heavy_rail")
        for ln in lines:
            ex.append(bool(ln.get("existing", False)))
            md.append(str(ln.get("mode") or dm))
            nm.append(str(ln.get("name", ln.get("id", ""))))
            s = np.array(
                [self.id2i[x] if isinstance(x, str) else int(x) for x in ln["stations"]], dtype=np.int64
            )
            st.append(s)
            if "seg_time_s" in ln and len(ln["seg_time_s"]) == len(s) - 1:
                seg.append(np.asarray(ln["seg_time_s"], dtype=float) / 60)
            else:
                seg.append(self.seg_minutes(s))
            hw.append(float(ln.get("headway_peak_min") or self.cfg.service["default_peak_headway_min"]))
        return CompiledNetwork(self.S, st, seg, np.array(hw), self.links, ex, nm, md)

    def compile_json(self, net: dict) -> CompiledNetwork:
        return self.compile(net["lines"])

    # ------------------------------------------------------------------ evaluate
    def access_for(self, act: np.ndarray) -> tuple[AccessTable, AccessTable]:
        """Origin/destination access tables compacted to the network's active stations."""
        mask = np.zeros(self.S, dtype=bool)
        mask[act] = True
        k = int(self.cfg.access.get("k_active", 32))
        return compact(self.orig, mask, k), compact(self.dest, mask, k)

    def od_gc(self, net: CompiledNetwork) -> np.ndarray:
        act, T = station_skim(net, self.w)
        if len(act) == 0:
            return np.full(len(self.o), INF, dtype=np.float32)
        orig, dest = self.access_for(act)
        ZS = zone_to_station(orig, act, T, self.S)
        return od_cost(ZS, dest, act, self.S, self.o, self.d)

    @cached_property
    def servable(self) -> np.ndarray:
        """OD pairs with at least one universe station within access range at both ends.

        The remaining pairs (~18%) can never use rail under any candidate network, so
        the optimizer's kernel skips them (they stay in all reported denominators).
        """
        return (self.orig.idx >= 0).any(1)[self.o] & (self.dest.idx >= 0).any(1)[self.d]

    @cached_property
    def _kernel_arrays(self) -> tuple[np.ndarray, ...]:
        m = self.servable
        # compact dtypes halve memory traffic when 7 workers stream these arrays in parallel
        return (
            np.ascontiguousarray(self.o[m], dtype=np.int32),
            np.ascontiguousarray(self.d[m], dtype=np.int32),
            np.ascontiguousarray(self.flow[m], dtype=np.float32),
            np.ascontiguousarray(self.flow_low[m], dtype=np.float32),
            # transit-dependent commuters: flow × zero-vehicle-household share at home (FTA CIG)
            np.ascontiguousarray((self.flow * self.X[:, 3])[m], dtype=np.float32),
        )

    def static_utility(self, beta: np.ndarray) -> np.ndarray:
        """Network-independent part of the utility for servable pairs (cached per β)."""
        key = tuple(np.round(beta, 12))
        if getattr(self, "_vstat_key", None) != key:
            X = self.X[self.servable]
            self._vstat = np.ascontiguousarray(X[:, [0, 2, 3, 4]] @ beta[[0, 2, 3, 4]], dtype=np.float32)
            self._vstat_key = key
        return self._vstat

    def objective_fast(self, net: CompiledNetwork, params: ChoiceParams) -> Objective:
        """All optimizer measures for one network in a single fused pass (see network.fast)."""
        from .network.fast import od_trips, zone_to_station_pos

        act, T = station_skim(net, self.w)
        if len(act) == 0:
            return Objective(0.0, 0.0, 0.0, 0.0)
        orig, dest = self.access_for(act)
        pos = np.full(self.S + 1, -1, dtype=np.int64)
        pos[act] = np.arange(len(act))
        ZS = zone_to_station_pos(pos[orig.idx], orig.gc, T)
        o, d, f, fl, ftd = self._kernel_arrays
        tot, low, ls, td = od_trips(
            ZS,
            pos[dest.idx].astype(np.int32),
            dest.gc,
            o,
            d,
            self.static_utility(params.beta),
            float(params.beta[1]),
            f,
            fl,
            ftd,
        )
        k = params.scale_trips
        # consumer surplus (logsum / |β_gc|, generalized minutes) per scaled trip, in hours
        return Objective(tot * k, low * k, ls * k / abs(float(params.beta[1])) / 60.0, td * k)

    def trips_fast(self, net: CompiledNetwork, params: ChoiceParams) -> tuple[float, float]:
        """(weekday trips, low-wage trips) via the fused kernel."""
        r = self.objective_fast(net, params)
        return r.trips, r.low_wage

    def rail_prob(self, gc: np.ndarray, beta: np.ndarray) -> np.ndarray:
        X = self.X
        v = X[:, [0, 2, 3, 4]] @ beta[[0, 2, 3, 4]] + beta[1] * np.where(np.isfinite(gc), gc, 0.0)
        p = 1.0 / (1.0 + np.exp(-v))
        p[~np.isfinite(gc)] = 0.0
        return p

    def ridership(self, net: CompiledNetwork, params: ChoiceParams) -> float:
        """Objective used by the optimizers: modeled weekday rail trips (station entries)."""
        p = self.rail_prob(self.od_gc(net), params.beta)
        return float(self.flow @ p) * params.scale_trips
