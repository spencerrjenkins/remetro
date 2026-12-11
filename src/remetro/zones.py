"""Analysis zones (2020 Census block groups) and the block-level point layer.

Design choices (vs. v1):
* Demand is measured, not inferred from point-of-interest *availability*: residents
  (2020 Census POP20), workers by residence (LODES RAC) and jobs by workplace and
  sector (LODES WAC).  Jobs in retail/education/health/food/arts sectors are the
  standard proxy for non-work trip attraction and are consistent across DC/MD/VA,
  which removes v1's state-by-state data-availability bias (VA POIs were empty).
* Zone centroids are population- and job-weighted block internal points in a metric
  CRS, so access distances reflect where people actually live and work.
* ACS attributes use the *correct* table cells (v1 used counts as rates, the total
  population as "disability", and zero-*worker* households as zero-*car*).
Speed: block geometries are never loaded — only attribute columns (pyogrio/Arrow) and
LODES crosswalk internal points — so this stage runs in seconds, not minutes.
"""

from __future__ import annotations

import logging
import zipfile

import geopandas as gpd
import pandas as pd
import pyogrio

from . import paths
from .config import Cfg
from .geo import transformer

log = logging.getLogger(__name__)

NONWORK_SECTORS = {  # LODES WAC NAICS sector columns used as non-work attractors
    "CNS07": "retail",
    "CNS15": "education",
    "CNS16": "health",
    "CNS17": "arts",
    "CNS18": "food",
}


# --------------------------------------------------------------------------- ACS
def read_acs_table(cfg: Cfg, table: str, sumlev: str) -> pd.DataFrame:
    """Read an ACS table-based summary file restricted to our states and a summary level.

    sumlev: "140" (tract) or "150" (block group).  Returns estimates indexed by GEOID
    with columns ``{TABLE}_{line:03d}`` and margins ``{TABLE}_{line:03d}_moe``.
    """
    y = cfg.data["acs_year"]
    path = paths.RAW / "acs" / f"acsdt5y{y}-{table.lower()}.dat"
    df = pd.read_csv(path, sep="|", dtype=str, engine="pyarrow")
    prefix = f"{sumlev}0000US"
    states = tuple(prefix + s for s in cfg.region["states"])
    df = df[df["GEO_ID"].str.startswith(states)].copy()
    df.index = df["GEO_ID"].str.slice(len(prefix))
    out = {}
    for col in df.columns:
        if "_E" in col and col.upper().startswith(table.upper()):
            line = int(col.split("_E")[1])
            out[f"{table.upper()}_{line:03d}"] = pd.to_numeric(df[col], errors="coerce")
        elif "_M" in col and col.upper().startswith(table.upper()):
            line = int(col.split("_M")[1])
            out[f"{table.upper()}_{line:03d}_moe"] = pd.to_numeric(df[col], errors="coerce")
    res = pd.DataFrame(out, index=df.index)
    # ACS "jam values" (e.g. -666666666 = not computable) must become NaN — v1 fed them
    # into a min-max normalization, collapsing every real income to ~1.0.
    return res.mask(res < -1)


# ------------------------------------------------------------------------ blocks
def _read_blocks(cfg: Cfg) -> pd.DataFrame:
    counties = set(cfg.region["all_counties"])
    frames = []
    for fips in cfg.region["states"]:
        d = paths.RAW / "tiger" / "tabblock20"
        shp = d / f"tl_2023_{fips}_tabblock20.shp"
        src = str(shp) if shp.exists() else f"/vsizip/{d / f'tl_2023_{fips}_tabblock20.zip'}"
        df = pyogrio.read_dataframe(
            src,
            columns=[
                "GEOID20",
                "STATEFP20",
                "COUNTYFP20",
                "ALAND20",
                "POP20",
                "HOUSING20",
                "INTPTLAT20",
                "INTPTLON20",
            ],
            read_geometry=False,
            use_arrow=True,
        )
        df = df[(df["STATEFP20"] + df["COUNTYFP20"]).isin(counties)]
        frames.append(df)
    b = pd.concat(frames, ignore_index=True)
    b["lat"] = pd.to_numeric(b["INTPTLAT20"])
    b["lon"] = pd.to_numeric(b["INTPTLON20"])
    b["pop"] = pd.to_numeric(b["POP20"]).astype("int32")
    b["housing"] = pd.to_numeric(b["HOUSING20"]).astype("int32")
    b["aland_m2"] = pd.to_numeric(b["ALAND20"]).astype("float64")
    b = b.rename(columns={"GEOID20": "block"})
    return b[["block", "lat", "lon", "pop", "housing", "aland_m2"]]


def _read_lodes_area(cfg: Cfg, kind: str) -> pd.DataFrame:
    y, jt = cfg.data["lodes_year"], cfg.data["lodes_job_type"]
    key = "w_geocode" if kind == "wac" else "h_geocode"
    frames = []
    for abbr in cfg.region["states"].values():
        f = paths.RAW / "lodes" / f"{abbr}_{kind}_S000_{jt}_{y}.csv.gz"
        df = pd.read_csv(f, dtype={key: str})
        frames.append(df)
    df = pd.concat(frames, ignore_index=True).rename(columns={key: "block"})
    return df


def build_blocks(cfg: Cfg) -> pd.DataFrame:
    b = _read_blocks(cfg)
    wac = _read_lodes_area(cfg, "wac")
    rac = _read_lodes_area(cfg, "rac")
    wac_cols = ["C000", "CE01", *NONWORK_SECTORS]
    b = b.merge(
        wac[["block", *wac_cols]].rename(columns={"C000": "jobs", "CE01": "jobs_lowwage"}),
        on="block",
        how="left",
    )
    b = b.merge(
        rac[["block", "C000", "CE01"]].rename(columns={"C000": "workers", "CE01": "workers_lowwage"}),
        on="block",
        how="left",
    )
    b = b.rename(columns={k: f"jobs_{v}" for k, v in NONWORK_SECTORS.items()})
    num = [c for c in b.columns if c.startswith(("jobs", "workers"))]
    b[num] = b[num].fillna(0).astype("int32")
    t = transformer("EPSG:4326", cfg.region["crs_metric"])
    b["x"], b["y"] = t.transform(b["lon"].to_numpy(), b["lat"].to_numpy())
    b["bg"] = b["block"].str.slice(0, 12)
    b["tract"] = b["block"].str.slice(0, 11)
    b["county"] = b["block"].str.slice(0, 5)
    b["design_area"] = b["county"].isin(set(cfg.region["design_counties"]))
    return b


# ------------------------------------------------------------------------ zones
def _weighted_xy(df: pd.DataFrame, w: str, by: str) -> pd.DataFrame:
    g = df.assign(_wx=df["x"] * df[w], _wy=df["y"] * df[w]).groupby(by)[["_wx", "_wy", w]].sum()
    return pd.DataFrame({"x": g["_wx"] / g[w], "y": g["_wy"] / g[w]})


def build_zones(cfg: Cfg, force: bool = False) -> None:
    out_z = paths.PROCESSED / "zones.parquet"
    out_b = paths.INTERIM / "blocks.parquet"
    if out_z.exists() and out_b.exists() and not force:
        log.info("zones cached")
        return
    blocks = build_blocks(cfg)
    blocks.to_parquet(out_b, index=False)
    log.info(
        "blocks: %d (pop %d, jobs %d, workers %d)",
        len(blocks),
        blocks["pop"].sum(),
        blocks["jobs"].sum(),
        blocks["workers"].sum(),
    )

    agg_cols = [
        "pop",
        "housing",
        "aland_m2",
        "jobs",
        "jobs_lowwage",
        "workers",
        "workers_lowwage",
        *[f"jobs_{v}" for v in NONWORK_SECTORS.values()],
    ]
    z = blocks.groupby("bg")[agg_cols].sum()
    z["county"] = z.index.str.slice(0, 5)
    z["tract"] = z.index.str.slice(0, 11)
    z["design_area"] = z["county"].isin(set(cfg.region["design_counties"]))
    geo = blocks.groupby("bg")[["x", "y"]].mean()  # unweighted fallback
    res = _weighted_xy(blocks[blocks["pop"] > 0], "pop", "bg").reindex(z.index)
    wrk = _weighted_xy(blocks[blocks["jobs"] > 0], "jobs", "bg").reindex(z.index)
    z["x_res"] = res["x"].fillna(geo["x"])
    z["y_res"] = res["y"].fillna(geo["y"])
    z["x_job"] = wrk["x"].fillna(z["x_res"])
    z["y_job"] = wrk["y"].fillna(z["y_res"])

    # ACS block-group attributes
    veh = read_acs_table(cfg, "b25044", "150")
    pov = read_acs_table(cfg, "c17002", "150")
    race = read_acs_table(cfg, "b03002", "150")
    inc = read_acs_table(cfg, "b19013", "150")
    acs = pd.DataFrame(index=z.index)
    acs["households"] = veh["B25044_001"]
    acs["hh_zero_vehicle"] = veh["B25044_003"] + veh["B25044_010"]
    acs["pov_universe"] = pov["C17002_001"]
    acs["pop_below_200pov"] = pov[[f"C17002_{i:03d}" for i in range(2, 8)]].sum(axis=1, min_count=1)
    acs["acs_pop"] = race["B03002_001"]
    acs["pop_nh_white"] = race["B03002_003"]
    acs["pop_nh_black"] = race["B03002_004"]
    acs["pop_nh_asian"] = race["B03002_006"]
    acs["pop_hispanic"] = race["B03002_012"]
    acs["median_hh_income"] = inc["B19013_001"]
    z = z.join(acs)
    z["share_zero_vehicle"] = (z["hh_zero_vehicle"] / z["households"]).where(z["households"] > 0)
    z["share_low_income"] = (z["pop_below_200pov"] / z["pov_universe"]).where(z["pov_universe"] > 0)
    z["share_minority"] = (1 - z["pop_nh_white"] / z["acs_pop"]).where(z["acs_pop"] > 0)
    # Tract-level fallback for unreliable/suppressed BG cells (small denominators).
    for col, num, den in (
        ("share_zero_vehicle", "hh_zero_vehicle", "households"),
        ("share_low_income", "pop_below_200pov", "pov_universe"),
    ):
        tr = z.groupby("tract")[[num, den]].sum()
        tr_share = (tr[num] / tr[den]).where(tr[den] > 0)
        z[col] = z[col].fillna(z["tract"].map(tr_share)).fillna(0.0)
    z["share_minority"] = (
        z["share_minority"].fillna(z["tract"].map(z.groupby("tract")["share_minority"].mean())).fillna(0.0)
    )
    z["area_km2"] = z["aland_m2"] / 1e6
    z["activity_density"] = (z["pop"] + z["jobs"]) / z["area_km2"].clip(lower=0.01)

    # Tract-level commute mode shares (ACS B08301) — calibration target.
    mode = read_acs_table(cfg, "b08301", "140")
    tracts = pd.DataFrame(
        {
            "workers_total": mode["B08301_001"],
            "wfh": mode["B08301_021"],
            "bus": mode["B08301_011"],
            "rail_metro": mode["B08301_012"],
            "rail_metro_moe": mode["B08301_012_moe"],
            "rail_commuter": mode["B08301_013"],
            "light_rail": mode["B08301_014"],
            "walk": mode["B08301_019"],
        }
    )
    tracts["commuters"] = tracts["workers_total"] - tracts["wfh"]
    tracts = tracts[tracts.index.isin(set(z["tract"]))]
    tracts.to_parquet(paths.PROCESSED / "tract_modes.parquet")

    z.index.name = "bg"
    z.reset_index().to_parquet(out_z, index=False)
    log.info(
        "zones: %d block groups (%d in design area); %d tracts with ACS modes",
        len(z),
        int(z["design_area"].sum()),
        len(tracts),
    )
    _write_zone_geometries(cfg, z)


def _write_zone_geometries(cfg: Cfg, z: pd.DataFrame) -> None:
    """Simplified block-group polygons (for maps only) in WGS84."""
    y = cfg.data["tiger_year"]
    frames = []
    for fips in cfg.region["states"]:
        zp = paths.RAW / "tiger" / f"cb_{y}_{fips}_bg_500k.zip"
        with zipfile.ZipFile(zp) as zf:
            shp = next(n for n in zf.namelist() if n.endswith(".shp"))
        frames.append(gpd.read_file(f"/vsizip/{zp}/{shp}", columns=["GEOID"], use_arrow=True))
    g = pd.concat(frames, ignore_index=True)
    g = gpd.GeoDataFrame(g[g["GEOID"].isin(z.index)], crs=frames[0].crs)
    g = g.to_crs(cfg.region["crs_metric"])
    g["geometry"] = g.geometry.simplify(25, preserve_topology=True)
    g = g.to_crs(4326).rename(columns={"GEOID": "bg"})
    g.to_parquet(paths.PROCESSED / "zone_shapes.parquet")
