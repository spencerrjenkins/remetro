# Performance

v1 evaluated candidate networks with Python loops over kernel-density grids and
catchments, and rebuilt map projections inside those loops. v1 was not re-timed for
this rebuild, so no v1 figure is quoted here. This page records what v2 measures and
how to reproduce it.

## Reproduce

```bash
python -m remetro.bench            # writes outputs/benchmark.json
```

The benchmark times each layer of the evaluation stack with a warm-up call (JIT
compilation, caches) followed by the median of 15 calls.

## Measured (Apple M2, 8 cores, Python 3.12, `configs/dc.yaml`)

The problem has 1,235,637 block-group OD pairs and 119 active stations (Metrorail plus
the Purple Line). Each zone may use any of its 32 cheapest-access active stations.

| Layer | Median time |
|---|---|
| Load the precomputed universe (access tables, OD, graph) | 715 ms, once per process |
| Station-to-station skim (line-expanded graph, SciPy C Dijkstra) | 2.2 ms |
| Objective, pure-NumPy reference implementation | 262 ms |
| **Objective, fused parallel Numba kernel** | **17.6 ms** |
| Capital cost | 0.1 ms |
| Assignment (station entries, line boardings, segment loads) | 377 ms |
| Full evaluation report (assignment, accessibility, costs) | 1.9 s |

A single process makes **56 objective evaluations per second**. The fused kernel is
15× faster than the NumPy reference and agrees with it to 10⁻⁵ (tested in CI).

### End-to-end pipeline

| Stage | Wall time | Notes |
|---|---|---|
| `calibrate` | 7.8 min | MLE, 200-draw cluster bootstrap, leave-one-county-out CV, feeder profile, choice-set selection, OD validation |
| `optimize` | 3.9 h | 360 runs × 2,000 unique evaluations = 720,000 evaluations on 7 worker processes, while the UTRP benchmark used 3 more cores |
| `evaluate` | 44 s | 10 networks, with a 200-draw coefficient bootstrap for ridership intervals |
| `sensitivity` | 41 s | 17 cases, each re-estimating the choice model where it is affected and re-evaluating every design |
| `benchmark` (UTRP) | 2.1 h | 175 runs × 10,000 evaluations on Mandl and Mumford0–3 |
| `export` | 4 s | web data, figures, LaTeX tables, paper macros |

Optimization workers run the kernel single-threaded, because process-level
parallelism across runs scales better than threads within one evaluation. Search
overhead and contention with the benchmark bring throughput to about 51 evaluations
per second overall.

## Where the speed comes from

1. **Precomputed access.** Walk and feeder access from every block group to every
   candidate station is computed once (`remetro candidates`) and stored as compact
   arrays. A candidate network only selects rows.
2. **Exact compaction.** For each network, the access tables are reduced to the
   active stations and each zone's k cheapest. This is exact for the chosen station
   choice set, not an approximation.
3. **One Dijkstra per network.** The line-expanded graph (one node per station and
   line, with transfer arcs) is solved once by SciPy's C implementation for all active
   station pairs.
4. **A fused kernel.** For every OD pair, the best combination of access station,
   rail path and egress station, the logit probability and the logsum are computed in
   one parallel Numba pass with no temporary arrays. This replaces several NumPy
   passes over 1.2 M × k² candidates.
5. **A free cache.** Optimizers often re-propose a network they have already seen.
   Results are cached by line set, and cache hits do not count against the
   evaluation budget.
6. **Typed intermediates.** Every stage writes Parquet or NPZ, so downstream stages
   start in under a second without re-parsing CSV or shapefiles.
7. **Lazy web assets.** The map library (1 MB) loads as a separate chunk after the
   panel, so charts and tables appear first. The main bundle is 25 KB gzipped.
