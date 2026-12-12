"""Download every external dataset the pipeline needs.

Public-domain U.S. federal data (Census TIGER/Line, LEHD LODES, ACS) and openly
licensed transit/OSM data only.  Each function is idempotent and records provenance.
National and state files are shared by all regions (``data/raw/{lodes,acs,tiger}``);
feeds and OSM extracts are per region (``data/raw/<region>/``).
"""

from __future__ import annotations

import logging
from pathlib import Path

from .. import paths
from ..config import Cfg
from ..provenance import fetch

log = logging.getLogger(__name__)

PUBLIC_DOMAIN = "U.S. Government work (public domain, 17 U.S.C. §105)"
ODBL = "ODbL 1.0 (© OpenStreetMap contributors)"
CENSUS = "https://www2.census.gov"
LODES = "https://lehd.ces.census.gov/data/lodes"

ACS_TABLES = {
    "b08301": "Means of transportation to work (workers 16+)",
    "b25044": "Tenure by vehicles available (households)",
    "b19013": "Median household income",
    "c17002": "Ratio of income to poverty level",
    "b03002": "Hispanic or Latino origin by race",
    "b01003": "Total population",
}


def _states(cfg: Cfg) -> dict[str, str]:
    return dict(cfg.region["states"])


def fetch_tiger(cfg: Cfg, force: bool = False) -> None:
    y = cfg.data["tiger_year"]
    for fips, abbr in _states(cfg).items():
        # 2020 tabulation blocks with decennial POP20/HOUSING20 counts.  v1 already has
        # these on disk (2023 vintage of the same 2020 blocks); reuse when present.
        legacy = paths.V1_ROOT / "data" / abbr / f"tl_2023_{fips}_tabblock20.shp"
        if legacy.exists():
            dest_dir = paths.RAW / "tiger" / "tabblock20"
            dest_dir.mkdir(parents=True, exist_ok=True)
            for ext in ("shp", "shx", "dbf", "prj", "cpg"):
                src = legacy.with_suffix(f".{ext}")
                if src.exists():
                    fetch(
                        f"{CENSUS}/geo/tiger/TIGER2023/TABBLOCK20/tl_2023_{fips}_tabblock20.zip",
                        dest_dir / src.name,
                        license=PUBLIC_DOMAIN,
                        description=f"2020 Census blocks with POP20 ({abbr.upper()}), {ext} component (from v1 project)",
                        local_candidates=(src,),
                        force=force,
                    )
        else:
            fetch(
                f"{CENSUS}/geo/tiger/TIGER2023/TABBLOCK20/tl_2023_{fips}_tabblock20.zip",
                paths.RAW / "tiger" / "tabblock20" / f"tl_2023_{fips}_tabblock20.zip",
                license=PUBLIC_DOMAIN,
                description=f"2020 Census blocks with POP20 ({abbr.upper()})",
                force=force,
            )
        for layer in ("bg", "tract", "place"):
            fetch(
                f"{CENSUS}/geo/tiger/GENZ{y}/shp/cb_{y}_{fips}_{layer}_500k.zip",
                paths.RAW / "tiger" / f"cb_{y}_{fips}_{layer}_500k.zip",
                license=PUBLIC_DOMAIN,
                description=f"Cartographic boundary {layer} ({abbr.upper()}) {y}",
                force=force,
            )
    fetch(
        f"{CENSUS}/geo/tiger/GENZ{y}/shp/cb_{y}_us_county_500k.zip",
        paths.RAW / "tiger" / f"cb_{y}_us_county_500k.zip",
        license=PUBLIC_DOMAIN,
        description=f"Cartographic boundary counties {y}",
        force=force,
    )
    for geoid in cfg.region["all_counties"]:
        fetch(
            f"{CENSUS}/geo/tiger/TIGER{y}/AREAWATER/tl_{y}_{geoid}_areawater.zip",
            paths.RAW / "tiger" / "areawater" / f"tl_{y}_{geoid}_areawater.zip",
            license=PUBLIC_DOMAIN,
            description=f"TIGER area hydrography county {geoid}",
            force=force,
        )


def fetch_lodes(cfg: Cfg, force: bool = False) -> None:
    v, y, jt = cfg.data["lodes_version"], cfg.data["lodes_year"], cfg.data["lodes_job_type"]
    for abbr in _states(cfg).values():
        base = f"{LODES}/{v}/{abbr}"
        files = {
            f"od/{abbr}_od_main_{jt}_{y}.csv.gz": "OD, residence and workplace in state",
            f"od/{abbr}_od_aux_{jt}_{y}.csv.gz": "OD, workplace in state, residence out of state",
            f"wac/{abbr}_wac_S000_{jt}_{y}.csv.gz": "Workplace area characteristics (jobs by sector/earnings)",
            f"rac/{abbr}_rac_S000_{jt}_{y}.csv.gz": "Residence area characteristics (workers by earnings)",
            f"{abbr}_xwalk.csv.gz": "Geography crosswalk (2020 blocks; internal points)",
        }
        for rel, desc in files.items():
            fetch(
                f"{base}/{rel}",
                paths.RAW / "lodes" / Path(rel).name,
                license=PUBLIC_DOMAIN,
                description=f"LEHD {v} {y} {abbr.upper()}: {desc}",
                force=force,
            )


def fetch_acs(cfg: Cfg, force: bool = False) -> None:
    y = cfg.data["acs_year"]
    base = f"{CENSUS}/programs-surveys/acs/summary_file/{y}/table-based-SF"
    for table, desc in ACS_TABLES.items():
        fetch(
            f"{base}/data/5YRData/acsdt5y{y}-{table}.dat",
            paths.RAW / "acs" / f"acsdt5y{y}-{table}.dat",
            license=PUBLIC_DOMAIN,
            description=f"ACS {y - 4}-{y} 5-year {table.upper()}: {desc} (all U.S. geographies)",
            force=force,
        )
    fetch(
        f"{base}/documentation/ACS{y}5YR_Table_Shells.txt",
        paths.RAW / "acs" / f"ACS{y}5YR_Table_Shells.txt",
        license=PUBLIC_DOMAIN,
        description="ACS table shells (line definitions)",
        force=force,
    )


def fetch_gtfs(cfg: Cfg, force: bool = False) -> None:
    """Every GTFS feed the region lists (rail systems and, optionally, the rest of the
    region's transit network), mirrored by the Mobility Database where agencies need keys."""
    licenses = cfg.data.get("gtfs_licenses") or {}
    for name, url in (cfg.data.get("gtfs") or {}).items():
        fetch(
            url,
            gtfs_path(name),
            license=licenses.get(name, "agency open-data terms (mirrored by MobilityData Mobility Database)"),
            description=f"GTFS static feed: {name}",
            force=force,
        )


def gtfs_path(name: str) -> Path:
    return paths.RAW_REGION / "gtfs" / f"{name}.zip"


OVERPASS = "https://overpass-api.de/api/interpreter"
OVERPASS_MIRRORS = (
    OVERPASS,
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)


def _bbox(cfg: Cfg, ring: bool) -> tuple[float, float, float, float]:
    """(south, west, north, east) query envelope: the region's stated one, else the bounds
    of its design (or all) counties from the Census county boundaries, padded by 0.05°."""
    key = "osm_bbox_ring" if ring else "osm_bbox_design"
    if cfg.region.get(key):
        return tuple(float(v) for v in cfg.region[key])  # type: ignore[return-value]
    return county_bounds(cfg, ring=ring, pad=0.05)


def county_bounds(cfg: Cfg, ring: bool = True, pad: float = 0.0) -> tuple[float, float, float, float]:
    """(south, west, north, east) of the design counties (``ring=False``) or all counties."""
    import geopandas as gpd

    y = cfg.data["tiger_year"]
    f = paths.RAW / "tiger" / f"cb_{y}_us_county_500k.zip"
    c = gpd.read_file(f, columns=["GEOID"])
    keys = cfg.region["all_counties"] if ring else cfg.region["design_counties"]
    w, s, e, n = c[c["GEOID"].isin(set(keys))].to_crs(4326).total_bounds
    return (round(s - pad, 3), round(w - pad, 3), round(n + pad, 3), round(e + pad, 3))


def overpass_query(cfg: Cfg, kind: str) -> str:
    s, w, n, e = _bbox(cfg, ring=False)
    bb = f"({s},{w},{n},{e})"
    if kind == "pois":
        filters = [
            'nwr["amenity"~"^(school|college|university|hospital|clinic|library|community_centre|townhall|courthouse|social_facility|place_of_worship|marketplace|theatre|arts_centre)$"]',
            'nwr["shop"~"^(supermarket|mall|department_store)$"]',
            'nwr["tourism"~"^(museum|attraction|zoo|aquarium)$"]',
            'nwr["leisure"~"^(stadium|sports_centre)$"]',
            'nwr["aeroway"="aerodrome"]["iata"]',
        ]
        body = "".join(f"{f}{bb};" for f in filters)
        return f"[out:json][timeout:600];({body});out center tags;"
    if kind == "places":
        return f'[out:json][timeout:300];(node["place"~"^(city|town|village|suburb|neighbourhood|quarter|hamlet)$"]["name"]{bb};);out body;'
    if kind == "arterials":  # streets whose median a street-running mode may use
        return f'[out:json][timeout:900];(way["highway"~"^(primary|secondary)$"]{bb};);out geom tags;'
    if kind == "corridors":
        s, w, n, e = _bbox(cfg, ring=True)
        bb = f"({s},{w},{n},{e})"
        return (
            "[out:json][timeout:900];("
            f'way["railway"~"^(rail|subway|light_rail)$"]{bb};'
            f'way["highway"~"^(motorway|trunk)$"]{bb};'
            ");out geom tags;"
        )
    raise ValueError(kind)


def fetch_osm(cfg: Cfg, force: bool = False) -> None:
    import requests

    from ..provenance import USER_AGENT, record

    kinds = ["pois", "places", "corridors"]
    if (cfg.get("alignment") or {}).get("street_running"):
        kinds.append("arterials")
    for kind in kinds:
        dest = paths.RAW_REGION / "osm" / f"{kind}.json"
        if dest.exists() and not force:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        q = overpass_query(cfg, kind)
        import time

        log.info("Overpass query: %s", kind)
        last = None
        for attempt in range(6):  # public Overpass servers are often busy (429/502/504)
            url = OVERPASS_MIRRORS[attempt % len(OVERPASS_MIRRORS)]
            try:
                r = requests.post(url, data={"data": q}, timeout=1200, headers={"User-Agent": USER_AGENT})
                r.raise_for_status()
                # a broken mirror answers 200 with an HTML error page; a timed-out query
                # answers JSON with a remark and no elements
                if not r.json().get("elements"):
                    raise requests.RequestException("response has no elements")
                break
            except requests.RequestException as exc:  # includes JSON decode errors
                last = exc
                log.warning("Overpass %s failed (%s); retrying", url, exc)
                time.sleep(15 * (attempt + 1))
        else:
            raise RuntimeError(f"Overpass query {kind} failed") from last
        dest.write_bytes(r.content)
        record(dest, f"{url} (query: {q})", ODBL, f"OpenStreetMap extract: {kind}")


LEGACY_FILES = {
    # v1 inputs that cannot be re-downloaded reproducibly (portal endpoints change)
    "data/dc/non-population-points/combined_df.geojson": "dc_pois_v1.geojson",
    "data/md/non-population-points/combined_df.geojson": "md_pois_v1.geojson",
    "data/neighborhoods/Arlington_Neighborhoods_Program_Areas.geojson": "arlington_neighborhoods.geojson",
    "data/neighborhoods/neighborhood-names-centroid.geojson": "dc_neighborhood_names.geojson",
    "data/real_transit/wmata/Metro_Lines_Regional.geojson": "wmata_lines.geojson",
    "data/real_transit/wmata/Metro_Stations_Regional.geojson": "wmata_stations.geojson",
    "data/real_transit/pl/PurpleLineAlignment.geojson": "purple_line_alignment.geojson",
    "data/real_transit/pl/Purple_Line_Stations.geojson": "purple_line_stations.geojson",
    "data/real_transit/dcs/DC_Streetcar_Routes.geojson": "dc_streetcar_routes.geojson",
    "data/real_transit/dcs/dc-streetcar-stops.geojson": "dc_streetcar_stops.geojson",
    "data/real_transit/marc/Maryland_Transit_-_MARC_Train_Lines.geojson": "marc_lines.geojson",
    "data/real_transit/marc/Maryland_Transit_-_MARC_Train_Stations.geojson": "marc_stations.geojson",
    "data/real_transit/vre/Virginia_Railway_Express_Routes.geojson": "vre_lines.geojson",
    "data/real_transit/vre/vre-stations.geojson": "vre_stations.geojson",
    "data/data_manifest.json": "v1_arcgis_source_manifest.json",
}

LEGACY_BUS_STOPS = {
    "wmata_bus": "data/real_transit/wmatabus/Metro_Bus_Stops.geojson",
    "ride_on": "data/real_transit/mc/Maryland_Local_Transit_-_Montgomery_County_Ride_On_Stops.geojson",
    "mta": "data/real_transit/mta/Maryland_Transit_-_MTA_Bus_Stops.geojson",
    "thebus_pg": "data/real_transit/pgc/Maryland_Local_Transit_-_Prince_Georges_County_Transit_Stops.geojson",
    "virginia": "data/real_transit/vbus/virginia_bus_stops.geojson",
}


def import_legacy(cfg: Cfg) -> None:
    """Washington only: carry forward irreplaceable v1 inputs into
    data/reference/dc/legacy (committed, with provenance)."""
    import geopandas as gpd
    import pandas as pd

    from ..provenance import record

    legacy = paths.REFERENCE / "legacy"
    legacy.mkdir(parents=True, exist_ok=True)
    for rel, name in LEGACY_FILES.items():
        src = paths.V1_ROOT / rel
        dest = legacy / name
        if dest.exists():
            continue
        if not src.exists():
            log.warning("legacy file not found (skipped): %s", src)
            continue
        dest.write_bytes(src.read_bytes())
        record(
            dest,
            f"v1 project file {rel}",
            "see v1 data_manifest / originating open-data portal",
            f"v1 input: {rel}",
            str(src),
        )
    # Bus stops: compact to one GeoParquet of points (lon/lat + agency), ~30x smaller.
    dest = legacy / "bus_stops_v1.parquet"
    if not dest.exists():
        frames = []
        for agency, rel in LEGACY_BUS_STOPS.items():
            src = paths.V1_ROOT / rel
            if not src.exists():
                continue
            g = gpd.read_file(src).to_crs(4326)
            g = g[g.geometry.notna() & ~g.geometry.is_empty]
            g = g.set_geometry(g.geometry.representative_point())
            if len(g) == 0:
                continue
            frames.append(
                gpd.GeoDataFrame({"agency": [agency] * len(g)}, geometry=g.geometry.values, crs=4326)
            )
        if frames:
            allstops = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=4326)
            allstops.to_parquet(dest)
            record(
                dest,
                "v1 bus stop layers (WMATA, Ride On, MTA, TheBus, VA statewide)",
                "agency open data",
                "bus stops compacted from v1",
            )


def fetch_all(cfg: Cfg, force: bool = False) -> None:
    paths.ensure_dirs()
    if cfg.data.get("import_v1_legacy"):
        import_legacy(cfg)
    fetch_gtfs(cfg, force)
    fetch_lodes(cfg, force)
    fetch_acs(cfg, force)
    fetch_tiger(cfg, force)  # before OSM: the query envelope comes from the county boundaries
    fetch_osm(cfg, force)
