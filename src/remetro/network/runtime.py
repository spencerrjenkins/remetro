"""Kinematic station-to-station run-time model, fitted to the existing system's GTFS schedule.

v1 assumed a flat 80 km/h door-to-door speed plus 0.4 min per stop, which is
roughly twice WMATA's real scheduled average speed (~45-55 km/h including dwell).
The fit uses the segments of the *design mode* (the technology of new lines, e.g.
heavy rail); other modes of a multimodal region are fitted separately and reported.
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
from ..config import Cfg, design_alternatives

log = logging.getLogger(__name__)


def run_time_s(
    d_m: np.ndarray, vmax_kmh: float, accel: float, decel: float, dwell_s: float, padding: float
) -> np.ndarray:
    """Scheduled station-to-station time (s) for track lengths ``d_m`` (vectorized)."""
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
        f = json.loads(fitted.read_text())
        mode = cfg.design.get("mode", "heavy_rail")
        if f.get("design_mode", mode) != mode:  # another technology (config.with_mode)
            return f["by_mode"][mode]["params"]
        return f["params"]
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
    res_ = t_s - pred
    mad = float(np.median(np.abs(res_ - np.median(res_)))) or 1.0
    keep = np.abs(res_) <= 5 * 1.4826 * mad
    r2_robust = 1 - float(np.sum(res_[keep] ** 2)) / float(np.sum((t_s[keep] - t_s[keep].mean()) ** 2))
    return {
        "r2_excluding_outliers": r2_robust,
        "n_outliers_5mad": int((~keep).sum()),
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


def borrowed_fit(mode: str, region: str) -> dict:
    """The run-time fit of ``mode`` in another region, for a technology this region does not
    have yet (``design.alternatives.<mode>.runtime_from``)."""
    f = json.loads((paths.DATA / "processed" / region / "runtime_params.json").read_text())
    r = dict(f.get("by_mode", {}).get(mode) or f)
    r.pop("by_mode", None)
    r["borrowed_from"] = region
    return r


def calibrate_runtime(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "runtime_params.json"
    if out.exists() and not force:
        log.info("runtime cached")
        return
    import pandas as pd

    seg = pd.read_parquet(paths.PROCESSED / "existing_segments.parquet")
    seg = seg[(seg["sched_s"] > 30) & (seg["track_m"] > 300)]
    mode = cfg.design.get("mode", "heavy_rail")
    by_mode = {}
    if "mode" in seg:
        for m, g in seg.groupby("mode"):
            if len(g) >= 5:
                r = fit(g["track_m"].to_numpy(), g["sched_s"].to_numpy())
                r["circuity_track_over_crowfly"] = float(np.median(g["track_m"] / g["crow_m"]))
                by_mode[m] = r
        seg = seg[seg["mode"] == mode]
    res = fit(seg["track_m"].to_numpy(), seg["sched_s"].to_numpy())
    res["circuity_track_over_crowfly"] = float(np.median(seg["track_m"] / seg["crow_m"]))
    for m, alt in design_alternatives(cfg).items():
        if m not in by_mode:
            by_mode[m] = borrowed_fit(m, alt["runtime_from"])
    if by_mode:
        res["design_mode"] = mode
        res["by_mode"] = by_mode
    out.write_text(json.dumps(res, indent=1))
    (paths.OUTPUTS / "validation").mkdir(parents=True, exist_ok=True)
    (paths.OUTPUTS / "validation" / "runtime_fit.json").write_text(json.dumps(res, indent=1))
    log.info("runtime fit: %s", res)
