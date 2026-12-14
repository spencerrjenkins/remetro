# Methods

This document specifies the model exactly as implemented. File references point to
`src/remetro/`. Parameters live in `configs/dc.yaml`; sourced values live in
`data/reference/`. Assumptions without a direct source are marked **ASSUMPTION**. The
main ones are covered by sensitivity tests in VALIDATION.md. Five modeling choices are
not tested: the 10-minute wait cap, the absence of line pooling, the limit of 32 nearest
stations, the feeder time weight and the peak-hour share.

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
  some defense/intelligence agencies, the legislative branch). These are added from
  `data/reference/federal_worksites_supplement.csv`, where each figure is sourced.
  The residences of added workers follow the LODES residence distribution of all
  jobs within 3 km of the site (**ASSUMPTION**).

## 3. Networks

### 3.1 Baselines (`network/baseline.py`)

The region config names two networks by role (`networks.existing`, `networks.committed`);
every later stage refers to the roles, never to an operator.

- **Existing network:** the union of one or more GTFS *systems* (one per operator),
  each selected by GTFS route type plus optional include/exclude regular expressions on
  route id and names (e.g. Muni's heritage F and E lines are excluded by pattern). Each
  system carries a mode (heavy_rail, light_rail, commuter_rail, people_mover), and a
  route can override it (BART's Oakland Airport Connector is a people mover).
  - Service day: the Tue–Thu date with the most scheduled trips, from `calendar.txt`
    and `calendar_dates.txt` together (some feeds use only exceptions).
  - For each route, the line pattern is the longest stop pattern used by at least 10%
    of its trips. Consecutive calls at the same station are collapsed. Routes published
    once per direction (BART) are merged when one pattern is the other reversed.
  - Segment times are medians of scheduled run + dwell times. Track lengths come from
    `shape_dist_traveled`, whose unit is detected per feed (the unit putting the median
    track/crow-fly ratio nearest 1.1: WMATA and Muni publish miles, VTA kilometres,
    Caltrain and SMART metres). Without it, stops are projected monotonically onto the
    trip's shape; without shapes, track = crow-fly × 1.1.
  - Headways are counted at the pattern's middle station: AM peak 07–09, midday
    10–15. Routes with no peak service (weekend-only, event) are dropped.
- **Committed network:** the existing network plus projects that are under
  construction or fully funded. A project is either a **new line** (stations from a
  GeoJSON or an inline list, ordered along an alignment if given; Washington's Purple
  Line) or an **extension** of existing lines beyond a terminal (BART Silicon Valley
  Phase II, VTA's Eastridge extension, SMART to Healdsburg). Run times use the kinematic
  model: the design mode's fit (`fitted`), another mode's fit (`fitted:light_rail`), or
  stated parameters (Purple Line: vmax 72 km/h, a = 1.0 m/s², dwell 25 s, padding 1.25;
  **ASSUMPTION**).
- **Transfer links:** walking links join stations within 400 m.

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

With `alignment.street_running: true` (regions designing light rail), major arterials
also count as at-grade corridors, because light rail can run in a street's median. San
Diego is the only region that sets it.

**Other technologies.** New lines use the region's *design mode* (`design.mode`). A region
can also ask the same question for another technology (`design.alternatives`), for example
a heavy-rail metro in a light-rail region. Every candidate segment then gets a second run
time and alignment for that technology. If the region has no line of that kind, the run-time
parameters and alignment rule are borrowed from a region that does (`runtime_from`,
`alignment_from`). Costs, train capacity and O&M follow the line's mode. An alternative
technology never shares existing track of the design mode.

**Track geometry** (`network/geometry.py`). The model needs only stations, times and track
lengths. For maps, the built alignment between consecutive stations is cut out of each
operator's GTFS shapes. New track has no surveyed route and is drawn straight.

### 3.4 Access (`network/candidates.build_access`)

For each zone end, the 32 cheapest universe stations within 40 km are stored, sorted
by generalized access cost:

- **walk:** crow-fly distance × 1.30 circuity at 4.8 km/h, up to 2 km, weighted ×2;
- **feeder:** distance × 1.25 at 25 km/h, weighted ×1.5, plus a penalty of 12 min
  at the home end (park-and-ride or bus) or 18 min at the work end (bus only).
  These penalties are **ASSUMPTION**s.

The 40 km feeder range was chosen by profile likelihood: the logit was re-estimated
on ACS tract shares for ranges of 15, 25, 40 and 60 km (`choice.feeder_profile`,
`outputs/<region>/validation/feeder_profile.csv`). The 15 km range used earlier left
outer-suburban park-and-ride commuters with no rail option at all; 25 and 60 km are
sensitivity cases.

When a network is evaluated, the tables are compacted to its active stations
(`skim.compact`). Every active station in the 32-station neighborhood is kept
(`access.k_active` = 32), so generalized cost is exactly monotone in added service
(tested). Smaller choice sets were tested and rejected because they make added
service lose riders. The resulting under-prediction of transfers (0.017 per trip
vs. 0.30 observed) is a documented limitation (VALIDATION.md §4–5), and k = 2 is a
sensitivity case.

### 3.5 Generalized cost (`network/skim.py`)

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
  mode is one of the B08301 rail categories that match the network
  (`calibration.acs_rail_lines`: Washington 12 "subway or elevated rail"; Bay Area 12,
  13 "long-distance train or commuter rail" and 14 "light rail, streetcar or trolley"),
  out of all commuters (total minus work-from-home); Washington 1,557 tracts. The ACS
  records the mode, not the operator: tracts whose nearest rail station belongs to a
  service outside the network (`calibration.out_of_network_rail`, e.g. Amtrak, ACE and
  Sacramento light rail around the Bay Area) are left out of estimation. Each tract's predicted share is the
  LODES-flow-weighted mean of its OD probabilities, and y_t ~ Bin(n_t, p_t).
  - The likelihood is minimized with an analytic gradient (L-BFGS-B); the gradient
    is checked by finite differences in the tests.
  - **Sign rule.** If the free estimate says that longer rail trips attract riders
    (β_gc > 0) or that dense workplaces repel them (β_jd < 0), the model is refitted
    with that coefficient bounded at zero, and `fit.sign_constrained` records it. In
    Washington and the Bay Area the free estimates and every bootstrap draw have the
    expected signs, so the rule changes nothing. In San Diego it sets β_jd to zero.
  - Overdispersion is reported as a Pearson dispersion. Parameter uncertainty comes
    from a 200-draw tract-cluster bootstrap, and these draws are propagated into the
    90% ridership ranges, which therefore cover the choice coefficients only. Across the
    model structures tested, results spread 6–20 times wider.
- **Validation:**
  - leave-one-county-out cross-validation (18 folds). Where fewer than
    `choice.min_cv_counties` (5) counties hold tracts, the folds are ten compact
    spatial blocks of tracts instead (San Diego, which is one county and its ring);
  - station entries from WMATA's ridership portal, which play no role in estimation.
- **Feeder range:** the maximum park-and-ride / feeder access distance is chosen by a
  rule (`access.feeder_max_km: auto`): the shortest range in the profile
  (15/25/40/60 km) whose leave-one-county-out NLL is within 1% of the best.
- **Scale:** modeled rail commuters → weekday station entries via a single factor
  κ, calibrated so the existing network reproduces the region's observed average
  weekday ridership (`model_targets` in `data/reference/<region>/operations_reference.yaml`;
  Washington: 438,000, WMATA FY25 Service Excellence Report). κ absorbs return trips, non-work
  trips and hybrid work.

## 5. Assignment, crowding, accessibility, equity (`evaluate.py`)

**Assignment.** All-or-nothing on the generalized-cost shortest paths.

- The station-to-station demand matrix is built from each OD pair's chosen access
  and egress stations (the arg-min of the GC).
- Demand is accumulated up each origin's shortest-path tree in reverse Dijkstra
  order. This gives boardings per station and line, transfers, and directional
  segment loads.
- Station entries = the average of the home-end and work-end demand, i.e. the
  morning and evening trips.

**Crowding.** Peak-hour load = daily directional load × peak-hour share (0.12,
**ASSUMPTION**). It is compared with capacity = 60/headway ×
800 (8 cars × 100 passengers per car, WMATA's planning standard).

**Accessibility.** For every design-area zone: the jobs reachable within 30, 45
and 60 min.

- Door to door by rail (with unweighted waits), reached on foot or by a bus or car
  feeder, or by walking alone (crow-fly × 1.3 at 4.8 km/h). The feeder runs at 25 km/h
  and is available to everyone, including households without a car. Bus-only trips are
  not counted.
- Summarized as population-weighted means for all residents, low-income residents
  (< 200% of the poverty line), people of color and zero-vehicle households.
- Inequality is reported as the Palma ratio (top 10% / bottom 40% of residents by
  access) and Lorenz curves.

**Sufficiency.** The share of each group whose 45-minute job access falls below a
minimum standard (`equity.sufficiency_jobs`, default 100,000 jobs, a normative
**ASSUMPTION** reported at every time threshold). This complements the Palma ratio,
which measures spread, with a measure of shortfall (Martens, Singer & Cohen-Zada 2022;
Ryan & Martens 2023).

**Coverage.** Residents, jobs, low-income residents and zero-vehicle households
within 800 m (crow-fly) of a station.

**User benefit.** Consumer surplus relative to "no rail", from the logit logsum
(de Jong et al. 2007): for each OD pair, ln(1 + e^V) / |β_gc| generalized minutes per
trip. This is scaled by κ, converted to hours, and valued at the USDOT value of
travel time for commuting ($20.10/h, 2024 $) over 300 weekday-equivalents per year.
The change against a comparator is the project's user benefit.

**Comparators.** Expansions are compared with Metrorail + Purple Line. Greenfield
designs and the Purple Line itself are compared with Metrorail today.

**Benefit–cost ratio.** Δ user benefit / (new capital × CRF + ΔO&M). This counts
**user benefits only**. Decongestion, emissions, safety, reliability and
agglomeration are omitted, so it is a partial ratio, not a full USDOT BCA, and is used to
rank designs, not to judge fundability.

**FTA CIG–style measures.** These follow the definitions of the Capital Investment
Grants mobility and cost-effectiveness measures:
- weekday boardings on the new lines;
- the same with transit-dependent riders weighted ×2, using the zero-vehicle share
  of modeled riders;
- annualized cost per project boarding.

Boardings over-count linked trips that ride two new lines, so these are indicative
only, not FTA ratings.

**Phasing.** For each expansion design, a greedy build order. Starting from the
committed network, add next the line with the largest added user benefit per dollar
of capital. The cumulative curve shows how much of a design's value an early,
partial build captures. Construction durations and annual budget profiles are
ignored (cf. Canca et al. 2019).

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
Buhl 2002) is reported separately and never enters the optimizer.

**Operations and maintenance.** Annual car revenue-hours × $438.12 (NTD 2025, WMATA
heavy rail). Modeled revenue-hours assume 8-car trains at all hours, which
overstates WMATA's NTD-reported total by 16%. They are therefore scaled by 0.860,
so that today's network reproduces its NTD vehicle revenue-hours and operating cost
($1.79 B). Service hours: 6 peak + 13 off-peak hours per weekday, 255 weekdays,
and 110 weekend days of 18 h (**ASSUMPTION**).

**Cost-effectiveness.** (Capital × capital-recovery factor + O&M) / annual trips.

- Capital-recovery factor: 7% real discount rate (USDOT BCA guidance), 50-year life.
- Annual trips: 300 weekday-equivalents per year (**ASSUMPTION**; WMATA's
  annual/weekday ratio was ~316 in FY2025).
- A 3.1% discount rate is a sensitivity case.

## 7. Optimization (`optimize/`)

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

**Objective.** Maximize annual **user benefit** (§5) subject to the constraints.
Ridership is a proxy that rewards slow detours collecting riders without saving them
time; welfare is the standard appraisal basis (FTA CIG, USDOT BCA). NSGA-II jointly
maximizes benefit and minimizes capital cost. For every evaluated solution, weekday
trips, low-wage trips, transit-dependent trips and O&M are also recorded.

Phase 2 re-optimizes each scenario to maximize **weekday trips**, using that
scenario's best phase-1 algorithm with 6 seeds. This objective-sensitivity run shows
how much the choice of objective changes the designs.

Benefit net of O&M was tested and rejected as the objective. Modeled user benefit
per commute trip is below rail O&M per trip, so "build nothing" wins.

**Scenarios:**

1. Expansion of Metrorail + Purple Line with $10 B, $25 B or $50 B.
2. Greenfield: the budget equals the modeled replacement cost of today's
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
- **Adaptive large neighborhood search** (Ropke & Pisinger 2006):
  - destroy operators: remove one or two random lines; remove a line and every line that
    shares a station with it; or shorten a line by up to three stops;
  - repair operators: greedy insertion (the best of six sampled lines), random insertion,
    extending a line by up to three stops, or changing a line's headway;
  - operator weights adapt every 25 iterations (scores 33/9/13, reaction 0.1);
  - acceptance as in SA.
- **MAX–MIN Ant System:** 10 ants, α = 1, β = 2, ρ = 0.1, τ ∈ [τ_min, τ_max],
  iteration- and global-best deposit.
- **Genetic algorithm:** population 30, Mumford crossover, p_c = 0.9, p_m = 0.5,
  tournament selection, 2 elites, budget repair.
- **NSGA-II:** population 40; budget cap 2× the scenario budget.

**Fairness:**

- a hard limit of 2,000 *unique* model evaluations per run, counting initialization
  and repair;
- the same 12 seeds for every algorithm;
- each run starts from a fresh cache.

**Statistics:**

- median and IQR per algorithm;
- Friedman test across algorithms, with seeds as blocks;
- Wilcoxon signed-rank tests against the best algorithm, Holm-corrected;
- Vargha–Delaney Â12 effect sizes.

**Pareto fronts and indicators.** Non-dominated (benefit, capital cost) among all
evaluated solutions of all runs, per scenario.
- **Hypervolume** (Zitzler et al. 2003) is computed against a fixed reference corner:
  the do-minimum network's benefit and the budget.
- **Unconstrained ceiling:** the benefit of a network containing every pool line at a
  4-minute headway, ignoring the budget. The best design's share of the gain to this
  ceiling shows how much budget-constrained designs capture. It is a reference value,
  not a proven bound, because station choice sets make the objective only
  approximately monotone.

**Benchmarks (`benchmarks/utrp.py`).** To show that the algorithms are competent,
the same code runs, through a `UTRPProblem` adapter, on the standard urban transit
routing instances: Mandl (1979) and Mumford0–3 (Mumford 2013). The objective is
passenger cost C_p = mean travel time + 5 min per transfer, with the instances'
route-count and length limits. Each run gets 10,000 evaluations and 5 seeds. Results
are reported as gaps to the best published C_p. The evaluator reproduces Mumford's
6-route Mandl solution exactly (C_p 10.27, 95.4% of demand direct; unit test).

## 8. Software and performance

See [PERFORMANCE.md](PERFORMANCE.md). Each objective evaluation does the following:

- compile the network;
- one sparse Dijkstra call (~2 ms);
- compact the access tables;
- run the fused parallel Numba kernel over ~1 M servable OD pairs;
- compute capital cost (~0.2 ms).

Every intermediate is cached as typed Parquet or NPZ, and every download is recorded
with its URL, SHA-256 and license in `data/manifest.lock.json`.
