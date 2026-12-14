# Does the method transfer? Washington → San Francisco Bay Area

**Question.** Is remetro a method that can be applied to any metro area, or a
Washington study whose choices only work for Metrorail? To find out, the complete
pipeline was run on a second, deliberately different region: the nine-county San
Francisco Bay Area, whose "existing metro" spans BART, Caltrain, Muni Metro, VTA light
rail and SMART.

**Answer, in short.** The *method* transfers: the same model structure, estimation,
validation, cost model, optimizers and evaluation ran on the Bay Area without
redesign. Out of sample it validates there at least as well as in Washington. The
*implementation* did not transfer as built. Making it run needed about a dozen
generalizations, listed in §3. Each one came from a Washington-specific assumption
hard-wired into the code or the data handling, not from a flaw in the method. Three
of them affect scientific validity in both regions and are now explicit rules:

- the census mode category must match the network definition;
- the commute shed must be chosen by a rule;
- the maximum candidate edge must come from the existing network rather than a
  constant.

The Bay Area also shows where the method itself stops working: commute-only demand
cannot explain short-trip light rail (VTA). A third region, San Diego, runs into that limit
across its whole network (§8).

## 1. Why the Bay Area is a hard test

| Property | Washington | Bay Area | What it stresses |
|---|---|---|---|
| Operators in the network | 1 (WMATA) | 5 (BART, Caltrain, Muni, VTA, SMART) | GTFS parsing, ids, transfers, ridership targets |
| Technologies | heavy rail (+ committed light rail) | heavy rail, commuter rail, light rail, people mover | costs, fleet, O&M, run times, alignment truth, track sharing |
| ACS rail categories | 12 only | 12, 13, 14, which also contain out-of-network rail | the estimation target |
| Geography | one core, river crossings < 1 km | bay crossings of 5–14 km, polycentric (SF, Oakland, San José) | candidate edges, water premium |
| Committed projects | one new line (Purple Line) | three extensions of existing lines | committed-network construction |
| Observed OD | WMATA 2015 (name-matched, pre-pandemic) | BART 2025 (code-matched, current) | validation data handling |
| Worksites missing from LODES | large, near rail (Pentagon, Capitol) | one large one, far from rail (Travis AFB) | supplement as optional input |

## 2. Washington reproduces exactly

Every change was checked against Washington before it was used on the Bay Area. The
generalized pipeline was run on a copy of the Washington config in a separate region
folder, and every processed file was compared with the published one:

| Output | Result |
|---|---|
| zones, OD, tract modes, zone shapes | identical |
| candidate stations, candidate edges, access tables, alignment classifier, station names | identical (edges gain `mode`, `line`, `overlay` columns) |
| `wmata.json`, `wmata_purple.json` | identical except an added `distance_source` field; the generic parser picks the same service day |
| segment table, run-time fit | identical values; added `mode`/`system` columns and per-mode fits |
| cost parameters, calibration targets | identical values; added `n_projects`; ridership key renamed |
| station validation | identical to the last digit |

The Washington integration tests and the unit suite pass.

## 3. What had to change, and what each change says about validity

Each item is a Washington assumption that was built into the code. The "validity" column
says whether it only blocked the Bay Area run (**plumbing**) or could bias results in any
region (**method**).

| # | Washington assumption | What broke in the Bay Area | Now | Kind |
|---|---|---|---|---|
| 1 | Network = one GTFS feed, route type 1, names like "Red Line" | 5 feeds, 3 route types; heritage streetcars, bus bridges and event services mixed in; BART publishes one route per direction | Systems with route-type and pattern selection, per-route modes, directional merging, id prefixes | plumbing |
| 2 | `shape_dist_traveled` in miles; `calendar.txt` present | Caltrain/SMART in metres, VTA in km; some feeds use only `calendar_dates` | Unit detected from the track/crow-fly ratio; service day from both calendar files; shape projection fallback | plumbing (silent 1,609× error otherwise) |
| 3 | Committed project = one new line from MDOT layers | Three projects, all extensions of existing lines | `new_line` and `extension` project kinds | plumbing |
| 4 | Costs, fleet, O&M for one technology | Four technologies with O&M from $412 to $763 per vehicle revenue hour | Mode-aware cost tables, fleet and O&M groups; express patterns over existing track not costed twice | method (replacement cost and O&M of the existing network) |
| 5 | ACS line 12 is "the network" | Lines 13 and 14 needed, but they also count Amtrak, ACE and Sacramento light-rail riders | `acs_rail_lines` per region, and the **out-of-network-rail rule** | **method** (§4) |
| 6 | Commute shed by judgment | No basis for a Bay Area list | `commute-shed` rule (≥ 10% and ≥ 5,000 workers into the design area) | **method** (§4) |
| 7 | Maximum candidate edge 6 km | Rules out every new bay crossing (the Transbay Tube hop is about 10 km) | Rule: the longest existing design-mode hop (Bay Area 13.0 km; Washington would be 8.8 km) | **method** |
| 8 | Feeder range 40 km chosen from a profile by eye | The profile needed a rule | Rule: the shortest range within 1% of the best LOCO likelihood (selects 40 km for Washington) | method (made explicit) |
| 9 | Greenfield line length cap 70 km | The longest Bay Area line is longer | Rule: the longest existing design-mode line, rounded up | method |
| 10 | Track capacity cap applies to every line | Existing lines above the cap would be infeasible | Cap = max(capacity, existing frequency) | plumbing |
| 11 | New lines may share any existing track | Heavy rail on light-rail track | `share_track: same_mode` default (Washington keeps `any`) | method |
| 12 | Validation data are WMATA files and names | BART codes, Caltrain and VTA boardings, several sources | Config-driven validation (by id or name, entries or boardings, several sources) | plumbing |
| 13 | Ridership target = one operator's entries | Five operators; transfers counted twice | Sum stated as an upper bound; FY2019 sum in the sensitivity analysis | method (documented) |
| 14 | Worksite supplement always applied | No Bay Area file | Optional input; sensitivity cases only where configured | plumbing |
| 15 | Service runs all day at the peak/off-peak headways (Metrorail-like), so modeled vehicle hours are close to NTD (factor 0.86) | Peak-oriented commuter rail: modeled vehicle hours are 2.8× NTD (factor 0.36; people mover 0.42; BART 0.81); SMART runs 2-car trains under the commuter-rail default of 7 | O&M calibrated to NTD per mode group, so existing-network O&M is right; the service-hours template is reported, not fixed (new lines are heavy rail) | method (documented) |
| 16 | Water crossings are short river crossings, so a premium added to the edge's own alignment class is adequate | 8–9 km open-bay crossings classed "elevated" or "at grade" (the rule sees a highway-bridge corridor) were priced at $620–720M/km instead of the stated tunnel + 50% (about $1,190M/km). The first Bay Area optimization's $25B design would have cost about $35B | `cost.water_alignment: tunnel` (default): every water km at the tunnel rate + premium; Washington keeps its published `as_classified`. Bay Area re-optimized | **method** |
| 17 | Paths, file names, labels "wmata", "Metrorail" in every stage, the web app and the report | Everything | Region-namespaced paths, network roles, `metro_name` | plumbing |

Two latent bugs surfaced along the way and are fixed:

- **Optimizer cache.** Runs were cached without their evaluation budget, so a `--quick`
  run would have been reused by a later full run.
- **Candidate-id test.** A station id was classed as a candidate if it began with "C",
  which also matches Caltrain's `CT_` prefix.

## 4. The three method findings

### 4.1 The census mode category must match the network definition

The ACS asks for the *mode* of the commute, not the operator. In Washington the model
used line 12 ("subway or elevated rail") and the network was Metrorail, so the two
matched. In the Bay Area the network definition (all rail except Amtrak, ACE and
heritage streetcars) needs lines 12, 13 and 14. But lines 13 and 14 also count
riders of rail outside the network:

- Sacramento light rail: 3,242 commuters;
- ACE from San Joaquin County: 1,093;
- the Capitol Corridor.

Left in, the estimator has only one way to explain those commuters: let them drive
ever further to BART. The feeder-range profile then ran to the top of its grid, with
the effect below.

| | Without the rule | With the rule |
|---|---|---|
| Feeder range selected | 60 km (top of the grid) | 25 km (interior) |
| β_gc | −0.022 | −0.049 |
| LOCO-weighted R² at the selected range | 0.31 | 0.34 (on a harder sample: see below) |
| LOCO NLL, 15 → 60 km | falls throughout (224.7 → 217.2) | flattens (248.2 → 244.5) |

The rule: tracts whose nearest rail station (from the workers' centroid) belongs to an
out-of-network service are left out of estimation. That removes 1,280 of 2,947 tracts,
holding 14,429 observed rail commuters. Most are ring tracts far from any rail; the
rest are Alameda and Contra Costa tracts nearest an Amtrak or ACE station. The
remaining sample has fewer "easy zeros", which is why R² is lower on it.

Washington avoided this problem only because its line 12 coincides with Metrorail and
its commute shed stops short of Baltimore. The generic commute-shed rule would have
added Baltimore City (Baltimore Metro Subway riders answer line 12 too) and reproduced
the problem there.

### 4.2 The commute shed must be chosen by rule

Washington's nine ring counties were chosen by judgment. The rule (at least 10% and at
least 5,000 of a county's resident workers commute into the design area) keeps all
nine but would add about ten more. For the Bay Area the rule gives 14 counties, from
San Joaquin and Sacramento to Lake. A judgment ring cannot be reproduced in a second
region, so the Bay Area uses the rule. Washington keeps its published ring, and the
difference is stated in [regions/dc.md](regions/dc.md).

### 4.3 Geometry constants must come from the existing network

The 6 km maximum candidate edge was a Washington choice. Washington's own longest
Metrorail hop is 8.8 km. In the Bay Area it would rule out every new bay crossing (the
existing tube hop is about 10 km; Link21's crossing is about 8 km). The same applies
to the greenfield maximum line length (70 km). Both are now rules derived from the
existing system; Washington keeps its published values as stated overrides.

## 5. Validation in both regions

The Bay Area numbers come from data that played no role in estimation.

| Check | Washington | Bay Area |
|---|---|---|
| Choice model: tracts | 1,557 | 1,656 |
| In-sample weighted R² | 0.65 | 0.49 |
| Leave-one-county-out R² | 0.46 | 0.34 |
| β_gc (per min) | −0.033 | −0.049 |
| All coefficients > 3 bootstrap SD from zero, expected signs | yes | yes |
| Station counts, Pearson r (n) | 0.78 (98 WMATA stations, entries) | 0.85 (137 stations); by operator below |
|  · heavy rail, entries | 0.78 | BART 0.84 (50) |
|  · commuter rail, boardings | — | Caltrain 0.57 (ρ 0.88; over-predicted 53%) |
|  · light rail, boardings | — | VTA 0.07 (under-predicted 48%) |
| Observed OD, pair-share r / ρ | 0.58 / 0.37 (WMATA Oct 2015) | 0.75 / 0.79 (BART 2025) |
| Trip-time coincidence ratio | 0.59 | 0.85 |
| Mean trip time, observed vs. model | 25.0 vs. 16.6 min | 35.3 vs. 33.4 min |
| Transfers per trip: model vs. observed OD on the model network | 0.017 vs. 0.36 | 0.031 vs. 0.042 |
| Run-time model, design mode R² | 0.88 | 0.62 (0.85 without the eBART timed transfer) |
| Alignment rule, CV accuracy | 0.77 | 0.65 |

How to read this:

- **Heavy rail transfers, and validates better in the Bay Area than at home.** BART's
  station entries and its station-to-station pattern are reproduced better than
  WMATA's. The OD data also differ: BART 2025 is current and code-matched, while WMATA
  2015 is pre-pandemic and was matched by name.
- **Washington's known defect is not universal.** In Washington the model's rail trips
  were too short (16.6 vs. 25.0 min) and transfers far too few. In the Bay Area trip
  times nearly match (33.4 vs. 35.3 min), and so do transfers on the observed OD
  (0.031 vs. 0.042). The Washington defect reflects that region's geography (a dense
  core with many short trips competing with bus), not the method.
- **The method does not represent light rail.** VTA light rail carries short,
  non-commute, bus-like trips. A model of commuting by rail versus everything else
  places almost none of them correctly. Ridership of light-rail designs from this model
  should not be used as a forecast, which is why the design mode here stays heavy rail.
  San Diego does optimize light rail, because that is the question there; §8 says what its
  results can and cannot support.
- **Commuter-rail levels are not identified separately.** Caltrain's ranking is right
  but its level is not. One scale factor κ for the whole network cannot give BART,
  Caltrain and Muni their own levels. A per-mode constant would, but it would need
  per-mode ridership targets.

## 6. Results in both regions

| | Washington | Bay Area |
|---|---|---|
| Existing network: user benefit, trips | $1,658M/yr, 438k | $826M/yr, 319k |
| $10B expansion: added benefit, BCR | +$75M/yr, 0.059 | +$74M/yr, 0.061 |
| $25B expansion | +$117M/yr, 0.047 | +$96M/yr, 0.042 |
| $50B expansion | +$152M/yr, 0.034 | +$134M/yr, 0.029 |
| Greenfield vs. existing, user benefit | +6.8%, dominates (cheaper to run) | +42%, does not dominate (O&M +$1.5B/yr) |
| Sensitivity: minimum rank correlation | 0.82 (two-station choice set; otherwise ≥ 0.96) | 0.96 (two-station choice set; otherwise ≥ 0.98) |
| Model ridership of the committed new line vs. agency forecast | Purple Line about 7% | BSVII about 26% |

Diminishing returns to expansion show up in both regions. The BCRs should not be compared
between regions, because they scale with κ, which is fitted separately in each. The optimizers find designs a planner would recognize: in the Bay Area, a
second bay crossing toward Richmond once the budget allows it. The greenfield
comparison is where the regions differ. Washington's Metrorail is close to what the
model would build; the Bay Area's patchwork of five systems is not. That conclusion,
however, rests on a model that cannot value the light rail it would replace (§5), so it
is the least transferable result.

## 7. Verdict

| Component | Transfers as is? |
|---|---|
| Data pipeline (LODES, ACS, TIGER, GTFS, OSM) | Yes, after the GTFS generalization (§3, items 1–2) |
| Demand (commute OD, zones) | Yes; the commute shed now by rule |
| Network representation, run times | Yes, multi-operator and multi-mode |
| Mode-choice estimation | Yes, **if** the ACS categories match the network (out-of-network rule) |
| Validation | Yes; better agreement in the Bay Area |
| Capital and O&M costs | Yes; the reference class is thin for at-grade heavy rail and for light rail |
| Optimizers, objective, evaluation | Yes, unchanged |
| Light-rail or short-trip systems as design objects | **Not for ridership levels**: outside what a commute-only binary logit can represent. San Diego (§8) uses it to rank plans only |

**The method is general. The Washington implementation was not, but has been
generalized without changing the model.** A new US region now needs a config, its
region reference data (ridership, operations, validation counts, committed projects)
and the checks in [ADAPTING.md](ADAPTING.md). No code changes are needed.

## 8. A third region: San Diego

San Diego was added after the test above, to see what the method gives in a smaller region
that mostly has light rail. Details are in [regions/sandiego.md](regions/sandiego.md).

**The pipeline transferred, with four additions.** None changes the Washington or Bay Area
results.

| San Diego needed | Now |
|---|---|
| Two technologies compared, one of which the region does not have | `design.mode` and `design.alternatives`; run times and the alignment rule can be borrowed from another region |
| Cross-validation with one county and a small ring | Spatial blocks of tracts where there are too few counties |
| A job-density coefficient with the wrong sign, which would steer lines away from jobs | Sign rule: the coefficient is held at zero only if the free estimate violates its expected sign |
| Light rail in the street | `alignment.street_running`: arterial medians count as at-grade corridors |

**The behavioral model did not.**

| | Washington | Bay Area | San Diego |
|---|---|---|---|
| Workers commuting by rail | 4.8% | 3.9% | 0.6% |
| Held-out R² of the choice model | 0.46 | 0.34 | 0.20 |
| Station counts, Pearson r | 0.78 | 0.85 | 0.29 |
| Weekday trips per modeled commuter (κ) | 3.0 | 2.7 | 19.4 |

κ is a useful warning sign. At 3, commuting is a fair stand-in for all rail travel. At 19,
most riders are people the demand data never saw, and the model puts them where commuters
would be.

**What survives.** The plans of $10B and more agree with SANDAG's on *where* to build, and light rail beats a
metro for the same $10B in every sensitivity case. **What does not** is the size of the
gains: on a corridor like SANDAG's Purple Line the model predicts about three times SANDAG's
ridership, at little more than half its cost per km.

**Rule of thumb for a new region.** Check κ and the station correlation before optimizing.
If κ is far above 3, or the correlation is below about 0.5, the results can rank plans but
not appraise them.
