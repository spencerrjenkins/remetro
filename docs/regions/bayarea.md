# Case study: San Francisco Bay Area (nine counties)

Config: [configs/bayarea.yaml](../../configs/bayarea.yaml). Region data:
`data/reference/bayarea/`, `data/processed/bayarea/`, `outputs/bayarea/`.

This region was added to test whether the method built for Washington transfers. The
Bay Area differs from Washington in almost every way that matters to the pipeline:

- five rail operators instead of one;
- four technologies;
- a water barrier crossed by a single tube;
- per-operator GTFS conventions;
- out-of-network rail inside the census mode categories;
- a polycentric job market.

The general conclusions are in [TRANSFERABILITY.md](../TRANSFERABILITY.md); this page
documents the region.

## 1. Region definition

| Item | Value |
|---|---|
| Design area | Alameda, Contra Costa, Marin, Napa, San Francisco, San Mateo, Santa Clara, Solano, Sonoma |
| Commute shed (by rule) | 14 counties sending ≥ 10% and ≥ 5,000 of their resident workers into the design area: San Joaquin, Sacramento, Stanislaus, Santa Cruz, Monterey, Placer, Yolo, Merced, El Dorado, San Benito, Tuolumne, Mendocino, Calaveras, Lake |
| Zones | 8,464 block groups (5,187 in the design area); 2,947 ACS tracts |
| Demand | LODES8 2024 California: 4.55 M block-level flows, 2.52 M block-group pairs, 4.97 M commuters. 11.5% of design-area jobs are held by ring residents |

**Existing network** (`bayrail`): all rail transit in the nine counties except Amtrak,
ACE and heritage streetcars.

| System | GTFS | Selection | Mode | Stations | Lines |
|---|---|---|---|---|---|
| BART | mdb-53 | route type 1, not "Bus Bridge" | heavy rail; Oakland Airport Connector = people mover | 50 | 6 |
| Caltrain | mdb-54 | route type 2, not "Weekend" | commuter rail | 28 | 4 |
| Muni Metro | mdb-2886 | route type 0, not E or F (heritage); cable cars are type 5 | light rail | 115 | 6 (J K L M N T) |
| VTA light rail | mdb-57 | route type 0, not "Event" | light rail | 60 | 3 |
| SMART | mdb-3222 | route type 2 | commuter rail | 14 | 1 |
| **Total** | | | | **267** | **20**, 658.5 route-km |

**Committed network** (`bayrail_committed`): three projects under construction, all
modeled as extensions of existing lines. Status and sources are in
`data/reference/bayarea/planning_context.md` and `committed_projects_research.yaml`.

| Project | Extends | New stations | Length | Status (Dec 2026) |
|---|---|---|---|---|
| BART Silicon Valley Phase II | Orange and Green lines beyond Berryessa | 28th St/Little Portugal, Downtown San José, Diridon, Santa Clara | 10.3 km | Under construction (launch shaft excavated); no FFGA; opening 2037–39 |
| VTA Eastridge extension | Orange line beyond Alum Rock | Story, Eastridge | 3.9 km | Under construction, fully funded; opening 2028–29 |
| SMART Windsor–Healdsburg | SMART beyond Windsor | Healdsburg (site provisional) | 7.8 km | Fully funded, contract awarded; opening late 2028 |

BART Silicon Valley Phase II is the closest analogue to Washington's Purple Line, but
its funding is less certain (a June 2026 Grand Jury report called the federal grant
"highly uncertain").

## 2. Region-specific inputs

| Item | Value and source |
|---|---|
| ACS rail categories | 12 (BART), 13 (Caltrain, SMART), 14 (Muni Metro, VTA) |
| Out-of-network rail | Amtrak (Capitol Corridor, San Joaquins), ACE, Sacramento RT light rail. Tracts whose nearest rail station is one of theirs are not used in estimation |
| Ridership target | 318,950 average weekday trips. Sum of BART 172,000, Caltrain 29,754, Muni Metro 98,958, VTA LR 14,622 and SMART 3,616 (FY2025). An upper bound on linked trips, because a BART–Muni or Caltrain–BART transfer counts twice. The sensitivity case uses the FY2019 sum (665,935) |
| Track capacity | 24 trains/h per direction: the Transbay Tube today (30 after the train-control replacement) |
| Train capacity | 805: 7 cars (NTD 2025 average consist) × 115 (BART planning load per car) |
| O&M per vehicle revenue hour (NTD 2024) | BART $412; light rail $481 (Muni + VTA); commuter rail $763 (Caltrain + SMART); people mover $442 |
| Worksite supplement | None. Travis AFB (about 7,500 active duty, omitted by LODES) is more than 10 km from any station |
| Out-of-sample data | BART 2025 fare-gate entries and station-to-station OD (250 weekdays); Caltrain FY2025 station boardings; VTA light rail October 2025 APC boardings. No station data exist for Muni Metro or SMART |

## 3. Pipeline checks

| Check | Bay Area | Washington |
|---|---|---|
| Run-time model, design mode (R²) | 0.62. 0.85 without the one outlier: the scheduled 12-minute timed transfer at Pittsburg/Bay Point → Antioch (eBART). BART publishes whole-minute times | 0.877 |
| Run-time model by mode (R²) | commuter rail 0.74; light rail 0.19 (street running, signal priority) | — |
| Alignment rule, 5-fold CV accuracy | 0.65 on 49 BART segments | 0.77 on 100 |
| Candidate universe | 882 stations (274 fixed + 608 candidates), 1,763 edges | 508 stations, 1,099 edges |
| Maximum candidate edge (rule) | 13.0 km (BART West Dublin–Castro Valley hop): admits new bay crossings | 6 km pinned (rule: 8.8 km) |

## 4. Results

| Network | Capital cost (P50) | User benefit | Added benefit | Weekday trips (90% range, choice coefficients only) | User-benefit BCR |
|---|---|---|---|---|---|
| Bay Area rail today | $171B (replacement) | $826M/yr | — | 319k (305–331k) | — |
| + committed (BSVII, Eastridge, Healdsburg) | sunk | $835M/yr | +$8M/yr | 322k | n/a |
| Expansion, $10B budget | +$9.9B | $914M/yr | +$79M/yr | 348k | 0.056 |
| Expansion, $25B budget | +$24.9B | $931M/yr | +$97M/yr | 352k | 0.038 |
| Expansion, $50B budget | +$50.0B | $965M/yr | +$130M/yr | 366k | 0.027 |
| Greenfield redesign | $170B (replacement) | $1,177M/yr | +$350M/yr vs. today | 430k | 0.25 (does not dominate) |

- **Returns fall as the budget grows.** User-benefit BCRs fall from 0.056 ($10B) to 0.027
  ($50B). These ratios count rider time savings only. Ridership error can run in either
  direction. They should not be compared with another region's: BCRs scale directly with
  κ, which is fitted separately in each region.
- **The designs:**
  - The $10B design adds new BART services on existing track and short new links in the
    East Bay (San Lorenzo–Daly City, Oakland–Livermore, Richmond–Martinez,
    Berkeley–Jack London Square).
  - From $25B up, every design builds a **second bay crossing** from San Francisco
    toward Richmond / West Contra Costa: about 12 km of water, priced as tunnel plus
    the water premium. Link21 studies the same kind of crossing.
  - The 6 km edge limit from Washington would have ruled this out.
- **A from-scratch heavy-rail network would carry far more benefit (+42%), but at
  much higher operating cost.** It replaces five operators' lines with ten heavy-rail
  lines at 4–8 minute peak headways. Its O&M is $3.1B/yr against $1.6B/yr, so unlike
  Washington's redesign it does not dominate the existing network (BCR 0.25).
  - The benefit gain is surely overstated. The model cannot represent short-trip
    light rail (§5 of TRANSFERABILITY.md), so the light-rail and commuter-rail lines
    it replaces are undervalued.
- **Equity:**
  - The share of residents reaching fewer than 100,000 jobs within 45 minutes falls
    from 45.3% today to 39.0% ($10B) and 38.3% ($50B); for low-income residents,
    from 41.5% to 36.0% and 35.0%.
  - Access here is by rail, reached on foot or by a bus or car
    feeder at 25 km/h that the model gives everyone, or by walking alone. Bus-only trips are
    not counted. The levels depend on that assumption.
- **Committed projects:**
  - The three projects add 3,460 weekday trips; BART Silicon Valley Phase II accounts
    for 3,080 of them (`outputs/bayarea/validation/committed_without_bsvii.json`).
  - The model gives BSVII's four stations 3,700 weekday entries, about 26% of FTA's
    current-year forecast of 14,200 daily linked trips (FTA risk assessment, 2024).
  - Washington's Purple Line received about 7% of its forecast, so the
    under-prediction against forecasts is milder here but in the same direction. Against
    *observed* riders on a recent extension the error reverses: the model over-predicts
    Milpitas and Berryessa by 42% ([VALIDATION.md](../VALIDATION.md) §7).
- **Robustness:** across 14 one-at-a-time sensitivity cases:
  - every expansion's gain stays positive ($10B: +$61–166M/yr; $50B: +$40–272M/yr);
  - the greenfield benefit stays 29–45% above today's network;
  - design rankings hold (Spearman ρ ≥ 0.98), except when the station choice set is
    cut to two stations (ρ = 0.80).
- **Search:**
  - Every scenario's algorithm differences are significant (Friedman p < 10⁻⁶).
  - The best algorithms are greedy ($10B), simulated annealing ($25B, greenfield)
    and ALNS ($50B); in Washington they were NSGA-II and SA.
  - The trips-objective design for $25B scores slightly higher on user benefit than
    the user-benefit design (+0.6%), so the $25B search is not fully converged.

### Earlier run with understated water-crossing costs

The first full optimization priced open-water km at the edge's own alignment class plus
the premium. Its $25B and $50B designs had the same crossing and gains of +$122M and
+$156M a year, but they would have cost about 40% more under the stated assumption. The
results above come from re-optimizing with `cost.water_alignment: tunnel`; the earlier
summary is kept in `outputs/bayarea/validation/summary_water_as_classified.csv`.

## 5. Reproducing

```bash
make all REGION=bayarea      # about 5 h, mostly the optimization on 8 cores
```
