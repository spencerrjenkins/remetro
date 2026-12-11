"""Kinematic station-to-station run-time model, fitted to the WMATA GTFS schedule.

v1 assumed a flat 80 km/h door-to-door speed plus 0.4 min per stop, which is
roughly twice WMATA's real scheduled average speed (~45-55 km/h including dwell).
Here a train accelerates at ``a``, cruises at ``vmax`` and brakes at ``b``
(trapezoidal/triangular profile), dwells ``dwell_s`` at each station, and the
schedule adds a recovery ``padding`` factor (Vuchic 2007, ch. 3).  The parameters
are estimated by least squares on scheduled segment times from GTFS and the fit
is reported (R², MAE) in outputs/validation/runtime_fit.json.
"""

from __future__ import annotations

import json
import logging

import numpy as np
from scipy.optimize import least_squares

from .. import paths
from ..config import Cfg

log = logging.getLogger(__name__)


def run_time_s(
    d_m: np.ndarray, vmax_kmh: float, accel: float, decel: float, dwell_s: float, padding: float
) -> np.ndarray:
    """Scheduled station-to-station time (s) for track lengths ``d_m`` (vectorised)."""
    d = np.asarray(d_m, dtype=float)
    v = vmax_kmh / 3.6
    d_crit = v * v / 2 * (1 / accel + 1 / decel)  # distance needed to reach vmax and stop
    t_trap = d / v + v / 2 * (1 / accel + 1 / decel)
    t_tri = np.sqrt(2 * d * (1 / accel + 1 / decel))
    t = np.where(d >= d_crit, t_trap, t_tri)
    return (t + dwell_s) * padding


def params_from_cfg(cfg: Cfg) -> dict:
    fitted = paths.PROCESSED / "runtime_params.json"
    if fitted.exists():
        return json.loads(fitted.read_text())["params"]
    r = cfg.runtime
    return {
        "vmax_kmh": r["vmax_kmh"],
        "accel": r["accel_ms2"],
        "decel": r["decel_ms2"],
        "dwell_s": r["dwell_s"],
        "padding": r["schedule_padding"],
    }


def fit(d_m: np.ndarray, t_s: np.ndarray) -> dict:
    """Fit vmax, accel (=decel) and dwell; padding is absorbed into dwell/vmax (identifiability)."""

    def resid(p):
        vmax, acc, dwell = p
        return run_time_s(d_m, vmax, acc, acc, dwell, 1.0) - t_s

    sol = least_squares(
        resid, x0=[90.0, 0.9, 30.0], bounds=([40, 0.3, 5], [130, 1.6, 90]), loss="soft_l1", f_scale=20
    )
    vmax, acc, dwell = sol.x
    pred = run_time_s(d_m, vmax, acc, acc, dwell, 1.0)
    ss_res = float(np.sum((t_s - pred) ** 2))
    ss_tot = float(np.sum((t_s - t_s.mean()) ** 2))
    return {
        "params": {
            "vmax_kmh": float(vmax),
            "accel": float(acc),
            "decel": float(acc),
            "dwell_s": float(dwell),
            "padding": 1.0,
        },
        "n_segments": int(len(d_m)),
        "r2": 1 - ss_res / ss_tot,
        "mae_s": float(np.mean(np.abs(t_s - pred))),
        "mape": float(np.mean(np.abs(t_s - pred) / t_s)),
        "implied_avg_speed_kmh": float(np.sum(d_m) / np.sum(pred) * 3.6),
        "observed_avg_speed_kmh": float(np.sum(d_m) / np.sum(t_s) * 3.6),
    }


def calibrate_runtime(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "runtime_params.json"
    if out.exists() and not force:
        log.info("runtime cached")
        return
    import pandas as pd

    seg = pd.read_parquet(paths.PROCESSED / "wmata_segments.parquet")
    seg = seg[(seg["sched_s"] > 30) & (seg["track_m"] > 300)]
    res = fit(seg["track_m"].to_numpy(), seg["sched_s"].to_numpy())
    res["circuity_track_over_crowfly"] = float(np.median(seg["track_m"] / seg["crow_m"]))
    out.write_text(json.dumps(res, indent=1))
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    (paths.OUTPUTS / "validation" / "runtime_fit.json").write_text(json.dumps(res, indent=1))
    log.info("runtime fit: %s", res)
