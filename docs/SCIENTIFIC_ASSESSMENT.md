# Is remetro barking up the right tree?

A field-expert assessment of the approach's scientific currency. The question is whether a
transportation or operations-research professor would see time spent on strictly worse algorithms or
outdated understanding. The assessment draws on the literature review (`LITERATURE_REVIEW.md`) and
on two independent reviews done for v2.0, one of the optimization side and one of the demand side.
Each finding below says what was changed in response, or why it was not.

## Verdict

**Yes, with corrections.** The core idea is legitimate and current: choose rapid-transit lines from
a candidate pool by optimizing a demand-model objective under a capital budget, then compare
algorithms fairly. This is the transit network design problem (TNDP) and its route-set variant
(UTRP), which remain active research areas (Iliopoulou et al. 2019; Hüsselmann et al. 2024;
Holliday, El-Geneidy & Dudek 2025). Nothing in the pipeline relies on a method the field has
abandoned.

Four parts of the original framing, however, would draw immediate criticism. Each has been changed:

| Original framing | Why an expert would object | v2.0 |
|---|---|---|
| Maximize **ridership** | Ridership is a proxy. Welfare economics and U.S. federal practice (FTA CIG, USDOT BCA) value **user benefits** and cost-effectiveness. A ridership objective rewards long, slow detours that collect riders without saving them time. | Primary objective is annual **consumer surplus** from the logit logsum (de Jong et al. 2007), valued at the USDOT value of time. Ridership is kept as an objective-sensitivity run. |
| Compare metaheuristics only against each other | Without standard instances there is no evidence the algorithms are competent; a weak search makes every design conclusion suspect (Sörensen 2015). | The same algorithm code is run on the **Mandl and Mumford UTRP benchmarks** and reported as gaps to the best published solutions. The evaluator reproduces a published Mandl solution exactly (C_p 10.27, 95.4% direct). |
| Report the best design per algorithm | Single-number comparisons ignore the budget–benefit trade-off and say nothing about how far from optimal the designs are. | **Hypervolume** of each Pareto front (Zitzler et al. 2003), plus an **unconstrained ceiling**: the value of a network containing every candidate line. |
| GA / ant colony / annealing as the algorithm set | These are reasonable baselines but not today's strongest general-purpose route-design heuristic. | **ALNS** added (Ropke & Pisinger 2006), the large-neighborhood standard in vehicle routing and increasingly in transit network design. |

## What was checked and found current

* **Pool-based line selection.** Choosing from a pre-generated candidate route pool is standard
  for rapid-transit design; Bertsimas, Ng & Yan (2021) use a pool-based method at city scale. It is not a shortcut the field has moved past.
* **Logit mode choice estimated on observed shares.** This is the core of FTA's STOPS model and of
  every regional travel model. Estimation by maximum likelihood with spatial cross-validation and a
  cluster bootstrap meets current practice.
* **Cumulative-opportunity accessibility with distributional measures** (Palma ratio by population
  group). This remains the standard; v2.0 adds the **sufficiency** view (Martens et al. 2022; Ryan &
  Martens 2023): the share of each group below a minimum access standard.
* **Reference-class capital costs with optimism-bias uplift** (Flyvbjerg) and Monte Carlo
  uncertainty, rather than v1's single street-construction rate.
* **Statistics for algorithm comparison.** Friedman, Holm-corrected Wilcoxon and the Vargha–Delaney
  effect size are the accepted protocol for stochastic optimizers.

## What validation against observed trips revealed

v2.0 adds a test v1 never had: WMATA's observed station-to-station trips (October 2015, recovered
from the Internet Archive), compared on shares with the model's station-to-station demand. Station
pairs were never used in estimation. This test found three things.

1. **Routing is consistent with observed transfer rates.** Assigning the *observed* trips to the model network gives
   about 0.36 transfers per trip, close to the 0.30 implied by NTD boardings ÷ WMATA entries. This does
   not test which line riders choose.
2. **The feeder range was too short.** With a 15 km limit on bus or park-and-ride access to a
   station, outer-suburban commuters had no rail option. A profile likelihood on the ACS data chose
   40 km (`docs/VALIDATION.md`). This change also roughly halved |β_gc|, which raises the
   modeled value of every time saving.
3. **Modeled rail trips are too short.** About 32% of modeled rail trips take under 10 minutes,
   against 12–14% observed; trips over 30 minutes are under-represented. The cause is structural.
   A binary rail/not-rail logit has no level-of-service term for the competing modes. It therefore
   cannot express that walking and buses win short trips while the car's advantage grows with
   distance. Adding linear-distance or short-trip terms did not fix it. Forcing the observed
   distribution into estimation conflicts with the ACS shares and distorts the coefficients. So the
   trip-length-calibrated model is carried as a **sensitivity case**, and every design is
   re-evaluated under it, rather than replacing the primary model.

**Direction of the resulting bias:** the objective over-rewards short, central service and
under-rewards long radial lines. The sensitivity case shows whether design rankings survive this.

## What the full run showed

The complete experiment (360 optimization runs, 17 sensitivity cases, 175 benchmark
runs) adds four findings a reviewer would ask about.

1. **The search is competent, though not fully converged.**
   On the standard route-design benchmarks, greedy construction, simulated annealing
   and ALNS come within about 1–14% of the best published solutions using 10,000
   evaluations (greedy 2–9%, simulated annealing 1–13%, ALNS 2–14%).
   On the DC expansions the leading three algorithms are within about 1% of each other
   on total benefit. On added benefit, the third-best median is 13–19% below the best, so
   the choice of algorithm does matter for the gain.
   MMAS and NSGA-II do no better than random search on the benchmarks. v1 put much of
   its effort into the ant colony and the genetic algorithm; the evidence says that
   effort belongs in the demand model instead. This is the clearest answer to "time
   spent on strictly worse algorithms": the population methods are not strictly worse
   on DC, but they are not where the scientific value lies.
2. **A redesign beats Metrorail in every case run.** A network designed from scratch at
   Metrorail's replacement cost gives 6.8% more user benefit, at about $114M/yr lower
   operating cost. The advantage is 5–11% in every sensitivity case. It falls to 3.6%
   when riders can board whichever suitable line comes first, which those cases do not
   cover; the redesign was not re-optimized for that. This is the project's original
   question. The sign of the answer is better supported than its size.
3. **Expansions are ranked more reliably than they are valued.** Design rankings hold
   (Spearman ρ ≥ 0.96 in 15 of 16 cases). User-benefit BCRs are 0.03–0.06. The
   levels can be wrong in either direction. The trip-length-calibrated model raises
   gains by up to 54%, and the model gives the committed Purple Line 7% of MTA's
   ridership forecast, because it under-represents transfers and has no bus
   alternative. But it over-predicts the observed riders of five recently opened
   segments by 18–95% (`VALIDATION.md` §7). The BCRs also leave out every benefit except
   rider time savings, so they should not be read as "rail expansion does not pay."
4. **The best expansion captures a modest share of the available gain.** The $50B
   design achieves 22% of the gain of an unconstrained network containing all 559 pool
   lines; the $10B design achieves 11%. Diminishing returns per dollar are steep after
   the first two or three lines (see the phasing curves).

## Remaining gaps relative to the state of the art

These are documented limitations, not hidden ones. Each is a natural next step.

| Gap | State of the art | Effect on conclusions |
|---|---|---|
| Binary logit without auto/bus level of service | Multinomial or nested logit with skims for every mode (STOPS; MWCOG Gen3 model) | Trip-length bias described above; crosstown lines undervalued (Purple Line at 7% of its forecast) |
| Transfers under-represented (0.017 vs 0.30–0.36 per trip) | Path choice with explicit transfer and access-mode alternatives | Transfer-feeding lines undervalued |
| No common-lines frequency aggregation | Spiess–Florian optimal strategies or frequency-based assignment | Parallel services on shared track add no benefit, so the optimizer has no incentive to interline |
| All-or-nothing, uncapacitated assignment | Capacity-constrained or crowding-aware assignment | Peak v/c is reported but does not feed back into choice |
| Commute demand only, one system-wide scale | Purpose-segmented demand (CTPP 2017–21 flows, household surveys) | Off-peak and non-work patterns are approximated |
| LODES reflects place of work, not days on site | Post-pandemic hybrid-work adjustments (Foote 2025; MWCOG State of the Commute) | The κ scale to FY2025 entries absorbs the level, not the spatial pattern |
| User benefits only in the BCR | Full USDOT BCA: decongestion, emissions, safety, reliability, agglomeration | BCRs leave out these benefits; useful to rank, not to fund |
| Heuristic search, no exact bounds | MILP or column generation with valid upper bounds | The ceiling is a reference value, not a proven bound |
| No learned construction policies | Reinforcement learning or MCTS for line planning (Wei et al. 2020; Alkilane & Lee 2025) | An active research front, not a prerequisite. Holliday et al. report results on the same Mandl/Mumford instances benchmarked here, so a learned policy can later be compared like for like |
| Greedy phasing | Multi-period construction scheduling (Canca et al. 2019) | The phasing curve ignores construction durations and annual budget profiles |

## What was removed as obsolete or invalid

See `AUDIT.md` for the full list. In brief: v1's ridership was population within a buffer, rescaled
so that every network carried the same 350,000 riders, which made design comparison impossible.
Other v1 elements were removed as well:
- the Gini coefficient across stations, a station-level statistic that says nothing about
  people;
- Web Mercator distances;
- every-segment "street" costing.

All are replaced by the behavioral, person-level and sourced methods above.
