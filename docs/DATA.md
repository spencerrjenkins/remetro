# Data: sources, provenance, licenses

## Provenance

- **Every download** is fetched by `remetro fetch` and recorded in
  `data/manifest.lock.json`: URL, SHA-256, size, retrieval time, license and a
  description. `remetro verify` re-hashes the local files against it.
- **Layout by region.** National downloads shared by every region (LODES, ACS, TIGER)
  sit in `data/raw/{lodes,acs,tiger}/`. Region-specific data have their own folders:
  `data/raw/<region>/` (GTFS, OSM), `data/reference/<region>/` (ridership, operations,
  validation counts, committed projects), `data/processed/<region>/` and
  `outputs/<region>/`. Method-wide reference tables (the capital-cost reference class,
  the NTD extract) stay in `data/reference/`.
- **Raw downloads** (`data/raw/`) are git-ignored and can be re-fetched.
- **Compact processed tables** (`data/processed/<region>/`) and **sourced reference
  tables** (`data/reference/`) are committed, so the model runs from a clean
  checkout without downloading anything.

## Primary sources: Washington, DC

| Source | Vintage | Used for | License |
|---|---|---|---|
| LEHD **LODES8** OD (main + aux), WAC, RAC, JT01 — DC, MD, VA | 2024 | Commute OD (1.2 M block-group pairs), jobs by sector, low-wage flows | U.S. Government work (public domain) |
| **ACS** 5-year table-based summary files: B08301, B25044, C17002, B03002, B19013, B01003 | 2020–2024 | Metrorail commute shares (estimation target), zero-vehicle households, poverty, race/ethnicity, income | Public domain |
| **TIGER/Line** 2020 tabulation blocks (v1 copies), 2024 cartographic block groups, tracts, places, counties; AREAWATER per county | 2020 / 2024 | Zones, block centroids, water crossings, place names | Public domain |
| **WMATA Metrorail GTFS** (via Mobility Database mirror mdb-1847) | current feed | Baseline network, segment times, track lengths, headways, run-time model fit | WMATA Transit Data Terms of Use |
| MARC (mdb-468) and VRE (tld-61) GTFS | current | Regional rail context (web map), commuter-rail stations | Agency open data |
| **OpenStreetMap** via Overpass: rail/subway/light-rail and motorway/trunk ways (with geometry), place nodes, POIs | 2026-12 | Alignment-rule calibration (tunnel/bridge tags), corridor share, station naming | ODbL 1.0 — © OpenStreetMap contributors |
| **WMATA ridership** (FY2019–FY2026 reports; ridership-portal station entries, snapshot 2026-12-10) | FY2025 | Scale calibration (438,000 avg weekday), out-of-sample station validation | Public agency reports |
| **NTD** TS2.1 (WMATA + peer HR systems) | 2019–2025 | O&M cost per vehicle revenue hour; fleet cross-check | Public domain |
| **Transit Costs Project** dataset (NYU, DOI 10.58153/9wnjp-kez15) + US agency project documents | 2023–2025 | Reference-class capital unit costs | **CC BY-NC 4.0** (non-commercial; attribution) |
| USDOT BCA guidance; OMB A-94 | 2026 / 1992 | Discount rate (7% real), values of time | Public domain |
| Federal worksite employment (DoD, AOC, House/Senate, agency fact sheets) | various | LODES coverage supplement | Public sources; see CSV |

Full parameter tables, with quotes, page numbers and confidence ratings, are in
`data/reference/README.md`, `operations_reference.yaml` and `data_sources.yaml`.

## Primary sources: San Francisco Bay Area

National sources (LODES8 2024 for California, ACS 2020–24, TIGER 2024) are as for
Washington. Region-specific:

| Source | Vintage | Used for | License |
|---|---|---|---|
| GTFS (Mobility Database mirrors): BART mdb-53, Caltrain mdb-54, SFMTA Muni mdb-2886, VTA mdb-57, SMART mdb-3222 | current feeds (service day 2026-08-11 for BART) | Existing network (5 systems, 267 stations, 20 lines) | Agency licenses (BART developer license, SFMTA TDLA, open GTFS) |
| GTFS: Amtrak mdb-11, ACE mdb-2684, SacRT mdb-3621 | current | Stations of rail *outside* the network definition (estimation-tract rule) | Agency open data |
| BART hourly OD files (afcweb.bart.gov), 2025 | 2025 | Station entries and station-to-station OD (out-of-sample validation) | BART open data |
| Caltrain Annual Ridership Report FY2025 (Table 3) | FY2025 | Station boardings (validation) | Public agency report |
| VTA light-rail APC boardings, October 2025 | Oct 2025 | Station boardings (validation) | Public agency data |
| Agency ridership reports (BART, Caltrain, SFMTA, VTA, SMART) and NTD 2024–25 profiles | FY2025 | Ridership target (318,950 weekday); O&M per vehicle revenue hour, vehicle revenue hours by mode | Public |
| OpenStreetMap via Overpass | 2026-12 | Alignment truth (BART `subway`, eBART `light_rail`, OAC `funicular`), corridors, place names | ODbL 1.0 |

Every figure with its quote and URL: `data/reference/bayarea/operations_reference.yaml`,
`README_station_and_od_data.md`, `planning_context.md` and
`committed_projects_research.yaml`.

## Primary sources: San Diego

National sources as above (LODES8 2024 and ACS 2020–24 for California, TIGER 2024).
Region-specific:

| Source | Vintage | Used for | License |
|---|---|---|---|
| GTFS: MTS (Mobility Database mirror mdb-13), NCTD (from gonctd.com; the mirror is out of date) | current feeds | Existing network: Trolley, SPRINTER, COASTER | MTS developer terms; NCTD open GTFS |
| MTS Trolley station boardings (three service periods) | FY2025 | Station validation | Public agency data |
| NCTD SPRINTER and COASTER station boardings. COASTER values are estimates scaled from an FY2023 sample | 2025 | Station validation | Public agency data |
| Agency ridership reports and NTD profiles (MTS, NCTD) | FY2025 | Ridership target, O&M per vehicle revenue hour | Public |
| SANDAG 2025 Regional Plan and corridor studies | 2024–2026 | Context and comparison only; no model input | Public |
| OpenStreetMap via Overpass, including primary and secondary roads | 2026-12 | Alignment rule, corridors, place names | ODbL 1.0 |

Every figure with its source: `data/reference/sandiego/operations_reference.yaml`,
`README_station_data.md`, `planning_context.md` and `committed_projects_research.yaml`.

## Real-time feeds (web map only)

The web map can show live vehicle positions from BART, MTS and, through the
development server, Caltrain, Muni, VTA and SMART (511.org). The visitor's browser fetches
them directly from the operator. They are never stored, never committed and play no part in
any result.

WMATA's feed is turned off, so Washington's trains are all simulated. Its developer terms
say not to have users obtain their own API keys, and the static app has no server to hold one.

## Legacy inputs carried forward from v1 (`data/reference/dc/legacy/`)

These v1 inputs came from open-data portals whose endpoints have since changed, so
they cannot be re-downloaded reproducibly. They are kept with their original source
manifest (`v1_arcgis_source_manifest.json`).

- Purple Line alignment and stations (MDOT open data).
- MARC and VRE lines and stations.
- DC streetcar routes and stops.
- WMATA lines and stations (used only for cross-checks).
- DC Office of Planning neighborhood labels and Arlington neighborhood areas (used
  for station naming).
- DC and MD POI layers.
- Regional bus stops (compacted to Parquet).

**Excluded:** v1's "Subway" seed points (Simplemaps restaurant locations, license
unclear) are not redistributed or used. The empty v1 Virginia POI file is not
carried forward.

## Known data limitations

1. **LODES coverage.** LODES omits uniformed military, some defense and
   intelligence employers, and the legislative branch. The sourced supplement
   (`federal_worksites_supplement.csv`) covers the largest Washington sites; smaller
   ones remain missing. See `data/reference/dc/LODES_FEDERAL_COVERAGE.md`. In the Bay
   Area the one large omission, Travis AFB (about 7,500 active duty), is more than
   10 km from any network station, so no supplement is used there.
2. **LODES geography.** Workplaces are geocoded to an establishment's reported
   address, which can be a headquarters rather than the actual worksite. Noise
   infusion protects confidentiality at block level; aggregating to block groups
   reduces, but does not remove, that noise.
3. **ACS mode share.** ACS records the *usual* mode last week for workers, with
   sampling margins of error. The 2020–24 window spans the pandemic, so absolute
   shares are lower than in 2019. The model's scale factor is calibrated to FY2025
   ridership, which is consistent with the post-pandemic level.
4. **Commuting only.** Non-work trips, airport trips and event trips are not
   modeled separately; they enter only through the single scale factor κ.
5. **Cost reference class.** US heavy-rail projects are few, especially at grade
   (only the two Silver Line phases) and elevated (Honolulu, Miami). The intervals
   are wide by design; AACE Class 5 accuracy is −50%/+100%.
6. **San Diego.** Two large groups are missing from LODES there: about 109,000 uniformed
   personnel at Navy and Marine Corps bases, and workers who live in Mexico. San Ysidro
   station (13,500 boardings a weekday, mostly people crossing the border) is therefore
   excluded from validation.
7. **Purple Line run times** are modeled, not scheduled; the line is not yet in
   revenue service.
