# Validation

Every model component is checked against data it was **not** fitted to, where
such data exist. The numbers below are for the **Washington** case study; they are
reproduced by `make model evaluate REGION=dc` and stored in `outputs/dc/validation/`.
The same checks for the Bay Area, and a side-by-side comparison, are in
[TRANSFERABILITY.md](TRANSFERABILITY.md) §5 and [regions/bayarea.md](regions/bayarea.md).
San Diego's checks, several of which are weak, are in
[regions/sandiego.md](regions/sandiego.md) §3.

## 1. Run-time model (`runtime_fit.json`)

A kinematic model (top speed, acceleration, braking, dwell) fitted to the 101
directed station-to-station segments of the WMATA GTFS.

| Statistic | Value |
|---|---|
| R² (segment times) | 0.877 |
| Mean absolute error | 17.4 s per segment |
| MAPE | 14.0% |
| Implied vs. observed system average speed | 50.1 vs. 50.1 km/h |
| Fitted top speed / accel = decel / dwell | 93 km/h / 0.48 m/s² / 18 s |
| Track length ÷ straight-line distance | 1.062 |

Acceleration and braking are only weakly identified separately (the test suite
checks recovery of synthetic parameters to ±30%), so they are constrained equal.
The error of 17 s per segment is small compared with the 2-minute average segment time.

## 2. Alignment classifier (`alignment_classifier.json`)

The three-parameter rule that assigns each candidate segment to tunnel, elevated or
at-grade construction was calibrated on OSM `tunnel=*`/`bridge=*` tags along
existing Metrorail track.

| | Value |
|---|---|
| Training accuracy | 0.80 |
| 5-fold CV accuracy | 0.77 |
| km by class, OSM truth (tunnel / elevated / at-grade) | 81.3 / 16.9 / 115.3 |
| km by class, rule | 86.2 / 31.7 / 95.6 |

The rule over-predicts elevated track by about 15 km. Because elevated track costs
more than at-grade (P50 $324M vs. $223M per km), this biases costs slightly upward.
Tunnel km, which dominate cost, are within 6%.

## 3. Mode-choice model (`choice_model.json`, `feeder_profile.csv`)

Binary logit estimated by binomial maximum likelihood on 1,557 ACS tracts
(B08301_012, "subway or elevated rail", 2020–24) with WMATA as the network in
place. Uncertainty comes from a 200-draw cluster bootstrap over tracts.

| Coefficient | Estimate | Bootstrap SD |
|---|---|---|
| ASC | −4.568 | 0.367 |
| Generalized cost (per min) | −0.0331 | 0.0031 |
| ln(distance) | 0.507 | 0.147 |
| Zero-vehicle household share | 1.525 | 0.320 |
| ln(1 + destination job density / 1000) | 0.993 | 0.080 |

All signs are as expected, and every coefficient is more than 3 bootstrap SDs from
zero. A 10-minute cut in generalized cost raises the odds of using rail by a factor
of e^0.33 ≈ 1.39.

| Fit statistic | Value |
|---|---|
| Mean negative log-likelihood per tract | 294.9 |
| Weighted R² of tract shares, in sample | 0.645 |
| Weighted R², **leave-one-county-out** | **0.462** |
| Observed vs. predicted regional share | 4.79% vs. 4.74% |
| Share of observed Metrorail commuters in tracts the model cannot serve | 1.5% |
| Pearson dispersion φ (served tracts) | 63 |

The large φ means tract shares vary far more than binomial sampling allows. That is
expected from unobserved tract-level heterogeneity, and it is why uncertainty comes
from the cluster bootstrap and not from the binomial Hessian.

### Feeder access range

How far commuters may travel by bus or car to reach a station
(`access.feeder_max_km`) is not observed, so it was chosen from the data. For each
range, the access tables were rebuilt and the logit re-estimated, and held-out-county
fit was measured (`choice.feeder_profile`):

| Feeder range | Commuters with a rail option | NLL per tract | Held-out NLL per tract | Held-out R² | β_gc |
|---|---|---|---|---|---|
| 15 km (earlier draft) | 62% | 332.5 | 336.2 | **0.557** | −0.058 |
| 20 km | 66% | 322.6 | 326.4 | 0.547 | −0.054 |
| 25 km | 71% | 306.3 | 310.8 | 0.504 | −0.042 |
| **40 km (used)** | 78% | 294.9 | **300.3** | 0.462 | −0.033 |
| 60 km | 79% | 292.0 | 297.9 | 0.441 | −0.029 |

**The two out-of-sample criteria disagree.**
- **Held-out log-likelihood** improves steadily with range. With 15 km, 38% of commuters
  have no rail option at all, including outer-suburban tracts where ACS records
  Metrorail commuters, and the likelihood penalizes predicting zero for them heavily.
- **Held-out R²** of shares falls with range. To reach outer-suburban riders, the
  model flattens β_gc, and that fits the high-share inner tracts, which dominate a
  commuter-weighted R², less well.

The range was chosen by held-out log-likelihood. It is a proper scoring rule and the
criterion the model is estimated on, whereas R² of shares ignores the zero-prediction
failure. Gains flatten beyond 40 km.

**The choice matters for results:** user benefit scales with 1/|β_gc|, so 15 km
would value the same time savings about 43% lower. The 15, 25 and 60 km ranges are
therefore sensitivity cases (§8).

### Scale factor

κ = 3.04 converts modeled rail commuters (144,300 on the baseline) into average
weekday station entries. It is fitted so the WMATA baseline reproduces **438,000**
(WMATA FY2025; source in `data/reference/calibration_targets.yaml`). κ absorbs
non-work trips, the return leg, and LODES/ACS definitional differences. It is held
fixed when networks are compared, so designs are compared on the commute
response, scaled. The FY2019 figure (610,000) is a sensitivity case (§8).

## 4. Transfers and the station choice set (`choice_set_selection.csv`)

**This is a known limitation of the model.** The model gives **0.017 transfers per
trip**. The observed figure is **0.30**: NTD counts 179.6 M unlinked boardings
against WMATA's 138.6 M station entries in FY2025, so each entry carries 1.30
boardings. §5 shows where the gap comes from.

Restricting each zone end to its k cheapest-access active stations was tested. For
each k the logit was re-estimated and κ refitted:

| k | Tract R² | Station r | Station MAPE | Transfers/trip | Δ trips, adding Purple Line | Flow made worse off |
|---|---|---|---|---|---|---|
| 1 | 0.665 | 0.695 | 0.369 | **0.350** | **−6,982** | 5.0% |
| 2 | 0.654 | 0.773 | 0.317 | 0.202 | **−3,696** | 3.9% |
| 3 | 0.646 | 0.765 | 0.338 | 0.142 | **−2,299** | 3.4% |
| 4 | 0.643 | 0.766 | 0.348 | 0.104 | **−1,623** | 3.1% |
| **32 (used)** | 0.645 | 0.778 | 0.360 | 0.017 | **+1,531** | **0%** |

(Station statistics exclude the two airports.)

Smaller choice sets move transfers toward the observed rate. **But every k < 32
makes the committed Purple Line lose riders.** New Purple stations become among the
k cheapest-access stations for nearby zones and push Red Line stations out of their
choice set, which no real rider would accept. A network-design model in which added
service loses riders would steer the optimizer away from stations near existing
lines. Monotonicity in added service was therefore treated as a hard requirement,
and k = 32 is used. k = 2 is a sensitivity case (§8).

## 5. Observed station-to-station trips (`od_observed.json`, `od_observed_pairs.csv`)

WMATA's fare-card OD table for October 2015 is no longer published, so it was
recovered from the Internet Archive (`odvalidation.py`). Station pairs were never
used in estimation. The comparison uses shares, because the 2015 levels predate the
pandemic and the Silver Line's second phase. The table also rounds each
quarter-hour cell up to at least one trip, which inflates its total.

| Check | Observed | Model |
|---|---|---|
| Station-pair share correlation (4,095 pairs, 91 stations) | — | Pearson r 0.58, Spearman ρ 0.37 |
| Station share correlation (entries + exits) | — | r 0.80 |
| Mean station-to-station rail time | 25.0 min | 16.6 min |
| Trip-time distribution overlap (coincidence ratio) | — | 0.59 |
| Transfers per trip | **0.36** (observed OD assigned to the model network) | 0.017 |

Two conclusions follow.

1. **Routing is consistent with observed transfer rates.** When the *observed* trips are
   assigned to the model network, they make 0.36 transfers per trip, close to the
   0.30 implied by NTD. The transfer gap is therefore not mainly a routing error. This
   does not test which line riders choose.
2. **The model's trips are too short.** About a third of modeled rail trips take
   under 10 minutes (observed: 12–14%), and trips over 30 minutes are
   under-represented. Short trips within one line rarely need a transfer, so this
   explains most of the transfer gap.

**Cause.** The binary rail-or-not logit has no level-of-service term for the
competing modes. It cannot represent that walking and buses win short trips while
the car's advantage grows with distance. Two fixes were tried:
- Adding linear-distance and short-trip terms did not fix it.
- Using the observed band shares as a second estimating equation, a
  trip-length-distribution moment with an analytic gradient
  (`choice.Estimator.set_tld`), conflicts with the ACS shares. At a weight strong
  enough to bring the short-trip share near the observed value, the ACS fit
  worsens by 3%, the job-density coefficient collapses to zero, and long trips
  remain under-predicted.

The primary model is therefore estimated on ACS shares only. The trip-length-calibrated
model is a **sensitivity case** (`trip_length_calibrated`, n_eff = 200,000), under
which every design is re-evaluated (§8).

**Consequence for design.** The objective over-rewards short, central service and
under-rewards long radial lines. The structural fix is a multinomial model with auto
and bus skims; see `SCIENTIFIC_ASSESSMENT.md`.

## 6. Station entries, out of sample (`station_entries.csv`)

The model was **not** fitted to station counts. It is compared with average
weekday entries by station from the WMATA ridership portal (98 stations matched).
The two totals differ: the portal entries sum to 495,724, which is 13% above the
438,000 the model is scaled to. Correlations are unaffected, but percentage errors
include that gap.

| | All stations | Excluding airports |
|---|---|---|
| Pearson r | 0.775 | 0.778 |
| Spearman ρ | 0.698 | 0.720 |
| R² on log entries | 0.31 | 0.38 |
| Median absolute % error | 37% | 36% |
| Within ±50% | 70% | 72% |

Residuals follow interpretable patterns:

- **Under-predicted:** stations whose ridership is mostly non-commute. Smithsonian
  (modeled at 6% of observed; tourism), National Airport (14%), Federal Triangle and
  Federal Center SW (visitors, plus federal jobs the LODES supplement does not
  cover), and Stadium-Armory (events). Some Prince George's County stations are also
  under-predicted: Hyattsville Crossing, West Hyattsville and Suitland are at about a
  third of observed.
- **Over-predicted:** Metro Center and Farragut North (about 1.8×). The model loads
  each block group's jobs onto its best station; real riders spread across the dense
  cluster of downtown stations within a few minutes' walk. Peripheral park-and-ride
  stations (Van Dorn St 3.3×, Reston Town Center 2.8×, Herndon 1.9×) are also
  over-predicted, because feeder access is modeled as uniform and does not see
  parking supply.

## 7. External checks: the Purple Line forecast and recent openings

The Purple Line (Bethesda–New Carrollton light rail, opening 2027) has an independent
forecast. The Maryland Transit Administration forecast **74,160 weekday boardings in
2040** (FEIS-era travel forecasts, as reported in the Montgomery County Planning staff
report on the Purple Line mandatory referrals, 2014,
<https://www.montgomeryplanningboard.org/agenda/2014/documents/PurpleLineMandatoryReferralsFINAL_000.pdf>);
FTA's figure without Metrorail transfer riders is about 50,000.

The model gives the Purple Line **5,032 weekday boardings**, about 7% of the MTA
forecast. The forecasts are for 2040, all trip purposes and pre-pandemic travel; the
model is for 2024 commuting scaled to FY2025 entries. Those differences explain a factor
of perhaps two to three, not fifteen. The rest comes from two documented structural
limits (`SCIENTIFIC_ASSESSMENT.md`):

1. **Too few transfers.** The model makes 0.017 transfers per trip against 0.30–0.36
   observed (§4, §5). With a 32-station choice set and 40 km feeder access, a traveler
   whose best path is "bus to Purple Line, transfer to the Red Line" is instead
   assigned a feeder trip directly to a Red Line station. Most of the Purple Line's
   forecast market is exactly this transfer traffic.
2. **No competing bus level of service.** The binary logit cannot represent riders
   switching from a crosstown bus to a faster crosstown train; such a trip is "not
   rail" before and after.

The same mechanisms show on the existing network: the Orange Line, which shares track
with the Silver Line, is assigned 17k boardings against 99k on the Silver Line,
because all-or-nothing assignment without common-lines pooling sends every rider to
one of the parallel services.

**Recent openings point the other way.** Five tests each removed a recently opened
segment, refitted the model without its corridor and predicted the segment's riders. All
five came out too high:

| Segment | Predicted ÷ observed riders |
|---|---|
| San Diego Mid-Coast | 1.95 |
| Silver Line Phase 2 | 1.63 |
| Silver Line Phases 1 and 2 | 1.54 |
| BART Milpitas and Berryessa | 1.42 |
| Potomac Yard (infill station) | 1.18 |

These are not true forecast tests, because some of the input data are from after the
openings.

**Consequence.** Crosstown and transfer-fed lines are undervalued, and outer extensions
are over-predicted. Added ridership and user benefit can therefore be wrong in either
direction, and so can the benefit–cost ratios, which count rider time savings only.
Design *rankings* are less affected (§8), but a crosstown-line design is penalized
relative to a radial one. A multinomial model with bus skims and frequency-based assignment is the
fix (`SCIENTIFIC_ASSESSMENT.md`, remaining gaps).

## 8. Sensitivity of conclusions (`sensitivity.json`)

Each case changes one assumption, re-estimates the choice model when the assumption
affects behavior, and re-evaluates every design. Columns give the Spearman correlation
of the ten networks' user-benefit ranking with the base case, the change in each
expansion's added benefit over Metrorail + Purple Line, and the greenfield design's
benefit advantage over Metrorail at the same replacement cost.

| Case | Rank ρ | Δ gain, $10B | Δ gain, $25B | Δ gain, $50B | Greenfield vs Metrorail |
|---|---|---|---|---|---|
| *base* | 1.00 | (+$75M/yr) | (+$117M/yr) | (+$152M/yr) | +6.8% |
| `transfer_penalty=5` | 1.00 | +1% | +2% | +0% | +7.1% |
| `transfer_penalty=15` | 1.00 | −1% | −1% | −0% | +6.7% |
| `wait_weight=1.5` | 1.00 | −6% | −7% | −5% | +5.0% |
| `walk_circuity=1.15` | 1.00 | −1% | −1% | +0% | +6.7% |
| `walk_circuity=1.45` | 1.00 | +1% | +0% | −0% | +6.9% |
| `feeder_penalties×0.5` | 1.00 | +0% | +5% | +3% | +6.8% |
| `feeder_penalties×1.5` | 1.00 | −0% | −4% | −1% | +6.8% |
| `no_worksite_supplement` | 0.96 | −11% | −17% | −10% | +6.1% |
| `worksite_supplement_incl_low_conf` | 1.00 | +0% | +1% | +1% | +6.8% |
| `scale_target=FY2019 (610k)` | 1.00 | +39% | +39% | +39% | +6.8% |
| `station_choice_set_k=2` | 0.82 | −20% | −15% | −50% | +8.0% |
| `trip_length_calibrated` | 0.96 | +10% | +31% | +54% | +10.0% |
| `feeder_max_km=15` | 0.96 | −17% | −23% | −25% | +11.2% |
| `feeder_max_km=25` | 0.96 | −8% | −11% | −11% | +8.4% |
| `feeder_max_km=60` | 1.00 | +5% | +6% | +6% | +6.1% |
| `unit_costs=P80` | 1.00 | +0% | +0% | +0% | +6.8% |

What survives every case:

- **Design rankings.** ρ ≥ 0.96 in 15 of 16 cases. The exception (ρ 0.82) is the
  two-station choice set, which §4 rejects because adding the Purple Line then *loses*
  riders.
- **The greenfield result.** A network designed from scratch at Metrorail's
  replacement cost yields 5–11% more user benefit than Metrorail in every case run. Line
  pooling is not among them: if riders can board whichever suitable line comes first, the
  lead falls to 3.6% (the redesign was not re-optimized for that).
- **The ordering of the budgets.** A larger budget buys more benefit, at a falling rate
  per dollar, in every case except that same two-station choice set, where the $50B
  design gains less than the $25B design.

What moves:

- **Benefit levels.** The FY2019 (pre-pandemic) ridership scale raises every gain by
  39%, the size of the post-pandemic ridership loss. The trip-length-calibrated model
  raises the $50B gain by 54%, because the base model favors short trips (§5). The
  recent openings in §7 point the other way, so this is not evidence that the gains are
  too low. Restricting feeder access to 15 km lowers gains by 17–25%.
- **The federal worksite supplement** matters for every expansion (−10 to
  −17% without it), because their lines serve worksites that LODES under-reports.

P80 unit costs change no benefit, only cost: P80 capital is about 1.5× P50, which
lowers each expansion's BCR by roughly a quarter once O&M is included. The discount rate also
changes cost only: at 3.1% instead of 7%, the expansions' BCRs rise from 0.059, 0.047
and 0.034 to 0.080, 0.069 and 0.052.

## 9. Optimizer benchmark (`outputs/benchmarks/utrp_summary.csv`)

The same algorithm implementations used on the DC problem were run on the standard
route-network design instances (Mandl 1979; Mumford 2013): 5 seeds × 10,000
evaluations each. The measure is C_p, mean passenger travel time plus 5 minutes per
transfer. Gaps are relative to the best published C_p, mean over seeds.

| Instance | Best known | Greedy | Sim. annealing | ALNS | Genetic | NSGA-II | MMAS | Random |
|---|---|---|---|---|---|---|---|---|
| Mandl | 10.18 | 2.3% | **1.0%** | 2.0% | 2.5% | 7.8% | 12.1% | 9.8% |
| Mumford0 | 14.09 | 9.3% | **8.5%** | 10.7% | 22.9% | 39.1% | 43.6% | 42.1% |
| Mumford1 | 21.69 | **8.5%** | 13.4% | 14.1% | 24.2% | 33.4% | 32.8% | 31.7% |
| Mumford2 | 24.92 | **4.3%** | 10.1% | 9.7% | 13.1% | 16.5% | 16.5% | 15.6% |
| Mumford3 | 27.60 | **3.4%** | 8.5% | 8.3% | 10.5% | 13.1% | 13.0% | 12.1% |

**Reading.** Greedy construction, simulated annealing and ALNS come within about 1–14% of
the best published route sets (greedy 2–9%, simulated annealing 1–13%, ALNS 2–14%), which come from specialized methods with 10⁵–10⁶
evaluations. That is evidence that the search used on the DC problem is competent.
MMAS and NSGA-II do no better than random search here: as implemented, they do not
exploit structure within a 10,000-evaluation budget on whole-route-set design.

On the DC problem, which chooses a few lines from a pool rather than a whole route
set, NSGA-II has the best median in every expansion and simulated annealing in the
greenfield (Friedman p = 0.003 at $10B and < 10⁻⁴ elsewhere). In the expansions the leading
three algorithms are within about 1% of each other on *total* benefit, but most of that
is the existing system. On *added* benefit, the third-best algorithm's median is 19%, 16%
and 13% below the best at $10B, $25B and $50B. The $50B search is also not fully
converged: the design found with the trips objective adds more benefit (+$156M a year)
than the one found with the benefit objective (+$152M), and a design from the search before
the train-cost correction, which still fits the budget, adds +$160M. The benchmark result is why the paper
draws conclusions about *designs* from the leading algorithms rather than about
which metaheuristic is best in general.

## 10. Invariants tested in CI (`tests/`)


- The baseline reproduces the calibration target to 0.1%.
- The fused Numba kernel and the pure-NumPy reference agree to 10⁻⁵.
- Adding a line never increases any OD pair's generalized cost.
- Adding the committed Purple Line increases modeled ridership.
- Assignment conserves trips: station entries sum to modeled trips, and boardings
  are at least trips.
- Every candidate station has a unique name.
- Unit tests cover the logit gradient (vs. finite differences), the Dijkstra skim
  on toy graphs, Deb's feasibility ordering, the hard evaluation budget (cache hits are free), the line key's
  orientation invariance, the run-time fit, and statistics helpers.
- The trip-length moment's analytic gradient matches finite differences.
- Hypervolume matches a hand computation; benefit–cost and CIG accounting match
  worked examples.
- The choice model's sign rule binds only when violated; cross-validation uses counties
  or compact blocks; alternative technologies replace the design rules without touching
  the region's own; exported bundles never contain NaN.
- In the web app, the change between two networks computed in the browser equals the
  pipeline's `incremental` figures for every exported design.
- The UTRP evaluator reproduces a published Mandl solution exactly (C_p 10.27, 95.4%
  of demand direct).
