"""remetro — calibrated sketch-planning for rapid transit network design.

The package is organized as a pipeline:

    data/      reproducible, provenance-tracked fetchers (TIGER, LODES, ACS, GTFS, OSM)
    zones      analysis zones with population, workers, jobs, equity attributes
    demand     observed commute OD (LODES main + aux) and access geometry
    network/   baseline (GTFS) and candidate networks, kinematic run times, skims
    choice     binary-logit rail mode choice calibrated to ACS commute shares
    evaluate   ridership, assignment, accessibility, equity, cost, cost-effectiveness
    optimize/  route-set design: random walks, local search, MMAS, GA, NSGA-II
    export     web bundle + GTFS export of designed networks
"""

__version__ = "2.0.0"
