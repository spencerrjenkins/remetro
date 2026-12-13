# Internal limitations of the `remetro` model: code audit and diagnostic experiments

**How to read this.** All numbers come from runs on the repo's committed data, made on 2026-12-12 against commit 32a51ba. "Gain" means added user benefit over the do-minimum network, in $M/yr. Scripts are in `S/` = `/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/`, run with `S/run.sh <script> <region>`. They used a copy of `data/processed`, `data/reference`, `outputs` and `configs` through `REMETRO_HOME`, so nothing in the repo was regenerated. That folder is temporary; copy it if the scripts are wanted. Repo paths are relative to the repo root.

**Controls that passed.** (1) My re-evaluation of every saved expansion design reproduces its saved objective to 1e-11. (2) My independent dense skim equals the repo's skim exactly, except on the walk-only pairs described under bugs. (3) The refitted base case reproduces the published β, R² and κ.

**Confidence labels.** High = deterministic and reproduced in two or more regions, or a direct code fact. Medium = one specification or an assumption I had to add. Low = a single run or a weak proxy.

**Likelihood units.** Tract NLL differences are in raw log-likelihood per tract. The model's Pearson dispersion is 36–63, so a raw total should be divided by that before it is read as evidence ("quasi units" below).

## 1. Which limitations matter most, by measured effect size?

### Takeaway
The largest problem is none of the suspects in the brief. It is the **access model**: feeder (bus or park-and-ride) access is far too cheap. The ACS data themselves want its fixed penalties 3–4 times larger, which lifts held-out R² from 0.47 to 0.63 in DC and changes gains by +40–60%. Next come the arbitrary scale κ in San Diego, the missing common-lines pooling in DC and the Bay Area, a rolling-stock costing bug, and an unconverged San Diego search. The published 90% intervals are far narrower than any of these.

### Cited Findings

| Rank | Limitation | Measured effect | Confidence | Script |
|---|---|---|---|---|
| 1 | Feeder access too cheap, so walk-shed riders are under-predicted and 1.6–6 km riders over-predicted in all three regions | Penalties ×4 in DC: CV R² 0.467→0.635; transfers 0.017→0.153 per trip; gains $10B +46%, $25B +42%, $50B +59%. San Diego ×3: CV R² 0.20→0.31, station r 0.29→0.46, $10B gain +43%. Bay Area ×3 (with feeder weight 2.5): CV R² 0.34→0.43, $50B gain +25% | High on direction, medium on the size of the penalty | [S/e13_feeder.py, S/e13_ext.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e13_feeder.py) |
| 2 | User-benefit *level* is not identified by the estimation data | DC feeder weight 1.5→4.0: NLL almost the same (294.9 vs 295.2), but existing-system benefit $1,658M→$4,614M/yr and $10B gain $74M→$143M | High | [S/e13_feeder.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e13_feeder.py) |
| 3 | One κ for all riders (19.4 in San Diego) | Benefit, trips and BCR are exactly proportional to κ. At DC's κ the San Diego metro line would carry 13,000 a day instead of 83,000 (SANDAG: 25,700–29,100) | High (arithmetic) | [S/e4_fleet_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e4_fleet_kappa.py) |
| 4 | No common-lines pooling | Bay Area: 56% of modeled trips would save >0.5 min (mean 5.5), and $10B/$50B gains fall 22%/18%. DC: 33% of trips, and the headline greenfield advantage falls 45% ($113M→$62M, i.e. +6.8%→+3.6%). San Diego: 3% of trips | High on prevalence, medium on gains (designs not re-optimized) | [S/pool.py, S/e14_walkbug.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e14_walkbug.py) |
| 5 | Wait cap and form | Irrelevant in DC (every headway ≤10 min). Bay Area: no cap fits better and moves Caltrain from 1.53× to 0.95×. San Diego: no cap fits worse. San Diego $10B gain ranges $59–210M across forms | High | [S/e1_wait.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e1_wait.py) |
| 6 | **Bug:** new trains costed by running-time share, ignoring headway | Fleet cost of new lines understated 40–48% in San Diego light rail and the Bay Area, 14–15% in DC. San Diego $2B design really costs $2.39B (+19%); Bay Area $10B design +10% | High (code fact) | [S/e4_fleet_kappa.py, S/e6_variants.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e4_fleet_kappa.py) |
| 7 | Choice set is the 32 nearest stations of the *candidate* universe, so the stated 25–40 km feeder range is rarely reached | Median effective range 8–9 km in DC and San Diego; DC commuters with a rail option 78%→95% without truncation; DC gains −8/−15/−18% | High | [S/e5_access.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e5_access.py) |
| 8 | Search not converged | San Diego $5B: the $2B design plus one pool line gains $80M, more than the published best of $76M; 2,000 more evaluations reach $87M (+14%) | High for this case | [S/e9_warm.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e9_warm.py) |
| 9 | Reported intervals | They hold κ, costs and structure fixed. The spread across structural cases is 6–20 times as wide as the parametric interval (it includes a deliberately extreme zero-wait case) | High | [S/e7_boot.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e7_boot.py) |

### Inferences
- Items 1, 2 and 7 are one problem: access is a deterministic, driver-speed, universal feeder with an assumed cost. Literature on access-mode choice, park-and-ride and station choice (nested or probabilistic) therefore has the highest value.
- The effects do not all have the same sign, so the published gains are neither upper nor lower bounds (§4).
- The fixes interact. I varied them one at a time and did not test combinations.

### Gaps
- I did no full re-optimization under any corrected specification. Gains under variants are for the *published* designs (§7 tests selection among the saved run designs only).

## 2. Does the 10-minute wait cap explain COASTER (about 5×) and Caltrain (about +50%)?

### Takeaway
**Caltrain: largely yes. COASTER: only in part, and the San Diego data reject the fix.** Removing the cap brings COASTER from 4.9× to 1.9× observed but worsens the ACS fit and held-out R². COASTER is over-predicted mainly because its riders are multiplied by the Trolley-dominated κ of 19.4.

### Cited Findings
Method: transform every headway, rebuild GC, re-estimate β, refit κ, re-validate. Source: [S/e1_wait.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e1_wait.py), `S/e1_wait_<region>.csv`. The formula is in [src/remetro/network/skim.py](../../src/remetro/network/skim.py) (`wait = min(hw / 2.0, w.wait_cap)`).

San Diego (peak headways: Blue Line 7.5 min, other Trolley lines 15, SPRINTER 30, COASTER 60):

| Wait form | β_gc | NLL/tract | CV R² | Station r | COASTER mod/obs | SPRINTER | Trolley | κ | Gain $2B | Gain $10B |
|---|---|---|---|---|---|---|---|---|---|---|
| cap 5 | −0.100 | 64.77 | 0.21 | 0.24 | 5.9 | 2.0 | 1.05 | 19.6 | 36 | 106 |
| **cap 10 (model)** | −0.078 | 64.60 | 0.20 | 0.29 | 4.9 | 1.28 | 1.13 | 19.4 | 64 | 154 |
| cap 20 | −0.063 | 64.67 | 0.18 | 0.37 | 3.3 | 0.87 | 1.22 | 19.1 | 76 | 195 |
| no cap | −0.054 | **64.89** | **0.13** | 0.41 | **1.9** | 1.06 | 1.26 | 19.1 | 81 | 210 |
| 5 min + 25% of the excess | −0.089 | **64.43** | **0.24** | 0.29 | 4.0 | 1.5 | 1.14 | 19.3 | 47 | 147 |
| 10 min + 50% of the excess | −0.066 | 64.57 | 0.25 | 0.36 | 3.0 | 1.1 | 1.21 | 19.2 | 74 | 194 |

Bay Area (CV not run for these cases):

| Wait form | NLL/tract | R² | Station r | Caltrain | BART | VTA | Gain $10B | Gain $50B |
|---|---|---|---|---|---|---|---|---|
| cap 5 | 239.4 | 0.484 | 0.852 | 1.79 | 1.17 | 0.43 | 32 | 67 |
| **cap 10 (model)** | 239.2 | 0.491 | 0.857 | **1.53** | 1.20 | 0.52 | 79 | 130 |
| cap 15 | 238.6 | 0.506 | 0.867 | 1.11 | 1.26 | 0.75 | 89 | 142 |
| no cap | **238.5** | 0.507 | 0.863 | **0.95** | 1.28 | 0.82 | 91 | 147 |
| 5 + 25% of the excess | 238.7 | 0.503 | 0.864 | 1.40 | 1.23 | 0.55 | 47 | 87 |

- DC: every cap from 5 min to none gives *identical* results, because no Metrorail headway exceeds 10 min. Only a sublinear wait matters there: √headway cuts the $10B gain from $74M to $57M at equal fit — [S/e1_wait_dc.csv](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e1_wait_dc.csv).
- κ barely moves with the wait form (San Diego 19.07–19.63; Bay Area 2.67–2.68; DC 3.03–3.04). The estimator always reproduces the regional ACS share, so κ is just ridership target ÷ ACS rail commuters.
- Implied κ by system, San Diego. Trolley and SPRINTER: 134,000 boardings ÷ 7,225 ACS commuters (lines 12 and 14) ≈ 18.5. COASTER: 2,758 ÷ 1,453 (line 13) ≈ 1.9, or ≈ 4.0 if only the 697 line-13 commuters within 5 km of a COASTER station are counted — [S/e4_fleet_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e4_fleet_kappa.py), [S/e12_mode_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e12_mode_kappa.py), [calibration targets](../../data/reference/sandiego/calibration_targets.yaml).
- In tracts whose nearest rail is the COASTER (<10 km), ACS shows 356 rail commuters of all kinds and the model 646 (1.8×). So COASTER's ~5× is roughly 1.8× commuter over-prediction times a ~2.7× κ mismatch — [S/e12_mode_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e12_mode_kappa.py).
- In the Bay Area the corresponding tracts show 10,469 (ACS) vs 14,965 (model), or 1.43×. That is nearly all of Caltrain's 1.53×, so there it is a commuter-model error and not a κ error — [S/e12_mode_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e12_mode_kappa.py).

### Inferences
- Evidence for dropping the cap: Bay Area +21 quasi units in favor; San Diego −6 against. The partial and square-root forms fit at least as well as the cap in both regions. The data support a *concave* wait (short wait plus partial schedule delay), but cannot fix its parameters.
- **Gains are very sensitive to the wait form** even where fit is not. Across San Diego forms with NLL within 0.5%, the $10B gain runs from $59M (zero wait) to $210M, and the $2B "frequency" design from $9M to $81M. Frequency-driven designs rest on an unestimated parameter. Stated-preference or smart-card evidence on wait perception is worth importing.
- A per-mode κ or constant is needed for COASTER in any case.

### Gaps
- ACS line 13 also catches Amtrak and Metrolink riders and Trolley riders who misreport. 462 of the 1,453 live more than 10 km from a COASTER station, so implied κ for COASTER is only known to be roughly 2–8.
- COASTER station values are scaled from an FY2023 sample, not counts ([README](../../data/reference/sandiego/README_station_data.md)).

## 3. Natural backtests on recently opened segments

### Takeaway
With the corridor's tracts held out of estimation and the segment removed from the network, the model **over-predicts** all four outward extensions: 1.4× for BART Berryessa, 1.5× for the Silver Line (both phases), 1.6× for Phase 2 alone, and 2.0× for Mid-Coast. It is about right for the one infill station (1.2×). Station-level errors inside a segment are much larger (0.2× to 10×). This contradicts "lower bound" for this class of project.

### Cited Findings
Source: [S/e3_backtest.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e3_backtest.py), `S/e3_<region>.csv`.
- **Method A (in sample):** published β and κ, estimated on data that include the segment.
- **Method B (spatially held out):** remove the stations; drop from estimation every tract near the segment (8 km; 3 km for the infill station) or whose predicted share falls >5% when it is removed; re-estimate β on the cut network; fit κ to the *rest* of the system; add the segment back and predict.

| Segment | Observed weekday entries/boardings | A: in sample | B: held out | B ÷ observed | B ÷ observed, rescaled* | Tracts dropped |
|---|---|---|---|---|---|---|
| San Diego Mid-Coast, 9 stations (Nov 2021) | 11,570 | 20,420 | 22,570 | **1.95** | 1.79 | 298 of 774 |
| WMATA Silver Line Phase 2, 6 stations (Nov 2022) | 8,481 | 12,250 | 13,810 | **1.63** | 1.84 | 143 |
| … same without Dulles Airport | 6,108 | 11,090 | 12,530 | **2.05** | 2.32 | 143 |
| WMATA Silver Phases 1+2, 11 stations | 17,700 | 24,180 | 27,240 | **1.54** | 1.74 | 249 |
| BART Milpitas + Berryessa (Jun 2020) | 2,729 | 3,704 | 3,876 | **1.42** | n/a | 208 |
| WMATA Potomac Yard infill (May 2023) | 1,960 | 2,328 | 2,317 | **1.18** | 1.34 | 26 |

\*Station counts and the κ target do not sum to the same total. WMATA portal entries sum to 495,724 against the 438,000 target; San Diego station counts to 125,135 against 136,733. The rescaled column removes that difference.

- Within Mid-Coast the pattern is wrong, not just the level. Held-out model ÷ observed: Balboa 7,563/1,308, Clairemont 3,283/314, Tecolote 2,817/502, but UCSD Central 1,230/3,177, UTC 879/1,970, VA Medical Center 131/815.
- Dulles is under-predicted (1,339/2,373); the five non-airport Phase 2 stations over (12,530/6,108).
- Corridor tracts, ACS vs held-out model rail commuters: Silver Phase 2 3,961 vs 5,813; Mid-Coast 2,293 vs 3,031; BART 3,185 vs 4,585. So the over-prediction is already in the commuter model.
- The infill station: adding Potomac Yard gives **−359** system trips, because through riders lose the 45 s stop time I assumed and few new riders are gained.
- VALIDATION.md §7 compares new lines only with *forecasts* (Purple Line 7%, BART Silicon Valley II 26%). It contains no observed-outcome test, though the observed data were already in `data/reference`.

### Inferences
- This is the strongest external evidence available on incremental predictions, and it points the opposite way from the Purple Line comparison. One reading fits both: the model over-values outer, park-and-ride-like stations and under-values transfer-fed crosstown lines.
- Making feeder access costlier improves Mid-Coast (A ratio 1.62→1.33 at ×3, 1.20 at ×4) but **not** Silver Phase 2 (2.06→2.35 at ×3). Reston–Ashburn needs something else, such as parking supply, hybrid work or ramp-up — [S/e13_feeder.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e13_feeder.py).

### Gaps
- **Not a true forecast test.** β and κ come from ACS 2020–24, LODES 2024 and FY2025 ridership, all of them partly or wholly post-opening, and land use is today's. A real test needs pre-opening LODES, ACS and ridership (for example 2017–19), which is not in `data/processed`. Part of the method-B error could be post-pandemic suppression of outer suburban commuting.
- Only segment entries are observed. *Net new* system trips (predicted: +29,700 Mid-Coast, +15,600 Silver 2, +6,800 BART) cannot be checked here.
- Five segments, two of them nested. Ramp-up is not modeled.

## 4. Is "lower bound" defensible, given about 3× SANDAG's forecast in San Diego?

### Takeaway
No. The bias is **unsigned and depends on the type of line and on κ**. "Benefits exclude decongestion and similar terms" is a fair statement about *scope*, but it does not make ridership or user benefit a lower bound.

### Cited Findings
- The claim: "Added ridership and added user benefit for every expansion are best read as lower bounds" — [docs/VALIDATION.md §7](../../docs/VALIDATION.md). README repeats it: "benefit levels are lower bounds". San Diego's page says the opposite: the gains "cannot be trusted" — [docs/regions/sandiego.md](../../docs/regions/sandiego.md).
- Model ÷ external evidence:

| Project | Model ÷ reference | Reference type |
|---|---|---|
| Purple Line, MD | 0.07 (5,032 / 74,160) | 2040 forecast |
| BART Silicon Valley II | 0.26 (3,700 / 14,200) | FTA current-year forecast |
| Potomac Yard infill | 1.2–1.3 | observed |
| BART Berryessa | 1.4 | observed |
| Silver Phase 2 | 1.6–1.8 | observed |
| Mid-Coast | 1.8–2.0 | observed |
| San Diego metro line vs SANDAG Purple Line | 2.9–3.2 (83,306 / 25,700–29,100) | 2029 forecast |

- κ flips the sign. The San Diego line is 4,301 modeled commuters × 19.37. With DC's κ (3.04) it would be 13,100, or **0.45–0.5×** SANDAG. DC's Purple Line is 1,658 commuters × 3.04; with San Diego's κ it would be 32,000 — arithmetic on [outputs/sandiego/evaluation/expansion_metro_10B.json](../../outputs/sandiego/evaluation/expansion_metro_10B.json), [outputs/dc/evaluation/wmata_purple.json](../../outputs/dc/evaluation/wmata_purple.json).
- Corrections that *lower* gains: full choice set (DC −8 to −18%, Bay Area $50B −8%), pooling (Bay Area −7 to −22%), concave wait (San Diego $2B −27%, Bay Area $10B −41%), correct fleet cost. Corrections that *raise* them: feeder penalties (DC +42–59% at ×4), no cap in San Diego (+27–67%), pooling on DC $10B (+16%), steeper feeder cost on committed lines (Purple Line benefit 5→12, Bay Area committed projects 8→31).

### Inferences
- Defensible wording: "BCRs count rider time savings only. Ridership has been over-predicted 1.4–2× on recent outward extensions and is far below agency forecasts for transfer-fed crosstown lines."
- The DC statement about transfer-fed lines still holds in direction. Increasing the feeder penalty ×4 recovers about half the observed transfer rate (0.153 vs 0.30) and more than doubles the Purple Line's benefit. I did not compute its boardings under ×4.

### Gaps
- Agency forecasts are themselves uncertain and often high. They are weaker evidence than the observed counts.
- San Diego's metro and SANDAG's line differ in alignment and length (27 vs about 35 km).

## 5. κ and the value of time

### Takeaway
User benefit, trips and BCR are exactly linear in κ and in the value of time (elasticity 1), so rankings inside a region never change while levels and cross-region comparisons do. In San Diego at least 90% of the valued benefit belongs to trips that the model never observed.

### Cited Findings
- Code: `surplus_hours = logsum × κ / |β_gc| / 60`, then × $20.10 × 300 days — [src/remetro/model.py](../../src/remetro/model.py) `objective_fast`, [src/remetro/evaluate.py](../../src/remetro/evaluate.py).
- If each rail commuter made two commute trips every weekday, commuting would be at most 2/κ of the trips: **66%** in DC, **75%** in the Bay Area, **10%** in San Diego. Everything else inherits the commute pattern, the commute elasticity and the commuting value of time.
- κ also distorts plausibility. In San Diego 13% of modeled trips today, and 26% with the $10B design, are on OD pairs with more than 2 rail trips *per worker* per day; 9% of the latter exceed 4. DC 5–6% (>2) and 0% (>4) — [S/e4_fleet_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e4_fleet_kappa.py).
- κ candidates from sourced alternatives: DC 3.04 (FY2025) vs 4.23 (FY2019); Bay Area 2.68 vs 5.59; San Diego 19.4 vs 18.0 — [sensitivity.csv](../../outputs/bayarea/validation/sensitivity.csv). San Ysidro's ~13,500 border boardings alone are 10% of San Diego's target.
- Average modeled benefit per trip: San Diego $4.4, Bay Area $8.6, DC $12.6. This is driven by 1/|β_gc| — outputs/*/evaluation/*.json.
- 1/|β_gc| matters more than the value of time. Across access specifications with nearly equal ACS likelihood, DC's existing-system benefit ranges from $1.47B to $4.6B a year (§1).

### Inferences
- The value-of-time choice is a second-order issue. The two multipliers that matter are κ and 1/|β_gc|, and neither is pinned down by the ACS.
- Cross-region BCR comparisons ("Expansion returns look like Washington's"; San Diego BCR 0.27 vs DC 0.055) compare multipliers as much as projects. San Diego's $2B BCR at κ = 3.0 would be 0.04.

### Gaps
- No non-commute OD data are in the repo, so I could not test whether non-commute trips follow the commute pattern. The station residuals (§9) suggest they do not.

## 6. All-or-nothing assignment without common-lines pooling

### Takeaway
Large in the Bay Area (BART lines every 20 min share the Transbay trunk), moderate in DC, negligible in San Diego. It cuts both ways: existing trunks are undervalued, and so is the *do-minimum*, which inflates designs whose gain is extra frequency. **DC's headline greenfield advantage loses 45%.**

### Cited Findings
Method: for each station pair served directly by several lines, the best set of lines is boarded at combined frequency (wait = 0.5/ΣF, capped at 10; frequency-weighted ride time). Other legs, transfers and walk links are as in the repo. β and κ are held at published values in the first table. Source: [S/pool.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/pool.py), [S/e14_walkbug.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e14_walkbug.py).

| Region | Trips saving >0.5 min | Mean saving among them (GC min) | Mean over all trips | Existing-system benefit | Change in gain from pooling |
|---|---|---|---|---|---|
| San Diego | 3% | 3.1 | 0.09 | +0.8% | $2B +7%, $10B +2%, metro $20B +4% |
| DC | 33% | 4.0 | 1.30 | +3.6% | $10B **+16%**, $25B +1%, $50B +2%, Purple −9%, **greenfield −45%** ($112.9M→$61.8M) |
| Bay Area | **56%** | 5.5 | 3.10 | **+13.5%** | $10B **−22%**, $25B −7%, $50B **−18%**, committed +34%, greenfield −30% |

- Re-estimating β and κ with pooling leaves the ACS fit unchanged (DC 294.9; Bay Area 239.2→239.3) and gives similar signs: Bay Area gains −29/−15/−26%, DC +13/−2/0% — [S/e6_variants.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e6_variants.py). So the ACS cannot detect pooling; it has to be imposed on theory.
- docs/VALIDATION.md §7 shows the symptom (Orange 17k vs Silver 99k boardings on shared track). SCIENTIFIC_ASSESSMENT.md says the effect is that "parallel services on shared track add no benefit, so the optimizer has no incentive to interline". The larger consequence, that the baseline is undervalued and extra-frequency designs overvalued, is not documented.
- dc.md and SCIENTIFIC_ASSESSMENT.md state that the greenfield advantage is "5–11% in every sensitivity case". With pooling it is +3.6%, outside that range.

### Inferences
- This is the best-supported *structural* fix for DC and the Bay Area. It is cheap (direct-pair pooling needs one extra dense pass per network), and there is standard theory for it (optimal strategies, frequency-based assignment).

### Gaps
- My version pools direct legs only. It ignores hyperpaths whose lines need different onward transfers, so prevalence is understated. It also assumes independent or evenly spaced arrivals.
- The greenfield design was optimized *without* pooling. A design optimized with it would recover some of the loss.

## 7. Optimizer convergence, selection and robustness of designs

### Takeaway
Search noise is large relative to gains, though it is hidden by reporting totals. Larger budgets do beat smaller ones in best values everywhere, but San Diego's $5B design is demonstrably sub-optimal. Near-best designs share few kilometres, with exceptions. Choosing among the saved designs under a *different* model specification costs little (usually 0%, at most 14%), so a classic winner's curse is **not** the main risk. Unconverged search and mis-costed fleet are.

### Cited Findings
Source: [S/e2_opt.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e2_opt.py), [S/e9_warm.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e9_warm.py), [S/e6_variants.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e6_variants.py). 84 runs per scenario (7 algorithms × 12 seeds, 2,000 evaluations).

| Scenario | Best gain | Median gain, best algorithm | Best ÷ median | Seed CV (best algorithm) | Edge overlap of top 12 designs, new-build km (Jaccard) | New-build km in ≥75% of top 12 / best design's km |
|---|---|---|---|---|---|---|
| SD $2B | 64 | 38 | **+68%** | 0.21 | 0.37 | 0 / 7 |
| SD $5B | 76 | 55 | +37% | 0.27 | 0.26 | 0 / 21 |
| SD $10B | 154 | 134 | +15% | 0.13 | 0.67 | 29 / 32 |
| SD metro $10B | 106 | 95 | +12% | 0.14 | **0.88** | 27 / 27 |
| SD metro $20B | 186 | 162 | +15% | 0.07 | 0.45 | 31 / 53 |
| DC $10B | 74 | 57 | +30% | 0.10 | 0.36 | 12 / 24 |
| DC $25B | 118 | 100 | +18% | 0.10 | 0.40 | 20 / 52 |
| DC $50B | 160 | 142 | +13% | 0.07 | 0.22 | 26 / 98 |
| BA $10B | 79 | 59 | +35% | 0.14 | 0.17 | 5 / 25 |
| BA $25B | 97 | 82 | +18% | 0.11 | 0.19 | 7 / 37 |
| BA $50B | 130 | 114 | +14% | 0.09 | 0.22 | 8 / 99 |

- **Budget monotonicity.** Best-of-all-runs rises with budget in every region. Single runs often do not: the best $2B San Diego design beats **94%** of all $5B runs; best Bay Area $10B beats 73% of $25B runs; best DC $25B beats 45% of $50B runs.
- **Smaller design plus more search** (gain; 2,000 evaluations per seed):

| Step | Small best | + best sampled line | After 2,000 evaluations | Published larger best |
|---|---|---|---|---|
| SD $2B→$5B | 64 | **80** (3 of 3 seeds) | **87, 85, 83** | 76 |
| SD $5B→$10B | 76 | 94, 113 | 107, 120 | 154 |
| SD metro $10B→$20B | 106 | 149, 149 | 150, 158 | 186 |
| DC $10B→$25B | 74 | 92, 96 | 105, 96 | 118 |
| DC $25B→$50B | 118 | 145, 140 | 159, **163** | 160 |

- One cold simulated-annealing run of 10,000 evaluations on San Diego $5B (seed 11) reached 62, against 44 for the same seed at 2,000 and 76 for the best of 84. Five times the budget is still short (single run, low confidence).
- In 9 of 14 scenarios the best algorithm's last improvement came at a median of 1,790 or more of its 2,000 evaluations, so it was still improving when stopped.
- **The "within 1%" claim uses the wrong denominator.** VALIDATION.md §9 and SCIENTIFIC_ASSESSMENT.md say DC's leading three algorithms are within 1% of each other. That is a share of total benefit including the $1,663M existing system. As a share of the *gain* the third-best median is 12% below the best at $10B, 4% at $25B and 12% at $50B.
- **Objective sensitivity runs are weaker searches, not a different optimum.** In San Diego's $2B, $5B, $20B and greenfield scenarios, and in DC's, the benefit-seeking runs found *more* trips than the trips-seeking runs (documented for San Diego, not for DC). Conversely the Bay Area $25B trips-seeking design has a higher benefit (936.6 vs 931.3).
- **Selection across specifications.** (The 35 pairs leave out the two wait variants in DC, which change nothing.) I re-scored every distinct saved design under pooling, no wait cap, the concave wait and the full choice set, re-estimating β and κ each time. The published design remained first in 25 of 35 scenario–variant pairs and lost at most 14% to the best alternative (Bay Area $50B with pooling, rank 22 of 84). Rank correlation over all runs is 0.76–1.0, but among the top 20 it falls as low as 0.4 in DC and the Bay Area, and to 0.10 for San Diego metro $20B without the cap.

### Inferences
- Robust *corridors*: San Diego metro $10B and light rail $10B (the Chula Vista–Kearny Mesa spine). Partly robust: DC $10B–$25B, where about 60% of the best design's new track recurs in at least half of the top 12. Not robust: San Diego $2B/$5B (0%), DC $50B (29%) and most Bay Area new track (17–53%).
- Cheap improvements: warm-start each budget from the smaller budget's best design, add a "best of the whole pool" insertion step, report convergence on gains, and publish corridor selection frequency instead of one design.

### Gaps
- No exact bound was computed, so the true optimality gap is unknown.
- Jaccard overlap is by exact edges. Parallel alignments in the same corridor count as different, so corridor-level robustness is understated.

## 8. Parameter uncertainty and paired comparisons

### Takeaway
The reported 90% interval covers only sampling error in β. It excludes κ, costs and structure, and it is stated for *levels*. The κ calibration would remove most of that level uncertainty, so the interval is too wide for levels and irrelevant for gains. Paired, the budget ordering holds in every draw.

### Cited Findings
Source: [S/e7_boot.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e7_boot.py); code [src/remetro/evaluate.py](../../src/remetro/evaluate.py) (`weekday_trips_ci90` uses a fixed `params.scale_trips`).
- The *existing* network gets an interval of 419–456k in DC, 305–331k in the Bay Area and 121–152k in San Diego, even though κ is defined so that it equals the target exactly. Refitting κ in each draw collapses these to a point.

| Network | Reported 90% CI, trips (k) | κ refitted per draw | Added trips (k), paired | Gain, paired 90% CI | Range of gain across the structural cases tested |
|---|---|---|---|---|---|
| DC $10B | 438–477 | 455.5–460.9 | 16.2–21.2 | 71–77 | 48–107 |
| DC $50B | 460–502 | 477–486 | 37–47 | 151–172 | 132–256 |
| BA $10B | 332–360 | 345–352 | 23–29 | 77–82 | 10–94 |
| BA $50B | 349–379 | 362–372 | 39–49 | 128–134 | 33–162 |
| SD LRT $2B | 162–207 | 175–191 | 39–55 | 61–68 | 9–81 |
| SD LRT $10B | 205–285 | 220–272 | 83–135 | 141–163 | 59–241 |
| SD metro $10B | 183–241 | 194–228 | 57–92 | 96–112 | 45–155 |

(Structural range = wait forms including the zero-wait extreme, feeder penalty up to ×4 at feeder weight 1.5, or ×3 at weight up to 2.5, full choice set and pooling. All are re-estimated except one fixed-parameter pooling case. It is a spread of cases, not a probability interval.)

- Paired draws (200, κ refitted): P(larger budget beats smaller) = 1.00 for every pair in DC and the Bay Area. In San Diego LRT $10B beats metro $10B in 100% of draws and $5B beats $2B in 100%.
- BCR with the cost model's own P50/P80 spread added independently: DC $10B 0.055 → 0.044–0.070 (β only: 0.053–0.057); DC $50B 0.035 → 0.021–0.057; San Diego LRT $10B 0.19 → 0.12–0.29. Cost uncertainty is about 6–7 times β uncertainty in the BCR and is not propagated to it in the repo. The +45% optimism uplift is not included either.

### Inferences
- "Design A beats B in every bootstrap draw" is true but uninformative: the draws share every structural assumption. An ensemble over access, wait, pooling and κ specifications would be far more honest than a wider bootstrap.
- Light rail over metro at $10B in San Diego survives the cases I ran, including correct fleet cost (light rail is then 4.5% over budget). The gap narrows to $139M vs $106M if only saved designs that fit the corrected budget are allowed.

### Gaps
- Cost draws were approximated as lognormal from the saved P50 and P80 and taken as independent between designs, although in truth they share unit costs. I therefore do not report paired BCR probabilities.

## 9. Spatial structure of residuals and omitted variables

### Takeaway
The dominant residual is **distance to the station**, and it has the same shape in all three regions. (VALIDATION.md §6 notes over-predicted park-and-ride stations in DC and blames unseen parking supply, but does not quantify the pattern or test the penalties.) After that come bus use and walking. Universities do not show up statistically; airports and tourist stations do. San Diego's ACS target is noisy enough that its R² ceiling is only about 0.6.

### Cited Findings
Source: [S/e8_resid.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e8_resid.py), `S/out_e8.txt`.

Model ÷ ACS rail commuters by distance from tract centroid to nearest station:

| Region | 0–0.4 km | 0.4–0.8 | 0.8–1.6 | 1.6–3 | 3–6 | 6–12 | >12 |
|---|---|---|---|---|---|---|---|
| San Diego | **0.51** | 0.73 | 1.29 | 1.34 | 1.21 | 0.75 | 0.25 |
| DC | **0.73** | 0.80 | 1.03 | 1.31 | **1.41** | 1.16 | 0.50 |
| Bay Area | **0.73** | 0.80 | 1.05 | **1.41** | 1.05 | 0.70 | 0.26 |

- Feeder-penalty profile (β re-estimated, κ refitted; feeder in-vehicle weight 1.5) — [S/e13_feeder.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e13_feeder.py), [S/e13_ext.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e13_ext.py):

| DC: penalty (home/work, min) | CV NLL | CV R² | Transfers/trip | Within 0.8 km, mod/ACS | Gain $10B/$25B/$50B |
|---|---|---|---|---|---|
| ×1 (12/18, model) | 300.2 | 0.467 | 0.017 | 0.78 | 74/118/160 |
| ×2 | 297.7 | 0.546 | 0.080 | 0.82 | 76/119/177 |
| ×3 | 294.9 | 0.623 | 0.124 | 0.89 | 92/137/220 |
| **×4** | **294.0** | **0.635** | 0.153 | 0.92 | 107/167/256 |
| ×6 | 294.1 | 0.616 | 0.188 | 0.93 | 151/233/373 |
| ×9 | 295.9 | 0.560 | 0.210 | 0.91 | 223/343/571 |

San Diego has the same interior optimum: CV NLL 65.22 (×1), 64.01 (×3), **63.96 (×4)**, 64.55 (×6). Station r rises from 0.29 to 0.53 at ×4. The repo's sensitivity test covers only ×0.5 and ×1.5 and finds gains moving by only −2% to +5% in DC, because the range is too narrow to reach the better-fitting values.

- Tract residuals are clustered: Moran's I (8 neighbors) 0.26 in DC, 0.39 in the Bay Area (both p = 0.002, the minimum possible with 499 permutations), only 0.04 in San Diego.
- Tract residual regressions (observed − predicted share, per SD of the covariate, robust t): log distance to station −2.6 pp in DC (t −10) and −1.3 in the Bay Area (t −7.5); **bus commute share −2.2 pp (t −7.9) and −1.8 (t −7.6)**; walk share −2.0 (t −5.6) and −1.2 (t −5.5); zero-vehicle share +1.0 and +1.5. Bus- and walk-oriented tracts use less rail than predicted, so competing modes matter. R² of these regressions is 0.14–0.20.
- Station errors, ln(observed ÷ modeled):
  - Trolley (64 stations, SD 1.40, Moran 0.35): under-predicted where activity and zero-vehicle households are high and where stations are closely spaced. Downtown stations get almost nothing: Gaslamp and Courthouse at 1% of observed, 12th & Imperial 10%, San Ysidro 6%. Over-predicted at park-and-ride stations: Clairemont 9×, 70th St 7×, Tecolote 5×.
  - WMATA (98, SD 0.59): train frequency (ρ +0.34), bus mode share nearby (+0.25) and zero-vehicle share (+0.25) are associated with under-prediction. Smithsonian 6%, National Airport 14%.
  - BART (50): terminals are under-predicted (median observed ÷ modeled 1.46 vs 0.87 elsewhere). SFO 38%, Oakland Airport 4%, and Millbrae 3%, probably because the model sends riders to the adjacent Caltrain platforms.
  - Caltrain: over-prediction grows with distance from the job center (ρ −0.65). VTA (59): nearby bus share +0.47, and closely spaced stations are under-predicted.
  - University effect: the education-job share near a station is uncorrelated with error (ρ from −0.25 to +0.23, none significant at 5%), though individual campuses are under-predicted (UCSD Central 0.4×, Cal State San Marcos 0.41×).
- ACS sampling noise: variance of a tract's rail count is about 16–21× the count (from the published MOEs). That noise is ~9% of share variance in DC, ~14% in the Bay Area and ~**40% in San Diego**, so the R² attainable is about 0.91, 0.86 and 0.60. San Diego's in-sample 0.27 is thus about 45% of what is possible — [S/e4_fleet_kappa.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e4_fleet_kappa.py).

### Inferences
- The access result is the most actionable finding. The same parameter change improves held-out fit, station fit, transfers and trip geography in DC and San Diego, and held-out fit in the Bay Area, without using any station data.
- A ×4 penalty (48 min at home, 72 at work) is not a plausible waiting time. It is a stand-in for a missing feature: few commuters use a feeder at the *work* end, many have no parking, and access mode is a choice with its own constant. The fix is an explicit access-mode model with separate home and work constants, not simply a bigger number.
- Downtown Trolley errors come from best-station all-or-nothing choice. Probabilistic station choice would address these and Millbrae/Caltrain.

### Gaps
- No parking supply or bus level-of-service data are in the repo, so those hypotheses rest on proxies (ACS bus share). The DC bus-stop layer has no usable coordinates in plain columns and I did not decode it.
- The station regressions are small-sample, many-covariate and exploratory; read signs, not sizes. Penalties at the home and work ends were scaled together.

## 10. Accessibility and equity

### Takeaway
The premise that accessibility is "rail + walk only" is **not what the code does**. It also counts a 25 km/h feeder to and from stations, for everybody, including households without a car. That assumption produces most of the reported access, and *all* of the reported improvement in the Palma ratio in DC and the Bay Area. Bus-only trips are not counted at all.

### Cited Findings
Source: [S/e10_equity.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e10_equity.py), `S/e10_<region>.csv`; code [evaluate.py](../../src/remetro/evaluate.py) `door_to_door_time` uses the full access tables.

| 45-minute job access | DC today+Purple | DC $50B | BA committed | BA $50B | SD today | SD $10B |
|---|---|---|---|---|---|---|
| Residents below 100k jobs, as published | 35.9% | 24.1% | 44.7% | 38.3% | 63.0% | 57.8% |
| … with walk access only | 72.7% | 65.9% | 81.1% | 75.6% | 92.4% | 88.5% |
| Low-income residents below, as published | 26.3% | 16.8% | 40.9% | 35.0% | 55.7% | 50.9% |
| … walk access only | 68.4% | 59.4% | 77.7% | 71.9% | 90.5% | 84.9% |
| Zero-vehicle households, mean jobs, published | 767k | 837k | 481k | 547k | 161k | 213k |
| … walk access only | 403k | 453k | 265k | 304k | 50k | 58k |
| Palma ratio, published | 33.4 | **14.4** | 34.1 | **26.5** | 21.8 | 26.4 |
| … walk access only | 126.5 | **132.3** | 70.4 | **75.7** | 25.1 | 32.8 |

- With walk-only access the Palma ratio *worsens* in DC and the Bay Area, where the published figures show a large improvement.
- Who is left out. ACS commuters by bus vs rail (design area): DC 80,826 vs 127,923; Bay Area 116,143 vs 111,463; San Diego **22,544 vs 8,678**. The poorest quartile of tracts holds 49% of bus commuters but 26% of rail commuters in DC, 36% vs 29% in the Bay Area and 57% vs 46% in San Diego.
- Low-wage workers are 8.6% of DC commuters but 3.7% of modeled rail commuters (Bay Area 8.8% vs 4.3%; San Diego 10.2% vs 8.7%).

### Inferences
- The feeder stands for "bus or park-and-ride", so one is crediting zero-vehicle households with car-like access while ignoring the bus network that serves them. The *level* of access for low-income groups is probably overstated near stations' park-and-ride sheds and understated where buses run. The *change* from new rail is overstated wherever it duplicates a bus.
- A feed-based transit router (GTFS bus + rail) is the clear fix, and bus GTFS is public for all three regions.
- Benefits use a single value of time, so there is no income bias in valuation. But κ spreads non-commute trips by commute geography, and non-commute riders are likely to be poorer than commuters (inference, not tested).

### Gaps
- Observed low-income rail use was not compared with the model, because B08301 has no income split. I did not build a bus network.

## 11. Bugs, and documentation the code contradicts

### Takeaway
One bug changes published results (rolling stock). A second affects user-sketched lines only, and a third is real but harmless. Several documentation claims are wrong or misleading.

### Cited Findings
1. **Rolling stock of new lines ignores their headway** (High). `_fleet_capex` multiplies *all* cars by the new lines' share of one-way running time (`_new_line_fraction`) — [src/remetro/cost.py](../../src/remetro/cost.py). docs/METHODS.md §6 says trains = Σ⌈cycle×1.10/headway⌉ per line. A new light-rail line in San Diego at a 4-min headway needs 13 trains ($276M); the code charges $124M. At 12 min the two agree ($106M) — [S/e11_bugs.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e11_bugs.py).
   - Effect on published designs' fleet cost (code → correct, $M): SD $2B 521→935; SD $5B 353→680; SD $10B 609→1,062; DC $10B 1,326→1,546; BA $10B 1,362→2,513; BA $50B 2,593→4,472. Metro designs in San Diego are unaffected (no existing heavy rail).
   - Over budget once corrected: SD $2B **+19.5%**, SD $5B +4.9%, SD $10B +4.5%, BA $10B +10.2%, BA $25B +3.5%, BA $50B +3.8%, DC $10B +2.1%, DC $25B +0.7%.
   - 61–76% of all saved San Diego light-rail run designs, 55–61% in the Bay Area and 27–35% in DC exceed their budget. The best saved $2B design that still fits gains $38M instead of $64M. This is a floor, because nothing was re-optimized.
   - BCR effect is small: SD $2B 0.271→0.240; others ≤6%.
   - It is an optimizer exploit: nearly every new San Diego line runs at 4 min, the shortest allowed. "The $2B plan returns the most per dollar" survives on BCR (0.24 vs 0.18) but the plan does not cost $2B.
2. **Off-graph hops are free to build** (High). `CostModel.edges_of` drops segments that are not in the candidate graph, while `Universe.seg_minutes` gives them a run time "e.g. user-drawn". A 30-km hop in San Diego is costed at $0 civil works, $124M of trains — [S/e11_bugs.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e11_bugs.py). It affects `remetro evaluate-network`; optimized designs use graph edges only.
3. **A pure walk can count as a rail trip** (High, negligible). A rider may board (pay the wait), then immediately take a transfer link without riding. The docs and the code comment in `skim.py` say this cannot happen. It involves 2 station pairs in DC, 264 in San Diego and 2,592 in the Bay Area, but ≤0.4% of trips and ≤0.2% of expansion gains (1.9% of the Purple Line's) — [S/e14_walkbug.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e14_walkbug.py).
4. **The feeder range is not what the docs say** (High). METHODS §3.4 does say that 32 stations "within 40 km" are stored, but they are the nearest of *all* candidates, built or not. The flow-weighted median distance to the 32nd is 9.1 km in DC and 8.6 km in San Diego (13.8 km in the Bay Area). DC zones hold on average 5.3 of the 72 existing stations within 40 km — [S/e5_access.py](/private/tmp/claude-502/-Users-spencerrjenkins-Documents-dataannotation-byop/004df9b3-fc7f-4026-a05e-a8d588f8948c/scratchpad/diag/e5_access.py).
   - Consequences: (a) adding unbuilt candidates to the universe changes ridership on the existing network; (b) San Diego's 25, 40 and 60 km sensitivity cases are numerically the *same model* (CV NLL 65.2192, 65.2191, 65.2193), so they are not evidence of robustness — [feeder_profile.csv](../../outputs/sandiego/validation/feeder_profile.csv); (c) the DC feeder-range profile is confounded with truncation.
   - With all stations in range: DC NLL 294.9→282.4 (about 310 quasi units, the largest likelihood gain found), CV NLL 300.2→287.8, commuters with a rail option 78%→95%. But CV R² is flat (0.467→0.463), transfers fall further (0.017→0.004), and gains change −8/−15/−18%. The Bay Area fit is unchanged (239.2→239.0) and its existing benefit falls 12%. San Diego: CV NLL 65.2→63.5 but CV R² 0.20→0.15, gains +2% to −16%.
   - So removing the truncation alone makes the transfer problem *worse*. It must go together with costlier feeder access or probabilistic station choice.
5. `zone_to_station_arg` stores the chosen access slot in an `int8`, so `access.k_active` above 127 crashes `assign` (OverflowError). Latent: the default is 32.
6. **ALNS is described wrongly.** METHODS §7 lists destroy operators "random line, least benefit, most expensive" and repairs "random, greedy, cheapest feasible". The code has random removal, related removal and shortening, with greedy insertion, random insertion, extension and headway retuning — [algorithms.py](../../src/remetro/optimize/algorithms.py).
7. **"Within 1% of each other"** (leading DC algorithms) is measured on totals; on gains it is 4–12% (§7).
8. **"The network, run times and routing are right"** (VALIDATION §5) rests on one number: 0.36 transfers from 2015 trips vs 0.30 from NTD 2025. It shows routing is *consistent* with transfers, not that line choice is right. The same section shows Orange/Silver splitting 17k/99k.
9. "Every flagged assumption is re-run" (README, Robustness): the sensitivity set has no case for the wait cap, the 32-station choice-set *truncation* (only k = 2), common lines, the feeder in-vehicle weight, or feeder penalties outside ±50%. These are the cases that move results most.
10. The portal station counts sum to 495,724, which is 13% above the 438,000 target that κ is fitted to. Docs compare them without saying so.

### Inferences
- Fix 1 and re-run the optimization before using any San Diego light-rail or Bay Area result. Fixes 2, 3 and 5 are a few lines each.

### Gaps
- I audited choice, skim, candidates (access, alignment), model, evaluate, cost, sensitivity, problem, experiment and the first half of algorithms. I did **not** audit baseline (GTFS parsing), demand, zones, export, benchmarks or the web app.

## 12. What was run, and what was not

### Takeaway
Every experiment is deterministic and repeatable except the searches. The main omissions are full re-optimization under corrected models, pre-opening-data backtests, and combined fixes.

### Cited Findings
- Run in all three regions: wait forms (11 each), backtests, fleet audit, residuals, feeder penalty and weight, choice-set truncation, pooling, paired bootstrap (200 draws), access decomposition, re-scoring of saved designs. The feeder penalties ×4–×9 were run in DC and San Diego only; the Bay Area had three feeder cases.
- Warm starts: San Diego (3 steps) and DC (2 steps), 2–3 seeds. Bay Area not run. One 10,000-evaluation run completed; I stopped the rest for time.
- Repository state: `git status --short` was empty at the start and showed only `?? research_notes/` at the end.

### Inferences
- Suggested order of work: (1) fix the fleet bug and warm-start the search; (2) replace the feeder with an access-mode and station-choice model estimated on the ACS, and report the walk-shed check; (3) add common-lines pooling; (4) add κ or constants by system and bring in non-commute demand; (5) report an ensemble over structures in place of the β-only interval; (6) compute bus + rail accessibility.

### Gaps
- Whether fixes 2 and 3 together preserve the design rankings is unknown and is the most important open experiment.
