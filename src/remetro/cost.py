"""Capital and operating cost model (AACE Class 5 concept-screening estimate).

v1 assigned every segment to "street" right-of-way via the nearest OSM way and
reported ~$190B networks with no uncertainty.  Here:

* Every segment has an alignment class (tunnel / elevated / at-grade) predicted by
  a rule calibrated on the existing system's own built alignments
  (``network/candidates.py``), and a mode (the design mode for new segments).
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
* Modes: a multimodal region prices each existing segment, train and vehicle-hour by its
  own mode's parameters (``per_km_musd_by_mode``, ``modes`` in cost_params.yaml); a mode
  without its own parameters uses the design mode's (Washington: heavy rail throughout).
  Existing express/limited segments that overlay all-stops track are not costed twice.
* O&M = annual train-hours × cars × cost per vehicle revenue hour (NTD), with vehicle
  revenue hours scaled, per mode, so the existing network reproduces its NTD-reported
  VRH (Washington: the uncalibrated fleet model overstates it by ~16%).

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
        dm = universe.cfg.design.get("mode", "heavy_rail")
        self.edge_mode = e["mode"].to_numpy() if "mode" in e else np.full(len(e), dm)
        self.overlay = e["overlay"].to_numpy(bool) if "overlay" in e else np.zeros(len(e), bool)
        self.by_mode = self.p.get("per_km_musd_by_mode") or {}
        self.mode_params = self.p.get("modes") or {}
        kinds = universe.stations["kind"].to_numpy()
        self.existing_station = kinds != "candidate"
        km = self.p["per_km_musd"]
        st = self.p["per_station_musd"]
        self.unit_km = np.array([km[a]["p50"] for a in ALIGN])
        self.unit_st = np.array([st[a]["p50"] for a in ALIGN])
        wp = self.p["water_premium_musd_per_km"]["p50"]
        unit = self.unit_km[self.align_code].astype(float)
        for m, tab in self.by_mode.items():
            sel = self.edge_mode == m
            unit[sel] = np.array([tab[a]["p50"] for a in ALIGN])[self.align_code[sel]]
        # Water crossings (cost.water_alignment): 'tunnel' (default) prices every water km at the
        # tunnel rate plus the premium, the stated assumption (immersed tube / bored tunnel);
        # 'as_classified' adds the premium to the edge's own class (Washington's published
        # results, where crossings are short river crossings).
        self.water_as_tunnel = (
            str((universe.cfg.get("cost") or {}).get("water_alignment", "tunnel")) == "tunnel"
        )
        tunnel = np.full(len(e), self.unit_km[RANK["tunnel"]], dtype=float)
        for m, tab in self.by_mode.items():
            tunnel[self.edge_mode == m] = tab["tunnel"]["p50"]
        wkm = np.minimum(self.water_km, self.km)
        self.water_tunnel_km = wkm if self.water_as_tunnel else np.zeros(len(e))
        self.edge_cost = (
            (self.km - self.water_tunnel_km) * unit + self.water_tunnel_km * tunnel + self.water_km * wp
        )
        self.edge_cost[self.overlay] = 0.0  # track already costed on the parallel all-stops edges
        if self.sunk:
            self.edge_cost[self.existing_edge] = 0.0
        self.vrh_factor = self._vrh_factor()

    # ------------------------------------------------------------- mode groups
    def group(self, mode: str) -> str:
        """Parameter group of a line's mode: the mode itself if it has its own fleet/O&M
        parameters, else 'default' (the design-mode scalars)."""
        return mode if mode in self.mode_params else "default"

    def gparam(self, group: str, key: str):
        if group != "default" and key in self.mode_params[group]:
            return self.mode_params[group][key]
        return self.p[key]

    def _vrh_factor(self) -> dict:
        """Per-group scale on modeled VRH that matches the existing network to NTD (cached
        per universe).  ``vrh_target_existing_network`` (default group) and
        ``modes.<m>.vrh_target_existing_network`` give the NTD totals."""
        cached = getattr(self.U, "_vrh_factor", None)
        if cached is not None:
            return cached
        from .config import existing_key

        f = paths.PROCESSED / "networks" / f"{existing_key(self.U.cfg)}.json"
        factor: dict = {}
        if f.exists():
            import json

            net = self.U.compile_json(json.loads(f.read_text()))
            self.vrh_factor = {}
            raw = self.fleet_by_group(net)
            for g, (_, v) in raw.items():
                target = (
                    self.gparam(g, "vrh_target_existing_network")
                    if g != "default"
                    else self.p.get("vrh_target_existing_network")
                )
                if target and v > 0:
                    factor[g] = float(target) / v
                    log.info(
                        "O&M calibration [%s]: modeled VRH %.0f vs NTD %.0f → factor %.3f",
                        g,
                        v,
                        target,
                        factor[g],
                    )
        for g, mp in self.mode_params.items():  # a technology without an NTD total here
            if g not in factor and mp.get("vrh_factor"):
                factor[g] = float(mp["vrh_factor"])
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

    def _line_modes(self, net) -> list[str]:
        dm = self.U.cfg.design.get("mode", "heavy_rail")
        m = getattr(net, "modes", None) or []
        return list(m) if len(m) == len(net.lines) else [dm] * len(net.lines)

    @staticmethod
    def _cycle_min(seg) -> float:
        """Round-trip running time with 10% terminal recovery (min)."""
        return 2 * float(np.sum(seg)) * 1.10

    @classmethod
    def _peak_trains(cls, seg, headway_min: float) -> int:
        return int(np.ceil(cls._cycle_min(seg) / headway_min))

    def purchased_trains(self, net) -> dict[str, int]:
        """Peak trains to buy per parameter group: every line's, or only the new lines' when the
        existing system is sunk.  Each line needs its own trains at its own headway."""
        existing = getattr(net, "existing", None) or [False] * len(net.lines)
        out: dict[str, int] = {}
        for seg, hw, mode, ex in zip(net.seg_min, net.headway_min, self._line_modes(net), existing):
            g = self.group(mode)
            out[g] = out.get(g, 0) + (0 if self.sunk and ex else self._peak_trains(seg, hw))
        return out

    def fleet_by_group(self, net) -> dict[str, tuple[int, float]]:
        """Peak trains and annual vehicle (car) revenue hours per parameter group."""
        sh = self.p["service_hours"]
        off = float(self.U.cfg.service["default_offpeak_headway_min"])
        fac = getattr(self, "vrh_factor", {}) or {}
        out: dict[str, list] = {}
        for seg, hw, mode in zip(net.seg_min, net.headway_min, self._line_modes(net)):
            g = self.group(mode)
            cycle = self._cycle_min(seg)
            trains = self._peak_trains(seg, hw)
            tph_peak, tph_off = 60 / hw, 60 / max(off, hw)
            train_hours_day = cycle / 60 * (tph_peak * sh["weekday_peak"] + tph_off * sh["weekday_offpeak"])
            train_hours_we = cycle / 60 * tph_off * sh["weekend_hours"]
            vrh = self.gparam(g, "cars_per_train") * (
                train_hours_day * sh["weekdays"] + train_hours_we * sh["weekend_days"]
            )
            acc = out.setdefault(g, [0, 0.0])
            acc[0] += trains
            acc[1] += vrh
        return {g: (t, v * (fac.get(g, 1.0) if isinstance(fac, dict) else fac)) for g, (t, v) in out.items()}

    def fleet(self, net) -> tuple[int, float]:
        """Peak trains required and annual vehicle (car) revenue hours (all modes)."""
        fb = self.fleet_by_group(net)
        return sum(t for t, _ in fb.values()), sum(v for _, v in fb.values())

    def _fleet_capex(self, net, car_key: str = "p50", draw=None) -> float:
        """Rolling stock (M$): cars × unit cost per group; only the new lines' trains when sunk."""
        total = 0.0
        for g, trains in self.purchased_trains(net).items():
            cars = trains * self.gparam(g, "cars_per_train") * (1 + self.gparam(g, "spare_ratio"))
            unit = self.gparam(g, "car_musd")
            total += cars * (draw(unit) if draw is not None else unit[car_key])
        return total

    # ---------------------------------------------------------------- fast path
    def capex(self, net) -> float:
        """Deterministic P50 capital cost (M$, base year) incl. soft costs, excl. optimism bias."""
        eids = self.edges_of(net)
        civil = float(self.edge_cost[eids].sum())
        act, ac = self.station_align(net, eids)
        new = ~self.existing_station[act] if self.sunk else np.ones(len(act), bool)
        stations = float(self.unit_st[ac[new]].sum())
        return (civil + stations) * (1 + self.p["soft_cost_share"]) + self._fleet_capex(net)

    def om_musd(self, net) -> float:
        """Annual operating and maintenance cost (M$/yr) of the whole network."""
        return (
            sum(
                v * self.gparam(g, "om_usd_per_vehicle_revenue_hour")
                for g, (_, v) in self.fleet_by_group(net).items()
            )
            / 1e6
        )

    # ---------------------------------------------------------------- reporting
    def breakdown(self, net) -> CostBreakdown:
        eids = self.edges_of(net)
        km_by = {a: float(self.km[eids][self.align_code[eids] == i].sum()) for i, a in enumerate(ALIGN)}
        new_mask = ~self.existing_edge[eids]
        act, ac = self.station_align(net, eids)
        newst = ~self.existing_station[act] if self.sunk else np.ones(len(act), bool)
        fb = self.fleet_by_group(net)
        trains = sum(t for t, _ in fb.values())
        vrh = sum(v for _, v in fb.values())
        cars = int(
            round(
                sum(
                    t * self.gparam(g, "cars_per_train") * (1 + self.gparam(g, "spare_ratio"))
                    for g, (t, _) in fb.items()
                )
            )
        )
        return CostBreakdown(
            route_km=float(self.km[eids].sum()),
            new_route_km=float(self.km[eids][new_mask].sum()),
            km_by_align=km_by,
            new_stations_by_align={a: int((ac[newst] == i).sum()) for i, a in enumerate(ALIGN)},
            water_km=float(self.water_km[eids].sum()),
            trains=trains,
            cars=cars,
            capex_p50_musd=self.capex(net),
            om_musd_per_year=self.om_musd(net),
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
        eids = eids[~self.overlay[eids]]
        emode = self.edge_mode[eids]
        tables = {None: p["per_km_musd"], **self.by_mode}
        for i, a in enumerate(ALIGN):
            ns = (ac[newst] == i).sum()
            for m, tab in tables.items():
                sel = self.align_code[eids] == i
                sel &= ~np.isin(emode, list(self.by_mode)) if m is None else emode == m
                km = (self.km[eids] - self.water_tunnel_km[eids])[sel].sum()
                if a == "tunnel":  # water km priced as tunnel (cost.water_alignment)
                    selw = ~np.isin(emode, list(self.by_mode)) if m is None else emode == m
                    km += self.water_tunnel_km[eids][selw & (self.align_code[eids] != i)].sum()
                if km > 0:
                    total += km * _lognormal(tab[a]["p50"], tab[a]["p80"], n, rng)
            total += ns * _lognormal(p["per_station_musd"][a]["p50"], p["per_station_musd"][a]["p80"], n, rng)
        wp = p["water_premium_musd_per_km"]
        total += self.water_km[eids].sum() * _lognormal(wp["p50"], wp["p80"], n, rng)
        total *= 1 + p["soft_cost_share"]
        total += self._fleet_capex(net, draw=lambda u: _lognormal(u["p50"], u["p80"], n, rng))
        ob = p["optimism_bias"]
        q = lambda x: {f"p{k}": float(np.percentile(x, k)) for k in (10, 50, 80, 90)}  # noqa: E731
        return {
            "raw": q(total),
            "with_optimism_bias_p50": float(np.percentile(total, 50) * (1 + ob["p50"])),
            "with_optimism_bias_p80": float(np.percentile(total, 50) * (1 + ob["p80"])),
        }
