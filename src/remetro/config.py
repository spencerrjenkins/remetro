"""Configuration loading.

A region is described by a single YAML file (see ``configs/dc.yaml``).  The file is
loaded into a light attribute-access mapping so that every parameter used by the
models is traceable to one place and can be overridden for sensitivity analysis.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml


class Cfg(dict):
    """dict with attribute access (recursive). Unknown keys raise AttributeError."""

    def __getattr__(self, key: str) -> Any:
        try:
            value = self[key]
        except KeyError as exc:  # pragma: no cover - message clarity only
            raise AttributeError(f"config has no key '{key}'") from exc
        return Cfg(value) if isinstance(value, dict) and not isinstance(value, Cfg) else value

    def __setattr__(self, key: str, value: Any) -> None:
        self[key] = value

    def override(self, dotted: str, value: Any) -> Cfg:
        """Return a deep copy with ``dotted`` (e.g. ``access.walk_speed_kmh``) replaced."""
        out = Cfg(copy.deepcopy(dict(self)))
        node: dict = out
        parts = dotted.split(".")
        for p in parts[:-1]:
            node = node[p]
        if parts[-1] not in node:
            raise KeyError(f"unknown config key: {dotted}")
        node[parts[-1]] = value
        return out


REQUIRED_SECTIONS = (
    "region",
    "data",
    "zones",
    "access",
    "runtime",
    "service",
    "candidates",
    "design",
    "optimize",
    "cost",
)


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if (
            isinstance(v, dict)
            and isinstance(out.get(k), dict)
            and k not in ("design_counties", "ring_counties", "states")
        ):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_config(path: str | Path) -> Cfg:
    """Load a region config.  ``inherit: other.yaml`` deep-merges this file over another
    (county maps are replaced, not merged), so new regions state only what differs."""
    path = Path(path)
    with path.open() as fh:
        raw = yaml.safe_load(fh)
    if "inherit" in raw:
        parent = load_config(path.parent / raw.pop("inherit"))
        parent = {k: v for k, v in dict(parent).items() if k != "_path"}
        parent["region"].pop("all_counties", None)
        raw = _deep_merge(parent, raw)
    missing = [s for s in REQUIRED_SECTIONS if s not in raw]
    if missing:
        raise ValueError(f"{path}: missing config sections {missing}")
    raw["_path"] = str(path.resolve())
    region = raw["region"]
    region["all_counties"] = {**region["design_counties"], **region.get("ring_counties", {})}
    return Cfg(raw)
