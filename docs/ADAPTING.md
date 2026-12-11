# Adapting remetro to another US region

The pipeline is driven by a config file plus national open data (LODES, ACS, TIGER,
GTFS, OSM), so any US metro with a rail GTFS feed can be modelled. Outside the US,
the demand (LODES) and census (ACS) loaders must be replaced; everything downstream
of `zones.parquet` and `od_bg.parquet` is country-agnostic.

## Steps

1. **Config.** Copy `configs/template.yaml` to `configs/<region>.yaml`. Set:
   - the metric CRS (the region's UTM zone);
   - design and commute-shed counties;
   - state FIPS → postal codes;
   - the rail GTFS URL.

   Find the feed on the [Mobility Database](https://mobilitydatabase.org); use its
   `files.mobilitydatabase.org/<id>/latest.zip` mirror when the agency requires an
   API key.
2. **Data and network.** Run `remetro fetch`, then `zones`, `demand`, `baseline`,
   `runtime` and `candidates` (or `make data CFG=configs/<region>.yaml`).
   - `baseline` parses any GTFS rail feed. The Purple Line merge is DC-specific and
     is skipped when `data/legacy/purple_line_*.geojson` is absent; supply your own
     committed projects the same way.
   - Check `outputs/validation/runtime_fit.json`. If R² is below ~0.8, inspect the
     feed's `shape_dist_traveled` units.
   - Check `outputs/validation/alignment_classifier.json`. The tunnel/elevated rule
     is calibrated on *your* system's OSM tags. Systems that are almost entirely in
     one class (e.g. all elevated) need the thresholds fixed by hand.
3. **Calibration targets.** Write `data/reference/calibration_targets.yaml` with
   the system's average weekday station entries (or unlinked trips; say which) and
   its source. The ACS tract target uses B08301_012 ("subway or elevated rail").
   Where light rail matters, add B08301_014 to the target in `zones.py`.
4. **Costs.** `remetro reference` derives unit costs from the US reference class.
   For a non-US region, filter `capital_costs_reference.csv` to the relevant country
   in `reference.py`; cost levels differ 3–10× between countries. Set the O&M cost
   per vehicle revenue-hour from the system's own NTD profile.
5. **Model and designs.** Run `remetro calibrate`, `optimize`, `evaluate` and
   `export`, then `cd web && npm run build`.

## Parameters to review for a new context

| Parameter | Why it matters |
|---|---|
| `access.feeder_*` | Park-and-ride and bus feeder behaviour varies widely; check against your survey data. |
| `service.train_capacity_pax` | Car size and planning load standard. |
| `service.track_capacity_tph` | Signalling (fixed block vs CBTC). |
| `candidates.min_spacing_*`, `density_*` | Urban form; spacing norms differ between legacy metros and newer systems. |
| `design.max_line_km` | Must admit the existing system's longest line for a fair greenfield comparison. |
| `scenarios.*.budgets_busd` | Scale to the region. |
| Worksite supplement | Only needed where LODES misses large employers (military, legislatures). Delete the CSV otherwise. |

## Validation checklist

- The baseline reproduces the calibration target exactly (`pytest -k calibration_target`).
- Leave-one-county-out R² is reported and not drastically below the in-sample R².
- Modelled station entries correlate with observed counts, if you have them. Put a
  CSV with `Station Name` / `Avg Daily Entries` columns in `data/reference/`.
- The run-time model error is under ~20 s per segment.
