# Applying remetro to another region

The method is driven by one region config plus national open data (LODES, ACS, TIGER),
GTFS and OSM, so any US metro with rail GTFS can be modeled. Outside the US the demand
(LODES) and census (ACS) loaders must be replaced; everything downstream of
`zones.parquet` and `od_bg.parquet` does not depend on the country.

The Bay Area case study ([regions/bayarea.md](regions/bayarea.md)) was built by following
these steps for the first time. Each step names what went wrong there and the rule that
now handles it. [TRANSFERABILITY.md](TRANSFERABILITY.md) gives the full assessment.

## 1. Config

Copy `configs/template.yaml` to `configs/<region>.yaml`. It inherits the method's
defaults from `configs/defaults.yaml`; state only what is specific to the region.

- **Region:**
  - a metric CRS (the region's UTM zone);
  - the time zone (`region.timezone`), used by the map's train clock;
  - the design counties (where lines may be built);
  - the state FIPS codes.
- **Commute shed.** Leave `ring_counties` empty, run `remetro fetch`, then
  `remetro commute-shed`, and copy the counties flagged `rule_ring` in
  `outputs/<region>/validation/commute_shed.csv`. The rule takes every county sending
  ≥ 10% and ≥ 5,000 of its resident workers into the design area. Re-run `fetch`
  afterwards: the ring's TIGER water files are fetched per county.
- **Network definition** (`networks.existing.systems`): one entry per operator. For
  each, give:
  - the GTFS feed;
  - the route types;
  - include/exclude patterns, e.g. to drop heritage streetcars, bus bridges or event
    services;
  - the mode;
  - an id prefix (required with more than one system).

  Find feeds on the [Mobility Database](https://mobilitydatabase.org) and use its
  keyless `files.mobilitydatabase.org/<id>/latest.zip` mirror.
- **Committed projects** (`networks.committed.projects`): projects under construction
  or fully funded. Each is either a `new_line` (stations plus an alignment) or an
  `extension` of existing lines beyond a terminal (stations in order, `from_station`, a
  pattern for the lines extended). If the region has none, omit the block: the committed
  role then falls back to the existing network.
- **Estimation target** (`calibration`):
  - Choose the B08301 lines that match the network: 12 subway/elevated, 13 commuter
    rail, 14 light rail/streetcar.
  - If those categories also contain rail that is *outside* the network (Amtrak,
    another city's light rail, a commuter railroad you excluded), list its GTFS feeds
    under `out_of_network_rail`.

  The Bay Area shows why this matters. Without the rule, ACE, Capitol Corridor and
  Sacramento light-rail commuters pulled the feeder range to the top of its grid,
  halved β_gc and cut cross-validated fit by a quarter.

- **Technology** (`design`). New lines are heavy rail unless `design.mode` says
  otherwise. To compare two technologies, list the second under `design.alternatives`
  and give it budgets under `scenarios.expansion.alternatives`. If the region has no line
  of that kind, borrow its run-time fit and alignment rule from one that does
  (`runtime_from`, `alignment_from`). For light rail, set `alignment.street_running: true`.
  `configs/sandiego.yaml` is the example. Read TRANSFERABILITY §5 first: the model
  represents light rail poorly.

## 2. Data, network, candidates

```bash
remetro fetch --region <id>
remetro zones --region <id>; remetro demand --region <id>; remetro commute-shed --region <id>
remetro baseline --region <id>      # also fits the run-time model
remetro candidates --region <id>
remetro reference --region <id>     # after candidates: station naming needs the universe
```

Stages cache their outputs. After changing the config, re-run with `--force`; caches do
not detect config changes.

Check:

- **`outputs/<region>/validation/runtime_fit.json`.** Look at R² and at
  `r2_excluding_outliers`.
  - A low R² with a high outlier-free R² means a scheduled timed transfer or terminal
    layover in the feed (BART: the 12-minute Pittsburg/Bay Point–Antioch connection).
  - A low outlier-free R² usually means a wrong distance unit. The parser detects it,
    but look at `distance_source` in the network JSON.
  - BART publishes whole-minute times, which caps R² near 0.85.
- **The network JSON.** Station and line counts per system against the agency's
  published figures, and headways against the timetable. Agencies differ in whether a
  route is one direction or both (BART publishes one route per direction; the parser
  merges reversed patterns) and in their use of parent stations.
- **`alignment_classifier.json`.** The tunnel/elevated/at-grade rule is calibrated on
  the OSM tags of the existing *design-mode* network. Tag conventions differ: BART is
  `railway=subway` even where it is elevated; eBART is `light_rail`; the Oakland
  Airport Connector is `funicular`. Map other modes' ways in
  `alignment.osm_railway_by_mode`.
- **Maximum candidate edge.** `candidates.max_edge_km: auto` uses the longest existing
  design-mode station-to-station hop. A fixed 6 km (Washington's choice) would rule out
  every new crossing of San Francisco Bay, where the existing tube hop is about 10 km.

## 3. Reference data

`data/reference/<region>/operations_reference.yaml` holds the region's sourced
operating facts and a `model_targets` block:

- **ridership:** average weekday trips to calibrate to, with the definition. Several
  operators' entries double-count transfers between them; state that the sum is an
  upper bound.
- **operations:** O&M cost per vehicle revenue hour, vehicle revenue hours, cars per
  train and car prices for the design mode, plus one entry per other mode in the
  network.

`remetro reference` combines them with the national capital-cost reference class into
`cost_params.yaml` and `calibration_targets.yaml`. Some cells of the reference class are
thin: heavy-rail at grade rests on one project family, and light-rail tunnel and
elevated on two. `per_km_detail.n_projects` shows this.

Out-of-sample data go under `validation` in the config. Each source can be matched by
station id or by name, and measures either entries or boardings:

- station counts per operator;
- a station-to-station OD table.

## 4. Model, designs, outputs

```bash
remetro calibrate --region <id>     # feeder-range profile, estimation, bootstrap, validation
remetro optimize --region <id>      # hours: 7 algorithms × 12 seeds × 4 scenarios
remetro evaluate --region <id>; remetro sensitivity --region <id>; remetro export --region <id>
```

`export` writes `web/public/data/<region>/` and adds the region to the web app's
selector.

## Live vehicles on the web map

The web map simulates trains on every line and replaces them with real ones where an
operator publishes positions. This is for display only: no result uses it. List the feeds
under `live.feeds`:

| Key | Meaning |
|---|---|
| `kind` | `gtfs_rt` (a GTFS-realtime vehicle-positions protobuf) or `bart_etd` (BART's departure countdowns, from which positions are inferred) |
| `url` | The feed address |
| `id_prefix` | The system's `id_prefix` in the network definition |
| `key_param`, `key_url` | The query parameter that carries the visitor's key, and where to get one. Keys are typed into the app and kept in that browser |
| `public_key` | Only for a key the operator publishes for everyone (BART). **Never put a private key here**: the bundle is public |
| `cors` | `false` if the server does not let web pages read it. Such feeds work only through the development server (`npm run dev`), whose proxy covers 511.org |

A region with no `live` block still gets simulated trains.

## Parameters to review for a new context

| Parameter | Why it matters |
|---|---|
| `service.track_capacity_tph` | The binding trunk (Transbay Tube: 24 tph, 30 after the train-control upgrade). Existing lines that already exceed it are not penalized for their own frequency. |
| `service.train_capacity_pax` | Cars per train × planning load per car. |
| `design.share_track` | `same_mode` (default): new lines may run on existing track of their own mode only. Washington keeps `any`. |
| `access.feeder_*` | Park-and-ride and feeder behavior. The range is chosen by the profile rule; the penalties are assumptions. |
| `scenarios.*.budgets_busd` | Scale to the region. |
| `data.worksite_supplement` | Only where LODES misses large employers near rail (military, legislatures). |

## Validation checklist

- The existing network reproduces the ridership target exactly
  (`pytest -k calibration_target` for Washington; `choice_model.json` → `scale_source`).
- Leave-one-county-out (or held-out-block) R² is reported and not far below the
  in-sample R².
- `fit.sign_constrained` in `choice_model.json` is empty. If it is not, the data cannot
  identify that effect; say so wherever results are shown.
- The feeder-range profile has an interior minimum. A rule result at the top of the
  grid signals rail riders the network cannot serve (step 1).
- Modeled station counts correlate with observed counts per operator.
- The run-time model error is under about 20 s per segment for the design mode.
