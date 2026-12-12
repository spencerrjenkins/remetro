"""Rail mode-choice model calibrated to observed commuting, with spatial validation.

v1 had no behavioral model at all: "ridership" was population near a station
re-scaled so that *every* network carried exactly 350,000 riders (and 9-12 of 20
lines in each network carried zero).  Here:

  P_rail(o,d) = logistic( β0 + β_gc·GC_od + β_d·ln dist_od + β_zv·ZeroVeh_o + β_j·ln(1+JobDens_d/1000) )

* GC_od: generalized rail cost over the *network being evaluated* (access, wait,
  in-vehicle, transfers, egress) — the only network-dependent term.
* Estimated by maximum likelihood on ACS 2020-24 tract counts of commuters whose
  usual mode is rail (the B08301 categories the region's riders report:
  ``calibration.acs_rail_lines``; Washington: 12 "subway or elevated rail"), aggregating
  OD-level probabilities with LODES flows:  y_t ~ Binomial(n_t, Σ_od f·P / Σ_od f).
* Overdispersion (ACS sampling error) handled with a quasi-likelihood dispersion
  factor; parameter uncertainty by a tract-cluster bootstrap whose draws are
  propagated to every reported ridership figure.
* Validated by leave-one-county-out cross-validation and, out of sample, against
  observed station counts and station-to-station OD where the region has them.
* Scaled to weekday station entries (linked rail trips) with one factor calibrated to
  the system's observed average weekday ridership (absorbs non-work trips and hybrid work).
"""

from __future__ import annotations

import json
import logging
import re
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import paths
from .config import Cfg, committed_key, existing_key
from .model import COVARIATES, ChoiceParams, Universe

ACS_LINE_COLUMN = {12: "rail_metro", 13: "rail_commuter", 14: "light_rail"}


def rail_tracts(cfg: Cfg, tracts: pd.DataFrame | None = None) -> pd.DataFrame:
    """Tract commute counts with ``rail_obs`` = the B08301 categories counted as rail.

    Tracts nearer to out-of-network rail than to the network (see
    :func:`out_of_network_tracts`) get ``commuters`` = 0, which keeps them out of
    estimation and fit statistics; ``commuters_all`` keeps the count."""
    t = pd.read_parquet(paths.PROCESSED / "tract_modes.parquet") if tracts is None else tracts.copy()
    lines = [int(x) for x in cfg.get("calibration", {}).get("acs_rail_lines", [12])]
    t["rail_obs"] = t[[ACS_LINE_COLUMN[k] for k in lines]].sum(axis=1, min_count=1)
    t["commuters_all"] = t["commuters"]
    drop = out_of_network_tracts(cfg)
    if len(drop):
        m = t.index.isin(drop)
        t.loc[m, "commuters"] = 0
        log.info(
            "out-of-network rail: %d tracts (%.0f commuters, %.0f observed rail commuters) not used in estimation",
            int(m.sum()),
            float(t.loc[m, "commuters_all"].sum()),
            float(t.loc[m, "rail_obs"].sum()),
        )
    return t


def _gtfs_rail_stops(feed: str, route_types: list) -> np.ndarray:
    """lon/lat of the stops served by a feed's routes of the given GTFS route types."""
    import zipfile

    from .data.sources import gtfs_path

    with zipfile.ZipFile(gtfs_path(feed)) as z:
        rd = lambda n: pd.read_csv(z.open(n), dtype=str, low_memory=False)  # noqa: E731
        routes = rd("routes.txt")
        routes = routes[routes["route_type"].astype(str).str.strip().isin({str(x) for x in route_types})]
        trips = rd("trips.txt")
        trips = trips[trips["route_id"].isin(routes["route_id"])]
        used = set(rd("stop_times.txt").query("trip_id in @trips.trip_id")["stop_id"])
        stops = rd("stops.txt")
    s = stops[stops["stop_id"].isin(used)]
    return s[["stop_lon", "stop_lat"]].astype(float).to_numpy()


def out_of_network_tracts(cfg: Cfg) -> pd.Index:
    """Tracts whose nearest rail station serves rail outside the network definition
    (``calibration.out_of_network_rail``: GTFS feeds and route types).  The ACS asks for
    the mode, not the operator, so their rail commuters cannot be attributed to the
    network.  Cached in processed/<region>/out_of_network_tracts.json."""
    spec = (cfg.get("calibration") or {}).get("out_of_network_rail")
    if not spec:
        return pd.Index([])
    f = paths.PROCESSED / "out_of_network_tracts.json"
    key = json.dumps(spec, sort_keys=True)
    if f.exists():
        c = json.loads(f.read_text())
        if c.get("spec") == key:
            return pd.Index(c["tracts"])
    from pyproj import Transformer
    from scipy.spatial import cKDTree

    from .config import existing_key

    tf = Transformer.from_crs(4326, cfg.region["crs_metric"], always_xy=True)
    net = json.loads((paths.PROCESSED / "networks" / f"{existing_key(cfg)}.json").read_text())
    xin = np.column_stack(
        tf.transform([s["lon"] for s in net["stations"]], [s["lat"] for s in net["stations"]])
    )
    out = np.vstack([_gtfs_rail_stops(fd, spec.get("route_types", [0, 1, 2])) for fd in spec["feeds"]])
    xout = np.column_stack(tf.transform(out[:, 0], out[:, 1]))
    z = pd.read_parquet(paths.PROCESSED / "zones.parquet", columns=["tract", "workers", "x_res", "y_res"])
    w = z["workers"].clip(lower=1e-6)
    g = z.assign(wx=z["x_res"] * w, wy=z["y_res"] * w, w=w).groupby("tract")[["wx", "wy", "w"]].sum()
    xy = np.column_stack([g["wx"] / g["w"], g["wy"] / g["w"]])
    d_in, _ = cKDTree(xin).query(xy)
    d_out, _ = cKDTree(xout).query(xy)
    drop = g.index[d_out < d_in]
    f.write_text(json.dumps({"spec": key, "n_out_stations": int(len(out)), "tracts": [str(t) for t in drop]}))
    return pd.Index([str(t) for t in drop])


log = logging.getLogger(__name__)
EPS = 1e-12
# COVARIATES order: a longer rail trip cannot attract riders, and denser (paid, scarce
# parking) workplaces cannot repel them.
SIGNS = [(None, None), (None, 0.0), (None, None), (None, None), (0.0, None)]


def cv_folds(
    U: Universe, tracts: np.ndarray, tract_of_zone: np.ndarray, valid: np.ndarray, k: int = 10
) -> tuple[np.ndarray, str]:
    """Spatial cross-validation folds: one per county, or, where fewer than
    ``choice.min_cv_counties`` counties hold tracts (a one-county metro would hold out
    everything at once), ``k`` compact spatial blocks: k-means clusters of tract centroids."""
    county = pd.Series(tracts).str.slice(0, 5).to_numpy()
    n_min = int((U.cfg.get("choice") or {}).get("min_cv_counties", 5))
    if len(np.unique(county[valid])) >= n_min:
        return county, "leave-one-county-out"
    from scipy.cluster.vq import kmeans2

    n = np.maximum(np.bincount(tract_of_zone, minlength=len(tracts)), 1)
    xy = np.column_stack(
        [np.bincount(tract_of_zone, U.zones[c].to_numpy(float), len(tracts)) / n for c in ("x_res", "y_res")]
    )
    centres, _ = kmeans2(xy[valid] / 1000, k, minit="++", seed=0, iter=50)
    d = np.linalg.norm(xy[:, None, :] / 1000 - centres[None], axis=2)
    return np.char.add("block", d.argmin(1).astype(str)), f"leave-one-of-{k}-spatial-blocks-out"


class Estimator:
    def __init__(self, U: Universe, gc: np.ndarray, tracts: pd.DataFrame):
        tract_of_zone = U.zones["tract"].to_numpy()
        tr_codes, tr_idx = np.unique(tract_of_zone, return_inverse=True)
        t_of_od = tr_idx[U.o]
        keep_t = pd.Index(tr_codes).isin(tracts.index[tracts["commuters"] > 0])
        m = keep_t[t_of_od]
        self.mask = m  # OD rows of the universe used here
        self.t = t_of_od[m]
        self.f = U.flow[m]
        self.X = U.X[m].copy()
        g = gc[m]
        self.access = np.isfinite(g)
        self.X[:, 1] = np.where(self.access, g, 0.0)
        self.nT = len(tr_codes)
        self.tract_codes = tr_codes
        self.F = np.bincount(self.t, self.f, self.nT)
        obs = tracts.reindex(tr_codes)
        self.n = obs["commuters"].fillna(0).to_numpy()
        self.y = obs["rail_obs" if "rail_obs" in obs else "rail_metro"].fillna(0).to_numpy()
        self.valid = (self.n > 0) & (self.F > 0)
        self.fold, self.cv_scheme = cv_folds(U, tr_codes, tr_idx, self.valid)

    def probs(self, beta: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        v = self.X @ beta
        P = np.where(self.access, 1 / (1 + np.exp(-v)), 0.0)
        pt = np.bincount(self.t, self.f * P, self.nT) / np.maximum(self.F, EPS)
        return P, pt

    def set_tld(self, band: np.ndarray, q: np.ndarray, n_eff: float) -> None:
        """Add an observed trip-time-band distribution as a second calibration moment.

        ``band`` gives each OD row its rail-time band (−1 = not comparable), ``q`` the
        observed band shares and ``n_eff`` the effective sample size of that evidence.
        The moment enters as a multinomial log-likelihood Σ_b n_eff·q_b·log m_b(β), where
        m_b is the model's rail-trip share in band b — the standard trip-length-distribution
        check of travel-model practice turned into an estimating equation.
        """
        self.tld_band, self.tld_q, self.tld_n = band, np.asarray(q, float), float(n_eff)

    def _tld(self, P: np.ndarray) -> tuple[float, np.ndarray]:
        b = self.tld_band
        ok = b >= 0
        nb = len(self.tld_q)
        fp = self.f * P
        Sb = np.bincount(b[ok], fp[ok], nb)
        S = Sb.sum()
        m = np.maximum(Sb / max(S, EPS), EPS)
        ll = self.tld_n * float(np.sum(self.tld_q * np.log(m)))
        # d m_b/dβ = (dS_b − m_b dS)/S with dS_b = Σ_{od∈b} f P (1−P) x
        g_od = (fp * (1 - P))[ok, None] * self.X[ok]
        dSb = np.stack([np.bincount(b[ok], g_od[:, k], nb) for k in range(self.X.shape[1])], 1)
        dS = dSb.sum(0)
        dm = (dSb - m[:, None] * dS[None, :]) / max(S, EPS)
        grad = self.tld_n * ((self.tld_q / m)[:, None] * dm).sum(0)
        return ll, grad

    def tld_shares(self, beta: np.ndarray) -> np.ndarray:
        P, _ = self.probs(beta)
        b = self.tld_band
        ok = b >= 0
        s = np.bincount(b[ok], (self.f * P)[ok], len(self.tld_q))
        return s / s.sum()

    def nll(self, beta: np.ndarray, w: np.ndarray | None = None) -> tuple[float, np.ndarray]:
        w = self.valid.astype(float) if w is None else w * self.valid
        P, pt = self.probs(beta)
        pt = np.clip(pt, EPS, 1 - EPS)
        ll = w * (self.y * np.log(pt) + (self.n - self.y) * np.log1p(-pt))
        dl_dp = w * (self.y / pt - (self.n - self.y) / (1 - pt))
        # dp_t/dβ = Σ f P(1-P) x / F_t
        g_od = (self.f * P * (1 - P))[:, None] * self.X
        dp = (
            np.stack([np.bincount(self.t, g_od[:, k], self.nT) for k in range(self.X.shape[1])], 1)
            / np.maximum(self.F, EPS)[:, None]
        )
        grad = -(dl_dp[:, None] * dp).sum(0)
        scale = max(w.sum(), 1.0)
        total = -ll.sum()
        if getattr(self, "tld_n", 0.0) > 0:
            lt, gt = self._tld(P)
            total -= lt
            grad = grad - gt
        return total / scale, grad / scale

    def fit(self, w: np.ndarray | None = None, x0: np.ndarray | None = None) -> np.ndarray:
        x0 = np.array([0.0, -0.05, 0.3, 2.0, 0.3]) if x0 is None else x0
        opt = {"jac": True, "method": "L-BFGS-B", "options": {"maxiter": 500}}
        x = minimize(lambda b: self.nll(b, w), x0, **opt).x
        # Sign constraints are applied only where the free estimate violates them (rail used
        # by well under 1% of commuters may not identify every coefficient), so they change
        # nothing in a region whose data give the expected signs.
        if any((lo is not None and v < lo) or (hi is not None and v > hi) for v, (lo, hi) in zip(x, SIGNS)):
            x = minimize(lambda b: self.nll(b, w), x0, bounds=SIGNS, **opt).x
        return x

    def predict_shares(self, beta: np.ndarray) -> np.ndarray:
        return self.probs(beta)[1]


def _boot(args):
    est, beta0, seed = args
    rng = np.random.default_rng(seed)
    # cluster bootstrap: resample tracts with replacement → multiplicity weights
    idx = rng.choice(np.where(est.valid)[0], size=int(est.valid.sum()), replace=True)
    w = np.bincount(idx, minlength=est.nT).astype(float)
    return est.fit(w, beta0)


def select_feeder_range(cfg: Cfg, force: bool = False) -> float:
    """Apply the feeder-range rule (configs/defaults.yaml ``access.feeder_max_km: auto``):
    profile the leave-one-county-out likelihood over ``feeder_profile_km`` and take the
    smallest distance within ``feeder_selection_tolerance`` of the best.  Rebuilds the
    universe access tables for the chosen distance."""
    from .network.candidates import build_access

    f = paths.PROCESSED / "feeder_choice.json"
    if f.exists() and not force:
        return float(json.loads(f.read_text())["feeder_max_km"])
    kms = tuple(float(k) for k in cfg.access.get("feeder_profile_km", (15, 25, 40, 60)))
    prof = feeder_profile(cfg, kms)
    best = prof["loco_mean_nll_per_tract"].min()
    tol = float(cfg.access.get("feeder_selection_tolerance", 0.01))
    ok = prof[prof["loco_mean_nll_per_tract"] <= best * (1 + tol)]
    km = float(ok["feeder_max_km"].min())
    f.write_text(
        json.dumps(
            {
                "feeder_max_km": km,
                "rule": f"smallest LOCO NLL within {tol:.0%} of best",
                "profile": prof.to_dict("records"),
            },
            indent=1,
        )
    )
    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    build_access(cfg, st, K=int(cfg.access.get("k_universe", 32)))
    log.info(
        "feeder range rule: %.0f km (profile %s)",
        km,
        prof[["feeder_max_km", "loco_mean_nll_per_tract"]].to_dict("records"),
    )
    return km


def calibrate(cfg: Cfg, force: bool = False, n_boot: int | None = None) -> None:
    out = paths.PROCESSED / "choice_params.json"
    if out.exists() and not force:
        log.info("choice model cached")
        return
    n_boot = int(n_boot or cfg.get("choice", {}).get("bootstrap_draws", 200))
    auto_feeder = cfg.access["feeder_max_km"] == "auto"
    if auto_feeder:
        select_feeder_range(cfg, force=force)
    U = Universe(cfg)
    base = json.loads((paths.PROCESSED / "networks" / f"{existing_key(cfg)}.json").read_text())
    gc = U.od_gc(U.compile_json(base))
    tracts = rail_tracts(cfg)
    est = Estimator(U, gc, tracts)
    beta = est.fit()
    nll, _ = est.nll(beta)
    pt = est.predict_shares(beta)
    v = est.valid
    obs = est.y[v] / est.n[v]
    pred = pt[v]
    wts = est.n[v]
    r2_w = 1 - np.sum(wts * (obs - pred) ** 2) / np.sum(wts * (obs - np.average(obs, weights=wts)) ** 2)
    # Pearson dispersion over tracts the model can serve (pred > 0.1%); tracts with no
    # rail access in the model contribute to the likelihood but would make φ meaningless.
    srv = pred > 1e-3
    pc = pred[srv]
    pearson = np.sum((est.y[v][srv] - est.n[v][srv] * pc) ** 2 / (est.n[v][srv] * pc * (1 - pc)))
    dispersion = pearson / (srv.sum() - len(beta))

    # Leave-one-county-out spatial CV
    cv_pred = np.full(est.nT, np.nan)
    for c in np.unique(est.fold[v]):
        w = (est.fold != c).astype(float)
        b = est.fit(w, beta)
        sel = est.fold == c
        cv_pred[sel] = est.predict_shares(b)[sel]
    cvp = cv_pred[v]
    r2_cv = 1 - np.sum(wts * (obs - cvp) ** 2) / np.sum(wts * (obs - np.average(obs, weights=wts)) ** 2)

    # Tract-cluster bootstrap
    with ProcessPoolExecutor() as ex:
        draws = np.array(list(ex.map(_boot, [(est, beta, s) for s in range(n_boot)], chunksize=4)))

    # Scale to the system's observed weekday ridership (linked trips)
    ref = ridership_reference()
    model_commuters = float(U.flow @ U.rail_prob(gc, beta))
    scale = ref["weekday_entries"] / model_commuters if ref else 1.0

    res = {
        "beta": dict(zip(COVARIATES, map(float, beta))),
        "beta_boot_sd": dict(zip(COVARIATES, map(float, draws.std(0)))),
        "beta_boot_draws": draws.tolist(),
        "scale_trips": scale,
        "scale_source": ref,
        "modeled_rail_commuters_baseline": model_commuters,
        "fit": {
            "n_tracts": int(v.sum()),
            "cv_scheme": est.cv_scheme,
            "sign_constrained": [c for c, b, s in zip(COVARIATES, beta, SIGNS) if b == 0.0 and s != (None, None)],
            "mean_nll": float(nll),
            "weighted_r2_in_sample": float(r2_w),
            "weighted_r2_leave_one_county_out": float(r2_cv),
            "dispersion": float(dispersion),
            "share_obs_in_unserved_tracts": float(est.y[v][~srv].sum() / max(est.y[v].sum(), 1)),
            "observed_metro_share_total": float(est.y[v].sum() / est.n[v].sum()),
            "predicted_metro_share_total": float(np.sum(pred * wts) / wts.sum()),
        },
    }
    out.write_text(json.dumps(res, indent=1))
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    res["fit"]["station_validation"] = validate_stations(cfg, U, base)
    res["fit"]["transfers"] = validate_transfers(U, base, ChoiceParams(beta, scale))
    choice_set_selection(cfg)
    if not auto_feeder:  # (under 'auto' the profile was already run to choose the range)
        feeder_profile(cfg)
    from .odvalidation import validate_od

    res["fit"]["od_observed"] = validate_od(cfg)
    pd.DataFrame(
        {
            "tract": est.tract_codes[v],
            "commuters": est.n[v],
            "observed_share": obs,
            "predicted_share": pred,
            "cv_predicted_share": cvp,
        }
    ).to_parquet(paths.OUTPUTS / "validation" / "choice_tracts.parquet", index=False)
    out.write_text(json.dumps(res, indent=1))
    summary = {k: v for k, v in res.items() if k != "beta_boot_draws"}
    (paths.OUTPUTS / "validation" / "choice_model.json").write_text(json.dumps(summary, indent=1))
    log.info("choice model: %s", json.dumps(summary["fit"]))
    log.info("beta: %s  (boot sd %s)", res["beta"], res["beta_boot_sd"])


def validate_transfers(U: Universe, base: dict, params) -> dict:
    """Modeled transfers per trip vs observed boardings per station entry, if the region has
    such a statistic (Washington: NTD unlinked trips ÷ WMATA entries, FY2025)."""
    from .evaluate import assign

    t = _targets().get("boardings_per_entry") or _targets().get("wmata_boardings_per_entry")
    a = assign(U, U.compile_json(base), params)
    return {
        "modeled_transfers_per_trip": float(a.transfers / a.trips),
        "observed_transfers_per_trip": float(t["value"] - 1) if t else None,
        "source": t.get("source", t.get("period")) if t else None,
    }


def feeder_profile(cfg: Cfg, kms: tuple[float, ...] = (15.0, 25.0, 40.0, 60.0)) -> pd.DataFrame:
    """Profile likelihood of the feeder (bus / park-and-ride) access range.

    For each maximum feeder distance the access tables are rebuilt, the logit is
    re-estimated on ACS tract shares and the mean negative log-likelihood per tract is
    recorded; ``access.feeder_max_km`` is chosen from this table (:func:`select_feeder_range`).
    """
    from .network.candidates import compute_access

    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    base = json.loads((paths.PROCESSED / "networks" / f"{existing_key(cfg)}.json").read_text())
    tracts = rail_tracts(cfg)
    rows = []
    for km in kms:
        c = cfg.override("access.feeder_max_km", float(km))
        U = Universe(c, access=compute_access(c, st, int(c.access.get("k_universe", 32))))
        est = Estimator(U, U.od_gc(U.compile_json(base)), tracts)
        beta = est.fit()
        # out of sample: leave-one-county-out likelihood and share R² (the selection criterion)
        v = est.valid
        cv = np.full(est.nT, np.nan)
        for cty in np.unique(est.fold[v]):
            sel = est.fold == cty
            cv[sel] = est.predict_shares(est.fit((~sel).astype(float), beta))[sel]
        pc = np.clip(cv[v], EPS, 1 - EPS)
        y, n = est.y[v], est.n[v]
        obs = y / n
        rows.append(
            {
                "feeder_max_km": km,
                "mean_nll_per_tract": est.nll(beta)[0],
                "loco_mean_nll_per_tract": float(-np.mean(y * np.log(pc) + (n - y) * np.log1p(-pc))),
                "loco_weighted_r2": float(
                    1 - np.sum(n * (obs - cv[v]) ** 2) / np.sum(n * (obs - np.average(obs, weights=n)) ** 2)
                ),
                "beta_gc": float(beta[1]),
                "share_commuters_with_rail_access": float(
                    U.flow[np.isfinite(U.od_gc(U.compile_json(base)))].sum() / U.flow.sum()
                ),
            }
        )
        log.info("feeder profile: %s", rows[-1])
    df = pd.DataFrame(rows)
    df.to_csv(paths.OUTPUTS / "validation" / "feeder_profile.csv", index=False)
    return df


def choice_set_selection(cfg: Cfg, ks: tuple[int, ...] = (1, 2, 3, 4, 32)) -> pd.DataFrame:
    """Compare station choice-set sizes (access.k_active) on three criteria.

    For each k the logit is re-estimated and κ refitted; reported are the ACS
    likelihood (in-sample), station-entry fit and the transfer rate.  Station
    entries and the transfer rate are used here for ONE structural choice (k), so
    they are not fully out-of-sample for the chosen k; this is disclosed in
    docs/VALIDATION.md.
    """
    from .model import ChoiceParams

    base = json.loads((paths.PROCESSED / "networks" / f"{existing_key(cfg)}.json").read_text())
    ck = committed_key(cfg)
    purple = json.loads((paths.PROCESSED / "networks" / f"{ck}.json").read_text())
    has_committed = ck != existing_key(cfg)
    tracts = rail_tracts(cfg)
    ref = ridership_reference()
    rows = []
    for k in ks:
        c = cfg.override("access.k_active", k)
        U = Universe(c)
        gc = U.od_gc(U.compile_json(base))
        est = Estimator(U, gc, tracts)
        b = est.fit()
        nll, _ = est.nll(b)
        v = est.valid
        obs, pred, w = est.y[v] / est.n[v], est.predict_shares(b)[v], est.n[v]
        r2 = 1 - np.sum(w * (obs - pred) ** 2) / np.sum(w * (obs - np.average(obs, weights=w)) ** 2)
        P = ChoiceParams(b, ref["weekday_entries"] / float(U.flow @ U.rail_prob(gc, b)))
        sv = validate_stations(cfg, U, base, P, write=False)
        sv = sv.get("excluding_pattern", sv.get("all", {}))
        tr = validate_transfers(U, base, P)
        # Face validity: adding a committed line must not lose riders.
        gc_p = U.od_gc(U.compile_json(purple))
        fin = np.isfinite(gc)
        worse = fin & (~np.isfinite(gc_p) | (gc_p > gc + 1e-4))
        d_purple = float(U.flow @ (U.rail_prob(gc_p, b) - U.rail_prob(gc, b))) * P.scale_trips
        rows.append(
            {
                "k_active": k,
                "nll_total": float(nll * v.sum()),
                "weighted_r2_tracts": float(r2),
                "beta_gc": float(b[1]),
                "station_pearson_r": sv.get("pearson_r"),
                "station_spearman_rho": sv.get("spearman_rho"),
                "station_r2_log": sv.get("r2_log"),
                "station_median_abs_pct_error": sv.get("median_abs_pct_error"),
                "transfers_per_trip": tr["modeled_transfers_per_trip"],
                "transfers_per_trip_observed": tr["observed_transfers_per_trip"],
                "delta_trips_adding_committed": d_purple if has_committed else None,
                "share_of_flow_with_higher_gc_after_committed": float(U.flow[worse].sum() / U.flow.sum())
                if has_committed
                else None,
            }
        )
        log.info("choice set k=%d: %s", k, rows[-1])
    df = pd.DataFrame(rows)
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    df.to_csv(paths.OUTPUTS / "validation" / "choice_set_selection.csv", index=False)
    return df


def load_station_counts(cfg: Cfg) -> pd.DataFrame | None:
    """Observed station counts (``validation.station_counts`` in the region config) as
    columns ``system`` (or None), ``station``, ``observed``."""
    sc = (cfg.get("validation") or {}).get("station_counts")
    if not sc:
        return None
    frames = []
    for spec in sc if isinstance(sc, list) else [sc]:
        f = paths.resolve(spec["file"])
        if not f.exists():
            log.warning("station counts file missing: %s", f)
            continue
        d = pd.read_csv(f, thousands=",")
        for k, v in (spec.get("filter") or {}).items():
            d = d[d[k] == v]
        out = pd.DataFrame(
            {
                "station": d[spec.get("name_col", "station")].astype(str).str.strip(),
                "observed": pd.to_numeric(d[spec.get("value_col", "observed")], errors="coerce"),
            }
        )
        sysname = spec.get("system")
        out["system"] = d[spec["system_col"]].astype(str) if "system_col" in spec else sysname
        out["source"] = spec.get("label", f.name)
        out["aliases"] = [spec.get("aliases") or {}] * len(out)
        out["exclude_pattern"] = spec.get("exclude_pattern")
        out["systems"] = [spec.get("systems")] * len(out)
        out["measure"] = spec.get("measure", "entries")  # entries (first boardings) or boardings
        out["station_id"] = (
            spec.get("id_prefix", "") + d[spec["id_col"]].astype(str) if "id_col" in spec else None
        )
        frames.append(out.dropna(subset=["observed"]))
    return pd.concat(frames, ignore_index=True) if frames else None


def validate_stations(cfg: Cfg, U: Universe, base: dict, params=None, write: bool = True) -> dict:
    """Out-of-sample check: modeled vs observed average weekday counts by station.

    The observed counts were *not* used in estimation; only the system total enters, via
    the single scale factor.  Stations are matched by name (aliases, then fuzzy match)
    among the stations of the counted system.  Counts that measure boardings on one
    system (e.g. Caltrain, VTA) are compared with modeled boardings at that system's
    stations, entries with modeled first boardings."""
    import difflib

    from .evaluate import assign
    from .model import ChoiceParams

    obs = load_station_counts(cfg)
    if obs is None or obs.empty:
        return {}
    asg = assign(U, U.compile_json(base), params if params is not None else ChoiceParams.load())
    rows = []
    for src, g in obs.groupby("source", sort=False):
        sysf = g["systems"].iloc[0]
        system = g["system"].iloc[0]
        cand = [
            s
            for s in base["stations"]
            if (not sysf or s.get("system", sysf[0]) in sysf)
            and (system is None or s.get("system", system) == system)
        ]
        aliases = g["aliases"].iloc[0]
        names = list(g["station"])
        val = dict(zip(g["station"], g["observed"]))
        used: set[str] = set()
        measure = g["measure"].iloc[0]
        by_id = dict(zip(g["station_id"], g["station"])) if g["station_id"].notna().all() else {}
        norm = {_norm_station(c, system): c for c in names}
        for s in cand:
            nm = s["name"]
            m = by_id.get(s["id"]) if by_id else aliases.get(nm, nm)
            if by_id and m is None:
                continue
            if m not in val:  # same name once "Station" and the operator's name are dropped
                m = norm.get(_norm_station(nm, system), m)
            if m not in val:
                m = next(
                    (c for c in difflib.get_close_matches(nm, names, n=3, cutoff=0.6) if c not in used), None
                )
            if m is None or m in used:
                log.warning("station validation (%s): no match for %s", src, nm)
                continue
            used.add(m)
            i = U.id2i[s["id"]]
            pat = g["exclude_pattern"].iloc[0]
            rows.append(
                {
                    "source": src,
                    "system": system or (sysf[0] if sysf else None),
                    "station": nm,
                    "portal_name": m,
                    "observed": float(val[m]),
                    "modeled": float(asg.boardings[i] if measure == "boardings" else asg.entries[i]),
                    "measure": measure,
                    "airport": bool(pat) and bool(re.search(str(pat), m)),
                }
            )
    df = pd.DataFrame(rows)
    if df.empty:
        return {}
    if write:
        df.to_csv(paths.OUTPUTS / "validation" / "station_entries.csv", index=False)
    out = {"source": "; ".join(obs["source"].unique()), "all": _fit_stats(df)}
    if df["airport"].any():
        out["excluding_pattern"] = _fit_stats(df[~df["airport"]])
        out["excluding_airports"] = out["excluding_pattern"]  # Washington's original key
    if df["source"].nunique() > 1:
        out["by_source"] = {k: _fit_stats(v) for k, v in df.groupby("source") if len(v) > 2}
    return out


def _norm_station(name: str, system: str | None = None) -> str:
    """Station name for matching across sources: lower case, without the words
    'station' / 'stn' and the operator's id ('San Bruno Caltrain Station' -> 'san bruno')."""
    t = re.sub(r"[^a-z0-9 ]+", " ", str(name).lower())
    drop = {"station", "stn"} | ({system.lower()} if system else set())
    return " ".join(w for w in t.split() if w not in drop)


def _fit_stats(df: pd.DataFrame) -> dict:
    from scipy import stats as st

    o, m = df["observed"].to_numpy(), df["modeled"].to_numpy()
    lo = np.log(np.maximum(o, 1))
    lm = np.log(np.maximum(m, 1))
    return {
        "n_stations": int(len(df)),
        "observed_total": float(o.sum()),
        "modeled_total": float(m.sum()),
        "pearson_r": float(np.corrcoef(o, m)[0, 1]),
        "spearman_rho": float(st.spearmanr(o, m).statistic),
        "r2_log": float(1 - np.sum((lo - lm) ** 2) / np.sum((lo - lo.mean()) ** 2)),
        "median_abs_pct_error": float(np.median(np.abs(m - o) / o)),
        "share_within_50pct": float(np.mean(np.abs(m - o) / o <= 0.5)),
    }


def _targets() -> dict:
    import yaml

    f = paths.REFERENCE / "calibration_targets.yaml"
    return yaml.safe_load(f.read_text()) if f.exists() else {}


def ridership_reference() -> dict | None:
    """Observed average weekday ridership of the existing system (linked trips; sourced,
    see data/reference/<region>/calibration_targets.yaml)."""
    t = _targets()
    r = t.get("rail_weekday") or t.get("wmata_rail_weekday")
    if r is None:
        log.warning("no calibration_targets.yaml yet — trips left in modeled-commuter units")
    return r
