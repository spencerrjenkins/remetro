"""Canonical project paths.  Everything is relative to the repository root so the
pipeline is relocatable; ``REMETRO_HOME`` overrides the root (useful for tests)."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("REMETRO_HOME", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data"
RAW = DATA / "raw"  # downloaded source files (git-ignored, re-fetchable)
INTERIM = DATA / "interim"  # heavy intermediates (git-ignored)
PROCESSED = DATA / "processed"  # compact analysis-ready tables (committed)
REFERENCE = DATA / "reference"  # sourced parameter tables (committed)
LEGACY = DATA / "legacy"  # irreplaceable v1 inputs carried forward (committed)
OUTPUTS = ROOT / "outputs"  # scenario results, tables, figures (committed)
WEB_DATA = ROOT / "web" / "public" / "data"
MANIFEST = DATA / "manifest.lock.json"

# Optional location of the v1 project; used only to reuse files already on disk
# (verified by checksum) instead of re-downloading them.
V1_ROOT = Path(os.environ.get("REMETRO_V1_ROOT", ROOT.parent))


def ensure_dirs() -> None:
    for p in (RAW, INTERIM, PROCESSED, OUTPUTS, WEB_DATA):
        p.mkdir(parents=True, exist_ok=True)
