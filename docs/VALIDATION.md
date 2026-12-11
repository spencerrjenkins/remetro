# Validation

Every model component is checked against data it was **not** fitted to, where
such data exist. All numbers below are reproduced by `make model evaluate` and
stored in `outputs/validation/`.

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
therefore sensitivity cases (§7).

### Scale factor

κ = 3.04 converts modeled rail commuters (144,300 on the baseline) into average
weekday station entries. It is fitted so the WMATA baseline reproduces **438,000**
(WMATA FY2025; source in `data/reference/calibration_targets.yaml`). κ absorbs
non-work trips, the return leg, and LODES/ACS definitional differences. It is held
fixed when networks are compared, so designs are compared on the commute
response, scaled. The FY2019 figure (610,000) is a sensitivity case (§7).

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
and k = 32 is used. k = 2 is a sensitivity case (§7).

## 5. Observed station-to-station trips (`od_2015.json`, `od_2015_pairs.csv`)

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

1. **The network, run times and routing are right.** When the *observed* trips are
   assigned to the model network, they make 0.36 transfers per trip, close to the
   0.30 implied by NTD. The transfer gap is therefore not a routing error.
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
which every design is re-evaluated (§7).

**Consequence for design.** The objective over-rewards short, central service and
under-rewards long radial lines. The structural fix is a multinomial model with auto
and bus skims; see `SCIENTIFIC_ASSESSMENT.md`.

## 6. Station entries, out of sample (`station_entries.csv`)

The model was **not** fitted to station counts. It is compared with average
weekday entries by station from the WMATA ridership portal (98 stations matched).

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

## 7. Sensitivity of conclusions

See §5 of the results (generated by `remetro sensitivity`; filled in below after
the full run).

## 8. Invariants tested in CI (`tests/`)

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
- The UTRP evaluator reproduces a published Mandl solution exactly (C_p 10.27, 95.4%
  of demand direct).
