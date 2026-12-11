"""Evaluation-speed benchmark: `python -m remetro.bench [--config configs/dc.yaml]`.

Reports median wall time over repeated calls for each layer of the evaluation stack,
so performance claims in docs/PERFORMANCE.md are reproducible on any machine.
"""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import time

from . import paths
from .config import load_config


def _t(fn, n: int = 15) -> float:
    fn()  # warm-up (JIT compile, caches)
    xs = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        xs.append(time.perf_counter() - t)
    return statistics.median(xs) * 1000


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(paths.ROOT / "configs" / "dc.yaml"))
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    t0 = time.perf_counter()
    from .cost import CostModel
    from .evaluate import assign, evaluate_network
    from .model import ChoiceParams, Universe
    from .network.skim import station_skim

    U = Universe(cfg)
    load_ms = (time.perf_counter() - t0) * 1000
    P = ChoiceParams.load()
    from .config import committed_key

    nj = json.loads((paths.PROCESSED / "networks" / f"{committed_key(cfg)}.json").read_text())
    net = U.compile_json(nj)
    cm = CostModel(U)
    res = {
        "machine": f"{platform.machine()} / {platform.processor() or platform.system()} / Python {platform.python_version()}",
        "od_pairs": int(len(U.o)),
        "active_stations": int(len(net.active)),
        "universe_load_ms": round(load_ms, 1),
        "station_skim_ms": round(_t(lambda: station_skim(net, U.w)), 2),
        "objective_numpy_ms": round(_t(lambda: float(U.flow @ U.rail_prob(U.od_gc(net), P.beta))), 1),
        "objective_fused_kernel_ms": round(_t(lambda: U.trips_fast(net, P)), 1),
        "capex_ms": round(_t(lambda: cm.capex(net)), 2),
        "assignment_ms": round(_t(lambda: assign(U, net, P), 5), 1),
        "full_report_ms": round(_t(lambda: evaluate_network(U, nj, P, cost=cm), 3), 0),
    }
    res["evaluations_per_second_single_process"] = round(
        1000 / (res["objective_fused_kernel_ms"] + res["capex_ms"]), 1
    )
    print(json.dumps(res, indent=1))
    out = paths.OUTPUTS / "benchmark.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main()
