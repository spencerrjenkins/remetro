"""Observed commute origin–destination matrix from LEHD LODES.

v1 used only the LODES *main* files (residence and workplace in the same state),
which silently drops every interstate commute — the majority of jobs in DC are held
by Maryland and Virginia residents and appear only in the *aux* files.  It also kept
only the 5,000 largest tract pairs and used only the workplace end.  Here every
block-level flow of primary jobs (JT01) with both ends in the commute shed is kept
and aggregated to block groups; nothing is truncated.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from . import paths
from .config import Cfg

log = logging.getLogger(__name__)


def read_lodes_od(cfg: Cfg) -> pd.DataFrame:
    y, jt = cfg.data["lodes_year"], cfg.data["lodes_job_type"]
    counties = set(cfg.region["all_counties"])
    frames = []
    for abbr in cfg.region["states"].values():
        for part in ("main", "aux"):
            f = paths.RAW / "lodes" / f"{abbr}_od_{part}_{jt}_{y}.csv.gz"
            df = pd.read_csv(
                f,
                usecols=["w_geocode", "h_geocode", "S000", "SE01"],
                dtype={"w_geocode": str, "h_geocode": str},
            )
            keep = df["w_geocode"].str.slice(0, 5).isin(counties) & df["h_geocode"].str.slice(0, 5).isin(
                counties
            )
            df = df[keep]
            df["part"] = part
            frames.append(df)
            log.info(
                "LODES %s %s: %d flows in commute shed (%d jobs)", abbr, part, len(df), int(df["S000"].sum())
            )
    return pd.concat(frames, ignore_index=True)


def build_demand(cfg: Cfg, force: bool = False) -> None:
    out = paths.PROCESSED / "od_bg.parquet"
    if out.exists() and not force:
        log.info("demand cached")
        return
    zones = pd.read_parquet(paths.PROCESSED / "zones.parquet")
    idx = pd.Series(np.arange(len(zones), dtype=np.int32), index=zones["bg"])
    od = read_lodes_od(cfg)
    od["o"] = od["h_geocode"].str.slice(0, 12).map(idx)
    od["d"] = od["w_geocode"].str.slice(0, 12).map(idx)
    missing = od["o"].isna() | od["d"].isna()
    if missing.any():
        log.warning(
            "dropping %d flows (%d jobs) whose block group is absent from zones",
            int(missing.sum()),
            int(od.loc[missing, "S000"].sum()),
        )
    od = od[~missing]
    agg = (
        od.groupby(["o", "d"], sort=True)
        .agg(jobs=("S000", "sum"), jobs_lowwage=("SE01", "sum"))
        .reset_index()
    )
    agg, supp = supplement_worksites(cfg, zones, agg)
    agg["o"] = agg["o"].astype(np.int32)
    agg["d"] = agg["d"].astype(np.int32)
    agg["jobs"] = agg["jobs"].astype(np.float32)
    agg["jobs_lowwage"] = agg["jobs_lowwage"].astype(np.float32)
    agg.to_parquet(out, index=False)
    share_aux = od.loc[od["part"] == "aux", "S000"].sum() / od["S000"].sum()
    dc_jobs = od["w_geocode"].str.startswith("11")
    dc_aux = od.loc[dc_jobs & (od["part"] == "aux"), "S000"].sum() / od.loc[dc_jobs, "S000"].sum()
    stats = {
        "flows_block": int(len(od)),
        "pairs_bg": int(len(agg)),
        "commuters": float(agg["jobs"].sum()),
        "share_interstate_aux": float(share_aux),
        "share_dc_jobs_held_by_nonresidents": float(dc_aux),
        "supplement_jobs_added": float(supp),
    }
    pd.Series(stats).to_json(paths.PROCESSED / "od_stats.json", indent=1)
    log.info("OD: %s", stats)


def supplement_worksites(
    cfg: Cfg, zones: pd.DataFrame, agg: pd.DataFrame, template_radius_m: float = 3000.0, write: bool = True
) -> tuple[pd.DataFrame, float]:
    """Add commuters to workplaces that LODES does not cover (uniformed military,
    some defense/intelligence agencies, the legislative branch).

    Source: data/reference/federal_worksites_supplement.csv (every row cites an
    official employment figure; see data/reference/LODES_FEDERAL_COVERAGE.md).
    Residences of the added workers follow the LODES residence distribution of all
    workers employed within ``template_radius_m`` of the site (a documented
    ASSUMPTION; federal workers' residential patterns are similar to those of
    other workers in the same employment cluster).  Zone job totals are updated
    so that accessibility and job-density covariates see the same jobs.
    """
    f = paths.REFERENCE / "federal_worksites_supplement.csv"
    zf = paths.PROCESSED / "zones.parquet"
    if "jobs_lodes" not in zones:
        zones["jobs_lodes"] = zones["jobs"]
    zones["jobs_supplement"] = 0.0
    added_total = 0.0
    if f.exists():
        from scipy.spatial import cKDTree

        from .geo import transformer

        sites = pd.read_csv(f)
        sites = sites[pd.to_numeric(sites["employees_missing_from_lodes"], errors="coerce").fillna(0) > 0]
        rank = {"low": 0, "medium": 1, "high": 2}
        floor = rank[str(cfg.data.get("worksite_supplement_min_confidence", "medium"))]
        skipped = sites[sites["confidence"].map(rank).fillna(0) < floor]
        if len(skipped):
            log.info(
                "supplement: %d low-confidence sites (%.0f jobs) left to the sensitivity run",
                len(skipped),
                skipped["employees_missing_from_lodes"].sum(),
            )
        sites = sites[sites["confidence"].map(rank).fillna(0) >= floor]
        tr = transformer("EPSG:4326", cfg.region["crs_metric"])
        jxy = zones[["x_job", "y_job"]].to_numpy()
        tree = cKDTree(jxy)
        inflow = agg.groupby("d")["jobs"].sum()
        extra = []
        for r in sites.itertuples():
            x, y = tr.transform(float(r.lon), float(r.lat))
            _, dz = tree.query([x, y])
            near = tree.query_ball_point([x, y], template_radius_m)
            tmpl = agg[agg["d"].isin(near)].groupby("o")["jobs"].sum()
            if tmpl.empty:
                continue
            n = float(r.employees_missing_from_lodes)
            share = tmpl / tmpl.sum()
            extra.append(
                pd.DataFrame(
                    {
                        "o": share.index.astype(np.int32),
                        "d": np.int32(dz),
                        "jobs": (share.to_numpy() * n).astype(np.float32),
                        "jobs_lowwage": np.float32(0.0),
                    }
                )
            )
            zones.loc[zones.index[dz], "jobs_supplement"] += n
            added_total += n
            log.info(
                "supplement: %-40s +%6.0f jobs → zone %s (LODES inflow there %.0f)",
                str(r.site)[:40],
                n,
                zones["bg"].iat[dz],
                inflow.get(dz, 0.0),
            )
        if extra:
            agg = pd.concat([agg] + extra).groupby(["o", "d"], sort=True, as_index=False).sum()
    zones["jobs"] = zones["jobs_lodes"] + zones["jobs_supplement"]
    if write:
        zones.to_parquet(zf, index=False)
    return agg, added_total
