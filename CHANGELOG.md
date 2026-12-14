# Changelog

## Unreleased

- Web app: removed the WMATA key field, because WMATA's developer terms say not to have users
  obtain their own keys. Washington's trains are all simulated for now, and a WMATA key saved
  by an earlier version is deleted from the browser.

### Expansion results changed in all three regions
- **New lines now pay for all the trains they need.** Before, a new line that ran partly on
  existing track was charged for only part of its fleet, so some plans cost more than their
  budget. The expansion searches were re-run with the same algorithms, seeds and evaluations.
  Existing networks, greenfield designs and San Diego's heavy-rail metro plans are unchanged.

  | Added benefit per year | Before | Now |
  |---|---|---|
  | Washington, $10B / $25B / $50B | $74M / $118M / $160M | $75M / $117M / $152M |
  | Bay Area, $10B / $25B / $50B | $79M / $97M / $130M | $74M / $96M / $134M |
  | San Diego light rail, $2B / $5B / $10B | $64M / $76M / $154M | $45M / $66M / $138M |

- Some searches are not fully converged. At $50B in Washington and $25B in the Bay Area, a
  plan from the earlier search still fits the budget and adds more benefit than the new one
  ($160M against $152M, and $102M against $96M). San Diego's $5B search is not converged either.

### Fixed
- An interrupted `optimize` run can be resumed and saved again.
- Benchmark best-known values for Mumford2 (24.92) and Mumford3 (27.60), and the gaps
  computed from them.
- Wording: benefit–cost ratios are no longer called lower bounds, because the model can
  over-predict ridership as well as under-predict it. Job-access figures now say which trips
  they count.

## 2.2.0 — baseline and proposal; live map; San Diego case study

### Web app
- **"Network" is now the baseline and "Compare with" the proposal.** Every figure, table and
  color follows *proposal − baseline*. Before, the roles were reversed: the comparison
  network was treated as the baseline, so gains could show as losses. Old links still open
  the same pair, in the new roles.
- The panel has six tabs instead of eight, each written in plain language with a definition
  for every measure: Overview, Lines, Trip, All plans, Sketch, Method.
- Map: real track geometry for existing lines, lines that share track drawn side by side,
  names and frequencies at line ends, whole-route view with stop times, cards for lines and
  stations, new track highlighted, coloring by change, frequency or ridership.
- Trains on the map: real positions where published (BART; WMATA and MTS with your own key;
  511.org operators through the development server) and simulated trains elsewhere.
- Fixed: the Bay Area's validation file contained `NaN`, which browsers reject, so its
  validation charts never loaded.

### San Diego
- Third region, and the first smaller one: MTS Trolley, SPRINTER and COASTER. Light-rail
  plans of $2B, $5B and $10B, heavy-rail metro plans of $10B and $20B, and a greenfield
  network. See `docs/regions/sandiego.md`.
- The model fits this region weakly (station r = 0.29), and the web app says so above the
  figures. Use its results to compare plans, not as ridership forecasts.

### Exports
- GTFS feeds now give each line its own route type (light and commuter rail were labeled
  as subway) and the region's time zone.

### Method (Washington and Bay Area results are unchanged)
- New lines can use the region's own technology or an alternative (`design.mode`,
  `design.alternatives`).
- Choice model: sign rule, applied only where the free estimate violates it.
- Cross-validation on spatial blocks where a region has too few counties.
- At-grade light rail may run in arterial medians (`alignment.street_running`).
- `track_geometry.json` and the bundle's `geometry.json`; line and edge alignment in the
  exported networks.

## 2.1.0 — multi-region method; San Francisco Bay Area case study

The pipeline no longer assumes Washington. A region is one config file that inherits
the method's defaults; every stage refers to network *roles* (existing, committed),
not to an operator. The Bay Area (nine counties, five rail operators) was added as the
transferability test. See `docs/TRANSFERABILITY.md`.

### Structure
- `configs/defaults.yaml` holds method parameters; `configs/dc.yaml`,
  `configs/bayarea.yaml` and `configs/template.yaml` inherit it.
- Region-namespaced data and outputs: `data/raw/<region>/`, `data/reference/<region>/`,
  `data/processed/<region>/`, `outputs/<region>/`, `web/public/data/<region>/`.
  National downloads and the cost reference class stay shared.
- CLI `--region <id>`; `make … REGION=<id>`; new `remetro commute-shed`.
- The web app reads `regions.json`, has a region selector, takes its map view from the
  bundle, and labels networks by role.

### Method changes (Washington's processed data reproduce byte for byte)
- Generic multi-operator GTFS parser:
  - route selection by type and pattern;
  - per-route modes;
  - representative weekday from calendar and calendar_dates;
  - `shape_dist_traveled` unit detection, with a shape-projection fallback;
  - directional route merging;
  - routes without peak service dropped.
- Committed projects as new lines or as extensions of existing lines.
- Mode-aware costs, fleet and O&M (heavy rail, light rail, commuter rail, people
  mover). Express patterns over existing track are not costed twice.
- Rules replacing Washington constants:
  - maximum candidate edge (the longest existing hop);
  - feeder range (profile rule);
  - greenfield maximum line length;
  - commute shed;
  - track sharing only within a mode.
- ACS rail categories chosen per region. Tracts nearest to out-of-network rail are
  excluded from estimation.
- Generic, config-driven validation:
  - station counts by name or id, entries or boardings, several sources;
  - observed OD.
- Optimizer runs are cached per evaluation budget (a `--quick` run is no longer reused
  by a full run).

## 2.0.0 — complete rewrite

A from-scratch reimplementation following the audit in `docs/AUDIT.md`. Nothing
from v1's code is reused. Some v1 data inputs are carried forward with their
provenance (`data/legacy/`).

### Data
- LODES8 2024 JT01 **main + aux** files (v1 dropped interstate commuters, 23% of
  the commute shed), aggregated to block groups.
- Sourced supplement for federal and legislative worksites that LODES omits
  (+102k jobs at 11 sites at medium confidence or better).
- ACS 2020–24 mode shares, vehicle availability, poverty and race/ethnicity.
- Current WMATA GTFS; NTD operating costs; WMATA ridership reports and
  station-entry data; Transit Costs Project reference class.
- Every download is hashed and recorded in `data/manifest.lock.json`.

### Model
- Binary logit mode-choice model **estimated** on ACS tract shares (v1 used
  hand-set weights), with a cluster bootstrap and leave-one-county-out
  cross-validation, then validated out of sample against WMATA station entries.
- Generalized cost on a line-expanded graph with explicit waits, transfers, and
  walk or feeder access.
- Kinematic run-time model fitted to GTFS segment times.
- Capital cost from a US reference class, split by alignment with P50/P80 and
  optimism bias; O&M cost from NTD. Discounting follows OMB A-94 and USDOT.
- Accessibility (jobs within 30/45/60 min) and equity (Palma ratio, by group), plus
  a **sufficiency** measure: the share of each group below a minimum access standard
  (Martens et al. 2022).
- **User benefit** (logsum consumer surplus valued at the USDOT value of time), a
  user-benefit-only benefit–cost ratio, FTA CIG–style project measures and a greedy
  **construction-phasing** sequence for every expansion design.
- O&M vehicle revenue hours calibrated so that today's network reproduces NTD 2025.
- Feeder (bus or park-and-ride) access range chosen by held-out-county
  log-likelihood (40 km; 15 km left outer-suburban commuters without a rail option).
- External check against MTA's Purple Line ridership forecast, documenting that new
  crosstown and transfer-feeding lines are undervalued (`docs/VALIDATION.md` §7).
- Cost ratios are not reported for committed projects (capital sunk); an alternative
  that is both cheaper and more beneficial is flagged as dominating its comparator
  instead of receiving a negative ratio.
- **Validation against observed station-to-station trips** (WMATA, October 2015),
  which locates the transfer under-prediction in the model's trip-length
  distribution rather than the network. A trip-length-calibrated model is carried as a
  sensitivity case.

### Optimization
- Seven algorithms: random search, greedy, SA, **ALNS**, MMAS, GA and NSGA-II. They
  share an evaluation budget, route pool and seeds, and are compared with Friedman,
  Holm–Wilcoxon and Vargha–Delaney Â12 tests.
- Primary objective: annual user benefit; weekday ridership is re-run as an
  objective-sensitivity case.
- **Benchmarks:** the same algorithm code is run on the Mandl and Mumford UTRP
  instances and reported as gaps to the best published solutions.
- Hypervolume of each Pareto front and an unconstrained-ceiling reference value.
- MMAS repairs an infeasible constructed solution before evaluation, so every
  algorithm returns a feasible route set on every benchmark instance (regression
  test included).
- Scenarios: budget-constrained expansion ($10B/$25B/$50B) and a greenfield redesign
  at the modeled replacement cost of Metrorail.
- Hard constraints with Deb's feasibility rules: budget, track capacity, line
  geometry.

### Performance
- The objective is evaluated by a fused Numba kernel (17.6 ms per evaluation over
  1.2 M OD pairs, 15× faster than the NumPy reference) instead of v1's Python loops
  over KDE grids, and runs in parallel across processes. The full 720,000-evaluation
  experiment runs in 3.9 hours on a laptop. The web map library is lazy-loaded. See
  `docs/PERFORMANCE.md`.

### Outputs
- Rebuilt web app (Vite, TypeScript, MapLibre): network A/B comparison, trip
  planner, isochrones, line sketcher, algorithm and validation dashboards, light
  and dark themes, mobile layout, WCAG-oriented. Data visualizations: scenario
  comparison, benefit-vs-cost, phasing curve, access distribution, sufficiency by
  group, boardings by line, observed-vs-modeled trip lengths and station pairs,
  sensitivity tornado and benchmark gaps, each with tooltips and a table view.
- Robustness: runtime validation of every data file, retries with timeouts, per-panel
  error boundaries, stale-load guards, a map fallback without WebGL or basemap, and a
  vitest suite.
- GTFS export of every designed network, figures and LaTeX tables, and a sensitivity
  analysis over every flagged assumption.
- The paper builds without errors from generated numbers; cost-estimate
  classification now cites AACE 98R-18 (road and rail infrastructure) rather than
  18R-97 (process industries).

### Packaging
- `jinja2` declared as a dependency (pandas needs it to write the LaTeX tables).
