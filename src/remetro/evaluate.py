"""Full evaluation of a network: ridership, assignment, crowding, access, equity, cost.

Everything reported for a network comes from one consistent model chain:

  LODES OD (2024) → rail GC over the network → calibrated logit → station-to-station
  demand → all-or-nothing assignment on the line-expanded graph (shortest-path tree
  accumulation) → boardings / segment loads / transfers / peak-hour v/c.

Accessibility (cumulative opportunities, jobs reachable within 30/45/60 min door to
door by rail + walk/feeder access, or by walking alone) is computed for every zone
of the design area, then summarised by population group (all, low-income <200% FPL,
minority, zero-vehicle households) with Palma ratios.  Unlike v1's "Gini across
stations", these are distributional measures *over people*, which is what transport
equity analysis requires (Lucas et al. 2016; Pereira, Schwanen & Banister 2017).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from . import paths
from .config import Cfg
from .cost import CostModel
from .model import ChoiceParams, Universe
from .network.skim import (
    INF,
    CompiledNetwork,
    _graph,
    od_cost_arg,
    station_skim,
    zone_to_station,
    zone_to_station_arg,
)

log = logging.getLogger(__name__)
THRESHOLDS = (30, 45, 60)


# ============================================================================ assignment
@dataclass
class Assignment:
    entries: np.ndarray  # per universe station: daily entries (first boardings)
    exits: np.ndarray
    boardings: np.ndarray  # per universe station incl. transfers
    line_boardings: np.ndarray  # per line
    seg_load: list[np.ndarray]  # per line: (2, n_seg) daily load forward/backward
    trips: float
    transfers: float
    gc: np.ndarray
    p: np.ndarray


def assign(U: Universe, net: CompiledNetwork, params: ChoiceParams) -> Assignment:
    act, T = station_skim(net, U.w)
    A = len(act)
    S = U.S
    if A == 0:
        z = np.zeros(S)
        return Assignment(z, z, z, np.zeros(0), [], 0.0, 0.0, np.full(len(U.o), INF), np.zeros(len(U.o)))
    orig, dest = U.access_for(act)
    ZS, karg = zone_to_station_arg(orig, act, T, S)
    gc, epos = od_cost_arg(ZS, dest, act, S, U.o, U.d)
    p = U.rail_prob(gc, params.beta)
    dem = U.flow * p * params.scale_trips
    ok = epos >= 0
    k = karg[U.o[ok], epos[ok]].astype(np.int64)
    a_univ = orig.idx[U.o[ok], k]
    pos = np.full(S, -1)
    pos[act] = np.arange(A)
    apos = pos[a_univ]
    M = np.bincount(apos * A + epos[ok], dem[ok], A * A).reshape(A, A)
    np.fill_diagonal(M, 0.0)

    # shortest-path trees on the same graph used for the skim; accumulate destination
    # demand up each tree (reverse Dijkstra order) to get flows on every graph edge
    G, _ = _graph(net, U.w, generalized=True)
    D, P = dijkstra(G, directed=True, indices=act, return_predecessors=True)
    node_st, node_line, node_pos = net.node_meta()
    N = G.shape[0]
    seg_load = [np.zeros((2, len(s) - 1)) for s in net.lines]
    boardings = np.zeros(S)
    line_board = np.zeros(len(net.lines))
    for i in range(A):
        row = M[i]
        if row.sum() <= 0:
            continue
        load = np.zeros(N)
        load[act] = row
        reach = np.where(np.isfinite(D[i]))[0]
        order = reach[np.argsort(-D[i, reach], kind="stable")]
        pred = P[i]
        for n in order:
            q = pred[n]
            if q < 0 or load[n] == 0:
                continue
            f = load[n]
            load[q] += f
            ln, lq = node_line[n], node_line[q]
            if lq < 0 and ln >= 0:  # boarding at hub q onto line ln
                boardings[q] += f
                line_board[ln] += f
            elif ln >= 0 and lq == ln:  # in-vehicle segment
                a, b = node_pos[q], node_pos[n]
                if b > a:
                    seg_load[ln][0, a] += f
                else:
                    seg_load[ln][1, b] += f
    # M is home→work, scaled to daily entries; return trips enter at the work end, so
    # station entries are the mean of both ends (the scale factor absorbs trip-chaining).
    entries = np.zeros(S)
    exits = np.zeros(S)
    entries[act] = (M.sum(1) + M.sum(0)) / 2
    exits[act] = entries[act]
    trips = float(M.sum())
    return Assignment(
        entries, exits, boardings, line_board, seg_load, trips, float(line_board.sum() - trips), gc, p
    )


# ======================================================================= accessibility
def _walk_time_matrix(
    U: Universe, orig_idx: np.ndarray, max_min: float
) -> list[tuple[np.ndarray, np.ndarray]]:
    a = U.cfg.access
    speed = a["walk_speed_kmh"] * 1000 / 60
    r = max_min * speed / a["walk_circuity"]
    z = U.zones
    tree = cKDTree(z[["x_job", "y_job"]].to_numpy())
    res = z[["x_res", "y_res"]].to_numpy()[orig_idx]
    nb = tree.query_ball_point(res, r, workers=-1)
    out = []
    for i, js in enumerate(nb):
        js = np.asarray(js, dtype=np.int64)
        d = np.hypot(*(z[["x_job", "y_job"]].to_numpy()[js] - res[i]).T)
        out.append((js, d * a["walk_circuity"] / speed))
    return out


def door_to_door_time(U: Universe, net: CompiledNetwork, orig_idx: np.ndarray) -> np.ndarray:
    """(len(orig_idx), Z) minutes by rail incl. access/wait/transfer/egress (unweighted)."""
    Z = len(U.zones)
    act, T = station_skim(net, U.w, generalized=False)
    if len(act) == 0:
        return np.full((len(orig_idx), Z), INF, dtype=np.float32)
    from .network.skim import AccessTable

    orig, dest = U.access_for(act)
    otime = AccessTable(orig.idx[orig_idx], orig.time[orig_idx], orig.time[orig_idx])
    ZS = zone_to_station(otime, act, T, U.S)  # (O, A)
    pos = np.full(U.S + 1, -1, dtype=np.int64)
    pos[act] = np.arange(len(act))
    A = len(act)
    pp = np.where(pos[dest.idx] < 0, A, pos[dest.idx])  # (Z, k)
    ZSpad = np.hstack([ZS, np.full((len(orig_idx), 1), INF, dtype=np.float32)])
    out = np.full((len(orig_idx), Z), INF, dtype=np.float32)
    for k in range(pp.shape[1]):
        np.minimum(out, ZSpad[:, pp[:, k]] + dest.time[:, k][None, :], out=out)
    return out


def palma(values: np.ndarray, weights: np.ndarray) -> float:
    """Mean of the top 10% / mean of the bottom 40% (population-weighted)."""
    o = np.argsort(values)
    v, w = values[o], weights[o]
    c = np.cumsum(w) / w.sum()
    bot = c <= 0.4
    top = c > 0.9
    if not bot.any() or not top.any() or np.average(v[bot], weights=w[bot]) <= 0:
        return float("nan")
    return float(np.average(v[top], weights=w[top]) / np.average(v[bot], weights=w[bot]))


def accessibility(U: Universe, net: CompiledNetwork) -> dict:
    z = U.zones
    orig = np.where(z["design_area"].to_numpy())[0]
    rail = door_to_door_time(U, net, orig)
    jobs = z["jobs"].to_numpy(float)
    walk = _walk_time_matrix(U, orig, max(THRESHOLDS))
    pop = z["pop"].to_numpy(float)[orig]
    groups = {
        "all": pop,
        "low_income": z["pop_below_200pov"].to_numpy(float)[orig],
        "minority": (z["acs_pop"] * z["share_minority"]).to_numpy(float)[orig],
        "zero_vehicle_hh": z["hh_zero_vehicle"].to_numpy(float)[orig],
    }
    out: dict = {"thresholds_min": list(THRESHOLDS), "per_zone": {}}
    for th in THRESHOLDS:
        reach = rail <= th
        for i, (js, t) in enumerate(walk):
            reach[i, js[t <= th]] = True
        acc = reach.astype(np.float32) @ jobs.astype(np.float32)
        walk_only = np.array([jobs[js[t <= th]].sum() for js, t in walk])
        out["per_zone"][th] = acc
        out[f"jobs_{th}min"] = {
            g: float(np.average(acc, weights=w)) for g, w in groups.items() if w.sum() > 0
        }
        out[f"jobs_{th}min_gain_over_walk"] = {
            g: float(np.average(acc - walk_only, weights=w)) for g, w in groups.items() if w.sum() > 0
        }
        out[f"palma_{th}min"] = palma(acc, pop)
        out[f"share_pop_reaching_100k_jobs_{th}min"] = float(pop[acc >= 1e5].sum() / pop.sum())
    out["zones"] = z["bg"].to_numpy()[orig].tolist()
    return out


# ============================================================================ coverage
def coverage(U: Universe, net: CompiledNetwork, radius_m: float = 800.0) -> dict:
    z = U.zones[U.zones["design_area"]]
    act = net.active
    if len(act) == 0:
        return {}
    tree = cKDTree(U.xy[act])
    dres, _ = tree.query(z[["x_res", "y_res"]].to_numpy(), workers=-1)
    djob, _ = tree.query(z[["x_job", "y_job"]].to_numpy(), workers=-1)
    r, j = dres <= radius_m, djob <= radius_m
    return {
        "radius_m": radius_m,
        "pop": float(z["pop"][r].sum()),
        "pop_share": float(z["pop"][r].sum() / z["pop"].sum()),
        "jobs": float(z["jobs"][j].sum()),
        "jobs_share": float(z["jobs"][j].sum() / z["jobs"].sum()),
        "low_income_share": float(z["pop_below_200pov"][r].sum() / z["pop_below_200pov"].sum()),
        "zero_vehicle_hh_share": float(z["hh_zero_vehicle"][r].sum() / z["hh_zero_vehicle"].sum()),
    }


# ========================================================================== full report
def evaluate_network(
    U: Universe,
    net_json: dict,
    params: ChoiceParams,
    *,
    cost: CostModel | None = None,
    draws: np.ndarray | None = None,
    with_access: bool = True,
) -> dict:
    cfg = U.cfg
    net = U.compile_json(net_json)
    asg = assign(U, net, params)
    svc = cfg.service
    lines = []
    for i, (ln, seg, hw) in enumerate(zip(net_json["lines"], asg.seg_load, net.headway_min)):
        cap_ph = 60 / hw * svc["train_capacity_pax"]
        peak = seg.max() * svc["peak_hour_share"] if seg.size else 0.0
        lines.append(
            {
                "id": ln.get("id", str(i)),
                "name": ln.get("name", ""),
                "boardings": float(asg.line_boardings[i]),
                "route_km": float(sum(ln.get("track_m", [])) / 1000) if ln.get("track_m") else None,
                "peak_hour_max_load": float(peak),
                "peak_hour_capacity": float(cap_ph),
                "max_vc": float(peak / cap_ph) if cap_ph else None,
                "seg_load": seg.round(1).tolist(),
            }
        )
    rep: dict = {
        "name": net_json.get("name", ""),
        "n_lines": len(net.lines),
        "n_stations": int(len(net.active)),
        "weekday_trips": asg.trips,
        "transfers_per_trip": asg.transfers / asg.trips if asg.trips else 0.0,
        "rail_commuters": float(U.flow @ asg.p),
        "rail_commute_share": float(U.flow @ asg.p / U.flow.sum()),
        "low_wage_share_of_rail_commuters": float(U.flow_low @ asg.p / max(U.flow @ asg.p, 1e-9)),
        "low_wage_share_of_all_commuters": float(U.flow_low.sum() / U.flow.sum()),
        "station_entries": {str(U.stations["id"].iat[s]): float(asg.entries[s]) for s in net.active},
        "lines": lines,
        "coverage": coverage(U, net),
    }
    if draws is not None:
        tr = np.array([float(U.flow @ U.rail_prob(asg.gc, b)) * params.scale_trips for b in draws])
        rep["weekday_trips_ci90"] = [float(np.percentile(tr, 5)), float(np.percentile(tr, 95))]
    if cost is not None:
        b = cost.breakdown(net)
        rep["cost"] = b.as_dict()
        rep["cost"]["capex_mc"] = cost.monte_carlo(net)
        econ = cfg.get("economics", {})
        r = econ.get("discount_rate", 0.03)
        life = econ.get("asset_life_years", 50)
        ann = econ.get("annualization_factor", 300)
        crf = r / (1 - (1 + r) ** -life)
        # Full-cost basis (whole system at replacement cost): comparable across networks.
        full = cost if not cost.sunk else type(cost)(U, cost.p, sunk_existing=False)
        capex_full = full.capex(net)
        rep["cost"]["capex_full_replacement_musd"] = capex_full
        rep["cost"]["crf"] = crf
        rep["cost"]["usd_per_trip_full_cost"] = (capex_full * 1e6 * crf + b.om_musd_per_year * 1e6) / max(
            asg.trips * ann, 1
        )
    if with_access:
        acc = accessibility(U, net)
        rep["accessibility"] = {k: v for k, v in acc.items() if k not in ("per_zone", "zones")}
        rep["_access_per_zone"] = {int(k): v for k, v in acc["per_zone"].items()}
        rep["_access_zones"] = acc["zones"]
    return rep


def comparator(name: str) -> str | None:
    """The network a design is measured against (its 'do-minimum')."""
    if name == "wmata":
        return None
    if name == "wmata_purple" or name.startswith("greenfield"):
        return "wmata"
    return "wmata_purple"  # expansions and user sketches build on the committed network


def add_increments(rep: dict, base: dict, cfg: Cfg) -> None:
    """Incremental trips, O&M and cost per new trip against the comparator."""
    ann = cfg.get("economics", {}).get("annualization_factor", 300)
    c, cb = rep["cost"], base["cost"]
    d_trips = rep["weekday_trips"] - base["weekday_trips"]
    d_om = c["om_musd_per_year"] - cb["om_musd_per_year"]
    inc = {"comparator": base.get("key"), "weekday_trips": d_trips, "om_musd_per_year": d_om}
    if rep.get("key", "").startswith("greenfield"):
        # a replacement system: compare whole-system costs at replacement value
        inc["capex_musd"] = c["capex_full_replacement_musd"] - cb["capex_full_replacement_musd"]
    else:
        inc["capex_musd"] = c["capex_p50_musd"]  # new works only (existing sunk)
    annual = inc["capex_musd"] * 1e6 * c["crf"] + d_om * 1e6
    inc["annualized_cost_musd"] = annual / 1e6
    inc["usd_per_new_trip"] = annual / (d_trips * ann) if d_trips > 0 else None
    rep["incremental"] = inc


def _scenario_networks() -> dict[str, dict]:
    nets = {}
    base = paths.PROCESSED / "networks"
    for f in sorted(base.glob("*.json")):
        nets[f.stem] = json.loads(f.read_text())
    for f in (
        sorted((paths.OUTPUTS / "networks").glob("*.json")) if (paths.OUTPUTS / "networks").exists() else []
    ):
        nets[f.stem] = json.loads(f.read_text())
    return nets


def evaluate_all(cfg: Cfg, force: bool = False, draws: int = 200) -> None:
    U = Universe(cfg)
    params = ChoiceParams.load()
    d = json.loads((paths.PROCESSED / "choice_params.json").read_text())
    boot = np.array(d.get("beta_boot_draws", []))[:draws] if draws else None
    out = paths.OUTPUTS / "evaluation"
    out.mkdir(parents=True, exist_ok=True)
    nets = _scenario_networks()
    access_rows = {}
    reps: dict[str, dict] = {}
    zones = None
    for name in sorted(nets, key=lambda n: (n != "wmata", n != "wmata_purple", n)):
        f = out / f"{name}.json"
        if f.exists() and not force:
            reps[name] = json.loads(f.read_text())
            continue
        greenfield = name.startswith("greenfield") or name == "wmata"
        cm = CostModel(U, sunk_existing=not greenfield)
        rep = evaluate_network(U, nets[name], params, cost=cm, draws=boot)
        rep["key"] = name
        access_rows[name] = rep.pop("_access_per_zone")
        zones = rep.pop("_access_zones")
        reps[name] = rep
        log.info(
            "%s: %.0f trips/day, %.2f transfers/trip, %.0f jobs@45 (low-inc %.0f)",
            name,
            rep["weekday_trips"],
            rep["transfers_per_trip"],
            rep["accessibility"]["jobs_45min"]["all"],
            rep["accessibility"]["jobs_45min"].get("low_income", np.nan),
        )
    for name, rep in reps.items():
        rep["key"] = name
        cmp = comparator(name)
        if cmp in reps and "cost" in rep:
            add_increments(rep, reps[cmp], cfg)
        (out / f"{name}.json").write_text(json.dumps(rep, indent=1))
    if access_rows:
        af = out / "access_by_zone.parquet"
        new = pd.DataFrame(
            {"bg": zones} | {f"{n}_{t}": v for n, per in access_rows.items() for t, v in per.items()}
        )
        if af.exists() and not force:  # keep columns of networks that were cached this run
            old = pd.read_parquet(af)
            if len(old) == len(new):
                new = old.drop(columns=[c for c in new if c != "bg" and c in old]).merge(new, on="bg")
        new.to_parquet(af, index=False)
    pd.DataFrame([_summary_row(n, r) for n, r in reps.items()]).to_csv(out / "summary.csv", index=False)


def _summary_row(name: str, rep: dict) -> dict:
    c = rep.get("cost", {})
    a = rep.get("accessibility", {})
    return {
        "network": name,
        "lines": rep["n_lines"],
        "stations": rep["n_stations"],
        "route_km": c.get("route_km"),
        "weekday_trips": rep["weekday_trips"],
        "trips_ci90_lo": rep.get("weekday_trips_ci90", [None, None])[0],
        "trips_ci90_hi": rep.get("weekday_trips_ci90", [None, None])[1],
        "transfers_per_trip": rep["transfers_per_trip"],
        "jobs_45_all": a.get("jobs_45min", {}).get("all"),
        "jobs_45_low_income": a.get("jobs_45min", {}).get("low_income"),
        "jobs_45_minority": a.get("jobs_45min", {}).get("minority"),
        "palma_45": a.get("palma_45min"),
        "pop_cov_share": rep["coverage"].get("pop_share"),
        "capex_p50_busd": c.get("capex_p50_musd", np.nan) / 1000,
        "capex_p80_busd": c.get("capex_mc", {}).get("raw", {}).get("p80", np.nan) / 1000,
        "om_musd_yr": c.get("om_musd_per_year"),
        "usd_per_trip_full_cost": c.get("usd_per_trip_full_cost"),
        "comparator": rep.get("incremental", {}).get("comparator"),
        "delta_trips": rep.get("incremental", {}).get("weekday_trips"),
        "delta_capex_busd": (rep.get("incremental", {}).get("capex_musd") or np.nan) / 1000,
        "usd_per_new_trip": rep.get("incremental", {}).get("usd_per_new_trip"),
        "max_vc": max((ln["max_vc"] or 0) for ln in rep["lines"]) if rep["lines"] else None,
    }


def evaluate_file(cfg: Cfg, path: str, base: str | None = "wmata_purple", draws: int = 200) -> dict:
    """Evaluate a user-supplied network (e.g. a web-app sketch) added to ``base``.

    Lines reference universe station ids; segment times come from the candidate graph
    (or the kinematic model for off-graph hops).  Returns the summary report including
    the change against the base network.
    """
    from pathlib import Path

    U = Universe(cfg)
    params = ChoiceParams.load()
    user = json.loads(Path(path).read_text())
    st = U.stations.set_index("id")
    base_net = (
        json.loads((paths.PROCESSED / "networks" / f"{base}.json").read_text())
        if base
        else {"stations": [], "lines": []}
    )
    used = {s for ln in user["lines"] for s in ln["stations"]}
    unknown = used - set(st.index)
    if unknown:
        raise ValueError(f"unknown station ids: {sorted(unknown)[:5]}")
    stations = list(base_net["stations"]) + [
        {"id": i, "name": str(st.at[i, "name"]), "lon": float(st.at[i, "lon"]), "lat": float(st.at[i, "lat"])}
        for i in sorted(used - {s["id"] for s in base_net["stations"]})
    ]
    net = {
        "name": user.get("name", Path(path).stem),
        "stations": stations,
        "lines": base_net["lines"] + [dict(ln, existing=False) for ln in user["lines"]],
    }
    d = json.loads((paths.PROCESSED / "choice_params.json").read_text())
    boot = np.array(d.get("beta_boot_draws", []))[:draws] if draws else None
    cm = CostModel(U, sunk_existing=bool(base))
    rep = evaluate_network(U, net, params, cost=cm, draws=boot)
    if base:
        base_rep = evaluate_network(
            U, base_net, params, cost=CostModel(U, sunk_existing=True), with_access=False
        )
        base_rep["key"] = base
        add_increments(rep, base_rep, cfg)
    rep.pop("_access_per_zone", None)
    rep.pop("_access_zones", None)
    rep.pop("station_entries", None)
    for ln in rep["lines"]:
        ln.pop("seg_load", None)
    return rep
