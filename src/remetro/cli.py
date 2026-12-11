"""Command-line interface: ``remetro <command> [--region dc | --config configs/<region>.yaml]``.

Stages are cached on disk and can be re-run with ``--force``.  ``remetro all`` runs
the complete, reproducible pipeline from raw downloads to the web bundle.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time

from . import paths
from .config import load_config

STAGES = [
    "fetch",  # download raw data with provenance
    "zones",  # analysis zones + attributes
    "demand",  # commute OD from LODES main+aux
    "baseline",  # existing (and committed) networks from GTFS + committed-project definitions
    "runtime",  # fit kinematic run-time model to GTFS
    "candidates",  # candidate station/segment graph
    "reference",  # derive unit costs + calibration targets from sourced reference data
    "calibrate",  # fit mode-choice model to ACS; validate
    "optimize",  # run all algorithms × seeds × scenarios
    "evaluate",  # full evaluation + uncertainty of selected networks
    "sensitivity",  # re-estimate and re-evaluate under every flagged assumption
    "benchmark",  # the same optimizers on the Mandl / Mumford UTRP benchmark instances
    "export",  # web bundle, GTFS export, tables, figures
]


def _run(stage: str, cfg, force: bool, args) -> None:
    if stage == "fetch":
        from .data.sources import fetch_all

        fetch_all(cfg, force=force)
    elif stage == "zones":
        from .zones import build_zones

        build_zones(cfg, force=force)
    elif stage == "demand":
        from .demand import build_demand

        build_demand(cfg, force=force)
    elif stage == "baseline":
        from .network.baseline import build_baselines

        build_baselines(cfg, force=force)
    elif stage == "runtime":
        from .network.runtime import calibrate_runtime

        calibrate_runtime(cfg, force=force)
    elif stage == "candidates":
        from .network.candidates import build_candidates

        build_candidates(cfg, force=force)
    elif stage == "reference":
        from .naming import station_names
        from .reference import build_reference_params

        build_reference_params(cfg, force=force)
        station_names(cfg, force=force)
    elif stage == "calibrate":
        from .choice import calibrate

        calibrate(cfg, force=force)
    elif stage == "optimize":
        from .optimize.experiment import run_experiments

        run_experiments(cfg, force=force, workers=args.workers or None, quick=args.quick)
    elif stage == "evaluate":
        from .evaluate import evaluate_all

        evaluate_all(cfg, force=force, draws=args.draws)
    elif stage == "sensitivity":
        from .sensitivity import run_sensitivity

        run_sensitivity(cfg, force=force)
    elif stage == "benchmark":
        from .benchmarks.utrp import run_benchmarks

        run_benchmarks(cfg, force=force, workers=args.workers or None, quick=args.quick)
    elif stage == "commute-shed":
        from .demand import commute_shed

        commute_shed(cfg)
    elif stage == "export":
        from .export import export_all

        export_all(cfg, force=force)
    else:  # pragma: no cover
        raise ValueError(stage)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="remetro", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument(
        "command",
        choices=STAGES + ["all", "verify", "evaluate-network", "commute-shed"],
        help="pipeline stage to run (or evaluate-network FILE)",
    )
    p.add_argument(
        "file", nargs="?", help="network JSON for evaluate-network (e.g. a sketch exported from the web app)"
    )
    p.add_argument(
        "--base",
        default="committed",
        help="evaluate-network: network the new lines are added to: a role (committed, existing), "
        "a network key, or 'none' for standalone",
    )
    p.add_argument("--region", help="region id: shorthand for --config configs/<region>.yaml")
    p.add_argument("--config", default=None, help="region config (default: configs/dc.yaml)")
    p.add_argument("--force", action="store_true", help="recompute even if cached outputs exist")
    p.add_argument("--workers", type=int, default=0, help="parallel worker processes (0 = cpu_count-1)")
    p.add_argument("--quick", action="store_true", help="small evaluation budget (smoke test)")
    p.add_argument("--draws", type=int, default=500, help="Monte Carlo draws for uncertainty")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    if args.region and args.config:
        p.error("give --region or --config, not both")
    cfg_path = args.config or str(paths.CONFIGS / f"{args.region or paths.DEFAULT_REGION}.yaml")
    cfg = load_config(cfg_path)
    paths.ensure_dirs()
    if args.command == "verify":
        from .provenance import verify_manifest

        problems = verify_manifest()
        for pr in problems:
            print(pr)
        print("manifest OK" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    if args.command == "evaluate-network":
        if not args.file:
            p.error("evaluate-network needs a network JSON file")
        from .evaluate import evaluate_file

        rep = evaluate_file(
            cfg, args.file, base=None if args.base == "none" else args.base, draws=min(args.draws, 200)
        )
        import json

        print(json.dumps(rep, indent=1, default=float))
        return 0
    stages = STAGES if args.command == "all" else [args.command]
    for st in stages:
        t0 = time.perf_counter()
        logging.getLogger("remetro").info("=== %s ===", st)
        _run(st, cfg, args.force, args)
        logging.getLogger("remetro").info("=== %s done (%.1fs) ===", st, time.perf_counter() - t0)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
