# Methods

This document specifies the model exactly as implemented. File references point to
`src/remetro/`. Parameters live in `configs/dc.yaml`; sourced values live in
`data/reference/`. Assumptions without a direct source are marked **ASSUMPTION**,
and each one is covered by a sensitivity test in VALIDATION.md.

## 1. Study area and zones (`zones.py`)

- **Design area:** DC; Montgomery and Prince George's counties (MD); Arlington,
  Fairfax and Loudoun counties (VA); and the cities of Alexandria, Fairfax and
  Falls Church (VA). New stations may be placed anywhere in this area.
- **Commute shed:** the design area plus a ring of nine surrounding counties
  (Anne Arundel, Calvert, Charles, Frederick, Howard, Prince William, Stafford,
  Manassas, Manassas Park). Ring commuters can reach the network by feeder.
- **Zones:** 2020 Census block groups (4,252; 3,018 in the design area).
- **Zone centroids:** each zone has two. The *residential* centroid is the
  population-weighted mean of 2020 block centroids; the *workplace* centroid is the
  LODES-job-weighted mean.
- **Zone attributes:** ACS 2020–24 5-year estimates from table-based summary files.
  - Zero-vehicle households: B25044_003 + B25044_010.
  - Population below 200% of the poverty line: sum of C17002_002–007.
  - Race and ethnicity: B03002.
  - Median household income: B19013.
  - ACS jam values (negative sentinels) are masked. Block-group shares that are
    missing are filled from the tract.
- **Coordinates:** all metric operations use NAD83 / UTM 18N (EPSG:26918).

## 2. Commute demand (`demand.py`)

- **Source:** LEHD LODES8 2024, job type JT01 (primary jobs, one per worker),
  main + aux OD files for DC, MD and VA.
- **Scope:** every block-level flow with both ends in the commute shed,
  aggregated to block-group pairs: 2,246,896 block flows → 1,205,511 pairs, 2.61 M
  commuters. Low-wage flows (SE01, ≤ $1,250/month) are kept for equity reporting.
- **Worksite supplement:** some workplaces are not in LODES (uniformed military,
  some defence/intelligence agencies, the legislative branch). These are added from
  `data/reference/federal_worksites_supplement.csv`, where each figure is sourced.
  The residences of added workers follow the LODES residence distribution of all
  jobs within 3 km of the site (**ASSUMPTION**).

## 3. Networks

### 3.1 Baselines (`network/baseline.py`)

- **Metrorail:** built from WMATA GTFS on a representative Tue–Thu service day.
  - For each route, the line pattern is the longest stop pattern used by ≥10% of
    direction-0 trips.
  - Segment times are medians of scheduled run + dwell times. Track lengths come
    from `shape_dist_traveled`.
  - Headways are counted at the pattern's middle station: AM peak 07–09, midday
    10–15.
- **Purple Line** (committed light rail, opening 2027): stations are ordered along
  the alignment; run times use the kinematic model with light-rail parameters
  (vmax 72 km/h, a = 1.0 m/s², dwell 25 s, padding 1.25; **ASSUMPTION**); headways
  are 7.5 / 10 min.
- **Transfer links:** walking links join stations of different systems within 400 m.

### 3.2 Run-time model (`network/runtime.py`)

The time to run between stations over track length d is

  t(d) = [ d/v + v/2·(1/a + 1/b) ] + dwell   if d ≥ v²/2·(1/a + 1/b)
  t(d) = √(2d·(1/a + 1/b)) + dwell           otherwise

- v is cruise speed, a acceleration and b braking (a = b in the fit).
- Fitted by robust least squares to 101 WMATA GTFS segments:
  v = 93 km/h, a = 0.48 m/s², dwell 18 s; R² 0.88, MAE 17 s.
- a is low because the fit also absorbs schedule padding. a and dwell are weakly
  identified separately, but predicted times are not affected (tests/test_core.py).

### 3.3 Candidate universe (`network/candidates.py`)

**Stations.** All 98 Metrorail and 21 Purple Line stations, plus greenfield
candidates chosen greedily by *activity density*: residents + LODES jobs within
1 km. Spacing depends on density:

- minimum spacing falls from 2,000 m (suburban) to 900 m (≥12,000 per km²);
- no candidate where density is below 1,500 per km²;
- no candidate inside the restricted zones (White House 250 m, Capitol 200 m).

The result is 389 candidates (508 stations in total).

**Segments.** The Gabriel graph of all stations (Delaunay + empty diametral
circle), limited to 0.6–6 km, plus every existing segment: 1,099 segments in total.

- Track length = straight-line distance × 1.062, the circuity measured on Metrorail.
- Run time comes from the kinematic model; scheduled times are used for existing
  segments.

**Alignment.** Each segment gets a three-class rule, calibrated on Metrorail's own
built alignment (OSM `tunnel`/`bridge` tags within 80 m):

- tunnel if median density ≥ *hi*, or if density ≥ *lo* and the share of the
  segment within 150 m of an existing rail/motorway/trunk corridor is < φ;
- at-grade if that corridor share is ≥ φ;
- elevated otherwise.

The fit gives hi ≈ 10,700 per km², lo ≈ 4,000 per km², φ = 0.4. Training accuracy
is 0.80; 5-fold CV accuracy is 0.77. Water crossings (TIGER AREAWATER polygons
> 20,000 m²) are measured per segment.

### 3.4 Access (`network/candidates.build_access`)

For each zone end, the 32 nearest universe stations within 15 km are stored, sorted
by generalised access cost:

- **walk:** crow-fly distance × 1.30 circuity at 4.8 km/h, up to 2 km, weighted ×2;
- **feeder:** distance × 1.25 at 25 km/h, weighted ×1.5, plus a penalty of 12 min
  at the home end (park-and-ride or bus) or 18 min at the work end (bus only).
  These penalties are **ASSUMPTION**s.

When a network is evaluated, the tables are compacted to its active stations
(`skim.compact`). The **station choice set** keeps the k = 2 cheapest-access active
stations at each zone end (`access.k_active`). Each OD pair then uses the cheapest
of the 2 × 2 access–path–egress combinations.

With every active station allowed (k = 32), riders avoid nearly all transfers by
walking or feeding to the line that serves their destination: 0.008 transfers per
trip, against 0.30 observed (NTD FY2025 boardings ÷ WMATA entries). k was selected
among {1, 2, 3, 4, 32} on ACS likelihood, station-entry fit and transfer rate
(VALIDATION.md §4). k = 1 and k = 3 are sensitivity cases.

With k = 32, generalised cost is exactly monotone in added service (tested). With
k = 2, a new station can draw riders from a better line, which is a behavioural
property of the restricted choice set.

### 3.5 Generalised cost (`network/skim.py`)

GC = 2·access + 2·wait₁ + IVT + Σ_transfers (2·wait + 3 + 10) + 2·egress  (minutes)

- wait = min(headway/2, 10).
- Each transfer costs 2·wait, a 3-minute walk, and a 10-minute penalty, which is
  within the 5–15 minute range in the literature.
- The access and wait weights follow Wardman (2004).

Each network is compiled into a line-expanded directed graph: a hub per station,
and a node per (line, stop). Boarding arcs carry the weighted wait plus the
transfer penalty; the penalty is removed once for the first boarding. In-vehicle
arcs carry segment times. Walking transfer links leave only from line nodes, so a
walk alone is never counted as a rail trip.

One SciPy Dijkstra call from all active stations gives the station × station
skim. Zone-to-zone GC is

GC(o,d) = min over i, j of [ acc(o,i) + T(i,j) + egr(j,d) ].

## 4. Mode choice (`choice.py`)

For each OD pair, P_rail(o,d) = logistic(V), with

V = β₀ + β_gc·GC(o,d) + β_dist·ln dist(o,d) + β_zv·ZeroVehShare(o) + β_jd·ln(1 + JobDensity(d)/1000).

- If no rail path exists (GC = ∞), P = 0. GC is the only network-dependent term.
- **Estimation:** maximum likelihood on ACS tract counts of commuters whose usual
  mode is "subway or elevated rail" (B08301_012), out of all commuters (total minus
  work-from-home), for 1,557 tracts. Each tract's predicted share is the
  LODES-flow-weighted mean of its OD probabilities, and y_t ~ Bin(n_t, p_t).
  - The likelihood is minimised with an analytic gradient (L-BFGS-B); the gradient
    is checked by finite differences in the tests.
  - Overdispersion is reported as a Pearson dispersion. Parameter uncertainty comes
    from a 200-draw tract-cluster bootstrap, and these draws are propagated into the
    90% ridership intervals.
- **Validation:**
  - leave-one-county-out cross-validation (18 folds);
  - station entries from WMATA's ridership portal, which play no role in estimation.
- **Scale:** modelled rail commuters → weekday station entries via a single factor
  κ, calibrated so the Metrorail baseline reproduces FY2025 average weekday trips
  (438,000; WMATA FY25 Service Excellence Report). κ absorbs return trips, non-work
  trips and hybrid work.

## 5. Assignment, crowding, accessibility, equity (`evaluate.py`)

**Assignment.** All-or-nothing on the generalised-cost shortest paths.

- The station-to-station demand matrix is built from each OD pair's chosen access
  and egress stations (the arg-min of the GC).
- Demand is accumulated up each origin's shortest-path tree in reverse Dijkstra
  order. This gives boardings per station and line, transfers, and directional
  segment loads.
- Station entries = the average of the home-end and work-end demand, i.e. the
  morning and evening trips.

**Crowding.** Peak-hour load = daily directional load × peak-hour share (0.12,
**ASSUMPTION**; sensitivity tested). It is compared with capacity = 60/headway ×
800 (8 cars × 100 passengers per car, WMATA's planning standard).

**Accessibility.** For every design-area zone: the jobs reachable within 30, 45
and 60 min.

- Door to door, rail with unweighted waits, or walking alone (crow-fly × 1.3 at
  4.8 km/h).
- Summarised as population-weighted means for all residents, low-income residents
  (< 200% of the poverty line), people of colour and zero-vehicle households.
- Inequality is reported as the Palma ratio (top 10% / bottom 40% of residents by
  access) and Lorenz curves.

**Coverage.** Residents, jobs, low-income residents and zero-vehicle households
within 800 m (crow-fly) of a station.

## 6. Cost (`cost.py`, `reference.py`)

**Reference class.** US heavy-rail projects started in 2000 or later, from the
Transit Costs Project and agency documents (`data/reference/capital_costs_reference.csv`),
escalated to 2025 dollars with CPI-U.

- Projects are grouped by dominant alignment (≥ 80% of route length).
- Each class median excludes NYC; the P80/P50 spread comes from the full class
  including NYC (floor σ_log = 0.35).

| Alignment | P50 $M/km | P80 $M/km | Reference projects |
|---|---|---|---|
| Tunnel | 792 | 1,360 | LA D Line 1–3, BART San José (+ NYC 7 ext., SAS 1–2 in dispersion) |
| Elevated | 324 | 493 | Honolulu Skyline, Miami MIA extension |
| At grade | 223 | 340 | Metrorail Silver Line phases 1–2 |

Transit Costs Project per-km costs are *all-in*: civil works, stations, systems and
soft costs, excluding rolling stock. So no station or soft-cost markups are added,
which would double-count.

Other components:

- **Water crossings:** +50% of the tunnel rate per km (**ASSUMPTION**).
- **Fleet:** trains = Σ_lines ⌈cycle time × 1.10 / headway⌉; cars = trains × 8 ×
  1.20 spare ratio; $3.5 M per car (**ASSUMPTION**, 7000-series price escalated).
- **Sunk costs:** in expansion scenarios, existing segments, stations and fleet
  cost nothing.

**Uncertainty.** Lognormal unit costs in a 5,000-draw Monte Carlo. Draws are
perfectly correlated within an alignment class and independent across classes.
The optimism-bias uplift (+44.7%, the mean rail cost overrun in Flyvbjerg, Holm &
Buhl 2002) is reported separately and never enters the optimiser.

**Operations and maintenance.** Annual car revenue-hours × $438.12 (NTD 2025, WMATA
heavy rail). Service hours: 6 peak + 13 off-peak hours per weekday, 255 weekdays,
and 110 weekend days of 18 h (**ASSUMPTION**).

**Cost-effectiveness.** (Capital × capital-recovery factor + O&M) / annual trips.

- Capital-recovery factor: 7% real discount rate (USDOT BCA guidance), 50-year life.
- Annual trips: 300 weekday-equivalents per year (**ASSUMPTION**; WMATA's
  annual/weekday ratio was ~316 in FY2025).
- A 3.1% discount rate is a sensitivity case.

## 7. Optimisation (`optimize/`)

**Decision.** Up to 10 new lines. Each line is a simple path in the candidate graph
with a peak headway in {4, 6, 8, 10, 12} min.

**Constraints:**

- length 8–45 km (greenfield: 8–70 km, so that the WMATA lines being compared
  against are feasible);
- at most 40 stations per line;
- interior turn angle ≥ 110°;
- Σ trains per hour on any segment ≤ 26, including existing lines;
- capital cost P50 ≤ the scenario budget.

Infeasible solutions are handled with Deb's feasibility rules.

**Objective.** Maximise modelled weekday trips. NSGA-II jointly maximises trips and
minimises capital cost. Low-wage trips are recorded for every evaluated solution.

**Scenarios:**

1. Expansion of Metrorail + Purple Line with $10 B, $25 B or $50 B.
2. Greenfield: the budget equals the modelled replacement cost of today's
   Metrorail under the same cost model.

**Route pool.** 1,200 terminal pairs sampled ∝ (station activity)^0.75. For each
pair, the shortest path by run time is computed, plus two diversified alternatives
from an iterative edge-penalty method (×1.6 per use). Paths are filtered by the
constraints. The pool is identical for all algorithms and seeds. Moves can extend
or truncate lines beyond the pool.

**Algorithms:**

- **Random search:** random feasible route sets.
- **Greedy:** best marginal trips per $ over 40 sampled lines per step; then local
  search.
- **Simulated annealing:** relative temperature 0.05 → 0.0005, geometric cooling.
- **MAX–MIN Ant System:** 10 ants, α = 1, β = 2, ρ = 0.1, τ ∈ [τ_min, τ_max],
  iteration- and global-best deposit.
- **Genetic algorithm:** population 30, Mumford crossover, p_c = 0.9, p_m = 0.5,
  tournament selection, 2 elites, budget repair.
- **NSGA-II:** population 40; budget cap 2× the scenario budget.

**Fairness:**

- a hard limit of 2,000 *unique* model evaluations per run, counting initialisation
  and repair;
- the same 12 seeds for every algorithm;
- each run starts from a fresh cache.

**Statistics:**

- median and IQR per algorithm;
- Friedman test across algorithms, with seeds as blocks;
- Wilcoxon signed-rank tests against the best algorithm, Holm-corrected;
- Vargha–Delaney Â12 effect sizes.

**Pareto fronts.** Non-dominated (trips, capital cost) among all evaluated
solutions of all runs, per scenario.

## 8. Software and performance

See [PERFORMANCE.md](PERFORMANCE.md). Each objective evaluation does the following:

- compile the network;
- one sparse Dijkstra call (~2 ms);
- compact the access tables;
- run the fused parallel Numba kernel over ~1 M servable OD pairs;
- compute capital cost (~0.2 ms).

Every intermediate is cached as typed Parquet or NPZ, and every download is recorded
with its URL, SHA-256 and licence in `data/manifest.lock.json`.
