"""Validation of the modeled trip *pattern* against WMATA's observed station-to-station OD.

Source: WMATA PlanItMetro "Metrorail ridership by origin and destination", October 2015
(fare-card tap-in/tap-out averages by day type, entry station, exit station and
quarter hour), retrieved from the Internet Archive because planitmetro.com is offline
and the current WMATA ridership portal publishes station totals only.  ``fetch_od``
downloads the archive and reduces it to an average-weekday station-pair table
(``data/reference/wmata_od_2015_10_avg_weekday.csv``) that ships with the repository.

What this can and cannot test
-----------------------------
* The model is calibrated on ACS mode shares (tract level) and a single systemwide
  scale factor; station pairs were **never** used in estimation, so pair-level
  agreement is genuinely out of sample.
* 2015 is pre-pandemic and pre-Silver Line Phase 2; the model uses 2024 LODES jobs and
  today's network.  Levels are therefore not comparable: both sides are normalized to
  shares and compared on the 91 stations open in October 2015.
* The published averages are rounded per quarter hour with a floor of 1 trip, so
  about half the rows are exactly 1 and the table's total overstates ridership
  (about 880,000 vs about 710,000 reported weekday trips).  Shares of the largest
  flows, which dominate every metric below, are barely affected.
* The model's OD is home end → work end (commute tours); the observed table is
  directional by time of day.  Both are symmetrized before comparison.

Metrics: Pearson r and Spearman ρ of pair shares, the coincidence ratio of the
trip-time distributions (TMIP's standard trip-length check; 1 = identical), mean trip
time, and the transfers per trip implied when the *observed* OD is assigned to the same
network — which isolates whether the model's very low transfer rate comes from where
people travel (the OD pattern) or from how the model picks stations.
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
REF_FILE = "wmata_od_2015_10_avg_weekday.csv"

# 2015 station names → names in today's GTFS where they differ (renamings since 2015).
ALIASES = {
    "Addison Road": "Addison Rd",
    "Archives-Navy Memorial": "Archives",
    "Ballston": "Ballston-MU",
    "Benning Road": "Benning Rd",
    "Braddock Road": "Braddock Rd",
    "Branch Avenue": "Branch Av",
    "Brookland": "Brookland-CUA",
    "College Park-U of MD": "College Park-U of Md",
    "Eisenhower Avenue": "Eisenhower Av",
    "Foggy Bottom": "Foggy Bottom-GWU",
    "Gallery Place-Chinatown": "Gallery Place",
    "Georgia Avenue-Petworth": "Georgia Av-Petworth",
    "Grosvenor": "Grosvenor-Strathmore",
    "Judiciary Square": "Judiciary Sq",
    "King Street": "King St-Old Town",
    "Largo Town Center": "Downtown Largo",
    "McPherson Square": "McPherson Sq",
    "Minnesota Avenue": "Minnesota Av",
    "Morgan Blvd.": "Morgan Blvd",
    "Mt. Vernon Square-UDC": "Mt Vernon Sq",
    "Navy Yard": "Navy Yard-Ballpark",
    "Naylor Road": "Naylor Rd",
    "New York Ave": "NoMa-Gallaudet U",
    "Potomac Avenue": "Potomac Av",
    "Prince George's Plaza": "Hyattsville Crossing",
    "Reagan Washington National Airport": "Ronald Reagan Washington National Airport",
    "Rhode Island Avenue": "Rhode Island Av",
    "Shaw-Howard University": "Shaw-Howard U",
    "Southern Avenue": "Southern Av",
    "Tysons Corner": "Tysons",
    "U Street-Cardozo": "U St",
    "Van Dorn Street": "Van Dorn St",
    "Virginia Square-GMU": "Virginia Sq-GMU",
    "White Flint": "North Bethesda",
    "Wiehle": "Wiehle-Reston East",
    "Woodley Park-Zoo": "Woodley Park",
}


def fetch_od(force: bool = False) -> None:
    """Download the October 2015 OD archive and write the average-weekday pair table."""
    from .provenance import fetch, record

    out = paths.REFERENCE / REF_FILE
    if out.exists() and not force:
        return
    z = fetch(
        WAYBACK_URL,
        paths.RAW / "wmata_od" / "2015-10-OD.zip",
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


def observed_matrix(stations: pd.DataFrame, act: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Observed OD on the active-station index and a mask of stations open in 2015."""
    od = pd.read_csv(paths.REFERENCE / REF_FILE)
    pos = {int(s): k for k, s in enumerate(act)}
    # names are not unique in the universe (e.g. a MARC and a Metrorail "New Carrollton"):
    # match against the network's active stations only
    nm = stations["name"].to_numpy()
    name2i = {str(nm[s]): int(s) for s in act}
    idx = {}
    for nm in set(od["entry_station"]) | set(od["exit_station"]):
        u = name2i.get(ALIASES.get(nm, nm))
        if u is None or u not in pos:
            log.warning("OD validation: no station for %r", nm)
            continue
        idx[nm] = pos[u]
    od = od[od["entry_station"].isin(idx) & od["exit_station"].isin(idx)]
    A = len(act)
    Obs = np.zeros((A, A))
    np.add.at(
        Obs,
        (od["entry_station"].map(idx).to_numpy(), od["exit_station"].map(idx).to_numpy()),
        od["avg_weekday_trips"].to_numpy(),
    )
    np.fill_diagonal(Obs, 0.0)  # entry = exit station (fare-gate artefacts)
    open15 = np.zeros(A, bool)
    open15[list(idx.values())] = True
    return Obs, open15


BAND_EDGES = np.array([0, 10, 15, 20, 30, 40, 60, 1e9])


def tld_moment(U, net) -> tuple[np.ndarray, np.ndarray] | None:
    """Per-OD rail-time band on ``net`` and the observed 2015 band shares.

    Bands use the un-weighted station-to-station rail time (waits included) of the
    station pair each OD flow is assigned to; flows touching a station not open in
    October 2015 get band −1.  Used for the trip-length sensitivity case.
    """
    from .network.skim import od_cost_arg, station_skim, zone_to_station_arg

    if not (paths.REFERENCE / REF_FILE).exists():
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
    Obs, open15 = observed_matrix(U.stations, act)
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
    from .evaluate import assign, load_matrix
    from .model import ChoiceParams, Universe
    from .network.skim import station_skim

    if not (paths.REFERENCE / REF_FILE).exists():
        log.warning("OD validation skipped: %s missing (run `remetro fetch`)", REF_FILE)
        return {}
    U = Universe(cfg)
    params = ChoiceParams.load()
    net = U.compile_json(json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text()))
    a = assign(U, net, params)
    act, M = a.act, a.od
    Obs, open15 = observed_matrix(U.stations, act)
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
    pairs.to_csv(out / "od_2015_pairs.csv", index=False)
    ent_o = Os.sum(1) / Os.sum()
    ent_m = Ms.sum(1) / Ms.sum()
    res = {
        "source": "WMATA PlanItMetro OD, October 2015 average weekday (Internet Archive)",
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
        "note": "pattern comparison on shares; 2015 vs 2024 demand; see module docstring",
    }
    (out / "od_2015.json").write_text(json.dumps(res, indent=1))
    log.info("OD validation: %s", json.dumps(res))
    return res
