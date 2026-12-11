# remetro

**How much more could a rapid-transit network for the Washington, DC region carry
per dollar than today's Metrorail?** `remetro` answers this with an open,
reproducible pipeline from public data to optimized network designs. Its demand
model is estimated and validated, its costs come from a reference class, and its
algorithm comparison is statistically controlled. Results can be explored in an
interactive web app.

<!-- RESULTS -->

## What it does

| Stage | What happens | Key sources |
| --- | --- | --- |
| **Demand** | Commute OD at block-group level, including interstate commuters, plus a sourced supplement for federal worksites that LODES omits | LODES8 2024, ACS 2020–24 |
| **Supply** | WMATA baseline from GTFS (plus the committed Purple Line); a candidate universe of 508 stations and 1,099 segments; a kinematic run-time model fitted to GTFS | GTFS, OSM, TIGER |
| **Behavior** | Binary logit mode choice **estimated** on ACS tract shares; cluster bootstrap; leave-one-county-out CV; out-of-sample check against WMATA station entries | ACS B08301, WMATA ridership |
| **Cost** | Reference-class capital cost by alignment (tunnel / elevated / at-grade) with P50/P80 and optimism bias; O&M from NTD | Transit Costs Project, NTD |
| **Design** | Six metaheuristics (random, greedy, SA, MMAS, GA, NSGA-II) with identical budgets, route pools and seeds; Friedman / Holm–Wilcoxon / Â12 statistics | — |
| **Evaluation** | Ridership with uncertainty, crowding, accessibility (jobs within 30/45/60 min) by population group, Palma ratio, coverage, cost per trip | — |
| **Robustness** | One-at-a-time sensitivity: every flagged assumption is re-run through re-estimation and re-evaluation | — |
| **Outputs** | Web app, GTFS feeds of every design, figures, LaTeX tables, a paper whose numbers are generated | — |

The objective (weekday trips for a candidate network over 1.2 M OD pairs) is
evaluated by a fused, parallel Numba kernel in about 15 ms. See
[docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Quick start

Requirements: Python ≥ 3.11 ([uv](https://docs.astral.sh/uv/) recommended), Node ≥ 20.19 (Vite 7).

```bash
make install       # Python venv + web dependencies
make test          # unit + integration tests (uses committed processed data)
make quick         # small optimization run, evaluation, export (minutes)
cd web && npm run dev
```

The committed `data/processed/` tables let everything downstream of data
preparation run without downloading anything. To rebuild from raw sources (about
830 MB, hashed against `data/manifest.lock.json`):

```bash
make all           # data → model → optimize → evaluate → export → web → paper
```

### Command line

```bash
remetro <stage> [--config configs/dc.yaml] [--force] [--workers N] [--quick] [--draws N]
```

Stages, in pipeline order: `fetch`, `zones`, `demand`, `baseline`, `runtime`,
`candidates`, `reference`, `calibrate`, `optimize`, `evaluate`, `sensitivity`,
`export`. To evaluate your own network (for example one exported from the web
app's sketch tool) added to Metrorail plus the Purple Line:

```bash
remetro evaluate-network my_lines.json --base wmata_purple
```

## Web app

`web/` is a static Vite + TypeScript + MapLibre app. It reads the bundle that
`remetro export` writes to `web/public/data/`.

- Compare any two networks (A/B) on ridership, cost, accessibility and equity.
- Zone maps: jobs reachable in 45 min, change against the comparison network,
  density, and equity layers (poverty, people of color, zero-vehicle households).
- Trip planner with itineraries, and isochrones from any station.
- Sketch your own lines on the candidate graph with live rule checks; export them
  as JSON for `evaluate-network`.
- Algorithm comparison, convergence and validation dashboards, all with table
  views.
- Light and dark themes, a mobile bottom-sheet layout, keyboard navigation,
  reduced-motion and forced-colors support.

`npm run build` produces `web/dist/`; `.github/workflows/pages.yml` deploys it to
GitHub Pages.

## Repository layout

```text
configs/          dc.yaml (all parameters) and template.yaml for other regions
data/
  manifest.lock.json   provenance (URL, SHA-256, license) of every download
  reference/      sourced parameter tables (costs, operations, ridership, worksites)
  processed/      compact model inputs (committed)
  legacy/         v1 inputs carried forward, with their original source manifest
src/remetro/      the pipeline (see docs/METHODS.md for a module-by-module spec)
tests/            unit tests (synthetic) and integration tests (processed data)
outputs/          validation, optimization runs, evaluations, figures, tables, GTFS
web/              interactive app
paper/            LaTeX paper (results are generated macros)
docs/             audit of v1, methods, validation, data, literature review, adapting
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
- [docs/ADAPTING.md](docs/ADAPTING.md): applying it to another region.

## Limitations

This is a **sketch-planning** model, not an investment-grade forecast. It models
commuting only, assigns routes all-or-nothing without crowding feedback, holds
land use fixed, and represents bus and commuter rail only as access modes. Capital
costs are AACE Class 5 concept estimates. Checked against WMATA's observed
station-to-station trips, the modeled rail trips are too short and transfers are
under-predicted; the cause is a binary logit without competing-mode level of service
(VALIDATION.md §4–5). Benefit–cost ratios count user benefits only. Treat the results as a comparison of designs under stated
assumptions; the sensitivity analysis shows which conclusions survive changes to
those assumptions. `docs/SCIENTIFIC_ASSESSMENT.md` places the approach against the
current state of the art.

## License and citation

Code: MIT. Data keep their own licenses (see [docs/DATA.md](docs/DATA.md)). The
Transit Costs Project data are CC BY-NC 4.0, so commercial reuse of the cost
reference tables needs separate permission. Cite this software with
[CITATION.cff](CITATION.cff).
