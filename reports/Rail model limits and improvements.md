# Fix costs and access before re-optimizing

**The model is sound enough to point to corridors. It is not sound enough to support the published benefit levels, the "lower bound" label, the San Diego and Bay Area budgets, or the equity gains.** What holds up: more budget buys more benefit; the San Diego $10B corridor (Chula Vista to Kearny Mesa); light rail beating a metro there at $10B; and the low benefit-cost ratios in Washington and the Bay Area, which would stay near 0.1 even if construction were free. What does not: new trains are under-costed, so the San Diego $2B plan really costs $2.39B. Washington's from-scratch redesign keeps its lead over Metrorail, but that lead falls from 6.8% to 3.6% once riders can board whichever suitable line comes first. Held-out tests on recently opened lines over-predict ridership by 1.2 to 2 times, so gains are not lower bounds. The largest weakness is one the repository has not measured: reaching a station by bus or car is priced far too cheaply, and correcting it raises held-out fit in all three regions and moves gains by tens of percent. **Do first:** fix the rolling-stock cost, re-run the San Diego and Bay Area searches, withdraw the "lower bound" wording, and stop collecting visitors' WMATA keys. Then rebuild the access model. One caution governs everything below: the published designs were mostly re-scored under corrected models, not re-optimized, and the model fixes were never tested together. No expected gain here is established.

## How to read the evidence

All measurements use the committed data at commit `32a51ba`, on 12 December 2026. I use three levels of evidence:

- **Measured**: run on this repository's data. The citation names the notes file and section, for example [Diagnostics §1][diag].
- **Read**: the source was opened. It is cited by link.
- **Excerpt only**: seen in a search result or summary, not opened. Treat it as a lead.

Anything marked *judgment* is an inference, including all effort estimates. While writing I re-checked the bugs in the code and ran two short checks of my own, marked "checked for this report".

Terms used throughout:

| Term | Meaning |
|---|---|
| Gain | Added rider benefit over the network you would have anyway (the "do-minimum"), in $M a year. The stored totals include the existing system, which hides differences between plans |
| κ (kappa) | The factor that turns modeled rail commuters into observed weekday trips: 3.0 in Washington, 2.7 in the Bay Area, 19.4 in San Diego |
| Generalized cost | Door-to-door time with waiting, walking and transfers weighted more heavily |
| Feeder | The model's single stand-in for both bus and park-and-ride access to a station |
| BCR | Benefit-cost ratio: here rider benefit divided by annualized capital plus added operating cost |
| Held-out R² | Fit on areas left out of estimation (1 is perfect) |

## Which published conclusions hold up

| Published conclusion | Verdict | Why |
|---|---|---|
| A larger budget buys more benefit, with falling returns | **Holds** for best-found designs | True in every coefficient draw in Washington and the Bay Area. Individual runs often break it because the search is noisy ([Diagnostics §7–8][diag]) |
| San Diego: an inland Chula Vista–Kearny Mesa line at $10B | **Holds as a corridor** | 29 of the best light-rail design's 32 new km appear in at least 75% of the top 12 designs; for the metro, 27 of 27 ([Diagnostics §7][diag]). Size, cost and capacity do not hold |
| San Diego: light rail beats a metro at $10B | **Holds in every case tested** | With corrected train costs, the best saved light-rail design that still fits gains $139M against $106M ([Diagnostics §8][diag]). All cases share the same κ |
| Washington and Bay Area expansions have BCRs of 0.03–0.06 | **Holds for the plans as modeled** | Free construction would give only 0.12 (Washington $10B) and 0.11 (Bay Area $10B). This does not show that expansion cannot pay; see below |
| Washington: a redesign beats Metrorail by 5–11% "in every sensitivity case" | **Sign holds, size does not** | +3.6% with line pooling ([Diagnostics §6][diag]). The redesign was not re-optimized, or tested with costlier station access |
| San Diego: $2B "returns the most per dollar" | **Unsettled** | Its BCR is still highest after the cost fix (0.24 against 0.17 at $5B and 0.18 at $10B), but the plan costs $2.39B. The best saved design that fits $2B gains $38M, not $64M ([Diagnostics §11][diag]) |
| Gains and BCRs are "lower bounds" | **Does not hold** | Four outward extensions over-predicted 1.4–2.0 times; corrections push gains both ways |
| San Diego $5B is the best plan at its budget | **Does not hold** | Better designs were found in hours, under the same (faulty) cost rule |
| "Expansion returns look like Washington's" (Bay Area), and any BCR compared across regions | **Does not hold** | The comparison mostly reflects κ and the time coefficient. At Washington's κ, San Diego's $2B BCR would be about 0.04 |
| The Palma ratio (access of the best-served 10% over the worst-served 40%) improves in Washington and the Bay Area | **Does not hold** | It reverses when people must walk to stations |
| The 90% ridership intervals | **Mislabeled** | They cover choice coefficients only |

Choosing among designs is more robust than valuing them. Re-scored under pooling, two wait forms and a fuller station list, the published design stayed first in **25 of 35** cases, and the worst loss was 14% (Bay Area $50B with pooling) ([Diagnostics §7][diag]). That test covers designs already saved. It cannot show what a new search would find.

## Limitations, ranked by how much they change conclusions

| # | Limitation | Measured size | Already acknowledged? |
|---|---|---|---|
| 1 | Feeder access too cheap, and benefit levels not pinned down by the data | Penalties ×4 in Washington: held-out R² 0.47→0.63, gains +42% to +59% | **Partly.** VALIDATION §6 blames unseen parking; only ±50% was tested |
| 2 | Commute-only demand scaled by one κ | Trips, benefit and BCR scale exactly with κ; San Diego's is 6 times Washington's | **Yes** for San Diego. The effect on cross-region comparison is **new** |
| 3 | Bias runs in both directions, so nothing is a lower bound | Held-out ÷ observed: 1.2–2.0 on five segments; Purple Line at 7% of its forecast | **New, and contradicts** README, VALIDATION §7, dc.md and bayarea.md. sandiego.md already distrusts its gains |
| 4 | New trains under-costed (a bug) | Fleet understated 43–48% in San Diego light rail, 40–46% in the Bay Area, 14–15% in Washington; plans up to 19.5% over budget | **New** |
| 5 | Search not converged, mainly San Diego | Median gain +59% ($2B) and +30% ($5B) from a better start | **Partly.** sandiego.md and bayarea.md say so; Washington's "within 1%" hides it |
| 6 | No pooling of common lines | Redesign lead −45%; Bay Area best designs −7% to −22% | **Partly.** SCIENTIFIC_ASSESSMENT notes lost interlining, not the undervalued baseline |
| 7 | Service far exceeds modeled demand | Washington $10B adds $628M a year in operating cost for $74M of benefit | **Partly.** METHODS §7 says "build nothing" wins net of operating cost; region pages omit it |
| 8 | Wait capped at 10 minutes | San Diego $10B gain is $59M–$210M across wait forms | **New.** Not in the sensitivity set |
| 9 | Access and equity measure gives everyone a feeder and ignores bus-only trips | Washington $50B Palma: 33→14 as published, 127→132 with walk-only access | **New.** METHODS and the app describe it as rail and walking |
| 10 | Each zone sees only its 32 nearest *candidate* stations | Washington gains −8%, −15%, −18% when removed | **Partly.** METHODS states the 32, not the effect |
| 11 | No car or bus travel times | Not measured here. Symptoms: trips of 16.6 min against 25.0 observed in Washington | **Yes**, thoroughly |
| 12 | No crowding feedback | San Diego $10B main line at 1.64 times planning capacity | **Yes.** San Diego's own page reports it |
| 13 | Capital cost ranges too narrow; extra stations are free | One-sigma error of about 1.9 times for US projects, outside New York | **Partly.** TRANSFERABILITY calls the light-rail and at-grade classes thin |
| 14 | Non-rider benefits, fares and construction time omitted | Washington $10B BCR 0.055→0.068 with modest additions, 0.133 with generous ones | **Mostly.** Fares and construction time are **new** |

Sources: rows 1–6 and 8–10, [Diagnostics][diag] §1–§11; row 5 medians, [Assignment §1][assign]; row 7, 13 and 14, [Cost][cost] §2, §4 and §6; row 12, `outputs/sandiego/evaluation/expansion_10B.json`.

### Station access drives the results more than any other assumption

The model under-predicts rail use close to stations and over-predicts it a few kilometers out, in all three regions. Within 400 m it predicts 0.51 times the surveyed rail commuters in San Diego and 0.73 times in Washington and the Bay Area. At 3–6 km in Washington it predicts 1.41 times ([Diagnostics §9][diag]). The cause is a feeder that every traveler can use at 25 km/h for a fixed penalty of 12 minutes at home and 18 at work.

Raising those penalties improves held-out fit everywhere. Washington peaks at about ×4 (R² 0.635), then worsens. San Diego also has an interior optimum at ×3 to ×4, with R² rising from 0.20 to about 0.30. The Bay Area was tried only to ×3 with a higher in-vehicle weight: 0.34 to 0.43. Washington's transfers rise from 0.017 to 0.153 per trip, about half the observed 0.30. **Do not simply adopt ×4.** A 48-minute penalty at home is not a real wait. It stands in for people who have no car, no parking, or no bus at the work end. It also fails to repair Silver Line Phase 2, whose over-prediction (airport excluded) goes from 2.06 to 2.27 times at ×4.

A second finding limits every dollar figure. Raising the weight on feeder *travel time* from 1.5 to 4.0 leaves the fit almost unchanged (294.9 against 295.2 in log-likelihood per tract). Yet it moves Metrorail's existing benefit from $1.66B to $4.61B a year and the $10B gain from $74M to $143M ([Diagnostics §1][diag]). **The survey data cannot choose between those worlds.** Outside evidence on access time has to.

The station list compounds this. Each zone stores its 32 nearest stations, built or not, so the stated 40 km range is really about 9 km for the median Washington commuter. Removing the limit improves likelihood more than any other change, but lowers transfers further, to 0.004 per trip. It must be fixed together with access cost. It also means San Diego's 25, 40 and 60 km cases are numerically the same model, so they are not evidence of robustness.

### κ is a warning light, not a calibration

The notes contain two κ figures for San Diego that look inconsistent and are not. Two trips per commuter divided by the commute share gives κ. Read one way, a κ of 19.4 means commuting is **at most about 10%** of modeled trips ([Diagnostics §5][diag]). Read the other way, SANDAG's onboard survey puts home–work trips at 37.3% of Trolley riding ([SANDAG 2023 survey](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/2023-onboard-transit-survey-report.pdf)), which implies a κ of 5.4 ([Demand §0][demand]). The 3.6-fold gap between them is the finding: **the commuting data the model is fitted to show far too few rail commuters, so κ has to make up the difference.** The survey implies up to about 24,000 daily Trolley commuters; the model finds about 7,060 on all rail.

Part of the gap has known causes. Boardings count transfers twice, and 16.6% of Trolley riders live in Mexico, outside the commuting data. The rest is not explained. Setting κ to 5.4 would not fix it, because the model would then reproduce only about 28% of observed ridership.

The same formula gives about 3.1 in Washington and 3.0 in the Bay Area, close to the fitted 3.0 and 2.7. That supports the *level* there, not the *pattern*: non-work trips still sit where commuters go, so Smithsonian gets 6% of its observed entries. One κ per region also explains much of the COASTER error. Trolley and SPRINTER together imply about 18.5; COASTER implies roughly 2 to 8.

### Recent openings show over-prediction, not a floor

This is the best outside evidence available. Each segment was removed, its corridor was dropped from estimation, the model was refitted, and the segment was added back ([Diagnostics §3][diag]).

| Segment | Observed weekday | Predicted, held out | Ratio |
|---|---|---|---|
| San Diego Mid-Coast (9 stations) | 11,570 | 22,570 | 1.95 |
| Silver Line Phase 2 (6) | 8,481 | 13,810 | 1.63 |
| Silver Line Phases 1 and 2 (11) | 17,700 | 27,240 | 1.54 |
| BART Milpitas and Berryessa (2) | 2,729 | 3,876 | 1.42 |
| Potomac Yard infill (1) | 1,960 | 2,317 | 1.18 |

This is not a true forecast test. Commuting data, survey data and ridership are all partly or wholly from after opening. Adjusting for mismatched ridership totals moves the Washington ratios up to 1.3–1.8 and Mid-Coast down to 1.8. Two of the five segments overlap.

Agency forecasts are comparisons, not truth. The model gives the Purple Line 7% of a 2040 forecast, BART Silicon Valley II 26% of FTA's figure, and a San Diego metro about three times SANDAG's forecast. But agency forecasts have missed badly too: a civil grand jury reports 20,110 weekday riders forecast for Berryessa and Milpitas against 2,789 in January 2026 ([Santa Clara County Civil Grand Jury](https://santaclara.courts.ca.gov/system/files/civil/vtas-management-and-oversight-bart-silicon-valley-phase-ii.pdf)). The fair summary is that the model tends to overvalue outer, park-and-ride-like stations and to sit far below forecasts for transfer-fed crosstown lines. Suggested wording: *"These ratios count rider time savings only. Ridership error can run in either direction."*

### The train-cost bug distorts San Diego and the Bay Area most

The cost model counts all trains on the network, then charges the new lines by their share of running time. It ignores how often they run. A new San Diego line every 4 minutes needs $276M of trains and is charged $124M ([Diagnostics §11][diag]). I recomputed the published designs and got the same totals:

| Design | Trains, as coded → correct ($M) | Corrected capital cost | Over budget |
|---|---|---|---|
| San Diego $2B | 521 → 935 | $2.39B | **+19.5%** |
| San Diego $5B | 353 → 680 | $5.24B | +4.9% |
| San Diego $10B light rail | 609 → 1,062 | $10.45B | +4.5% |
| Bay Area $10B | 1,362 → 2,513 | $11.02B | **+10.2%** |
| Bay Area $25B / $50B | 1,408 → 2,365 / 2,593 → 4,472 | $25.88B / $51.88B | +3.5% / +3.8% |
| Washington $10B / $25B | 1,326 → 1,546 / 1,172 → 1,378 | $10.21B / $25.17B | +2.1% / +0.7% |

Washington's $50B plan and San Diego's metro plans stay within budget. BCRs barely move except at San Diego $2B (0.27 to 0.24). The larger harm is to the search. Cheap frequency is something the optimizer exploits: every new line in the best San Diego light-rail designs runs at the 4-minute minimum.

### The search stops early, and better starts help

Seed-to-seed spread is large once measured on gains. In Washington the third-best algorithm's median is 12%, 4% and 12% below the best at $10B, $25B and $50B, not "within 1%" ([Diagnostics §7][diag]).

One recipe worked well in San Diego at the same 2,000-evaluation budget. Score each candidate line alone ("screening"), build a starting plan greedily, then run the existing annealing search from there. Median gains rose from $35.5M to $56.3M at $2B and from $47.9M to $62.3M at $5B. At $10B the rise was 6% and not statistically clear (p = 0.08). In Washington it was inconclusive, with six seeds. Adding "warm starts", which begin from the best smaller-budget plan, produced a $5B design gaining $102M against the published $76M ([Assignment §1][assign]).

**Those improved designs inherit the cost bug.** Checked for this report: all 60 San Diego designs from the improved starts exceed their budget once trains are costed correctly, and the $102M design costs $5.44B (+8.8%). The recipe is promising. The gains it showed must be measured again after the fix.

### Line pooling moves regions in opposite directions, and both notes are right

Pooling lets a rider board whichever suitable line comes first, so parallel lines share a shorter wait. One set of notes reports median gains up 2–13%. Another reports Bay Area gains down 7–22%. The difference is the region, not the method, and I confirmed this by running one method on all 84 saved designs per budget, with the do-minimum network pooled too and the coefficients and κ held fixed.

| Scenario | Full optimal-strategy routing, median ([Assignment §2][assign]) | Simpler direct-ride pooling, median (checked for this report) | Published design, direct-ride pooling |
|---|---|---|---|
| Washington $10B / $25B / $50B | +7% / +4% / +4% | +6% / +3% / +3% | +16% / +1% / +2% |
| San Diego light rail $2B / $5B / $10B | +13% / +9% / +2% | +13% / +9% / +2% | +7% / +2% / +2% |
| Bay Area $10B / $25B / $50B | not run | **−19% / −14% / −11%** | −22% / −7% / −18% |

The two methods agree within about a point wherever both were run. Bay Area gains fall because existing BART lines already share the Transbay trunk at 20-minute headways. Pooling raises the value of today's network by 13.5%, so new service there has less left to add. The same holds for Washington's redesign: Metrorail gains 3.6% and the redesign less. Refitting the model leaves the signs mostly unchanged (Bay Area −29%, −15%, −26% for the published designs) and does not change the fit to survey data. Pooling therefore has to be adopted on theory and outside evidence. The full method was not run in the Bay Area, and no design was re-optimized under either.

### The wait cap needs a gentler slope, not removal

The cap makes a 60-minute headway as good as a 20-minute one. That is wrong in principle: smart-card evidence from London finds that waiting grows by only about one third of each extra headway minute beyond 2–3 minutes ([Singh et al. 2021](https://spiral.imperial.ac.uk/server/api/core/bitstreams/d3b1d171-cdc7-4a7d-9fe7-38d2cecffc20/content)). But its effect differs by region ([Diagnostics §2][diag]):

- **Washington:** none, because no line runs less often than every 10 minutes.
- **Bay Area:** removing the cap takes Caltrain from 1.53 to 0.95 times observed and slightly improves fit.
- **San Diego:** removing it takes COASTER from 4.9 to 1.9 times observed, but held-out R² falls from 0.20 to 0.13.

A partial slope does better than either extreme. Counting half of the wait beyond 10 minutes takes Caltrain to 1.14 and COASTER to 3.0, while San Diego's held-out R² *rises* to 0.25. The exact form proposed in the demand notes was not run, but at 60 minutes it gives nearly the same wait. So this is a cheap fix with a real caveat: fit barely distinguishes the forms, while the San Diego $2B gain ranges from $9M to $81M across them. A plan built on frequency rests on a parameter the data do not settle.

### San Diego's $10B plan: right corridor, unproven line

A stable corridor and an overloaded line are compatible, because they answer different questions. Top designs agree on *where* to build. On the busiest section, the model then loads 8,874 peak-hour riders onto a line planned for 5,400, or 1.64 times. Even at the assumed track limit of 24 trains an hour, three-car trains would carry 8,640. That load scales with κ. If ridership is about three times too high, as the SANDAG comparison suggests, the ratio is near 0.5 and the problem disappears. **So the corridor can be published as robust; the mode, train length, cost and benefit cannot.** The existing Blue Line is already at 1.26 in the model today, so its overload is not created by the plan. The Bay Area also shows overloads before any expansion (Caltrain Express at 2.87), partly for the configuration reason listed under bugs.

### Low BCRs reflect too much service as well as missing benefits

Operating cost is 46% of the Washington $10B plan's annual cost. That plan adds more operating cost than the $25B plan ($628M against $556M), a sign that headways have no price in the search. Average-cost accounting also overstates the cost of adding trains to existing track. A study of 22 US systems found that short-run variable cost rises about 0.67% for each 1% more car-hours ([Savage 1997](https://faculty.wcas.northwestern.edu/ipsavage/423.pdf)). The data are from 1985–91, so the figure needs re-estimating. Applying it lifts the Washington $10B BCR only from 0.055 to 0.064 ([Cost §6][cost]).

Omitted external benefits are real but uncertain by a factor of about 20. With USDOT per-mile values, congestion relief adds about 5% to Washington's $10B benefit. With values from a Los Angeles transit strike ([Anderson 2014](https://anderson.are.berkeley.edu/pdf/Anderson%202014.pdf)) it adds about 100%. Even the generous total reaches a BCR of 0.133 ([Cost §2][cost]). These are calculations on fixed designs. The honest conclusion is that the modeled $10B plans in Washington and the Bay Area do not approach 1 unless ridership is several times higher *and* service is matched to load (*judgment*). Cheaper, high-ridership plans such as San Diego $2B can flip with generous values, but their trip counts are the least trustworthy.

### Equity results depend on a feeder that people without cars may not have

Two descriptions in the notes need reconciling. The documentation says access is rail plus walking. The code also lets everyone, including zero-car households, reach stations by the 25 km/h feeder. Both notes agree that **trips made only by bus are left out**. So the measure errs both ways: too generous around stations, too low where buses already run.

| 45-minute job access | As published | Walk access only |
|---|---|---|
| Washington residents below 100,000 jobs, today plus Purple Line → $50B | 35.9% → 24.1% | 72.7% → 65.9% |
| Palma ratio, Washington $50B | 33.4 → **14.4** | 126.5 → **132.3** |
| Palma ratio, Bay Area $50B, from committed network | 34.1 → **26.5** | 70.4 → **75.7** |

Source: [Diagnostics §10][diag]. Walk-only is not the truth either; it is the opposite extreme. The missing riders matter most in San Diego, where surveyed bus commuters outnumber rail commuters 22,544 to 8,678. Until bus is included, publish changes in access by group, not Palma ratios.

### Intervals answer the wrong question

The 90% ranges vary only the choice coefficients and hold κ, costs and model structure fixed. The spread across the structural cases tested is **6 to 20 times wider**. Washington's $10B gain is $71M–77M from coefficient draws and $48M–107M across structures. San Diego's $10B gain is $141M–163M and $59M–241M ([Diagnostics §8][diag]). The structural range is a set of cases, not a probability, and includes a deliberately extreme zero-wait case. Cost uncertainty is wider still for BCRs, about 6–7 times the coefficient effect.

## Bugs and documentation errors

I checked each of these against the current files.

**Code and configuration**

1. **Trains costed by running-time share, ignoring headway.** `src/remetro/cost.py` lines 266–276 and 298–304. Changes published results.
2. **Hops outside the candidate graph cost nothing to build.** `cost.py` lines 219–220 drop them, while `src/remetro/model.py` lines 154–156 give them a run time. Affects `evaluate-network` on hand-written files, not optimized designs or lines from the sketch tool.
3. **A pure walk can count as a rail trip.** `src/remetro/network/skim.py` lines 80–100: a rider can board, then take a walking link without riding, despite the comment at lines 91–92. Effect: at most 0.4% of trips.
4. **Station slots stored in 8-bit integers.** `skim.py` line 187. Harmless at 32 stations. It fails once both `k_universe` and `k_active` exceed 127, which the fuller station list in step 4 below could require.
5. **One train capacity for every Bay Area operator.** `configs/bayarea.yaml` line 195 sets BART's 805 passengers, and `src/remetro/config.py` line 149 applies it to Muni, VTA and Caltrain. Their load ratios are unreliable. Found while writing this report.

**Documentation and interface**

1. "Lower bound": README line 56, VALIDATION §7, `dc.md`, `bayarea.md`, METHODS §5, SCIENTIFIC_ASSESSMENT, the paper (`main.tex` line 234, `results.tex` line 31), and generated text in `src/remetro/report.py` line 230. Saying that some benefit *categories* are excluded is fine.
2. "Within 1% of each other": VALIDATION §9, SCIENTIFIC_ASSESSMENT, `paper/results.tex` line 68. True of totals, false of gains.
3. "Come within 1–9%" of benchmark records: VALIDATION §9 and SCIENTIFIC_ASSESSMENT. VALIDATION's own table shows simulated annealing at 13.4% and adaptive large neighborhood search (ALNS) at 14.1% on Mumford1. Two records in `src/remetro/benchmarks/utrp.py` line 44 are also out of date: 24.92 and 27.60 are now published for Mumford2 and Mumford3 ([Holliday et al.](https://arxiv.org/html/2404.05894)), making the greedy gaps 4.3% and 3.4%.
4. "Every flagged assumption is re-run": README and the METHODS introduction. No case covers the wait cap, pooling, the 32-station limit, the feeder time weight or, despite METHODS §5, the peak-hour share.
5. Accessibility described as "by rail and walking": METHODS §5, `web/src/overview.ts` line 33, `web/src/map.ts` line 320. The feeder is also included.
6. ALNS operators misdescribed in METHODS §7. The code uses random removal, related removal and shortening; then greedy insertion, random insertion, extension and headway changes (`src/remetro/optimize/algorithms.py` lines 183–233).
7. "The network, run times and routing are right": VALIDATION §5. One matching transfer rate shows consistency, not correct line choice.
8. Station counts and the κ target are compared without noting that the WMATA portal entries sum to 495,724, which is 13% above the 438,000 target.
9. SCIENTIFIC_ASSESSMENT credits Bertsimas et al. with near-optimal city-scale solutions and valid upper bounds. The [author manuscript](https://mitsloan.mit.edu/shared/ods/documents?PublicationDocumentID=8229) uses a restricted problem with heuristic pricing, and the notes found no optimality gap for Boston.

## Improvements to the model, ranked

Value is how much the change could alter conclusions. Effort is for one developer who knows the code (*judgment*).

| # | Improvement | Value | Effort | Basis |
|---|---|---|---|---|
| 1 | Charge each new line its own trains; fix the four smaller bugs | Very high | 1–3 days | Measured |
| 2 | Replace the feeder with separate walk, bus and drive access, with different home and work constants, a zero-car limit, and shared choice among nearby stations | Very high | 3–5 weeks | Direction measured; form not tested |
| 3 | Standing backtests and a fixed validation scorecard | High; guards every later step | About 1 week | Method already run once |
| 4 | Screened and warm-started search, plus local moves that insert, skip or replace a station | High in San Diego, unproven in Washington, untested in the Bay Area | Days, then 1–2 weeks | Measured under the faulty cost rule |
| 5 | Price operations: report operating cost and net benefit beside every BCR, put a cost on frequency in the search, let service vary by line and period | High | Days to 2 weeks | Arithmetic on outputs |
| 6 | Separate trip purposes and car ownership; border, airport and visitor trips pinned to counts; factors by system | Very high in San Diego | 4–8 weeks | Need measured; gain not |
| 7 | Pooled waiting (optimal-strategy routing) | High for the redesign and the Bay Area | Days | Measured; about +2% run time |
| 8 | Car and bus travel times in a multi-mode choice model | High; most important structural change | 4–8 weeks | Source-based; effect unmeasured |
| 9 | Predict *changes* from observed station or station-pair trips ("pivoting") | High for expansions, none for redesigns | 1–2 weeks | Source-based |
| 10 | Bus-plus-rail accessibility by time of day, reported as changes by group | High for equity claims | 2–3 weeks | Need measured |
| 11 | Structural ensemble in place of the coefficient interval; cost ranges with a shared risk term | High for honesty | 1–2 weeks | Measured |
| 12 | Gentler wait slope beyond a 10-minute headway | Medium; high for frequency plans | 1–2 days | Nearby forms measured |
| 13 | Capacity limit, then a crowding penalty | Medium, after κ is fixed | Days to 2 weeks | Source-based |
| 14 | Station-sensitive capital cost from pooled projects | Medium | 2–3 weeks | Pilot regression |
| 15 | Fares, construction time, dated appraisal profiles; congestion relief as a low–high band | Medium | About 1 week | Arithmetic |

**Why purposes and other modes rank high.** FTA's own forecasting tool, STOPS, scales census work flows into other trip purposes, splits travelers by car ownership, and takes highway times as an input ([FTA slides, 2014](https://planfortransit.com/wp-content/uploads/downloads/2014/06/STOPS.pdf)). Public surveys give the targets: 35% of Metrorail trips ([WMATA](https://wmata.com/about/board/meetings/board-pdfs/upload/3A-Fleet-of-the-Future-Design-Review.pdf)) and 34% of weekday BART trips ([BART 2024](https://www.bart.gov/sites/default/files/2025-05/CS2024_Report_050225.pdf)) are not commutes. In the Mid-Coast corridor, 36.5% of surveyed riders previously used other bus or rail routes, which a rail-or-nothing model cannot represent (SANDAG survey, above). Car and bus times do not depend on the rail design, so they can be computed once and the search stays fast. The weak point is congestion, because free routing tools give free-flow car times.

**Pivoting is cheap and well supported, but it splits the product.** Modeling only the change significantly reduces expected forecast error, and it is required practice in the UK ([Daly et al. 2012](https://alogit.com/papers/2012_Daly_Fox_Patruni_Milthorpe.pdf)). A from-scratch network has nothing to pivot from. Show both versions, or redesigns and expansions will be scored by different rules.

**Pooling has a ready reference.** AequilibraE implements the standard optimal-strategy algorithm and can serve as a test oracle ([documentation](https://www.aequilibrae.com/develop/python/public_transport/hyperpath_routing.html)). It assumes lines arrive independently. Lines sharing a trunk are coordinated in practice, so test both pooled and scheduled waits.

**Crowding should wait for credible ridership.** The evidence conflicts. One metro study finds a standing penalty of 26.5% of travel time plus 11.9% per passenger per square meter ([Hörcher et al. 2017](https://spiral.imperial.ac.uk/server/api/core/bitstreams/5bbe9ef2-92ce-4cbb-936e-4bba805001fe/content)); a post-pandemic London study finds a slope about 3.5 times steeper ([Yap et al.](https://doi.org/10.1007/s11116-023-10420-1)). Use them as a low and high case. A simple capacity limit is enough at first, and only after κ is repaired. Otherwise the search will design around riders who do not exist.

**Capital cost needs honest ranges more than new point estimates.** A pilot regression on 1,058 international projects cut the median US error by about a quarter, but the spread stayed at about 0.64 in logs, so the 80th percentile sits about 1.7 times above the median. It also found that one more station per kilometer raises cost by about 32% (tunnel) to 60% (surface), while the model now adds stations for nothing ([Cost §4][cost]). These data carry a non-commercial license, already noted in the README.

**Skip for now** (*judgment*): reinforcement learning, a full exact optimizer, joint bus-network redesign, soil and utility cost coefficients, displacement forecasts, and adding land-value gains to rider benefits, which would double count.

### Federal rules: what applies now and what is only proposed

**In force.** USDOT's 2026 guidance uses a 7% real discount rate and $20.10 an hour for personal travel, both of which the model already matches. It puts net operating cost in the numerator, so the Washington and Bay Area $10B plans would have *negative* USDOT-style ratios ([USDOT guidance, hosted copy](https://connect.ncdot.gov/resources/BIP2026-Div04/Documents/Benefit%20Cost%20Analysis%20Guidance%202026%20Update%20(Final).pdf)). Report net benefit beside the ratio; `evaluate.py` already computes the annual figure. DOT's removal of disparate-impact liability from its Title VI civil-rights rules took effect on 11 June 2026 ([final rule](https://www.govinfo.gov/content/pkg/FR-2026-06-11/pdf/2026-11790.pdf)). Equity metrics are still worth reporting, but the docs should not present them as a federal test.

**Proposed only.** FTA's notice of 1 October 2026 would rate transit grant projects by cost per linked trip, from "High" under $8 to "Low" over $20 ([91 FR 62586](https://www.govinfo.gov/content/pkg/FR-2026-10-01/html/2026-20179.htm)). Comments closed on 16 November; the notes found no final version. Keep any such rating switchable and dated. As a rough illustration, the San Diego $2B plan moves from $9.07 to about $10.21 per boarding once its trains are costed correctly, dropping from the proposed "Medium-High" to "Medium". The model counts boardings rather than linked trips, so this is not a rating.

## New app features, ranked

First, one compliance item. **The app asks visitors for their own WMATA key and stores it in their browser.** WMATA's terms say "do not require your users to obtain their own keys" and bar requesting or collecting API keys other than your own ([WMATA terms](https://developer.wmata.com/license), re-checked for this report). Live trains are optional, so there is an argument that nothing is "required". That is too thin to rely on. Remove the field, or use your own key behind a small server after asking WMATA. This is a reading of the terms, not legal advice. MTS's terms were not reviewed.

| # | Feature | Value | Effort (*judgment*) | Depends on |
|---|---|---|---|---|
| 1 | **Ridership for sketched lines**: trips, rider benefit and cost per trip, compared with the chosen baseline | Very high | 1–4 weeks | Frozen model kernel; corrected train cost |
| 2 | **Scenario editor**: several lines, headways, cutting or extending lines, save, share by link, import and export | Very high | 2–4 weeks | Editing can start now; results need #1 |
| 3 | **Backcast page**: predicted against observed for opened lines, misses first | High | 1–3 weeks | Backtest harness |
| 4 | **Two-part uncertainty display**: model-structure cases beside coefficient draws | High | About 1 week | Structural ensemble |
| 5 | **Reachable-area maps and door-to-door trips** from any neighborhood | High | About 1 week | Data files from #1; bus access before equity use |
| 6 | **Robust-corridor view**: how often each segment appears in near-best plans, with 3–5 distinct alternatives | High | About 1 week | A first version can use saved runs |
| 7 | **Accessible sketching**: searchable station list, move and remove buttons, map pan buttons | Medium-high | 1–2 days | None |
| 8 | **Model card per region**, versioned data release with a DOI, and a frozen forecast file for lines not yet open | Medium-high | 2–5 days | None |
| 9 | **Timetable against actual service** | Medium-high | 2–4 weeks | Vehicle archives |
| 10 | **Budget game** and a printable one-page brief | Medium | About 1 week | #1 |
| 11 | **"Improve my line"** local search | Medium | About 1 week | #1 |
| 12 | **Live positions for Caltrain, Muni and VTA** through a cached server | Medium | Up to 1 week | A small server |

**Live ridership is feasible without a server.** A plain JavaScript port of today's kernel reproduced the Python trip totals and took 80–97 ms in Washington and 128–170 ms in the Bay Area on one thread, plus up to 38 ms for station routing. The extra data is about 1.7 MB and 3.2 MB compressed ([Tools §4][tools]). That was one laptop running Node, not browsers or phones. A choice model with several access modes will cost more, which is why the port should follow the model freeze. In San Diego, show a rank against known plans rather than a rider count. The notes found no open browser tool that combines drawing, costing, calibrated ridership and published validation, although that search was not exhaustive.

**The uncertainty display needs a change from the notes' first idea.** Plots showing 50 possible outcomes as dots helped people make better bus decisions ([Fernandes et al. 2018](https://idl.cs.washington.edu/files/2018-UncertaintyBus-CHI.pdf)), and numeric ranges cost little trust, while vague words cost more ([van der Bles et al. 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7149229/)). But a statement like "better in 43 of 50 runs" built from coefficient draws would mostly read "50 of 50" here, because every draw shares the same structure. Build it from structural cases, and call them cases, not odds. A caption about past US projects averaging 24.6% below forecast ([Hoque et al. 2024](https://www.sciencedirect.com/science/article/abs/pii/S0965856424001903), seen in an excerpt and a thesis abstract) is useful context. It is not a correction factor, because it describes sponsors' forecasts.

**Reachable-area maps and real service address known failures.** In small workshops, an access-based planning tool seemed to soften skepticism, but many participants lost enthusiasm, which the authors link to a baseline that assumed perfect schedules ([Stewart and Zegras 2022](https://jtlu.org/index.php/jtlu/article/view/1760)). An open archive of California vehicle positions now lists feeds for Muni, Caltrain, VTA, MTS and NCTD ([Cal-ITP](https://github.com/cal-itp/watch-the-tides/)). No equivalent public archive was found for WMATA, and coverage per agency was not checked.

**Accessibility.** The map appears to lack a non-drag way to pan. The standard's own example is a map with direction buttons, and keyboard support alone does not automatically satisfy it ([W3C, criterion 2.5.7](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html)). No full accessibility audit was done.

## One recommended order of work

The order follows three dependencies. Costs must be right before any search. A scorecard must exist before the demand model changes, or improvements cannot be told from overfitting. The full re-optimization and the browser port should each happen once per model freeze. The thresholds are proposals.

| Step | Work | Check that shows it worked |
|---|---|---|
| **0. This week** | Remove "lower bound"; label San Diego and Bay Area budgets as under revision; withdraw the Palma claims; rename the interval "coefficient uncertainty"; correct the documentation list; remove the WMATA key field | No "lower bound" claim remains for ridership or gains, including generated text; no WMATA key is requested or stored |
| **1. Costs (days)** | Fix bugs 1–5. Show operating cost and net benefit everywhere | A unit test charges the San Diego test line 13 trains at a 4-minute headway and 5 at 12 minutes. San Diego $2B re-costs to $2.39B; metro plans are unchanged |
| **2. Interim search (1–2 weeks)** | Add screened and warm starts; put a price or limit on operating cost; re-run San Diego and the Bay Area | All designs fit the corrected budget. Each larger budget's best beats the smaller one's. On the same 12 seeds, the new search's median gain beats the old one's, *both under corrected costs* |
| **3. Scorecard (about 1 week)** | Automate the backtests and fix the metrics: distance bands, stations by system, trip length, transfers, held-out fit | Reproduces today's ratios (1.95, 1.63, 1.54, 1.42, 1.18). Runs in one command |
| **4. Access, station list, pooling, wait (4–6 weeks)** | Build the new access model. Test all 16 on/off combinations of these four changes in each region, re-estimating every time | Predicted ÷ surveyed is within 0.9–1.1 in each band to 6 km. Held-out fit is no worse than today. Backtest ratios move toward 1 *without* a κ change. Added service never loses riders |
| **5. Who travels, and the alternatives (2–4 months)** | Trip purposes, zero-car travelers, border and airport trips, factors by system, car and bus times, pivoting | San Diego's residual κ falls from 3.6 toward 1. COASTER is within 2 times observed. Smithsonian and San Ysidro improve without being fitted. Mid-Coast improves station by station |
| **6. Freeze, then re-optimize everything (1–2 weeks)** | Full search in all regions and the redesigns, with a capacity limit and structural cases | Publish gains, seed spread, corridor frequency and 3–5 alternatives. Old and new designs are scored under both models, so the change is visible |
| **7. Equity and appraisal (3–5 weeks, can overlap 5)** | Bus-plus-rail access, station-sensitive costs, dated appraisal profiles, congestion band | Baseline access is checked against an outside dataset. Every equity claim keeps its sign across access assumptions, or is dropped |
| **8. Browser kernel and features** | Sketch ridership, editor, reach maps, uncertainty view | The browser matches Python within 0.1% on gains for shared test networks. Measured on a mid-range phone |

Features 7 and 8, the editing half of feature 2 and a first robust-corridor view need none of this and can proceed at any time. The bus routing in step 5 also serves step 7, so build it once.

If time is short, do steps 0 to 3. They leave published numbers that respect their budgets, a search that is measurably better or shown not to be, and a test that will judge everything after. **Step 4 is the decisive experiment**, because it answers the question nobody has tested: whether the corrections offset or compound, and whether the corridors survive.

## What was not tested

- **Re-optimization.** Designs were re-scored, not redesigned, under new access, pooling, wait or station-list rules. The search tests used the original model and the faulty train cost. The interaction of operating-cost pricing with design is unknown.
- **Combinations.** Access cost and the feeder time weight were varied together. Otherwise the fixes were tested one at a time. Access fixes raise gains, while pooling and the fuller station list mostly lower them in Washington and the Bay Area.
- **The Bay Area is thinner.** It has no warm starts, full optimal-strategy run, feeder penalty above ×3, or re-scoring with the full station list. Whether the second bay crossing survives correction was not isolated.
- **The redesigns** were tested under pooling, and Washington's under the fuller station list (+7.3%), but not under costlier access.
- **True forecasting.** No backtest used only pre-opening data. Net new system trips were never observed.
- **Unaudited code.** Timetable parsing, demand, zones, export and most of the app were not audited for correctness.
- **Costs.** The FTA capital cost database could not be opened. Operating-cost and external-benefit results are arithmetic on existing designs.
- **Optimality.** No proven bound exists for any design, so the true gap to the best plan is unknown.

## Conclusion

The repository's habit of publishing its own failures is what made these problems findable. Several sit one step beyond a limitation it already states. It documented missing transfers but not that cheap access causes much of the shortfall. It documented the optimizer's indifference to parallel lines but not that this flatters new service over old. Its sensitivity tables looked reassuring partly because they varied what barely matters and left out what does.

That suggests a different product from a table of best plans and dollar gains. The defensible output today is a map of corridors that keep reappearing, beside a public record of how the model did on lines that already opened. Dollar values can return when that record supports them.

[diag]: ../research_notes/Rail%20model%20limits%20and%20improvements/model_diagnostics.md
[assign]: ../research_notes/Rail%20model%20limits%20and%20improvements/assignment_and_optimization.md
[cost]: ../research_notes/Rail%20model%20limits%20and%20improvements/cost_appraisal_equity.md
[demand]: ../research_notes/Rail%20model%20limits%20and%20improvements/demand_and_choice.md
[tools]: ../research_notes/Rail%20model%20limits%20and%20improvements/tools_and_features.md
