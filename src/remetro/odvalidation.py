"""Validation of the modeled trip *pattern* against an observed station-to-station OD.

The observed table is named in the region config (``validation.od``): a CSV of average
weekday trips by origin and destination station, matched to the existing network's
stations either by station id (``id_prefix`` + code, e.g. BART's GTFS codes) or by name
(with an optional alias file for renamed stations), restricted to the stations of
``system`` when given.  Washington: WMATA PlanItMetro OD, October 2015 (fare-card
tap-in/tap-out, Internet Archive copy; ``fetch_wmata_od_2015`` rebuilds the table).
Bay Area: BART 2025 hourly OD files (afcweb.bart.gov), averaged over weekdays.

What this can and cannot test
-----------------------------
* The model is calibrated on ACS mode shares (tract level) and a single systemwide
  scale factor; station pairs were **never** used in estimation, so pair-level
  agreement is genuinely out of sample.
* Observed and modeled years differ (Washington: 2015 OD vs 2024 jobs).  Levels are
  therefore not compared: both sides are normalized to shares over the stations that
  appear in the observed table.
* An observed table that covers one operator of a multi-operator network (BART in the
  Bay Area) records fare-gate pairs of that operator: a trip that starts on another
  system enters at its transfer station.  The modeled side is the station pair each
  modeled trip *boards and alights the network at*, so trips that touch another
  operator are compared at the wrong ends; the note in the output says so.
* The model's OD is home end -> work end (commute tours); the observed table is
  directional by time of day.  Both are symmetrized before comparison.

Metrics: Pearson r and Spearman rho of pair shares, the coincidence ratio of the
trip-time distributions (TMIP's standard trip-length check; 1 = identical), mean trip
time, and the transfers per trip implied when the *observed* OD is assigned to the same
network, which isolates whether the model's transfer rate comes from where people travel
(the OD pattern) or from how the model picks stations.
"""

from __future__ import annotations

import io
import json
import logging
import zipfile

import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr

from . import paths
from .config import Cfg

log = logging.getLogger(__name__)

WAYBACK_URL = "http://web.archive.org/web/20160804110925/http://planitmetro.com/uploads/2015-10-OD.zip"
WMATA_2015_FILE = "wmata_od_2015_10_avg_weekday.csv"


def spec(cfg: Cfg | None = None) -> dict | None:
    """The region's ``validation.od`` block, or None when the region has no observed OD."""
    if cfg is None:
        from .config import load_config

        cfg = load_config(paths.CONFIGS / f"{paths.REGION}.yaml", activate=False)
    sp = (cfg.get("validation") or {}).get("od")
    if not sp or not paths.resolve(sp["file"]).exists():
        return None
    return sp


def aliases(sp: dict) -> dict:
    """Observed-table station names -> network station names (``aliases_file``)."""
    import yaml

    f = sp.get("aliases_file")
    return (yaml.safe_load(paths.resolve(f).read_text()) or {}) if f else {}


def fetch_wmata_od_2015(force: bool = False) -> None:
    """Washington only: download WMATA's October 2015 OD archive and write the
    average-weekday pair table (data/reference/dc/wmata_od_2015_10_avg_weekday.csv)."""
    from .provenance import fetch, record

    out = paths.REFERENCE / WMATA_2015_FILE
    if out.exists() and not force:
        return
    z = fetch(
        WAYBACK_URL,
        paths.RAW_REGION / "wmata_od" / "2015-10-OD.zip",
        license="WMATA open data (PlanItMetro); see data/reference/README.md",
        description="WMATA Metrorail OD by quarter hour, October 2015 (Internet Archive copy)",
        force=force,
    )
    with zipfile.ZipFile(z) as zf:
        d = pd.read_csv(io.BytesIO(zf.read("export.csv")))
    w = d[d["ENTDATESERVICETYPE"] == "Weekday"]
    ndow = w["ENTDATEDAYOFWEEK"].nunique()  # AVG_TRIPS is per day of week; average Mon-Fri
    g = (w.groupby(["ENTSTATION", "EXTSTATION"])["AVG_TRIPS"].sum() / ndow).round(3)
    g = g.rename("avg_weekday_trips").reset_index()
    g.columns = ["entry_station", "exit_station", "avg_weekday_trips"]
    g.to_csv(out, index=False)
    record(out, WAYBACK_URL, "WMATA open data (PlanItMetro)", "derived: average weekday station-pair trips")
    log.info(
        "WMATA OD 2015: %d pairs, %.0f weekday trips (table total)", len(g), g["avg_weekday_trips"].sum()
    )


def observed_matrix(sp: dict, stations: pd.DataFrame, act: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Observed OD on the active-station index and a mask of the stations it covers."""
    oc, dc, vc = (
        sp.get("origin_col", "origin"),
        sp.get("destination_col", "destination"),
        sp.get("value_col", "trips"),
    )
    od = pd.read_csv(paths.resolve(sp["file"]))
    od[oc], od[dc] = od[oc].astype(str).str.strip(), od[dc].astype(str).str.strip()
    pos = {int(s): k for k, s in enumerate(act)}
    system = sp.get("system")
    sysc = stations["kind"].to_numpy() if "kind" in stations else None  # system id of fixed stations
    act_sys = [int(s) for s in act if system is None or sysc is None or sysc[s] == system]
    if "id_prefix" in sp:  # observed codes are station ids
        ids = stations["id"].to_numpy()
        key2i = {str(ids[s]): s for s in act_sys}
        lookup = lambda c: key2i.get(sp["id_prefix"] + c)  # noqa: E731
    else:
        # names are not unique across systems (e.g. a MARC and a Metrorail "New
        # Carrollton"): match against the network's active stations of the system only
        nm = stations["name"].to_numpy()
        key2i = {str(nm[s]): s for s in act_sys}
        al = aliases(sp)
        lookup = lambda c: key2i.get(al.get(c, c))  # noqa: E731
    idx = {}
    for c in set(od[oc]) | set(od[dc]):
        u = lookup(c)
        if u is None or u not in pos:
            log.warning("OD validation: no station for %r", c)
            continue
        idx[c] = pos[u]
    od = od[od[oc].isin(idx) & od[dc].isin(idx)]
    A = len(act)
    Obs = np.zeros((A, A))
    np.add.at(Obs, (od[oc].map(idx).to_numpy(), od[dc].map(idx).to_numpy()), od[vc].to_numpy(float))
    np.fill_diagonal(Obs, 0.0)  # entry = exit station (fare-gate artefacts)
    covered = np.zeros(A, bool)
    covered[list(idx.values())] = True
    return Obs, covered


BAND_EDGES = np.array([0, 10, 15, 20, 30, 40, 60, 1e9])


def tld_moment(U, net) -> tuple[np.ndarray, np.ndarray] | None:
    """Per-OD rail-time band on ``net`` and the observed band shares.

    Bands use the un-weighted station-to-station rail time (waits included) of the
    station pair each OD flow is assigned to; flows touching a station the observed
    table does not cover get band -1.  Used for the trip-length sensitivity case.
    """
    from .network.skim import od_cost_arg, station_skim, zone_to_station_arg

    sp = spec()
    if sp is None:
        return None
    act, T = station_skim(net, U.w)
    orig, dest = U.access_for(act)
    ZS, karg = zone_to_station_arg(orig, act, T, U.S)
    _, epos = od_cost_arg(ZS, dest, act, U.S, U.o, U.d)
    ok = epos >= 0
    k = np.zeros(len(U.o), dtype=np.int64)
    k[ok] = karg[U.o[ok], epos[ok]]
    pos = np.full(U.S, -1)
    pos[act] = np.arange(len(act))
    apos = np.where(ok, pos[orig.idx[U.o, k]], -1)
    _, Tt = station_skim(net, U.w, generalized=False)
    Obs, open15 = observed_matrix(sp, U.stations, act)
    good = ok & (apos >= 0)
    good[good] &= open15[apos[good]] & open15[epos[good]]
    band = np.full(len(U.o), -1, dtype=np.int64)
    band[good] = np.digitize(Tt[apos[good], epos[good]], BAND_EDGES) - 1
    iu = np.triu_indices(len(act), 1)
    w = (Obs + Obs.T)[iu] * open15[iu[0]] * open15[iu[1]]
    q = np.bincount(np.digitize(Tt[iu], BAND_EDGES) - 1, w, len(BAND_EDGES) - 1)
    return band, q / q.sum()


def _coincidence(t: np.ndarray, w1: np.ndarray, w2: np.ndarray, width: float = 5.0) -> float:
    bins = np.arange(0, np.nanmax(t[np.isfinite(t)]) + width, width)
    ok = np.isfinite(t)
    h1, _ = np.histogram(t[ok], bins, weights=w1[ok])
    h2, _ = np.histogram(t[ok], bins, weights=w2[ok])
    h1, h2 = h1 / h1.sum(), h2 / h2.sum()
    return float(np.minimum(h1, h2).sum() / np.maximum(h1, h2).sum())


def validate_od(cfg: Cfg) -> dict:
    from .config import existing_key
    from .evaluate import assign, load_matrix
    from .model import ChoiceParams, Universe
    from .network.skim import station_skim

    sp = spec(cfg)
    if sp is None:
        log.warning("OD validation skipped: no validation.od table for region %s", paths.REGION)
        return {}
    U = Universe(cfg)
    params = ChoiceParams.load()
    net = U.compile_json(json.loads((paths.PROCESSED / "networks" / f"{existing_key(cfg)}.json").read_text()))
    a = assign(U, net, params)
    act, M = a.act, a.od
    Obs, open15 = observed_matrix(sp, U.stations, act)
    keep = np.ix_(open15, open15)
    Ms, Os = (M + M.T)[keep], (Obs + Obs.T)[keep]
    iu = np.triu_indices(len(Ms), 1)
    m, o = Ms[iu] / Ms[iu].sum(), Os[iu] / Os[iu].sum()
    _, Tt = station_skim(net, U.w, generalized=False)
    t = Tt[keep][iu].astype(float)
    tl = {
        "coincidence_ratio": _coincidence(t, o, m),
        "mean_min_observed": float(np.average(t[np.isfinite(t)], weights=o[np.isfinite(t)])),
        "mean_min_model": float(np.average(t[np.isfinite(t)], weights=m[np.isfinite(t)])),
    }
    _, lb, _ = load_matrix(U, net, act, Obs)
    obs_transfers = float((lb.sum() - Obs.sum()) / Obs.sum())
    top = np.argsort(-o)[:20]
    names = U.stations["name"].to_numpy()[act][open15]
    pairs = pd.DataFrame(
        {
            "station_a": names[iu[0]],
            "station_b": names[iu[1]],
            "observed_share": o,
            "model_share": m,
            "rail_time_min": t,
        }
    ).sort_values("observed_share", ascending=False)
    out = paths.OUTPUTS / "validation"
    out.mkdir(parents=True, exist_ok=True)
    pairs.to_csv(out / "od_observed_pairs.csv", index=False)
    ent_o = Os.sum(1) / Os.sum()
    ent_m = Ms.sum(1) / Ms.sum()
    res = {
        "source": sp.get("label", sp["file"]),
        "system": sp.get("system"),
        "n_stations": int(open15.sum()),
        "n_pairs": int(len(o)),
        "pair_share_pearson_r": float(pearsonr(m, o)[0]),
        "pair_share_spearman_rho": float(spearmanr(m, o)[0]),
        "top20_observed_pairs_share_of_trips": float(o[top].sum()),
        "top20_model_share_of_same_pairs": float(m[top].sum()),
        "station_share_pearson_r": float(pearsonr(ent_m, ent_o)[0]),
        "trip_time": tl,
        "transfers_per_trip_observed_od_on_model_network": obs_transfers,
        "transfers_per_trip_model": float(a.transfers / a.trips),
        "observed_trips_covered": float(Obs.sum()),
        "note": " ".join(
            str(sp.get("note", "pattern comparison on shares; see remetro.odvalidation")).split()
        ),
    }
    (out / "od_observed.json").write_text(json.dumps(res, indent=1))
    log.info("OD validation: %s", json.dumps(res))
    return res
