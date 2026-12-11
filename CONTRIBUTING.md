# Contributing

Bug reports, data corrections and adaptations to other regions are welcome.

## Setup

```bash
make install          # Python 3.12 venv via uv, plus web dependencies
make test lint        # must pass before a pull request
```

The committed `data/processed/` tables let the model, tests and web app run without
downloading raw data. `make data` re-fetches everything and checks hashes against
`data/manifest.lock.json`.

## Ground rules

- **No unsourced numbers.** Every parameter is either estimated from data in this
  repository, taken from a cited source (put the source in `data/reference/` or
  `docs/METHODS.md`), or labelled `ASSUMPTION` in the code and listed in the
  sensitivity analysis (`src/remetro/sensitivity.py`).
- **Fair comparisons.** Any new optimisation algorithm must use the shared
  `Problem.evaluate` (it enforces the evaluation budget) and the shared route pool,
  and must be run over the same seeds as the others.
- **Performance.** The objective is the inner loop. Run `make bench` before and
  after changing `model.py`, `network/skim.py` or `network/fast.py`, and report
  both numbers in the pull request.
- **Tests.** Add a unit test for new logic. The integration tests in
  `tests/test_integration.py` must keep passing; they check invariants (exact
  calibration, monotonicity of cost in added service, trip conservation).
- **Style.** `ruff format` and `ruff check` for Python; `tsc --noEmit` for the web app.
- **Accessibility.** UI changes must work with the keyboard, in both themes, at
  320 px width and under `prefers-reduced-motion` and forced colours.

## Data licences

The Transit Costs Project data are CC BY-NC 4.0. Do not add data whose licence
forbids redistribution; add a fetcher to `src/remetro/data/sources.py` instead.
