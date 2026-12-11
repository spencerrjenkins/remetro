"""Canonical project paths, namespaced by region.

Everything is relative to the repository root so the pipeline is relocatable;
``REMETRO_HOME`` overrides the root (useful for tests).

Layout::

    data/raw/{lodes,acs,tiger}/      national / state-level downloads, shared by all regions
    data/raw/<region>/{gtfs,osm,..}  region-specific downloads
    data/reference/                  region-independent sourced tables (cost reference class, NTD)
    data/reference/<region>/         region-specific sourced tables (ridership, operations, ...)
    data/processed/<region>/         compact model inputs (committed)
    data/interim/<region>/           heavy intermediates (git-ignored)
    outputs/<region>/                results, validation, figures, tables (committed)
    outputs/benchmarks/              region-independent optimizer benchmarks (UTRP)
    web/public/data/<region>/        web bundle

The active region is set once per process by :func:`set_region` (the CLI does this
from the config's ``region.id``).  It is also exported as ``REMETRO_REGION`` so that
worker processes started with *spawn* see the same region.  Modules must access the
region-dependent attributes as ``paths.PROCESSED`` (never ``from .paths import ...``)
so that they follow the active region.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("REMETRO_HOME", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data"
RAW = DATA / "raw"  # shared national/state downloads (git-ignored, re-fetchable)
REFERENCE_SHARED = DATA / "reference"  # region-independent sourced tables (committed)
MANIFEST = DATA / "manifest.lock.json"
OUTPUTS_ROOT = ROOT / "outputs"
BENCHMARKS = OUTPUTS_ROOT / "benchmarks"  # UTRP instances: region-independent
CONFIGS = ROOT / "configs"
WEB_DATA_ROOT = ROOT / "web" / "public" / "data"

# Optional location of the v1 (Washington) project; used only to reuse files already on
# disk (verified by checksum) instead of re-downloading them.
V1_ROOT = Path(os.environ.get("REMETRO_V1_ROOT", ROOT.parent))

DEFAULT_REGION = "dc"

# Region-dependent locations (bound by set_region)
REGION: str
RAW_REGION: Path
REFERENCE: Path
PROCESSED: Path
INTERIM: Path
OUTPUTS: Path
WEB_DATA: Path


def set_region(region: str) -> None:
    """Bind every region-dependent path to ``region`` (and export it to child processes)."""
    global REGION, RAW_REGION, REFERENCE, PROCESSED, INTERIM, OUTPUTS, WEB_DATA
    if not region or "/" in region or region.startswith("."):
        raise ValueError(f"invalid region id: {region!r}")
    REGION = region
    RAW_REGION = RAW / region
    REFERENCE = REFERENCE_SHARED / region
    PROCESSED = DATA / "processed" / region
    INTERIM = DATA / "interim" / region
    OUTPUTS = OUTPUTS_ROOT / region
    WEB_DATA = WEB_DATA_ROOT / region
    os.environ["REMETRO_REGION"] = region


def reference_file(name: str) -> Path:
    """A reference table: the region's own copy if present, else the shared one."""
    own = REFERENCE / name
    return own if own.exists() else REFERENCE_SHARED / name


def resolve(p: str | Path) -> Path:
    """A path from a config file: absolute, or relative to the repository root."""
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def ensure_dirs() -> None:
    for p in (RAW, RAW_REGION, INTERIM, PROCESSED, OUTPUTS, WEB_DATA, REFERENCE):
        p.mkdir(parents=True, exist_ok=True)


set_region(os.environ.get("REMETRO_REGION", DEFAULT_REGION))
