# Audit of remetro v1

This audit reviews the v1 repository (the parent directory of `2.0/`: `pipeline.py`,
`core/`, `genetic.py`, `demand_model.py`, `report/sample-manuscript.tex`, `app/`,
`data/`) from the perspective of transit network design, travel-demand modeling,
cost estimation and research software practice. Each finding has a **severity**:

- **Critical:** invalidates a headline result.
- **Major:** materially biases a result or misstates what was done.
- **Minor:** quality, clarity or maintainability.

It also gives the **v2 resolution**. Citations are listed in
[`v1_citation_audit.md`](v1_citation_audit.md), and the literature behind each
resolution is in [`LITERATURE_REVIEW.md`](LITERATURE_REVIEW.md).

Every quantitative statement below was re-measured on the v1 code and data, or
re-derived from primary sources, during this audit.

## Summary

v1 had the right ambition: design a better Metro from data. Its pipeline still
could not support its conclusions.

- **Ridership was fixed by construction.** Every network carried exactly 350,000
  riders, so networks could not be compared on ridership.
- **Distances were inflated by about 29%** because everything was measured in Web
  Mercator.
- **Most interstate commuters were missing.** The LODES files used drop them, and
  most DC jobs are held by Maryland and Virginia residents.
- **Costs had no uncertainty and every segment was priced as street running.**
- **The algorithm comparison was unfair.** It set a 20-line, ~1,400 km design
  against WMATA's 6-line, ~210 km network, and gave the algorithms unequal budgets.
- **Three references were fabricated.**

v2 is a rewrite. Some v1 ideas survive in corrected form: candidate stations from
activity data, Gabriel-graph corridors, a genetic algorithm and an ant colony
optimizer, and an interactive map. The demand model, ridership estimation, cost
model, evaluation and experimental design are new.

## 1. Geography and units

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| G1 | Buffers, KDE bandwidths, station spacing and line lengths are measured in EPSG:3857 (Web Mercator). At 38.9° N, Mercator inflates lengths by sec φ ≈ **1.285**, so a "900 m" buffer is really ~700 m and "km" of line are overstated ~29%. | Critical | Every metric operation uses NAD83 / UTM 18N (EPSG:26918) (`geo.py`); a unit test pins the Mercator factor (`tests/test_core.py`). |
| G2 | Restricted ("no-go") zones are 900 m buffers in Mercator units around landmarks. That would exclude real stations such as Capitol South and Farragut West/McPherson Sq. They were applied only in the ACO/GA paths. | Major | Small, documented exclusion radii (White House 250 m, Capitol 200 m) applied to candidate generation for all algorithms; every existing station is kept. |
| G3 | Several `pyproj.Transformer` objects are rebuilt inside inner loops. | Minor | Transformers are cached (`geo.transformer`). |

## 2. Demand data

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| D1 | Only LODES **main** OD files are read; these contain flows with home and work in the same state. Interstate commutes are in the **aux** files. Measured on LODES8 2024: **64.0% of DC jobs are held by non-residents**, and 23.4% of all commuting in the shed is interstate. | Critical | Main **and** aux files for DC, MD and VA (`demand.py`); `od_stats.json` records the shares. |
| D2 | LODES 2021, job type JT00 (all jobs, double-counting multiple job holders), truncated to the 5,000 largest tract pairs (936 points), using only workplace centroids. | Major | LODES8 **2024**, **JT01** (primary jobs, one per worker), no truncation (2.25 M block flows → 1.21 M block-group pairs), residence- and workplace-weighted centroids. |
| D3 | ACS variables misused: B17001_002 (a **count** below poverty) used as a rate; B18101_001 (**total** population) used as "disability"; B08202_002 (households with **no workers**) used as "zero-vehicle"; ACS jam values (−666666666 etc.) not masked. | Major | Correct tables (B25044 vehicles, C17002 ratio of income to poverty, B03002 race/ethnicity, B08301 means of transport), shares computed from numerators/denominators, jam values masked (`zones.py`). |
| D4 | `demand_features` uses 1990 DC neighborhood-composition data. | Major | Removed; all attributes are ACS 2020–24 and LODES 2024. |
| D5 | The Virginia POI file is empty (159 bytes), and a Virginia neighborhoods file referenced by the pipeline does not exist. Candidate generation was therefore systematically sparse in Virginia. | Major | Candidates come from LODES/Census activity (population + jobs) for every county; POIs are not a demand proxy. |
| D6 | **New in v2:** LODES does not cover uniformed military, some defense and intelligence workplaces, or the legislative branch. The Pentagon block group has ~0 LODES jobs. | Major (discovered) | Sourced worksite supplement (`data/reference/federal_worksites_supplement.csv`, `LODES_FEDERAL_COVERAGE.md`) applied in `demand.supplement_worksites`; see VALIDATION.md. |

## 3. Ridership and demand model

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| R1 | Ridership is **fixed by construction**. Station "ridership" is a catchment-population share rescaled so that **every network sums to exactly 350,000**. Network comparisons on ridership are therefore meaningless; in each 20-line design, **9–12 lines carry zero riders**. | Critical | A binary-logit rail mode-choice model on 1.2 M OD pairs whose only network-dependent input is the generalized cost of rail over the evaluated network. Ridership responds to the network (`model.py`, `choice.py`). |
| R2 | The manuscript calls the demand model "doubly constrained"; the code applies no such constraint. | Major | Claims are limited to what the code does (METHODS.md). |
| R3 | The time-of-day profile is "calibrated from WMATA FY2023", but no such calibration exists in the code; hour 24 is dropped. | Major | Removed. Peak-hour loads use a documented peak-hour share, with sensitivity; WMATA time-of-day shares are sourced in `data/reference/operations_reference.yaml`. |
| R4 | No calibration or validation against any observed ridership. | Critical | Estimated on ACS tract Metrorail commute shares (1,557 tracts) with a cluster bootstrap. Validated by leave-one-county-out CV and **out of sample** against WMATA station entries. A single scale factor is fitted to WMATA's FY2025 average weekday (438,000). |
| R5 | The "GNN" station scorer has no trained weights (random initialization); `score_node` multiplies by 1e10. | Critical | Removed. Station attractiveness emerges from the demand model. |
| R6 | The KDE "demand surface" is fitted to the density of *candidate points* (bus stops and POIs), not people or jobs. Its bandwidth is 2 km in code but 1 km in the paper. | Major | Removed as a demand proxy. Activity density (population + jobs within 1 km, metric CRS) is used only to place candidate stations. |

## 4. Network representation and operations

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| N1 | Travel times assume a constant 80 km/h; there are no dwell, acceleration or wait times. | Major | Kinematic run-time model (acceleration, cruise, braking, dwell) fitted to 101 WMATA GTFS segments (R² 0.88, MAE 17 s); waits = min(headway/2, 10 min); scheduled GTFS times for existing segments. |
| N2 | Transfers are counted by line-group membership; there is no path choice. | Major | Line-expanded graph with explicit boarding/transfer arcs; one C-level Dijkstra per network; walking transfer links usable only after alighting. |
| N3 | Every segment is classified as "street" right-of-way via the nearest OSM way; there are no tunnels or elevated sections. | Critical | Tunnel/elevated/at-grade rule calibrated on Metrorail's own built alignments (OSM tunnel/bridge tags), 5-fold CV accuracy 0.77. |
| N4 | No capacity or crowding check. | Major | Assignment by shortest-path-tree accumulation gives segment loads; peak-hour v/c against 8-car × 100 pax/car (WMATA planning standard). A track-capacity constraint (26 tph) applies to shared segments. |
| N5 | The baseline network is drawn from shapefiles, with no schedule. | Minor | Built from WMATA GTFS (representative Tue–Thu): patterns, segment times, track lengths, AM-peak and midday headways. |

## 5. Optimization

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| O1 | ACO pheromone deposit is 1/(1+\|F\|) with \|F\| ≈ 10⁵–10⁶, so the deposit is ~0 and **the colony never learns**. It uses raw KDE rather than the GNN scores the paper claims, and the paper says 1 generation while the code says 30. | Critical | MAX–MIN Ant System with bounded pheromone, evaporation and iteration-/global-best deposit (Stützle & Hoos 2000) over a route pool. |
| O2 | GA crossover swaps whole routes by index, and most mutations produce invalid networks. Fitness is non-stationary (re-normalized per generation). The GA's line-length cap is 80 km versus 100 km elsewhere. | Major | Mumford (2013) route-set crossover, feasibility-preserving moves (add/remove/replace/extend/truncate/headway), Deb's feasibility rules, a stationary objective, and identical constraints for all algorithms. |
| O3 | **Unfair comparison:** v1 designs had 20 lines and ~1,400 km against WMATA's 6 lines and ~210 km. Algorithms had different budgets and no repeated seeds. | Critical | Greenfield designs are **budget-matched** to WMATA's modeled replacement cost, with the same line-length cap WMATA meets. All algorithms get the same route pool, the same number of unique evaluations (hard limit) and the same 12 seeds; Friedman, Holm–Wilcoxon and Â12 tests. |
| O4 | `perform_walks` uses mutable default arguments; `get_points` takes the second row; `reduce_degree` contains dead code; iterative improvement favors longer walks irrespective of benefit. | Minor–Major | Rewritten from scratch. |
| O5 | No random-search baseline, so algorithm "success" cannot be judged. | Major | A random-search baseline and a greedy baseline are included. |

## 6. Cost

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| C1 | All lines priced as street running; network costs are ~$190 B with no uncertainty. | Critical | Reference-class unit costs by alignment from US heavy-rail projects (Transit Costs Project + agency documents, 2025 $; `reference.py`); lognormal Monte Carlo (P10–P90); fleet costed from cycle time and headway; AACE Class 5 labeling. |
| C2 | The Flyvbjerg DOI is wrong (it resolves to a Camporeale paper); the "Halcrow Fox 2000 / TRR / arXiv:1303.6569" source is actually Flyvbjerg, Bruzelius & van Wee (2008); "44.7% across 258 projects" conflates two statistics (44.7% is the rail mean over 58 projects). | Major | Corrected citations. The optimism-bias uplift (44.7% rail mean) is reported separately and never used inside the optimizer. |
| C3 | No operating cost. | Major | O&M from NTD 2025 WMATA heavy-rail operating cost per vehicle revenue hour ($438.12) × modeled car-hours. |

## 7. Evaluation and equity

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| E1 | The "Gini across stations" is presented as an equity metric. Inequality between stations is not inequality between people. | Major | Person-based cumulative-opportunity accessibility (jobs reachable in 30/45/60 min, rail + walk) for all residents, low-income residents, people of color and zero-vehicle households; Palma ratios; Lorenz curves. |
| E2 | Coverage counts points, not people. | Minor | Residents, jobs, low-income residents and zero-vehicle households within 800 m. |

## 8. Research integrity

| # | Finding | Sev. | v2 resolution |
|---|---|---|---|
| I1 | **Three fabricated references.** Their DOIs resolve to unrelated papers (`libera1986btrees`, `dib2017ga`, `camporeale2017equity`). | Critical | Removed. Every reference in `paper/references.bib` was resolved via Crossref, DataCite, arXiv or an agency page. |
| I2 | `zhao2022ridership` has the wrong authors and DOI and does not support the gravity calibration it is cited for. | Major | Corrected (Yousefzadeh Barri et al. 2022) and not used for unsupported claims. |
| I3 | The web app shows **fabricated** live "occupancy" and "delay" chips. | Critical | Removed. Every number shown comes from the exported model results, with its definition. |
| I4 | The ACO code cites a bee-colony paper (Nikolić & Teodorović 2013) for ant-colony methods. | Minor | Corrected. |
| I5 | Station names repeat ("Potomac 12"). | Minor | Unique names from DC Office of Planning, Arlington, OSM and TIGER gazetteers (`naming.py`). |
| I6 | The "Subway data" source is a list of Subway restaurant locations (Simplemaps, license unclear), used as candidate seed points. | Major | Not redistributed and not used. |
| I7 | `funcs.py` is a stale duplicate imported by `genetic.py`; there are no tests and no lockfile; results are not reproducible from a clean checkout. | Major | Single package, pinned environment, provenance manifest with SHA-256 for every download, `pytest` suite, CI, `make all`. |
| I8 | An abandoned San Francisco attempt (`sf_neighborhoods.csv`, `bart.svg`) is mixed into the repository. | Minor | Removed; adapting to another region is a documented, config-driven path (ADAPTING.md). |

## 9. Performance

v1 evaluated candidate networks with Python loops over KDE grids and catchments,
and rebuilt projections inside loops; the author reports it as extremely slow (v1
was not re-timed for this audit, so no v1 figure is quoted). v2 uses:

- precomputed zone→station access tables;
- a line-expanded sparse graph with SciPy C Dijkstra;
- exact compaction of the access tables to active stations;
- a fused, parallel Numba kernel for the 1 M-pair objective;
- process-level parallelism across runs;
- cached, typed (Parquet/Arrow) intermediates.

The measured cost is 17.6 ms per objective evaluation (1.2 M OD pairs, 32-station
choice set), 15× faster than a pure-NumPy implementation of the same objective. The
full 720,000-evaluation optimization experiment runs in 3.9 hours on one laptop; see
[PERFORMANCE.md](PERFORMANCE.md).

## 10. What was kept

- **The goal.** A data-driven redesign and expansion of Metrorail, viewed through
  an interactive map.
- **Candidate stations from where people live and work, and Gabriel-graph corridor
  generation.** The literature supports Gabriel graphs as a link generator
  (Gabriel & Sokal 1969).
- **Population-based metaheuristics (GA, ant colony).** Re-implemented correctly
  and benchmarked against baselines.
- **The legacy inputs that cannot be re-downloaded reproducibly.** Purple Line
  alignment and stations, regional rail lines, neighborhood names and v1 POIs are
  carried forward under `data/legacy/` with their source manifest.
