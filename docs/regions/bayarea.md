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

RESULTS_PLACEHOLDER
