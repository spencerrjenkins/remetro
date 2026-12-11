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

## 3. Mode-choice model (`choice_model.json`)

Binary logit estimated by binomial maximum likelihood on 1,557 ACS tracts
(B08301_012, "subway or elevated rail", 2020–24) with WMATA as the network in
place. Uncertainty comes from a 200-draw cluster bootstrap over tracts.

| Coefficient | Estimate | Bootstrap SD |
|---|---|---|
| ASC | −4.150 | 0.430 |
| Generalized cost (per min) | −0.0581 | 0.0047 |
| ln(distance) | 1.097 | 0.173 |
| Zero-vehicle household share | 1.639 | 0.329 |
| ln(1 + destination job density / 1000) | 0.946 | 0.093 |

All signs are as expected, and every coefficient is more than 5 bootstrap SDs from
zero. The GC coefficient implies that a 10-minute cut in generalized cost raises the
odds of using rail by a factor of e^0.58 ≈ 1.79.

| Fit statistic | Value |
|---|---|
| Weighted R² of tract shares, in sample | 0.669 |
| Weighted R², **leave-one-county-out** | **0.557** |
| Observed vs. predicted regional share | 4.79% vs. 4.63% |
| Share of observed Metrorail commuters in tracts the model cannot serve | 3.2% |
| Pearson dispersion φ (served tracts) | 61 |

The large φ means tract shares vary far more than binomial sampling allows. That is
expected from unobserved tract-level heterogeneity, and it is why uncertainty comes
from the cluster bootstrap and not from the binomial Hessian.

### Scale factor

κ = 3.09 converts modeled rail commuters (141,800 on the baseline) into average
weekday station entries. It is fitted so the WMATA baseline reproduces **438,000**
(WMATA FY2025; source in `data/reference/calibration_targets.yaml`). κ absorbs
non-work trips, the return leg, and LODES/ACS definitional differences. It is held
fixed when networks are compared, so designs are compared on the commute
response, scaled. The FY2019 figure (610,000) is a sensitivity case (§6).

## 4. Transfers and the station choice set (`choice_set_selection.csv`)

**This is a known limitation of the model.** Each OD pair uses the cheapest
combination of access station, rail path and egress station, chosen from every
active station among the 32 nearest. With that freedom the model avoids transfers:
it prefers walking a few hundred meters further, or taking a feeder, to a station on
the line that serves the destination. It gives **0.008 transfers per trip**. The
observed figure is **0.30**: NTD counts 179.6 M unlinked boardings against WMATA's
138.6 M station entries in FY2025, so each entry carries 1.30 boardings.

Restricting each zone end to its k cheapest-access active stations was tested. For
each k the logit was re-estimated and κ refitted:

| k | ACS NLL | Tract R² | Station r | Station MAPE | Transfers/trip | Δ trips, adding Purple Line | Flow made worse off |
|---|---|---|---|---|---|---|---|
| 1 | 516,394 | 0.689 | 0.701 | 0.366 | **0.283** | **−10,780** | 4.1% |
| 2 | 517,139 | 0.675 | 0.771 | 0.313 | 0.153 | **−5,864** | 3.3% |
| 3 | 517,663 | 0.667 | 0.763 | 0.340 | 0.104 | **−3,873** | 2.7% |
| 4 | 517,860 | 0.664 | 0.765 | 0.350 | 0.073 | **−2,870** | 2.5% |
| **32 (used)** | 517,629 | 0.669 | 0.778 | 0.346 | 0.008 | **+2,077** | **0%** |

(Station statistics exclude the two airports; observed transfers per trip = 0.296.)

Smaller choice sets move transfers toward the observed rate and slightly improve
the station fit. **But every k < 32 makes the committed Purple Line lose riders.**
New Purple stations become among the k cheapest-access stations for nearby zones and
push Red Line stations out of their choice set, which no real rider would accept. A
network-design model in which added service loses riders would steer the optimizer
away from stations near existing lines. Monotonicity in added service was therefore
treated as a hard requirement, and k = 32 is used. No monotone restriction can
raise the transfer rate: rules that do not depend on the network (distance caps,
fixed station ranks) leave the short downtown walks between lines untouched.

**Consequence for design.** The model gives riders more flexibility to avoid
transfers than they use in practice. It may therefore under-value transfer-free
service relative to coverage, and over-value parallel lines a short walk apart. The
sensitivity analysis re-runs every design with k = 2 (§6) to test whether the
conclusions depend on this.

The transfer shortfall is not all line-shopping. Even with k = 1 the rate is 0.28,
and the remainder is consistent with what a commute-only model cannot see:
non-work trips, and transfers riders make on the shared Orange/Blue/Silver trunk for
a faster train.

## 5. Station entries, out of sample (`station_entries.csv`)

The model was **not** fitted to station counts. It is compared with average
weekday entries by station from the WMATA ridership portal (98 stations matched).

| | All stations | Excluding airports |
|---|---|---|
| Pearson r | 0.775 | 0.778 |
| Spearman ρ | 0.696 | 0.719 |
| R² on log entries | 0.29 | 0.39 |
| Median absolute % error | 36% | 35% |
| Within ±50% | 68% | 70% |

Residuals follow interpretable patterns:

- **Under-predicted:** stations whose ridership is mostly non-commute. Smithsonian
  (modeled at 6% of observed; tourism), both airports (13% and 30%),
  Stadium-Armory (events), Federal Triangle and Federal Center SW (visitors, plus
  federal jobs the LODES supplement does not cover).
- **Over-predicted:** Metro Center and Farragut North (about 1.8–1.9×). The model
  loads each block group's jobs onto its best station; real riders spread across
  the dense cluster of downtown stations within a few minutes' walk. Peripheral
  park-and-ride stations (Van Dorn St 2.7×, Reston Town Center 2.5×, Herndon 1.8×)
  are also over-predicted, because feeder access is modeled as uniform and does
  not see parking supply.

These are the expected limits of a commute-only model. They matter more for
station-level loads than for network-level trips, which is what the optimization
compares.

## 6. Sensitivity of conclusions

See §5 of the results (generated by `remetro sensitivity`; filled in below after
the full run).

## 7. Invariants tested in CI (`tests/`)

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
