# remetro

**An open, reproducible method for designing and appraising rapid-transit networks from
public data.** Given a region's commuting data and its rail GTFS, `remetro`:

1. estimates and validates a mode-choice model;
2. builds a universe of candidate stations and lines;
3. costs them from a reference class of built projects;
4. searches for the network extensions (and the from-scratch redesign) that add the most
   rider benefit per dollar;
5. evaluates every design for ridership, accessibility and equity, with uncertainty.

It is valued in rider benefits as U.S. federal appraisal does, and its algorithm
comparison is statistically controlled. Results can be explored in an interactive web app.

A region is one config file. Three case studies are included:

| Region | Existing network | Questions | Write-up |
|---|---|---|---|
| **Washington, DC** | WMATA Metrorail (+ the committed Purple Line) | Which lines add the most value per dollar? Would a network designed from scratch beat Metrorail? | [docs/regions/dc.md](docs/regions/dc.md), `paper/` |
| **San Francisco Bay Area** (9 counties) | BART, Caltrain, Muni Metro, VTA light rail, SMART (+ 3 committed extensions) | The same, and: does the method transfer? | [docs/regions/bayarea.md](docs/regions/bayarea.md), [docs/TRANSFERABILITY.md](docs/TRANSFERABILITY.md) |
| **San Diego County** | MTS Trolley, SPRINTER, COASTER | A smaller region: expand light rail, or build a heavy-rail metro? | [docs/regions/sandiego.md](docs/regions/sandiego.md) |

**Does it transfer?** The method ran on the Bay Area without changes to the model, and
validates there at least as well as in Washington. Examples:

- BART station entries: r = 0.84 (WMATA: 0.78).
- BART station-to-station flows: r = 0.75 (WMATA: 0.58).

The Washington *implementation* needed about a dozen generalizations; three of them
matter for validity in any region and are now explicit rules:

- the census mode category must match the network definition;
- the commute shed is chosen by rule;
- the maximum candidate edge is derived from the existing network.

The Bay Area also marks a limit of the method: a commute-only model cannot represent
short-trip light rail. San Diego, where only 0.6% of workers commute by rail, shows that
limit plainly: the same pipeline runs, but station ridership is predicted poorly (r = 0.29).
See [docs/TRANSFERABILITY.md](docs/TRANSFERABILITY.md).

## Results: Washington, DC

| Network | Capital cost (P50) | User benefit | Added benefit | Weekday trips | User-benefit BCR |
|---|---|---|---|---|---|
| Metrorail today | $101B (replacement) | $1,658M/yr | — | 438k | — |
| + Purple Line (committed, 2027) | sunk | $1,663M/yr | +$5M/yr | 440k | n/a |
| Expansion, $10B budget | +$10.0B | $1,738M/yr | +$75M/yr | 459k | 0.059 |
| Expansion, $25B budget | +$23.5B | $1,780M/yr | +$117M/yr | 470k | 0.047 |
| Expansion, $50B budget | +$47.1B | $1,815M/yr | +$152M/yr | 481k | 0.034 |
| Greenfield redesign | $101B (replacement) | $1,771M/yr | +$113M/yr vs. Metrorail | 464k | dominates |

- **A network designed from scratch would serve the region better than Metrorail:**
  6.8% more user benefit at Metrorail's replacement cost (5–11% across the 16 sensitivity
  cases). The lead falls to 3.6% if riders can board whichever suitable line comes first,
  which those cases do not cover; the redesign was not re-optimized for that.
- **Expansion rankings are more reliable than benefit levels.** The BCRs count rider time
  savings only. Ridership error can run in either direction.

Details, equity results and caveats: [docs/regions/dc.md](docs/regions/dc.md).

## Results: San Francisco Bay Area

| Network | Capital cost (P50) | User benefit | Added benefit | Weekday trips | User-benefit BCR |
|---|---|---|---|---|---|
| Bay Area rail today | $171B (replacement) | $826M/yr | — | 319k | — |
| + committed extensions | sunk | $835M/yr | +$8M/yr | 322k | n/a |
| Expansion, $10B / $25B / $50B | +$9.9B / +$24.9B / +$50.0B | | +$79M / +$97M / +$130M per yr | 348k / 352k / 366k | 0.056 / 0.038 / 0.027 |
| Greenfield redesign | $170B (replacement) | $1,177M/yr | +$350M/yr | 430k | 0.25 |

From $25B up, every design builds a second bay crossing toward Richmond. A heavy-rail
redesign would carry far more benefit but cost $1.5B/yr more to run. Details:
[docs/regions/bayarea.md](docs/regions/bayarea.md).

## Results: San Diego County

| Network | Capital cost (P50) | Added benefit | Weekday trips | User-benefit BCR |
|---|---|---|---|---|
| San Diego rail today | $45B (replacement) | — | 137k | — |
| Light rail, $2B / $5B / $10B budget | +$2.0B / +$5.0B / +$9.7B | +$45M / +$66M / +$138M per yr | 170k / 185k / 237k | 0.21 / 0.13 / 0.17 |
| Metro, $10B / $20B budget | +$9.6B / +$19.7B | +$106M / +$186M per yr | 214k / 274k | 0.13 / 0.11 |

**Read these as a ranking, not a forecast.** The model fits San Diego weakly. On a corridor
like SANDAG's Purple Line it predicts about three times SANDAG's own ridership.

- For the same $10B, light rail beats a metro in every sensitivity case.
- The $10B light-rail plan and both metro plans pick the inland north–south corridor that
  SANDAG's Purple Line concept serves. The $5B plan does not.
- $2B, spent mostly on more frequent trains over existing Trolley track, has the highest
  benefit–cost ratio of any expansion (0.21).

Details: [docs/regions/sandiego.md](docs/regions/sandiego.md).

## What it does

| Stage | What happens | Key sources |
| --- | --- | --- |
| **Demand** | Commute OD at block-group level over the design area and a rule-based commute shed, including interstate commuters; optional sourced supplement for worksites that LODES omits | LODES8 2024, ACS 2020–24 |
| **Supply** | Existing network from one or more operators' GTFS (any mix of heavy rail, light rail, commuter rail, people movers), plus committed projects (new lines or extensions); a candidate universe of stations and segments; a kinematic run-time model fitted to GTFS | GTFS, OSM, TIGER |
| **Behavior** | Binary logit mode choice **estimated** on ACS tract shares for the rail categories that match the network; cluster bootstrap; leave-one-county-out CV; out-of-sample checks against station counts | ACS B08301, agency ridership |
| **Cost** | Reference-class capital cost by alignment (tunnel / elevated / at-grade) with P50/P80 and optimism bias; O&M from NTD | Transit Costs Project, NTD |
| **Design** | Maximize annual user benefit (logsum consumer surplus) under a capital budget. Seven algorithms (random, greedy, SA, ALNS, MMAS, GA, NSGA-II) with identical budgets, route pools and seeds; Friedman / Holm–Wilcoxon / Â12 statistics; hypervolume and an unconstrained ceiling | USDOT BCA guidance |
| **Benchmarks** | The same algorithm code on the Mandl and Mumford0–3 route-design instances, reported as gaps to the best published solutions | Mumford (2013) |
| **Evaluation** | User benefit and partial benefit–cost ratio; FTA CIG–style project boardings and cost per boarding; ridership with uncertainty; crowding; accessibility (jobs within 30/45/60 min) by population group, Palma ratio and share below a sufficiency standard; greedy phasing of each expansion | FTA CIG, USDOT BCA |
| **Validation** | Station counts out of sample; observed station-to-station trips (WMATA Oct 2015; BART 2025); a held-out-county profile that selects the feeder access range | agency data |
| **Robustness** | One-at-a-time sensitivity: the main assumptions are re-run through re-estimation and re-evaluation. Not tested: the 10-minute wait cap, line pooling, the limit of 32 nearest stations, the feeder time weight and the peak-hour share | — |
| **Outputs** | Web app, GTFS feeds of every design, figures, LaTeX tables, a paper whose numbers are generated | — |

The objective (annual user benefit of a candidate network over 1.2 M OD pairs in
Washington, 2.5 M in the Bay Area) is evaluated by a fused, parallel Numba kernel in
about 18 ms for Washington. See
[docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Quick start

Requirements: Python ≥ 3.11 ([uv](https://docs.astral.sh/uv/) recommended), Node ≥ 20.19 (Vite 7).

```bash
make install       # Python venv + web dependencies
make test          # unit + integration tests (uses committed processed data)
make quick         # small optimization run, evaluation, export (minutes; REGION=dc default)
cd web && npm run dev
```

The committed `data/processed/` tables let everything downstream of data
preparation run without downloading anything. To rebuild from raw sources (about
830 MB, hashed against `data/manifest.lock.json`):

```bash
make all REGION=bayarea   # data → model → optimize → evaluate → export (one region)
```

### Command line

```bash
remetro <stage> [--region dc|bayarea|sandiego | --config configs/<region>.yaml] [--force] [--workers N] [--quick] [--draws N]
```

Stages, in pipeline order: `fetch`, `zones`, `demand`, `baseline`, `runtime`,
`candidates`, `reference`, `calibrate`, `optimize`, `evaluate`, `sensitivity`,
`export`; plus `commute-shed` (the ring-county rule). To evaluate your own network
(for example one exported from the web app's sketch tool) added to the region's
committed network:

```bash
remetro evaluate-network my_lines.json --region dc --base committed
```

A new region: [docs/ADAPTING.md](docs/ADAPTING.md).

## Web app

`web/` is a static Vite + TypeScript + MapLibre app. It reads the bundle that
`remetro export` writes to `web/public/data/<region>/`, and offers a region selector
when more than one region is exported.

- **Baseline and proposal.** "Network" is the baseline and "Compare with" is the plan
  being judged. Every figure is *proposal − baseline*; green is better for riders, orange
  is worse, and money and size have no color.
- **Overview:** one paragraph, one table, what gets built, who gains, and which line to
  build first. Every measure is defined in plain words.
- **Map:** whole routes with stop-by-stop times, line names and frequencies, new track
  highlighted, and track that a plan gives up. Lines can be colored by change, frequency or
  ridership, and neighborhoods shaded by job access or population.
- **Trains:** real positions where an operator publishes them and simulated trains
  everywhere else, including on lines that do not exist. When live data are available, the
  simulated trains follow today's real service level and speed. BART works without a key;
  San Diego MTS needs a free key of your own. Washington's trains are all simulated.
- **Trip:** the same journey on both networks, side by side.
- **All plans:** every design against the baseline you chose.
- **Sketch:** draw a line on the candidate graph, price it, and save it for
  `evaluate-network`.
- **Method:** how far to trust the model in this region (good, fair or weak for each
  check), how the search algorithms compare, assumptions and data sources.
- Light and dark themes, a mobile bottom-sheet layout, keyboard navigation,
  reduced-motion and forced-colors support.

`npm run build` produces `web/dist/`; `.github/workflows/pages.yml` deploys it to
GitHub Pages.

## Repository layout

```text
configs/          defaults.yaml (method parameters); dc, bayarea, sandiego (regions); template.yaml
data/
  manifest.lock.json   provenance (URL, SHA-256, license) of every download
  reference/      method-wide reference tables (capital-cost reference class, NTD)
    <region>/     sourced region tables (ridership, operations, validation counts, projects)
  processed/<region>/  compact model inputs (committed)
src/remetro/      the pipeline (see docs/METHODS.md for a module-by-module spec)
tests/            unit tests (synthetic), region-generic tests, Washington integration tests
outputs/<region>/ validation, optimization runs, evaluations, figures, tables, GTFS
outputs/benchmarks/  UTRP benchmark results (region-independent)
web/              interactive app
paper/            LaTeX paper on the Washington case (results are generated macros)
docs/             methods, validation, transferability, data, literature, adapting; regions/
```

## Documentation

- [docs/AUDIT.md](docs/AUDIT.md): what was wrong with v1, and what changed.
- [docs/METHODS.md](docs/METHODS.md): the model, exactly as implemented.
- [docs/VALIDATION.md](docs/VALIDATION.md): every check against data, including
  known limitations.
- [docs/DATA.md](docs/DATA.md): sources, vintages and licenses.
- [docs/LITERATURE_REVIEW.md](docs/LITERATURE_REVIEW.md): the field, and where this
  work sits in it.
- [docs/PERFORMANCE.md](docs/PERFORMANCE.md): benchmarks and how the speed is
  achieved.
- [docs/TRANSFERABILITY.md](docs/TRANSFERABILITY.md): Washington → Bay Area → San Diego;
  what transfers, what had to change, and where the method stops.
- [docs/ADAPTING.md](docs/ADAPTING.md): applying it to another region.
- [docs/regions/](docs/regions/): the case studies.

## Limitations

This is a **sketch-planning** model, not an investment-grade forecast. It models
commuting only, assigns routes all-or-nothing without crowding feedback, holds
land use fixed, and represents bus and commuter rail only as access modes. Capital
costs are AACE Class 5 concept estimates. In Washington, modeled rail trips are too
short and transfers are under-predicted against observed station-to-station trips
(VALIDATION.md §4–5); in the Bay Area trip lengths match, but short-trip light rail
(VTA) is not represented at all ([docs/TRANSFERABILITY.md](docs/TRANSFERABILITY.md) §5); in San
Diego the model fits weakly and its ridership is for ranking plans only
([docs/regions/sandiego.md](docs/regions/sandiego.md) §3). Benefit–cost ratios count user benefits only. Treat the results as a comparison of designs under stated
assumptions; the sensitivity analysis shows which conclusions survive changes to
those assumptions. `docs/SCIENTIFIC_ASSESSMENT.md` places the approach against the
current state of the art.

## License and citation

Code: MIT. Data keep their own licenses (see [docs/DATA.md](docs/DATA.md)). The
Transit Costs Project data are CC BY-NC 4.0, so commercial reuse of the cost
reference tables needs separate permission. Cite this software with
[CITATION.cff](CITATION.cff).
