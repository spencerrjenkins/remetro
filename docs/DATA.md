# Data: sources, provenance, licences

## Provenance

- **Every download** is fetched by `remetro fetch` and recorded in
  `data/manifest.lock.json`: URL, SHA-256, size, retrieval time, licence and a
  description. `remetro verify` re-hashes the local files against it.
- **Raw downloads** (`data/raw/`, ~830 MB) are git-ignored and can be re-fetched.
- **Compact processed tables** (`data/processed/`, ~7 MB) and **sourced reference
  tables** (`data/reference/`) are committed, so the model runs from a clean
  checkout without downloading anything.

## Primary sources

| Source | Vintage | Used for | Licence |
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

## Legacy inputs carried forward from v1 (`data/legacy/`)

These v1 inputs came from open-data portals whose endpoints have since changed, so
they cannot be re-downloaded reproducibly. They are kept with their original source
manifest (`v1_arcgis_source_manifest.json`).

- Purple Line alignment and stations (MDOT open data).
- MARC and VRE lines and stations.
- DC streetcar routes and stops.
- WMATA lines and stations (used only for cross-checks).
- DC Office of Planning neighbourhood labels and Arlington neighbourhood areas (used
  for station naming).
- DC and MD POI layers.
- Regional bus stops (compacted to Parquet).

**Excluded:** v1's "Subway" seed points (Simplemaps restaurant locations, licence
unclear) are not redistributed or used. The empty v1 Virginia POI file is not
carried forward.

## Known data limitations

1. **LODES coverage.** LODES omits uniformed military, some defence and
   intelligence employers, and the legislative branch. The sourced supplement
   (`federal_worksites_supplement.csv`) covers the largest sites; smaller ones
   remain missing. See `data/reference/LODES_FEDERAL_COVERAGE.md`.
2. **LODES geography.** Workplaces are geocoded to an establishment's reported
   address, which can be a headquarters rather than the actual worksite. Noise
   infusion protects confidentiality at block level; aggregating to block groups
   reduces, but does not remove, that noise.
3. **ACS mode share.** ACS records the *usual* mode last week for workers, with
   sampling margins of error. The 2020–24 window spans the pandemic, so absolute
   shares are lower than in 2019. The model's scale factor is calibrated to FY2025
   ridership, which is consistent with the post-pandemic level.
4. **Commuting only.** Non-work trips, airport trips and event trips are not
   modelled separately; they enter only through the single scale factor κ.
5. **Cost reference class.** US heavy-rail projects are few, especially at grade
   (only the two Silver Line phases) and elevated (Honolulu, Miami). The intervals
   are wide by design; AACE Class 5 accuracy is −50%/+100%.
6. **Purple Line run times** are modelled, not scheduled; the line is not yet in
   revenue service.
