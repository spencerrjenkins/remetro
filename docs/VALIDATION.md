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
| ASC | −3.950 | 0.417 |
| Generalised cost (per min) | −0.0556 | 0.0041 |
| ln(distance) | 0.955 | 0.150 |
| Zero-vehicle household share | 1.794 | 0.344 |
| ln(1 + destination job density / 1000) | 0.980 | 0.088 |

All signs are as expected, and every coefficient is more than 5 bootstrap SDs from
zero. The GC coefficient implies that a 10-minute cut in generalised cost raises the
odds of using rail by a factor of e^0.556 ≈ 1.74.

| Fit statistic | Value |
|---|---|
| Weighted R² of tract shares, in sample | 0.675 |
| Weighted R², **leave-one-county-out** | **0.587** |
| Observed vs. predicted regional share | 4.79% vs. 4.63% |
| Share of observed Metrorail commuters in tracts the model cannot serve | 3.2% |
| Pearson dispersion φ (served tracts) | 60 |

The large φ means tract shares vary far more than binomial sampling allows. That is
expected from unobserved tract-level heterogeneity, and it is why uncertainty comes
from the cluster bootstrap and not from the binomial Hessian.

### Scale factor

κ = 3.09 converts modelled rail commuters (141,900 on the baseline) into average
weekday station entries. It is fitted so the WMATA baseline reproduces **438,000**
(WMATA FY2025; source in `data/reference/calibration_targets.yaml`). κ absorbs
non-work trips, the return leg, and LODES/ACS definitional differences. It is held
fixed when networks are compared, so designs are compared on the commute
response, scaled. The FY2019 figure (610,000) is a sensitivity case (§6).

## 4. Station choice set and transfers (`choice_set_selection.csv`)

Each OD pair is assigned to the cheapest combination of access station, rail path
and egress station. If *every* active station within reach is allowed, riders
"line-shop": instead of transferring, they walk or take a feeder to a station on
the line that serves their destination. The model then gives **0.008 transfers
per trip**. The observed figure is **0.30**: NTD counts 179.6 M unlinked
boardings against WMATA's 138.6 M station entries in FY2025, so each entry carries
1.30 boardings. A model with almost no transfers would undervalue connectivity in
network design.

The choice set is therefore restricted to the k cheapest-access *active*
stations at each zone end (`access.k_active`). k was selected among five values,
with the logit re-estimated and κ refitted for each:

| k | ACS NLL (total) | Tract R² | Station r | Station ρ | Station log-R² | Station MAPE | Transfers/trip |
|---|---|---|---|---|---|---|---|
| 1 | **516,394** | **0.689** | 0.701 | 0.630 | −2.63 | 0.366 | **0.283** |
| **2 (chosen)** | 517,139 | 0.675 | 0.771 | 0.722 | 0.423 | **0.313** | 0.153 |
| 3 | 517,663 | 0.667 | 0.763 | 0.733 | 0.422 | 0.340 | 0.104 |
| 4 | 517,860 | 0.664 | 0.765 | 0.733 | 0.427 | 0.350 | 0.073 |
| 32 | 517,629 | 0.669 | 0.778 | 0.719 | 0.385 | 0.346 | 0.008 |

(Station statistics exclude the two airports; observed transfers per trip = 0.296.)

- **k = 1** fits the ACS shares best and nearly reproduces the transfer rate. But
  it maps every block group onto a single station, so stations that are never
  "nearest" to a job centroid get almost nothing (Pentagon: 2 modelled entries vs.
  10,424 observed; Farragut West 10% of observed). That is an artefact of
  representing a block group by one point.
- **k = 2** gives the best station-entry fit (median error 31%, log-R² 0.42) and
  near-best correlation. It recovers about half of the observed transfers. The
  remainder is consistent with what a commute-only model cannot see: non-work
  trips, and transfers riders make on the shared Orange/Blue/Silver trunk for a
  faster train.

**Disclosure.** Station entries and the transfer rate were used for this one
structural choice. For k = 2 they are therefore not fully out-of-sample. No
coefficient was fitted to them. k = 1 and k = 3 are sensitivity cases (§6).

A restricted choice set means a new station on a slow line can draw riders away
from a nearer-to-ideal one, so generalised cost is no longer strictly monotone in
added service. With k = 32 it is (tested in CI).

## 5. Station entries (`station_entries.csv`)

Modelled vs. average weekday entries by station from the WMATA ridership portal
(98 stations matched).

| | All stations | Excluding airports |
|---|---|---|
| Pearson r | 0.768 | 0.771 |
| Spearman ρ | 0.700 | 0.722 |
| R² on log entries | 0.33 | 0.42 |
| Median absolute % error | 32% | 31% |
| Within ±50% | 77% | 78% |

Residuals follow interpretable patterns:

- **Under-predicted:** stations whose ridership is mostly non-commute. Reagan
  National Airport (modelled at 14% of observed), Arlington Cemetery (15%),
  Smithsonian (15%; tourism), Dulles Airport (28%), Federal Center SW and Federal
  Triangle (visitors, plus federal jobs the LODES supplement does not cover), and
  Union Station (35%; Amtrak, MARC and VRE transfers, which are not modelled).
- **Over-predicted:** Metro Center and Farragut North (about 1.8–1.9×). The model
  loads each block group's jobs onto its best stations; real riders spread across
  the dense cluster of downtown stations within a few minutes' walk. Peripheral
  park-and-ride stations (Van Dorn St, Reston Town Center, Herndon) are also
  over-predicted, because feeder access is modelled as uniform and does not see
  parking supply.

These are the expected limits of a commute-only model. They matter more for
station-level loads than for network-level trips, which is what the optimisation
compares.

## 6. Sensitivity of conclusions

See §5 of the results (generated by `remetro sensitivity`; filled in below after
the full run).

## 7. Invariants tested in CI (`tests/`)

- The baseline reproduces the calibration target to 0.1%.
- The fused Numba kernel and the pure-NumPy reference agree to 10⁻⁵.
- With the full choice set (k = 32), adding a line never increases any OD pair's
  generalised cost.
- The modelled transfer rate on the baseline lies in a plausible band (0.05–0.5).
- Assignment conserves trips: station entries sum to modelled trips, and boardings
  are at least trips.
- Every candidate station has a unique name.
- Unit tests cover the logit gradient (vs. finite differences), the Dijkstra skim
  on toy graphs, Deb's feasibility ordering, the hard evaluation budget (cache hits are free), the line key's
  orientation invariance, the run-time fit, and statistics helpers.
