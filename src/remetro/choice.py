"""Rail mode-choice model calibrated to observed commuting, with spatial validation.

v1 had no behavioral model at all: "ridership" was population near a station
re-scaled so that *every* network carried exactly 350,000 riders (and 9-12 of 20
lines in each network carried zero).  Here:

  P_rail(o,d) = logistic( β0 + β_gc·GC_od + β_d·ln dist_od + β_zv·ZeroVeh_o + β_j·ln(1+JobDens_d/1000) )

* GC_od: generalized rail cost over the *network being evaluated* (access, wait,
  in-vehicle, transfers, egress) — the only network-dependent term.
* Estimated by maximum likelihood on ACS 2020-24 tract counts of commuters whose
  usual mode is "subway or elevated rail" (B08301_012, Metrorail), aggregating
  OD-level probabilities with LODES flows:  y_t ~ Binomial(n_t, Σ_od f·P / Σ_od f).
* Overdispersion (ACS sampling error) handled with a quasi-likelihood dispersion
  factor; parameter uncertainty by a tract-cluster bootstrap whose draws are
  propagated to every reported ridership figure.
* Validated by leave-one-county-out cross-validation (18 folds) and, out of sample,
  against WMATA station entries where available (docs/VALIDATION.md).
* Scaled to weekday station entries with one factor calibrated to WMATA's observed
  average weekday ridership (absorbs non-work trips and hybrid work).
"""

from __future__ import annotations

import json
import logging
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import paths
from .config import Cfg
from .model import COVARIATES, ChoiceParams, Universe

log = logging.getLogger(__name__)
EPS = 1e-12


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
        self.y = obs["rail_metro"].fillna(0).to_numpy()
        self.valid = (self.n > 0) & (self.F > 0)
        self.county = pd.Series(tr_codes).str.slice(0, 5).to_numpy()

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
        res = minimize(lambda b: self.nll(b, w), x0, jac=True, method="L-BFGS-B", options={"maxiter": 500})
        return res.x

    def predict_shares(self, beta: np.ndarray) -> np.ndarray:
        return self.probs(beta)[1]


def _boot(args):
    est, beta0, seed = args
    rng = np.random.default_rng(seed)
    # cluster bootstrap: resample tracts with replacement → multiplicity weights
    idx = rng.choice(np.where(est.valid)[0], size=int(est.valid.sum()), replace=True)
    w = np.bincount(idx, minlength=est.nT).astype(float)
    return est.fit(w, beta0)


def calibrate(cfg: Cfg, force: bool = False, n_boot: int = 200) -> None:
    out = paths.PROCESSED / "choice_params.json"
    if out.exists() and not force:
        log.info("choice model cached")
        return
    U = Universe(cfg)
    base = json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text())
    gc = U.od_gc(U.compile_json(base))
    tracts = pd.read_parquet(paths.PROCESSED / "tract_modes.parquet")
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
    for c in np.unique(est.county[v]):
        w = (est.county != c).astype(float)
        b = est.fit(w, beta)
        sel = est.county == c
        cv_pred[sel] = est.predict_shares(b)[sel]
    cvp = cv_pred[v]
    r2_cv = 1 - np.sum(wts * (obs - cvp) ** 2) / np.sum(wts * (obs - np.average(obs, weights=wts)) ** 2)

    # Tract-cluster bootstrap
    with ProcessPoolExecutor() as ex:
        draws = np.array(list(ex.map(_boot, [(est, beta, s) for s in range(n_boot)], chunksize=4)))

    # Scale to WMATA weekday entries
    ref = _wmata_reference()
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
    res["fit"]["station_validation"] = validate_stations(U, base)
    res["fit"]["transfers"] = validate_transfers(U, base, ChoiceParams(beta, scale))
    choice_set_selection(cfg)
    feeder_profile(cfg)
    from .odvalidation import validate_od

    res["fit"]["od_2015"] = validate_od(cfg)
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
    """Modeled transfers per trip vs NTD boardings ÷ WMATA entries (FY2025)."""
    import yaml

    from .evaluate import assign

    t = yaml.safe_load((paths.REFERENCE / "calibration_targets.yaml").read_text()).get(
        "wmata_boardings_per_entry"
    )
    a = assign(U, U.compile_json(base), params)
    return {
        "modeled_transfers_per_trip": float(a.transfers / a.trips),
        "observed_transfers_per_trip": float(t["value"] - 1) if t else None,
        "source": "NTD 2025 unlinked trips / WMATA FY2025 entries" if t else None,
    }


def feeder_profile(cfg: Cfg, kms: tuple[float, ...] = (15.0, 25.0, 40.0, 60.0)) -> pd.DataFrame:
    """Profile likelihood of the feeder (bus / park-and-ride) access range.

    For each maximum feeder distance the access tables are rebuilt, the logit is
    re-estimated on ACS tract shares and the mean negative log-likelihood per tract is
    recorded; ``access.feeder_max_km`` is chosen from this table (configs/dc.yaml).
    """
    from .network.candidates import compute_access

    st = pd.read_parquet(paths.PROCESSED / "universe" / "stations.parquet")
    base = json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text())
    tracts = pd.read_parquet(paths.PROCESSED / "tract_modes.parquet")
    rows = []
    for km in kms:
        c = cfg.override("access.feeder_max_km", float(km))
        U = Universe(c, access=compute_access(c, st, int(c.access.get("k_universe", 32))))
        est = Estimator(U, U.od_gc(U.compile_json(base)), tracts)
        beta = est.fit()
        # out of sample: leave-one-county-out likelihood and share R² (the selection criterion)
        v = est.valid
        cv = np.full(est.nT, np.nan)
        for cty in np.unique(est.county[v]):
            sel = est.county == cty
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

    base = json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text())
    purple = json.loads((paths.PROCESSED / "networks" / "wmata_purple.json").read_text())
    tracts = pd.read_parquet(paths.PROCESSED / "tract_modes.parquet")
    ref = _wmata_reference()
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
        sv = validate_stations(U, base, P, write=False).get("excluding_airports", {})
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
                "delta_trips_adding_purple_line": d_purple,
                "share_of_flow_with_higher_gc_after_purple": float(U.flow[worse].sum() / U.flow.sum()),
            }
        )
        log.info("choice set k=%d: %s", k, rows[-1])
    df = pd.DataFrame(rows)
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    df.to_csv(paths.OUTPUTS / "validation" / "choice_set_selection.csv", index=False)
    return df


def validate_stations(U: Universe, base: dict, params=None, write: bool = True) -> dict:
    """Out-of-sample check: modeled vs observed average weekday entries by station.

    The observed counts (WMATA ridership portal snapshot, data/reference) were *not*
    used in estimation; only the system total enters, via the single scale factor.
    """
    import difflib

    from .evaluate import assign
    from .model import ChoiceParams

    f = sorted(paths.REFERENCE.glob("wmata_portal_avg_weekday_entries_by_station_snapshot_*.csv"))
    if not f:
        return {}
    obs = pd.read_csv(f[-1], thousands=",")
    obs = (
        obs[obs["Measure Names"] == "Avg Daily Entries"]
        .set_index("Station Name")["Measure Values"]
        .astype(float)
    )
    asg = assign(U, U.compile_json(base), params if params is not None else ChoiceParams.load())
    rows = []
    names = list(obs.index)
    used: set[str] = set()
    for s in base["stations"]:
        nm = s["name"]
        m = STATION_ALIASES.get(nm, nm)
        if m not in obs.index:
            m = next(
                (c for c in difflib.get_close_matches(nm, names, n=3, cutoff=0.6) if c not in used), None
            )
        if m is None or m in used:
            log.warning("station validation: no portal match for %s", nm)
            continue
        used.add(m)
        rows.append(
            {
                "station": nm,
                "portal_name": m,
                "observed": float(obs[m]),
                "modeled": float(asg.entries[U.id2i[s["id"]]]),
                "airport": "Airport" in m,
            }
        )
    df = pd.DataFrame(rows)
    if write:
        df.to_csv(paths.OUTPUTS / "validation" / "station_entries.csv", index=False)
    out = {"source": f[-1].name, "all": _fit_stats(df), "excluding_airports": _fit_stats(df[~df["airport"]])}
    return out


STATION_ALIASES = {
    "Washington Dulles International Airport": "Dulles Airport",
    "Ronald Reagan Washington National Airport": "Reagan National Airport",
}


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


def _wmata_reference() -> dict | None:
    """Observed average weekday Metrorail entries (sourced; see data/reference)."""
    import yaml

    f = paths.REFERENCE / "calibration_targets.yaml"
    if not f.exists():
        log.warning("no calibration_targets.yaml yet — trips left in modeled-commuter units")
        return None
    return yaml.safe_load(f.read_text())["wmata_rail_weekday"]
