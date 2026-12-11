"""Quality indicators for the optimization experiment.

* ``hypervolume_2d`` — area dominated by a (maximize value, minimize capital cost) front
  inside a fixed reference box (Zitzler et al. 2003).  Unlike "best value found",
  it rewards a front that offers good designs at *every* budget level, and it is
  Pareto-compliant, so it is the standard way to compare multi-objective optimizers.
* ``ceiling`` — the objective of the network that contains *every* line in the
  candidate pool at the shortest headway, ignoring the budget, track capacity and the
  line-count limit.  It is a reference point that shows how much of the attainable
  benefit a budget-constrained design captures, not a proven bound: the station choice
  set keeps the 32 cheapest active stations per zone, so adding stations is not
  guaranteed to be monotone (``docs/VALIDATION.md`` §4).
"""

from __future__ import annotations

import numpy as np


def nondominated(points: np.ndarray) -> np.ndarray:
    """Rows of (value, cost) not dominated by any other row (max value, min cost)."""
    if len(points) == 0:
        return points
    p = points[np.lexsort((-points[:, 0], points[:, 1]))]  # cost asc, value desc
    keep, best = [], -np.inf
    for v, c in p:
        if v > best:
            keep.append((v, c))
            best = v
    return np.array(keep)


def hypervolume_2d(points, ref_value: float, ref_cost: float) -> float:
    """Dominated area of (value, cost) points relative to the reference corner.

    Points with value <= ref_value or cost >= ref_cost contribute nothing.
    """
    p = np.asarray(points, dtype=float).reshape(-1, 2)
    p = p[(p[:, 0] > ref_value) & (p[:, 1] < ref_cost)]
    f = nondominated(p)
    if len(f) == 0:
        return 0.0
    # sweep in increasing cost: each point dominates the strip [cost_i, cost_{i+1}) up to its value
    costs = np.append(f[:, 1], ref_cost)
    return float(np.sum((f[:, 0] - ref_value) * np.diff(costs)))


def ceiling(P) -> dict:
    """Objective of the all-pool network (see module docstring)."""
    from .problem import HEADWAYS, Line

    sol = [Line(p, HEADWAYS[0]) for p in P.pool]
    net = P.U.compile(P.to_lines(sol))
    ob = P.U.objective_fast(net, P.params)
    benefit = ob.surplus_hours * P.usd_per_hour * P.days / 1e6
    value = ob.trips if P.objective == "trips" else benefit
    return {"value": float(value), "trips": float(ob.trips), "n_lines": len(sol)}
