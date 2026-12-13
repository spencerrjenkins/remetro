# Assignment and optimization: limits of the current model and evidence-based improvements

**Evidence labels.** `[V]` = I read the full text or the abstract at the source. `[S]` = known only from a search-engine excerpt, because the publisher blocked access; check before quoting. `[T]` = my own diagnostic test on this repository's data and code (12 Dec 2026). I ran it from a temporary folder and changed no repository file; the method is described where used. `[R]` = computed from files already stored in the repository.

**"Gain"** means added annual user benefit over the do-minimum network (M$/yr). It is the quantity that matters. The stored `value` includes the benefit of the existing network, which hides differences between designs.

## 1. Which weaknesses most affect the designs, and what is realistic to adopt?

### Takeaway
In San Diego the biggest problem is the search, not the assignment rule: a better start for the existing annealer raised the median gain by about 59% at $2B and 30% at $5B (6% at $10B), and the best $5B design found is 34% better than the stored one. The route pool and random starts, not the number of seeds or evaluations, look like the main causes. Crowding is the second priority, because the stored San Diego $10B design carries 1.64 times its planning capacity. Frequency-based assignment is cheap to add and changes values more than rankings.

### Cited Findings
**Diagnostics on this repository**

- `[R]` The claim that the leading algorithms are "within 1% of each other" is measured on total benefit, which includes the existing network ($1,663M/yr in Washington). Measured on *gain*, the median run captures far less of the best design found:

| Scenario | Best stored gain (M$/yr) | Median run as % of it: best algorithm | SA | ALNS | Random search |
|---|---|---|---|---|---|
| Washington $10B | 73.7 | 77% (NSGA-II) | 70% | 66% | 61% |
| Washington $25B | 117.8 | 85% (SA) | 85% | 68% | 52% |
| Washington $50B | 160.3 | 89% (NSGA-II) | 78% | 76% | 50% |
| San Diego $2B | 64.2 | 60% (ALNS) | 55% | 60% | 44% |
| San Diego $5B | 76.2 | 73% (ALNS) | 63% | 73% | 57% |
| San Diego $10B | 154.4 | 87% (SA) | 87% | 85% | 60% |

  — source: `outputs/dc/optimization/runs.parquet`, `outputs/sandiego/optimization/runs.parquet`. On San Diego $2B and $5B, plain random search matches or beats the median greedy and MMAS runs.
- `[T]` **Starting the annealer better fixes most of the seed spread.** Same 2,000-evaluation budget, same 12 seeds, same moves. The test harness reproduces the stored SA run for seed 11 exactly (237.1). Gains in M$/yr:

| Variant | Scenario | Median | IQR | Min–max | Beats stored SA, same seed |
|---|---|---|---|---|---|
| Stored SA | $2B | 35.5 | 25.7–41.5 | 18.3–64.2 | – |
| SA with temperature scaled to gain only | $2B | 31.8 | 27.1–45.3 | 18.8–60.5 | 6/12 (no effect, p = 0.79) |
| **Screen the pool, greedy start, guided SA** | $2B | **56.3** | 52.5–58.3 | 28.6–61.2 | 10/12 (p = 0.012) |
| Stored SA | $5B | 47.9 | 45.3–52.1 | 37.6–67.6 | – |
| **Screen, greedy start, guided SA** | $5B | **62.3** | 61.6–66.2 | 59.8–71.6 | 12/12 (p < 0.001) |
| **Warm start from the $2B SA design of the same seed** | $5B | **66.5** | 59.6–75.1 | 52.5–95.8 | 11/12 (p = 0.007) |
| **Better of screen and warm start** | $5B | 63.2 | 61.6–84.1 | 59.8–**102.2** | 12/12 (p < 0.001) |
| Stored SA | $10B | 133.7 | 130.0–139.2 | 94.8–154.4 | – |
| Screen, greedy start, guided SA | $10B | 142.0 | 132.3–143.3 | 109.9–148.4 | 8/12 (p = 0.077) |
| Stored SA algorithm, **10,000 evaluations** (3 seeds only) | $2B | 33.4 | – | 29.7–64.2 | 2/3 |

- `[T]` **More evaluations alone do not cure the spread.** With five times the evaluations, three San Diego $2B seeds still ended at 29.7, 33.4 and 64.2 (last row above). Three seeds are too few for a firm conclusion.
- `[T]` **In Washington the effect is smaller and unproven.** At $10B, over the first 6 seeds, the screened start had a median gain of 58.7 (55.2–64.3) against 54.4 for stored SA on the same seeds. It won 4 of 6 (p = 0.56), raised the worst run, and did not beat the stored best of 73.7.

  - *Screen* = evaluate each of the 416 pool lines alone at an 8-min headway (about 21% of the budget), build greedy sets from the best 12 by gain and by gain per dollar, then anneal from there. One third of moves draw a pool line with probability decaying in its screening rank; the rest are the existing extend, truncate, headway and remove moves.
  - The warm-start rows also use the 2,000 evaluations already spent on the $2B run. If all budgets are run anyway, that is free.
- `[T]` The best $5B design found in these tests gains **$102.2M/yr, against $76.2M/yr for the stored "best" design (+34%)**. The stored San Diego $5B map should not be presented as near-optimal.
- `[R]`/`[T]` **The route pool is the binding limit.** None of the lines in the stored best $2B, $5B and $10B San Diego designs is in the 416-line pool; all were reached by extending or truncating. The best single pool line that fits $2B gains only $20.9M/yr. A knapsack over all pool lines and headways, which nearly bounds any pool-only design (see section 5), gives $51.2M/yr, *below* the $64.2M/yr actually found off-pool.
- `[R]` **Crowding is material in San Diego and not in Washington.** In the stored San Diego $10B design, line N1 has peak volume/capacity 1.64 at the shortest headway allowed (4 min). The Blue Line reaches 1.27, 1.13 and 1.16 in the $2B, $5B and $10B designs. In the Washington $10B, $50B and greenfield designs no line exceeds 0.59. — source: `outputs/*/evaluation/*.json`, field `max_vc`.
- `[R]` **Headways are pushed to the minimum.** Every line in the best San Diego $2B, $5B and $10B light-rail designs runs every 4 min. O&M is not in the objective or the constraint, so frequency is limited only by fleet capital and track capacity (METHODS.md §7).
- `[R]`/`[V]` **The benchmark gaps in VALIDATION.md §9 need correcting.** The published best passenger costs have improved: RC-EA reports 24.92 on Mumford2 and 27.60 on Mumford3, against 25.19 and 27.96 in `benchmarks/utrp.py` — [Holliday et al.](https://arxiv.org/html/2404.05894). The repository's greedy gaps become 4.3% and 3.4% instead of 3.2% and 2.1%. The text "SA, greedy and ALNS come within 1–9%" is also not what the table shows: SA is at 13.4% and ALNS at 14.1% on Mumford1, and ALNS at 10.7% on Mumford0. Only the best of the three per instance is within 9%.

### Inferences
Recommended order of work. Benefit figures marked `[T]` are measured; the rest are judgement.

| # | Change | Effort | Run-time cost | Expected effect | Ready-made code |
|---|---|---|---|---|---|
| 1 | Screen + greedy start + guided SA/ALNS; reuse smaller-budget designs at larger budgets; final pooled search from all seeds' best designs | Days | None | San Diego median gain +59% ($2B), +30% ($5B), +6% ($10B, p = 0.08); Washington $10B inconclusive `[T]` | None needed; about 60 lines |
| 2 | Better pool and local moves: insert, skip or replace a station, re-route a segment, splice two lines, locally improve each pool line | 1–2 weeks | Small | Likely the largest remaining gain, since the best lines are off-pool | None |
| 3 | Delta evaluation of OD pairs | 1 week | 4–10× cheaper per move (estimate) | 10,000+ evaluations in today's time | None |
| 4 | Peak capacity as a constraint, or a crowding multiplier in re-evaluation and then in the objective | Days (constraint) to 2 weeks (feedback) | 1 to 5+ assignments per evaluation | Removes impossible designs in San Diego; little in Washington | [AequilibraE](https://github.com/AequilibraE/aequilibrae) for checks |
| 5 | Optimal-strategies (hyperpath) skim | Days | Skim 1.2–1.4× Dijkstra `[T]` | Gains +2% to +13% at the median; some rank changes | AequilibraE as a reference test |
| 6 | Report gains, an approximate bound and 3–5 diverse near-optimal designs | Days | Small | More honest reporting | None |
| 7 | O&M in the budget or objective, so headway has a cost | Days | None | Headways stop sitting at the minimum | None |
| 8 | Phasing by exact enumeration or DP over line order | Days | 2^10 evaluations at most | Small for 1–5 lines | None |
| – | Reinforcement learning, full MILP, joint bus redesign | Months | Large | Not justified before 1–4 | See sections 5, 6, 9 |

- Re-running San Diego with item 1 should come before any conclusion about how benefit grows with budget. The "best $2B beats median $5B" result is a search artifact: any $2B design is feasible at $5B.

### Gaps
- The search tests cover San Diego light rail mainly, with 6 Washington seeds at one budget. Gains in the Bay Area and in greenfield scenarios are untested.
- The machine was shared with other jobs, so I report evaluation counts and not run times for the search tests.
- Test settings were chosen once and not tuned, but they were also not validated on a held-out city.

## 2. Common lines and frequency-based assignment: effect, cost and implementations

### Takeaway
Pooling common lines is cheap: a hyperpath skim costs about the same as the current Dijkstra call. It raises the value of designs that add service parallel to existing lines. It mostly preserves rankings, but not always.

### Cited Findings
- `[V]` Optimal-strategies assignment is available in open source: AequilibraE implements Spiess and Florian (1989), where each link has a travel time and a frequency, and zero waiting reduces the result to the ordinary shortest path — [AequilibraE documentation](https://www.aequilibrae.com/develop/python/public_transport/hyperpath_routing.html). Its multithreaded implementation was announced with version 1.0 `[S]` — [Outer Loop](https://www.outerloop.io/blog/20231216_aequilibrae1.0/). I found no published timings.
- `[T]` **Cost.** I wrote a 25-line Numba version of the Spiess–Florian label-setting step on the repository's line-expanded graph (same penalties, wait weight and wait cap):

| Network | Active stations / lines | Dijkstra skim | Hyperpath skim | Full objective, one thread |
|---|---|---|---|---|
| San Diego | 99 / 8 | 1.9 ms | 2.7 ms | 36 ms |
| Washington | 151 / 12 | 9.0 ms | 11.2 ms | 114 ms |

  Timed on a busy machine, so read the ratios, not the absolute times. The OD kernel dominates, so switching the skim adds about 2% to an evaluation.
- `[T]` **Effect on values and rankings.** I re-evaluated all 84 stored designs per scenario (7 algorithms × 12 seeds) without re-optimizing:

| Scenario | Gain with hyperpaths ÷ gain with shortest paths: median (range) | Rank correlation | Rank of the stored best design | Regret |
|---|---|---|---|---|
| Washington $10B | 1.07 (0.92–1.42) | 0.81 | 1 | 0% |
| Washington $25B | 1.04 (0.94–1.27) | 0.94 | 7 | 9.3% |
| Washington $50B | 1.04 (0.95–1.20) | 0.96 | 2 | 1.1% |
| San Diego $2B | 1.13 (1.02–1.63) | 0.97 | 1 | 0% |
| San Diego $5B | 1.09 (0.99–1.25) | 0.95 | 1 | 0% |
| San Diego $10B | 1.02 (1.00–1.24) | 0.97 | 1 | 0% |

  The base network's benefit rises 3.6% in Washington, which has long shared trunks, and 0.9% in San Diego.
- `[V]` Evidence on fixed line plans points the same way. Re-assigning the solutions of an exact line-planning model by shortest path changed passenger cost by −0.6%, and by logit +0.4% — [Hansen et al. 2026](https://arxiv.org/abs/2604.18013).
- `[V]` A different speed-up exists for constant transfer penalties. The Direct Link Network adds an edge for every direct ride instead of a node per line and stop. It is about 350× faster on average than node expansion, for example 0.012 s against 9.45 s on Mumford3 — [Aktaş et al. 2024](https://lirias.kuleuven.be/retrieve/b15d4b79-dd3e-4380-8ae2-4e2e2ef413bb). The authors state that frequency-dependent penalties need a modified algorithm.
- `[S]` MILP formulations with optimal strategies exist but have been solved only for small cases — [Martínez, Mauttone & Urquhart 2014](https://ideas.repec.org/a/eee/ejores/v236y2014i1p27-36.html), [Cancela, Mauttone & Urquhart 2015](https://www.worldtransitresearch.info/research/5603/).

### Inferences
- Adopt the hyperpath skim. It adds a real incentive to interline, and its monotonicity is as good as the current rule: adding a line to a strategy is only done when it lowers expected cost.
- A standard caution applies: optimal strategies assume random arrivals at independent lines. Lines that share a track are coordinated in practice, so the pooled wait at a trunk is closer to correct than the one-line wait, while two lines on different tracks between the same stations may be over-pooled.
- Schedule-based assignment is not suited to this stage: the designs have no timetable. Use it only to check a final design through synthetic GTFS.
- DLN is not worth adopting here. The skim is a small share of evaluation time (5–8% in the tests above), and headway-dependent transfers break its assumption.

### Gaps
- I found no study that *re-optimizes* the same network under shortest-path, frequency-based and logit assignment and compares the resulting designs.
- I re-evaluated designs and did not re-optimize under hyperpaths, so the true change in the chosen design may be larger than the regret shown.

## 3. Crowding and capacity: multipliers, assignment, effect on designs

### Takeaway
Multipliers are well documented: about 1.05–1.55 seated and 1.6–2.4 standing for British commuters, with lower values from observed choices before the pandemic and higher ones after it. Crowding pushes optimal designs toward higher frequency and more lines. A capacity check is essential for the light-rail case.

### Cited Findings
- `[V]` Meta-analysis of British evidence (17 studies, 208 valuations), in-vehicle time multipliers by load factor — Wardman & Whelan 2011, Table 1.23 in [OECD/ITF 2014](https://www.oecd.org/content/dam/oecd/en/publications/reports/2014/12/valuing-convenience-in-public-transport_g1g4525d/9789282107683-en.pdf):

| Load factor (passengers ÷ seats) | Seated, commute | Seated, leisure | Standing, commute | Standing, leisure |
|---|---|---|---|---|
| 75% | 0.95 | 1.14 | – | – |
| 100% | 1.05 | 1.26 | 1.62 | 1.94 |
| 125% | 1.16 | 1.39 | 1.79 | 2.15 |
| 150% | 1.27 | 1.53 | 1.99 | 2.39 |
| 175% | 1.40 | 1.69 | 2.20 | 2.64 |
| 200% | 1.55 | 1.86 | 2.44 | 2.93 |

- `[V]` The same report prefers passengers per square metre over load factor for standing conditions, and gives an overall standing range of about 1.4 to over 2.5 — [OECD/ITF 2014](https://www.oecd.org/content/dam/oecd/en/publications/reports/2014/12/valuing-convenience-in-public-transport_g1g4525d/9789282107683-en.pdf).
- `[V]` Observed metro route choices (smart cards and train positions) give a standing penalty of 26.5% of in-vehicle time plus 11.9% per passenger/m². The authors suggest that stated-preference values may be too high — [Hörcher, Graham & Anderson 2017](https://spiral.imperial.ac.uk/server/api/core/bitstreams/5bbe9ef2-92ce-4cbb-936e-4bba805001fe/content).
- `[V]` Post-pandemic, also from observed choices: on the London metro, once seats are full, in-vehicle time value rises by 0.42 per standing passenger/m². The ratio of out-of-vehicle to in-vehicle time was 1.94 before and 1.92 after the pandemic, which supports the repository's weight of 2 — [Yap, Wong & Cats](https://doi.org/10.1007/s11116-023-10420-1). **Conflict:** the slope is about 3.5 times Hörcher et al.'s; the studies differ in city, period and specification.
- `[V]` In a corridor model comparing light rail, heavy rail and BRT, accounting for crowding raises optimal frequency and the number of lines, lowers occupancy and gives more weight to fast modes — [Tirachini, Hensher & Jara-Díaz](https://thredbo-conference-series.org/downloads/Thredbo11_Tirachini_Comparing_operator_and_user_costs_of_light_rail.pdf).
- `[V]` Across about 3,000 bus routes in 19 metropolitan areas, frequency scales with demand ÷ duration to a power between 1/2 (crowding negligible) and 2/3 (most routes overloaded) — [Patwardhan et al. 2026](https://arxiv.org/abs/2609.04520).
- `[V]` A logit-demand line-planning ALNS keeps vehicle capacity inside the evaluation with at most 20 assignment iterations per design — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1). This shows that a capacity-aware inner loop is workable, at a real cost per evaluation.

### Inferences
Three steps, by rising cost:

1. **Report and constrain.** Reject designs whose peak load on any new line exceeds planning capacity, using Deb's rules as for other constraints. This needs one assignment per evaluation. The stored full assignment takes 377 ms in Python (PERFORMANCE.md) and would need a compiled kernel: loads can be accumulated in the same pass that finds the best station pair. Capacity should be applied to the peak hour only.
2. **Price crowding once (no feedback).** Multiply in-vehicle time on each segment by a factor from the table above, using loads from the uncrowded assignment. This is two passes per evaluation and captures most of the welfare signal, though it overstates crowding because riders do not move away.
3. **Equilibrium by successive averages,** for final designs and for the elite set only.

- A simple form for step 2, for use as a central case: 1 + 0.12 per standing passenger/m² plus the probability of standing × 0.27 (Hörcher et al.), with 0.42 per passenger/m² (Yap et al.) as the high case. The choice between them is a sensitivity test, not a settled value.
- Existing overloaded lines matter too. The San Diego Blue Line at 1.27 means that a new line relieving it has a benefit the current model cannot see.
- With crowding in the objective, benefit is no longer guaranteed to rise with added service, because feeder demand can overload a trunk. The CI invariant on monotonicity would need to apply to the uncrowded mode only.

### Gaps
- I did not find a published measurement of how much a *rapid-transit network* design changes when crowding is added to the objective; the evidence is from corridor and frequency models.
- Seats and floor area per car are needed for per-m² multipliers. The configurations hold planning loads only.

## 4. Stochastic path choice (logit, recursive logit) against all-or-nothing

### Takeaway
Moving to logit path choice changes fixed-design costs little (0–8%) and is not a priority for search. The real defect is the missing transfer and access-mode alternatives, which is a demand-model problem more than an assignment one.

### Cited Findings
- `[V]` Logit instead of model-optimal assignment raised passenger cost by 0.4%, averaged over 23 optimally solved instances — [Hansen et al. 2026, exact](https://arxiv.org/abs/2604.18013).
- `[V]` In a real case (Odense, about 1,800 OD pairs), average generalized cost under shortest-path and system-optimal assignment was near-identical. Logit was higher: 76.95 against 71.07 DKK at the lowest subsidy level, and 80.13 against 79.30 at the highest. Demand was held fixed in that comparison — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1).
- `[V]` In the same study the *mode-choice* sensitivity mattered far more. Changing the logit coefficient from 0.02 to 0.10 changed the optimized network from 5 lines and 35 vehicles to 28 lines and 472 vehicles — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1).
- `[S]` A strategy-based recursive logit for transit smart-card data avoids path enumeration by solving two linked systems of equations — [TR-B paper](https://www.sciencedirect.com/science/article/abs/pii/S0191261517300899).
- `[S]` Metro route choice models for London and Santiago include transfers, crowding, map layout and user characteristics besides time — [Raveau et al. 2014](https://www.sciencedirect.com/science/article/abs/pii/S0965856414001347).
- `[R]` Modeled transfers are about 0.01 per trip in San Diego (`outputs/sandiego/tables/networks.csv`) and 0.017 in Washington against about 0.30 observed (METHODS.md §3.4).

### Inferences
- With almost no modeled transfers, the path set per OD pair is nearly always a single direct ride, so the path-choice rule has little to act on. The choice of *access station* is where alternatives exist: up to 32 origin and 32 destination stations per pair, of which one combination is used.
- A cheap improvement is therefore a logsum over the few best access–egress pairs, instead of a strict minimum. It smooths the objective, removes ties and gives consistent user benefits. It must be estimated together with the mode-choice scale, or overlapping stations will create artificial benefit (the red-bus/blue-bus problem).
- Recursive logit requires solving linear systems per destination. I see no case for it inside the search loop.

### Gaps
- No verified share of metro passengers who use the shortest generalized-cost path was found.

## 5. Exact and bounded methods: instance sizes, bounds, code; upper bounds for a logsum objective

### Takeaway
Exact methods prove optimality for about 20–50 nodes or about 100 candidate lines, and get useful bounds somewhat beyond. The present problem (340–880 candidate stations, about a million OD pairs) is out of reach as a full MILP. An instance-specific bound on a restricted line pool is realistic, because station-to-station costs can be precomputed and the benefit function is nearly submodular.

### Cited Findings
**Solved sizes**

| Work | Problem | Size and result | Code |
|---|---|---|---|
| `[V]` [Bucarey et al. 2022](https://arxiv.org/abs/2007.06647) | Choose stations and edges to maximize covered OD demand within budget (no lines, no frequencies) | Seville, 49 nodes/119 edges: optimal in 21–2,244 s. Random 40-node cases all solved within 1 h when cut-set inequalities are added. 60 nodes: average gap after 1 h still 22–46% for coverage maximization, depending on the cuts used. An earlier GRASP was 0.7–7% below optimal on Seville | [Supplementary material](http://github.com/vbucarey/network_design_coverage/) |
| `[V]` [Bertsimas, Ng & Yan 2021](https://mitsloan.mit.edu/shared/ods/documents?PublicationDocumentID=8229) | Column generation for bus lines and 2 frequencies, at most 1 transfer | 233 stops, 2,042 edges, 597 OD pairs; 40 lines generated in 14–33 min | Not found |
| `[V]` [Hartleb et al. 2022](https://repub.eur.nl/pub/135542/ERS-2021-005-LIS.pdf) | Line planning with logit mode choice, shares precomputed per route | 21 stations, 107 pool lines, 174 OD pairs: optimal in under 22 min on average | Not found |
| `[V]` [Hansen et al. 2026](https://arxiv.org/abs/2604.18013) | Lines and up to 19 frequencies, capacity, lost demand | 24–51 stops, 23–129 pool lines, 100–300 OD pairs, 10 h: 27 of 36 instances within a 15% gap at λ = 0.25; the 13 hardest average 28% | Instances from LinTim |
| `[V]` [Jiang, Averbakh & Samaranayake](https://arxiv.org/abs/2311.03327) | Bus allocation to candidate routes, multiple resources | LP rounding with ratio 1 − 1/e; 95–98% of the LP bound with up to 120 buses and nearly 94,000 requests | Not found |

- `[V]` **Correction to the repository's documents.** LITERATURE/SCIENTIFIC_ASSESSMENT describe Bertsimas et al. as obtaining "near-optimal solutions at city scale" and "valid upper bounds". The paper reports ridership and run times for a *restricted* master problem, capped at 20 iterations with a pre-processed (heuristic) pricing step. I found no optimality gap for the Boston case. Its objective is ridership with preset coefficients, not a logit logsum — [author manuscript](https://mitsloan.mit.edu/shared/ods/documents?PublicationDocumentID=8229).
- `[S]` Rapid-transit-specific exact work continues: a branch-and-Benders-cut for one new rapid line plus changes to a slow line, tested on small cases and Seville, improves coverage by at least 5.2% over earlier methods — [TR-B 2026](https://www.sciencedirect.com/science/article/abs/pii/S0191261526001530).
- `[S]` Canca, De-Los-Santos, Laporte and Mesa use adaptive neighborhood search, not exact solution, for realistic rapid transit with line planning; Seville is the test case — [C&OR 2017](https://www.researchgate.net/publication/306322815_An_adaptive_neighborhood_search_metaheuristic_for_the_integrated_railway_rapid_transit_network_design_and_line_planning_problem).
- `[V]` The authors of the most comparable large logit heuristic name lower-bounding techniques as future work; they report no gaps — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1).
- `[V]` LinTim, the open toolbox that supplied those instances, includes a 51-stop Athens metro — [Hansen et al. 2026](https://arxiv.org/abs/2604.18013); documentation `[S]` — [LinTim](https://kluedo.ub.rptu.de/frontdoor/index/index/docId/8355).

**Structure of this repository's objective**

- `[T]` **Nearly submodular.** For 40 random pairs of pool lines in each city, the joint gain exceeded the sum of single gains in 3 of 40 pairs, by at most 0.4%. For 80 pairs of the best 60 San Diego lines, 21% did so, by at most 1.8%; the median pair lost 0.9% and the worst lost 49% to overlap.

### Inferences
**How to get a valid upper bound for the logsum objective**

1. *Per-OD form.* The benefit of an OD pair, ln(1 + e^V)/|β|, is a decreasing function of its best generalized cost and nothing else. For a finite set of candidate itineraries with fixed costs, its value can be computed before optimization. The problem becomes: choose lines, and assign each OD pair to at most one available itinerary, to maximize a *linear* sum. This is the device of Hartleb et al. and needs no linearization of the logit. Its LP relaxation is a valid bound **for that line pool, path set and headway set**.
2. *Size reduction that keeps the bound valid.* Group OD pairs by zone-cluster pair and give each group the most optimistic access and path cost of its members. That over-estimates benefit, so the bound stays valid but loosens. Cutting small OD pairs is not valid unless each is credited with its ceiling value.
3. *Per-line decomposition.* Relax the coupling "one itinerary per OD pair" or the budget with Lagrange multipliers, then solve a knapsack over lines. Any multiplier gives a valid bound.
4. *Submodular bound.* If the function were exactly submodular and monotone, then for any design A: optimum ≤ value(A) + the best knapsack of marginal gains over A. It costs one evaluation per pool line and headway (2,080 in San Diego).

- `[T]` **Trial of method 4 in San Diego** (pool lines × 5 headways, standalone costs, at most 10 lines; costs rounded down to the nearest $20M). Knapsack of single-line gains: $51M at $2B, $97M at $5B, $155M at $10B. The stored best designs reach $64M, $76M and $154M, and my best $5B design reaches $102M. Two readings:
  - Pool-restricted bounds are **not** valid for designs with extended or truncated lines. A bound for the real decision space needs pricing over all feasible paths, that is, a resource-constrained longest-path step as in column generation.
  - The bound is informative about the pool. A design that beats it proves that the pool is too poor.
- The bound is approximate for two more reasons: small supermodular pairs exist (up to 1.8%), and lines that share new track cost less together than apart, which makes standalone costs too high. Call it an "indicative ceiling", not a proof. It is still better than the present "every pool line at 4 min" ceiling.
- Near-submodularity explains why screening lines one at a time works. It is partly an artifact of the missing transfers: a model with realistic transfers (0.3 per trip) would have stronger complementarity, and the knapsack bound would fail more often.
- A restricted master MILP over the union of lines found by all runs ("solve over the elite pool") is a practical compromise: a few hundred columns, HiGHS or CP-SAT as solver, and a proven optimum over that set under aggregated OD pairs. It is untested here.

### Gaps
- I found no published valid upper bound for a rapid transit design problem with a logsum objective at more than about 50 stations.
- I could not read the full text of the Canca et al. papers or the 2026 TR-B paper.

## 6. State-of-the-art heuristics and learning methods: verified numbers and code

### Takeaway
On passenger cost, strong evolutionary search with good operators matches or beats learned policies: a version with a *random* policy set the Mumford2 and Mumford3 records. Learning helps when operator cost matters. None of the published learned metro methods has been shown on a problem like this one, with headways, costs and a logsum objective.

### Cited Findings
- `[V]` Passenger-perspective mean trip time C_p, minutes, lower is better (10-run means for NEA and RC-EA) — [Holliday et al. 2025, Table 3](https://arxiv.org/html/2404.05894):

| Method | Mandl | Mumford0 | Mumford1 | Mumford2 | Mumford3 |
|---|---|---|---|---|---|
| Mumford 2013 | 10.27 | 16.05 | 24.79 | 28.65 | 31.44 |
| John et al. 2014 | 10.25 | 15.40 | 23.91 | 27.02 | 29.50 |
| Ahmed et al. 2019 (hyper-heuristic) | **10.18** | **14.09** | **21.69** | 25.19 | 28.05 |
| Hüsselmann et al. 2024 (NSGA-II) | 10.19 | 14.34 | 21.94 | 25.31 | 28.03 |
| Zervas et al. 2024 | 10.19 | 14.76 | 22.73 | 25.71 | 28.10 |
| NEA (learned policy) | 10.37 | 15.26 | 22.85 | 25.25 | 27.96 |
| RC-EA (random policy) | 10.27 | 14.62 | 22.29 | **24.92** | **27.60** |
| *This repository, best mean (10,000 evaluations)* | 10.28 SA | 15.28 SA | 23.53 greedy | 26.00 greedy | 28.53 greedy |

- `[V]` Reported effort on Mumford3: NEA about 10 h, RC-EA about 6 h, Ahmed et al. 10 h, and more than two days for John et al. and Hüsselmann et al. The 400-iteration setting equals 40,000 evaluated networks — [Holliday et al.](https://arxiv.org/html/2404.05894).
- `[V]` **Reproducibility warning.** Holliday's thesis says the authors could not replicate Ahmed et al.'s record results, despite corresponding with an author; two parameter values were not published — [Holliday 2025, "Caveat for Ahmed et al."](https://arxiv.org/pdf/2502.17758). Gaps quoted against Ahmed et al. on the smaller instances should carry that caveat.
- `[V]` At the operator end (α = 0), the learned policy lowered mean cost by 12% on Mumford2 (0.938 against 1.067) and Mumford3 (0.927 against 1.052); at the passenger end the difference was under 1% — [Holliday et al., Table 2](https://arxiv.org/html/2404.05894).
- `[V]` AlphaTransit couples Monte Carlo tree search with a policy-value network. Service rates are 54.6% and 82.1% on a Bloomington bus benchmark, 2.5% and 11.2% above plain tree search. The authors list limited geography as a limitation — [Poudel et al. 2026](https://arxiv.org/abs/2605.28730).
- `[V]` MetroGNN claims over 30% more satisfied demand than earlier methods on real city data — [Su et al. 2024](https://arxiv.org/abs/2403.09197). The measure is captured OD demand, not user benefit.
- `[V]` Tabular reinforcement learning uses 18 times fewer episodes than deep RL for metro expansion (25,000 against about 448,000). It scored lower than deep RL on most measures and above greedy on all eight. A genetic algorithm still beat it on two of eight — [Michailidis et al. 2026](https://arxiv.org/html/2606.04167v1).
- `[V]` In a logit-demand ALNS, the most valuable components were adding random lines (+2.25% worse without it), frequency local search (+1.60%), shortening lines (+1.24%) and adding lines along a backbone of flows (+0.91%). Two removal operators had no measurable effect. Starting from the existing network ended 1–1.5% better than starting from a greedy construction. Run-to-run deviation was 0.6–1.1% of the objective after 3 h — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1).

**Code**

| Repository | Content | License |
|---|---|---|
| [aholliday/transit_learning](https://github.com/aholliday/transit_learning) | EA, neural EA, training and Mumford evaluation; README puts training at 3–6 h on one GPU | GPL-3.0 |
| [poudel-bibek/AlphaTransit](https://github.com/poudel-bibek/AlphaTransit) | Tree search with network, Bloomington data | MIT |
| [tsinghua-fib-lab/MetroGNN](https://github.com/tsinghua-fib-lab/MetroGNN) | RL metro expansion | Not checked |
| [dimichai/tabular-tndp](https://github.com/dimichai/tabular-tndp) | Tabular RL metro expansion | Not checked |

### Inferences
- Adopt *operators*, not networks. The RC-EA result says that population search with route-construction mutations is enough for the passenger objective. A useful form here: "remove a line, then rebuild it by extending along the best marginal gain per dollar".
- GPL-3.0 code cannot be copied into a project under a permissive license. Compare against it as an external tool.
- RL would have to be retrained for each objective change (hyperpaths, crowding, new demand model), while metaheuristics simply call the new evaluator. That argues against RL until the model is stable.

### Gaps
- I found no public code for Ahmed et al. 2019 or Hüsselmann et al. 2024, and no Mumford results newer than Holliday et al. that beat RC-EA.
- No learned method was found with verified results on capital-budgeted rapid transit with headways and a logit benefit.

## 7. Curing seed variance at small budgets

### Takeaway
The best-supported cure is to stop starting from random designs: screen single lines, start from a good construction at low temperature, pass solutions up the budget ladder, and combine the elite designs of all seeds. Delta evaluation then buys 4–10 times more moves. Machine-learning surrogates are a poor fit while an evaluation costs 20–100 ms.

### Cited Findings
- `[T]` Start quality: see the table in section 1. Screening and warm starts raised San Diego medians by 30–59% at $2B and $5B, and narrowed the interquartile range of screened runs. The effect was 6% at $10B and inconclusive in Washington. Rescaling the temperature alone did nothing in either city.
- `[T]` The best $5B results came from *warm starts* (95.8 and 102.2), the steadiest from *screening* (minimum 59.8 against 37.6 for stored SA). The two are complementary.
- `[V]` Classic evidence: in graph partitioning, starting annealing from a good constructed solution at a very low temperature lost no quality and gave speed-ups of up to 5× — [Johnson et al. 1989](https://faculty.washington.edu/aragon/pubs/annealing-pt1.pdf).
- `[R]` **SA and ALNS temperature scale.** Both accept moves by the change relative to *total* benefit, starting at 5% and ending at 0.05% (`optimize/algorithms.py`). In Washington at $10B the starting temperature is therefore $83M/yr, 1.13 times the gain of the best design ever found; in San Diego it is 0.06–0.14 times. Early Washington search is close to a random walk, and median SA had 56% of the best gain at half the budget against 74% for NSGA-II.
- `[T]` **Fixing that scale alone did not help.** With temperature tied to the incumbent gain (10% falling to 0.2%), Washington $10B SA had a median gain of 50.8 against 54.4 for stored SA on the same 6 seeds, and won 2 of 6. The mis-scaled temperature is worth correcting for clarity, but a random start is the larger problem.
- `[V]` **Path relinking over an elite set.** Iteratively relinking and polishing the elite of a parallel annealer never does worse than polishing the best solution alone. It beat longer annealing and restarts in matched-run-time tests on one benchmark family (15 of 15 wins), and was about equal on another — [Ichikawa 2026](https://arxiv.org/abs/2611.33766). Those problems have very cheap evaluations, so transfer to this setting is an assumption.
- `[S]` Adding relinking to GRASP cut time-to-target in the surveyed cases — [Martí et al., multi-start survey](https://www.uv.es/rmarti/paper/docs/multi4.pdf).
- `[T]` **Delta evaluation potential.** Adding one pool line to the base network changes the generalized cost of a median 3.7% of OD pairs in Washington (maximum 16%) and 9.0% in San Diego (maximum 25%). Everything else is recomputed for nothing.
- `[V]` The Direct Link Network authors make the same point about small plan changes, and leave it as future work — [Aktaş et al. 2024](https://lirias.kuleuven.be/retrieve/b15d4b79-dd3e-4380-8ae2-4e2e2ef413bb).
- `[S]` Surrogates have been used where evaluation is slow: bus-lane allocation with traffic simulation — [Li et al. 2022](https://www.sciencedirect.com/science/article/abs/pii/S0968090X22002480); stop spacing with Walsh functions — [Leprêtre et al. 2020](https://link.springer.com/chapter/10.1007/978-3-030-45715-0_4). I found none on Mandl or Mumford instances.

### Inferences
**Suggested search recipe at about the present cost**

1. Evaluate every pool line alone, once per city and technology. Store the result: it serves all budgets, seeds and algorithms (a one-time cost of about 400–600 evaluations).
2. Improve the top 30–50 lines one by one with extend, truncate and station moves. Add the improved lines to the pool.
3. Build greedy sets by gain and by gain per dollar.
4. Run SA or ALNS from those sets with a starting temperature of about 5–10% of the *incumbent gain*.
5. Go through budgets in increasing order. Start half of the seeds from the best design of the previous budget. Afterwards, also try the reverse: drop lines from larger designs.
6. Pool the best design of every seed and algorithm. Search combinations of their lines (path relinking, or the small MILP of section 5).
7. Report gain, spread over seeds and the indicative ceiling.

- Design of delta evaluation: for a *line addition*, the new cost is min(old cost, best cost through the new line), so only station pairs whose skim value fell matter. Keep the zone × station array of the incumbent and update changed columns. Removals need a full update for pairs that used the line. OD lists sorted by origin zone let whole zones be skipped. The estimate of 4–10× allows for overhead and for moves that touch busy trunks.
- A cheap exact-ish surrogate beats a learned one: evaluate on aggregated OD pairs first (for example the 20% of OD groups with most potential benefit), and confirm only promising moves with the full kernel. Near-submodularity also makes "sum of single gains" a free filter for new combinations.
- Equal-budget comparisons between algorithms stay fair if the screening evaluations are charged to every algorithm, or to none.

### Gaps
- Path relinking, pooled elite search and delta evaluation were not implemented here. Their effect is inferred.
- Published evidence on *seed variance* in transit design at a few thousand evaluations is thin. Most papers use 40,000 evaluations or more.

## 8. Design under uncertainty, the optimizer's curse, and diverse alternatives

### Takeaway
Choosing the best of thousands of noisy estimates guarantees disappointment, even with unbiased estimates. The tool should choose and report designs on average performance over parameter draws, and show planners several good designs that differ. In San Diego such designs exist.

### Cited Findings
- `[V]` Choosing the highest of several unbiased estimates produces expected disappointment: 0.85 standard deviations of estimation error with 3 equal alternatives, 1.03 with 4 and 1.54 with 10. The remedy proposed is Bayesian shrinkage of the estimates — [Smith & Winkler 2006](https://jimsmith.host.dartmouth.edu/wp-content/uploads/2022/04/The_Optimizers_Curse.pdf).
- `[V]` The same selection effect can produce cost overruns and demand shortfalls in transport projects without any bias in the forecasts, and the bias grows with a stricter selection threshold — [Eliasson & Fosgerau 2013](https://mpra.ub.uni-muenchen.de/49744/). This complements the optimism-bias uplift already in the repository.
- `[V]` Robust line planning can be cheap: under a common fleet budget, a design robust to travel-time uncertainty served 39.0% of demand against 39.7% for the deterministic one, and cut late-headway incidence from 52.3% to 6.0% over 500 scenarios — [Adegbindin et al. 2026](https://arxiv.org/abs/2611.37662). Demand was synthetic.
- `[V]` A contextual stochastic transit design model with machine-learned rider choice was solved with CP-SAT for over 6,600 candidate arcs and 38,000 trips in Atlanta — [Guan et al. 2026](https://arxiv.org/abs/2603.00010). I read the abstract and introduction only.
- `[S]` A deterministic and a robust model for metro network *expansion* exist — [Springer 2022](https://link.springer.com/article/10.1007/s11067-022-09584-7).
- `[S]` Modeling to Generate Alternatives comes from land-use planning and is now common in energy planning: accept a small loss and search for designs that are as different as possible — [Brill, Chang & Hopkins 1982](https://doi.org/10.1287/mnsc.28.3.221), [DeCarolis 2011](https://ideas.repec.org/a/eee/eneeco/v33y2011i2p145-152.html). Several search methods have been compared — [method comparison](https://arxiv.org/pdf/2405.17342).
- `[S]` The nearest transit equivalent is a decentralised genetic algorithm whose sub-populations pursue different sub-objectives, giving planners several distinct good networks — [C&OR 2025](https://www.sciencedirect.com/science/article/abs/pii/S0305054825002199).
- `[V]` Two line plans with nearly equal profit "do not need to have any line in common" — [Hartleb et al. 2022](https://repub.eur.nl/pub/135542/ERS-2021-005-LIS.pdf).
- `[T]` The same is true here. Four distinct San Diego $2B designs lie within 10% of the best gain, and their station sets overlap only 30% (median Jaccard index). At $5B the three distinct designs within 10% overlap 78%, so that corridor choice is firmer.

### Inferences
- *Selection under uncertainty.* Keep the top 50–100 distinct designs and evaluate each on the 200 bootstrap coefficient draws, the sensitivity cases and the cost draws. Rank by mean gain, and show the share of draws in which each design is best and its maximum regret. This costs about 10,000–20,000 evaluations per scenario, or a small part of that with aggregated OD pairs. It needs no change to the optimizer.
- *Honest reporting.* Re-estimate the chosen design's gain on draws that were not used to choose it. The drop is a direct measure of the optimizer's curse.
- *Alternatives.* A penalty-based version of MGA fits a metaheuristic: maximize the distance to the designs already chosen (one minus the Jaccard index on stations or segment-km), subject to gain ≥ 95% of the best and the same budget. Return 3–5 designs and mark the segments common to all as "robust corridors". The archives in `runs.parquet` are enough for a first version.
- Full robust or stochastic optimization inside the search is premature. Errors in demand structure (no transit alternative, few transfers) exceed sampling error.

### Gaps
- I found no published application of MGA by name to rapid transit networks.
- The size of the optimizer's curse for these designs was not computed.

## 9. Candidate generation: alignment, stations, bus redesign, frequency and stopping patterns

### Takeaway
Straight Gabriel-graph segments with fixed circuity are acceptable for screening. The published remedy for realism is a corridor or alignment optimizer run *after* line choice, where reported gains over manual designs are modest for metro (about 4–5%). Feeding the bus network back into the model matters more for transfers and crosstown lines than finer geometry.

### Cited Findings
- `[S]` Review of 25 years of alignment optimization for roads, railways and rail transit, including GIS use and solution algorithms — [Song, Schonfeld & Pu 2023](https://doi.org/10.1109/TITS.2023.3235685).
- `[S]` Concurrent optimization of rail transit stations and alignment by genetic algorithm with GIS data assumes that both terminals are given — [Lai & Schonfeld 2016](https://www.semanticscholar.org/paper/Concurrent-Optimization-of-Rail-Transit-Alignments-Lai-Schonfeld/a2ae98c83cec7cbd9a20cf98677d88a142f065fe).
- `[S]` A metro version that adds deep reinforcement learning and headway reports 4.3% higher user net benefit and 4.9% higher operator net benefit than the manual design of a real line — [Wang, Bai, Chen & Schonfeld](https://papers.ssrn.com/sol3/Delivery.cfm/fa6eaa70-b14c-4c91-8a1a-642898a09b03-MECA.pdf?abstractid=5100791&mirid=1).
- `[S]` For mountain railways, larger savings are claimed: 13.2% of cost with a 3D distance transform, 6.5% with an older 2D version — [3D distance-transform paper, about 2021](https://www.researchgate.net/publication/349540640_Concurrent_Optimization_of_Mountain_Railway_Alignment_and_Station_Locations_With_a_Three-Dimensional_Distance_Transform_Algorithm_Incorporating_a_Perceptual_Search_Strategy). Its station spacing is far from metro conditions.
- `[V]` Generating candidate lines during the search, instead of a fixed pool, is an explicit contribution of the newest large logit-demand study: a pre-defined pool "may limit the quality of the resulting network design" — [Hansen et al. 2026, ALNS](https://arxiv.org/html/2607.13263v1). This matches the pool result in section 1.
- `[V]` A pricing step can find new lines by direction-restricted search: pre-processing the edges by direction cut subproblem time about tenfold, with a 0–2.2% loss in objective at the recommended setting — [Bertsimas et al. 2021](https://mitsloan.mit.edu/shared/ods/documents?PublicationDocumentID=8229).
- `[S]` Corridor-based metro design selects corridors and line placement together to capture demand; the test city is Concepción, Chile — [Gutiérrez-Jarpa et al. 2018](https://www.ing.uc.cl/publicaciones/corridor-based-metro-network-design-with-travel-flow-capture/).
- `[S]` Bus design around a *fixed* metro is active: line counts, routes and frequencies for several bus types — [TR-B 2025](https://www.sciencedirect.com/science/article/abs/pii/S0191261525001353). I found no paper that jointly designs a new metro alignment and the bus network at metropolitan scale.
- `[V]` One exact approach offers 19 frequency options per line, where earlier exact studies used one to four — [Hansen et al. 2026, exact](https://arxiv.org/abs/2604.18013).

### Inferences
- *Cheap realism gains, in order:*
  1. Replace straight segments by least-cost paths on a raster of slope, water, buildings, protected land and existing rights-of-way. These are standard GIS tools and need computing once per segment. Length, class and cost then come from the path.
  2. Check curvature on the smoothed path against a minimum radius for the mode. The present 110° station-angle rule is a crude proxy: it allows turns that fail at short spacing, and it forbids some that are feasible at long spacing.
  3. Shift each station of a *final* design to the best site within about 400 m, and re-evaluate.
- *Pool generation.* Terminal pairs sampled by density and joined by the *fastest* path ignore demand along the way. Add paths found with edge weights reduced by the demand they serve, flow-based backbones, extensions of existing lines, and lines harvested from earlier searches.
- *Bus redesign.* Full joint design would multiply the search space. A workable first step is rule-based: for each rail design, truncate parallel bus routes and add a feeder connection at stations, then let the bus skim enter access cost. This belongs with the demand work on a transit alternative.
- *Stopping patterns.* Express or skip-stop patterns need passing tracks or long headways. At 4–12 min headways on two tracks they give little. Leave them out; station spacing as a decision (the skip-station move) captures most of the trade-off.
- *Frequency.* Once O&M is priced, a frequency-only local search on each incumbent is cheap and has published support (section 6).

### Gaps
- No verified figure was found for how much wrong alignment geometry changes *network* choice, as opposed to the cost of a given line.
- Minimum radius and gradient limits per mode were not collected here.

## 10. Multi-period phasing and construction scheduling

### Takeaway
The published problem is a resource-constrained schedule that maximizes discounted long-run benefit with partial openings. For designs of 1–10 lines, an exact search over build orders is easy and would replace the greedy rule. Interactions are weak, so expect small changes.

### Cited Findings
- `[V]` The stochastic version sequences line construction to maximize discounted long-term profit. Construction durations and demand growth are random; budget and equipment are the limited resources; partial lines may open early. It is solved by an iterated greedy matheuristic, and applied to the full planned Seville metro — [Canca & Laporte, workshop abstract](https://arxiv.org/pdf/2202.13878); full paper `[S]` — [C&OR 2022](https://www.sciencedirect.com/science/article/abs/pii/S030505482100321X).
- `[S]` The earlier deterministic version takes a finished network design as its input — [C&IE 2019](https://www.sciencedirect.com/science/article/abs/pii/S0360835219305340). A related model re-optimizes operations in each period — [EJOR 2021](https://www.sciencedirect.com/science/article/abs/pii/S0377221721001119).
- `[T]` Interactions between line pairs in this model are mostly zero or negative (section 5).

### Inferences
- *Exact order.* With n lines there are 2^n subsets: at most 1,024 evaluations for 10 lines, about 20–100 s. Dynamic programming over subsets then gives the order that maximizes discounted benefit for any budget profile and construction time. It also measures how far greedy is from optimal.
- *Minimum realistic inputs:* annual capital limit, construction time per line as a function of km and alignment class, opening only when a line connects to the network or has a depot, and a discount rate. Splitting each line into 2–3 openable segments raises the subset count, so use DP with precedence constraints or beam search.
- *Feedback into design.* The budget-ladder warm starts of section 7 also produce nested designs ("no-regret first phase"). Comparing the nested $2B → $5B → $10B path with independent optima shows the price of staging. Planners need that figure, and no extra model is required.

### Gaps
- I could not read the result tables of the Canca papers, so no verified figure for the benefit of optimized against greedy sequencing is given.
- Construction durations and spending profiles were outside my scope.
