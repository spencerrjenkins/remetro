"""Capital and operating cost model (AACE Class 5 concept-screening estimate).

v1 assigned every segment to "street" right-of-way via the nearest OSM way and
reported ~$190B networks with no uncertainty.  Here:

* Every segment has an alignment class (tunnel / elevated / at-grade) predicted by
  a rule calibrated on WMATA's own built alignments (``network/candidates.py``).
* Unit costs per route-km and per station come from a *reference class* of recent
  US heavy-rail / light-rail projects (``data/reference/cost_params.yaml``, built from
  ``capital_costs_reference.csv``; Transit Costs Project + FTA CIG ratings), escalated
  to the base year.
* Water crossings carry a per-km premium.
* Fleet = Σ_lines ceil(cycle time / headway) trains × cars × (1 + spare ratio).
* Uncertainty: unit costs are lognormal (median, P80/P50 ratio from the reference
  class); a Monte Carlo propagates them and an optimism-bias uplift (Flyvbjerg 2004,
  rail: +40% at P50, +57% at P80 of the reference forecast-to-outturn distribution)
  is reported separately so the raw and bias-adjusted numbers are both visible.
* O&M = annual train-hours × cars × cost per vehicle revenue hour (NTD, WMATA HR),
  with vehicle revenue hours scaled so the existing WMATA network reproduces its
  NTD-reported VRH (the uncalibrated fleet model overstates it by ~16%).

The optimizers need only the fast deterministic P50 (``CostModel.capex``); the
Monte Carlo is run for the final reported networks.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import yaml

from . import paths

log = logging.getLogger(__name__)
ALIGN = ("tunnel", "elevated", "at_grade")
RANK = {a: i for i, a in enumerate(ALIGN)}  # station type = most expensive adjacent segment

# Fallbacks only; the sourced values in data/reference/cost_params.yaml take precedence.
DEFAULTS = {
    "currency_year": 2025,
    "per_km_musd": {
        "tunnel": {"p50": 750, "p80": 1150},
        "elevated": {"p50": 250, "p80": 380},
        "at_grade": {"p50": 110, "p80": 170},
    },
    "per_station_musd": {
        "tunnel": {"p50": 300, "p80": 450},
        "elevated": {"p50": 90, "p80": 140},
        "at_grade": {"p50": 35, "p80": 55},
    },
    "water_premium_musd_per_km": {"p50": 600, "p80": 950},
    "car_musd": {"p50": 2.6, "p80": 3.0},
    "cars_per_train": 8,
    "spare_ratio": 0.2,
    "soft_cost_share": 0.30,
    "optimism_bias": {"p50": 0.40, "p80": 0.57},
    "om_usd_per_vehicle_revenue_hour": 330.0,
    "service_hours": {
        "weekday_peak": 6,
        "weekday_offpeak": 13,
        "weekdays": 255,
        "weekend_days": 110,
        "weekend_hours": 18,
    },
    "source": "PROVISIONAL defaults; see data/reference/README.md",
}


def load_params() -> dict:
    f = paths.REFERENCE / "cost_params.yaml"
    p = dict(DEFAULTS)
    if f.exists():
        p.update(yaml.safe_load(f.read_text()))
    else:
        log.warning("cost_params.yaml missing — using provisional defaults")
    return p


def _lognormal(p50: float, p80: float, n: int, rng: np.random.Generator) -> np.ndarray:
    if p50 <= 0:
        return np.zeros(n)
    sigma = np.log(max(p80, p50 * 1.0001) / p50) / 0.8416  # z(0.8)
    return p50 * np.exp(sigma * rng.standard_normal(n))


@dataclass
class CostBreakdown:
    route_km: float
    new_route_km: float
    km_by_align: dict
    new_stations_by_align: dict
    water_km: float
    trains: int
    cars: int
    capex_p50_musd: float
    om_musd_per_year: float
    vehicle_revenue_hours: float

    def as_dict(self) -> dict:
        return self.__dict__.copy()


class CostModel:
    """Fast deterministic P50 costing for optimization + Monte Carlo for reporting."""

    def __init__(self, universe, params: dict | None = None, *, sunk_existing: bool = True):
        self.U = universe
        self.p = params or load_params()
        self.sunk = sunk_existing
        e = universe.edges
        self.km = e["track_m"].to_numpy() / 1000
        self.water_km = e["water_m"].to_numpy() / 1000
        self.align = e["align"].to_numpy()
        self.align_code = np.array([RANK[a] for a in self.align])
        self.existing_edge = e["existing"].to_numpy(bool)
        kinds = universe.stations["kind"].to_numpy()
        self.existing_station = kinds != "candidate"
        km = self.p["per_km_musd"]
        st = self.p["per_station_musd"]
        self.unit_km = np.array([km[a]["p50"] for a in ALIGN])
        self.unit_st = np.array([st[a]["p50"] for a in ALIGN])
        wp = self.p["water_premium_musd_per_km"]["p50"]
        self.edge_cost = self.km * self.unit_km[self.align_code] + self.water_km * wp
        if self.sunk:
            self.edge_cost[self.existing_edge] = 0.0
        self.vrh_factor = self._vrh_factor()

    def _vrh_factor(self) -> float:
        """Scale on modeled VRH that matches the existing network to NTD (cached per universe)."""
        cached = getattr(self.U, "_vrh_factor", None)
        if cached is not None:
            return cached
        target = self.p.get("vrh_target_existing_network")
        f = paths.PROCESSED / "networks" / "wmata.json"
        factor = 1.0
        if target and f.exists():
            import json

            net = self.U.compile_json(json.loads(f.read_text()))
            self.vrh_factor = 1.0
            raw = self.fleet(net)[1]
            factor = float(target) / raw if raw > 0 else 1.0
            log.info("O&M calibration: modeled VRH %.0f vs NTD %.0f → factor %.3f", raw, target, factor)
        self.U._vrh_factor = factor
        return factor

    # ---------------------------------------------------------------- structure
    def edges_of(self, net) -> np.ndarray:
        """Unique universe edge ids used by a CompiledNetwork (shared trunks counted once)."""
        S = self.U.S
        keys = []
        for s in net.lines:
            u = np.minimum(s[:-1], s[1:])
            v = np.maximum(s[:-1], s[1:])
            keys.append(u * S + v)
        if not keys:
            return np.zeros(0, dtype=np.int64)
        idx = self.U.edge_index.reindex(np.unique(np.concatenate(keys))).to_numpy()
        return idx[~np.isnan(idx)].astype(np.int64)

    def station_align(self, net, eids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(station idx, alignment code) — each station takes its most expensive adjacent segment."""
        e = self.U.edges
        u = e["u"].to_numpy()[eids]
        v = e["v"].to_numpy()[eids]
        c = self.align_code[eids]
        best = np.full(self.U.S, 99)
        np.minimum.at(best, u, c)
        np.minimum.at(best, v, c)
        act = net.active
        return act, np.where(best[act] == 99, RANK["at_grade"], best[act])

    def fleet(self, net) -> tuple[int, float]:
        """Peak trains required and annual vehicle (car) revenue hours."""
        p = self.p
        layover = 1.10  # +10% terminal recovery
        trains = 0
        vrh = 0.0
        sh = p["service_hours"]
        off = float(self.U.cfg.service["default_offpeak_headway_min"])
        for seg, hw in zip(net.seg_min, net.headway_min):
            cycle = 2 * float(np.sum(seg)) * layover
            trains += int(np.ceil(cycle / hw))
            tph_peak, tph_off = 60 / hw, 60 / max(off, hw)
            train_hours_day = cycle / 60 * (tph_peak * sh["weekday_peak"] + tph_off * sh["weekday_offpeak"])
            train_hours_we = cycle / 60 * tph_off * sh["weekend_hours"]
            vrh += p["cars_per_train"] * (
                train_hours_day * sh["weekdays"] + train_hours_we * sh["weekend_days"]
            )
        return trains, vrh * getattr(self, "vrh_factor", 1.0)

    # ---------------------------------------------------------------- fast path
    def capex(self, net) -> float:
        """Deterministic P50 capital cost (M$, base year) incl. soft costs, excl. optimism bias."""
        eids = self.edges_of(net)
        civil = float(self.edge_cost[eids].sum())
        act, ac = self.station_align(net, eids)
        new = ~self.existing_station[act] if self.sunk else np.ones(len(act), bool)
        stations = float(self.unit_st[ac[new]].sum())
        trains, _ = self.fleet(net)
        cars = trains * self.p["cars_per_train"] * (1 + self.p["spare_ratio"])
        if self.sunk:  # only incremental fleet for new lines
            cars *= self._new_line_fraction(net)
        fleet = cars * self.p["car_musd"]["p50"]
        return (civil + stations) * (1 + self.p["soft_cost_share"]) + fleet

    def om_musd(self, net) -> float:
        """Annual operating and maintenance cost (M$/yr) of the whole network."""
        return self.fleet(net)[1] * self.p["om_usd_per_vehicle_revenue_hour"] / 1e6

    def _new_line_fraction(self, net) -> float:
        tot = sum(float(np.sum(s)) for s in net.seg_min) or 1.0
        new = sum(
            float(np.sum(s))
            for s, ex in zip(net.seg_min, getattr(net, "existing", [False] * len(net.lines)))
            if not ex
        )
        return new / tot

    # ---------------------------------------------------------------- reporting
    def breakdown(self, net) -> CostBreakdown:
        eids = self.edges_of(net)
        km_by = {a: float(self.km[eids][self.align_code[eids] == i].sum()) for i, a in enumerate(ALIGN)}
        new_mask = ~self.existing_edge[eids]
        act, ac = self.station_align(net, eids)
        newst = ~self.existing_station[act] if self.sunk else np.ones(len(act), bool)
        trains, vrh = self.fleet(net)
        cars = int(round(trains * self.p["cars_per_train"] * (1 + self.p["spare_ratio"])))
        return CostBreakdown(
            route_km=float(self.km[eids].sum()),
            new_route_km=float(self.km[eids][new_mask].sum()),
            km_by_align=km_by,
            new_stations_by_align={a: int((ac[newst] == i).sum()) for i, a in enumerate(ALIGN)},
            water_km=float(self.water_km[eids].sum()),
            trains=trains,
            cars=cars,
            capex_p50_musd=self.capex(net),
            om_musd_per_year=vrh * self.p["om_usd_per_vehicle_revenue_hour"] / 1e6,
            vehicle_revenue_hours=vrh,
        )

    def monte_carlo(self, net, n: int = 5000, seed: int = 0) -> dict:
        """Capital cost distribution (M$): raw and optimism-bias-adjusted percentiles."""
        rng = np.random.default_rng(seed)
        p = self.p
        eids = self.edges_of(net)
        if self.sunk:
            eids = eids[~self.existing_edge[eids]]
        act, ac = self.station_align(net, self.edges_of(net))
        newst = ~self.existing_station[act] if self.sunk else np.ones(len(act), bool)
        total = np.zeros(n)
        # perfectly correlated within a class, independent across classes (conservative middle ground)
        for i, a in enumerate(ALIGN):
            km = self.km[eids][self.align_code[eids] == i].sum()
            ns = (ac[newst] == i).sum()
            total += km * _lognormal(p["per_km_musd"][a]["p50"], p["per_km_musd"][a]["p80"], n, rng)
            total += ns * _lognormal(p["per_station_musd"][a]["p50"], p["per_station_musd"][a]["p80"], n, rng)
        wp = p["water_premium_musd_per_km"]
        total += self.water_km[eids].sum() * _lognormal(wp["p50"], wp["p80"], n, rng)
        total *= 1 + p["soft_cost_share"]
        trains, _ = self.fleet(net)
        cars = trains * p["cars_per_train"] * (1 + p["spare_ratio"])
        if self.sunk:
            cars *= self._new_line_fraction(net)
        total += cars * _lognormal(p["car_musd"]["p50"], p["car_musd"]["p80"], n, rng)
        ob = p["optimism_bias"]
        q = lambda x: {f"p{k}": float(np.percentile(x, k)) for k in (10, 50, 80, 90)}  # noqa: E731
        return {
            "raw": q(total),
            "with_optimism_bias_p50": float(np.percentile(total, 50) * (1 + ob["p50"])),
            "with_optimism_bias_p80": float(np.percentile(total, 50) * (1 + ob["p80"])),
        }
