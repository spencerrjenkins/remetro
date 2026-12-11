"""Configuration loading.

A region is described by one YAML file (``configs/<region>.yaml``) that inherits the
method defaults (``configs/defaults.yaml``) and states only what is particular to the
region.  The merged file is loaded into a light attribute-access mapping so that every
parameter used by the models is traceable to one place and can be overridden for
sensitivity analysis.  Loading a config activates its region's data paths
(:func:`remetro.paths.set_region`).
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
    "networks",
)

# Mappings that a region states completely: replaced, never merged with the parent's.
_REPLACE = ("design_counties", "ring_counties", "states", "gtfs", "gtfs_licenses", "networks", "validation")


def _deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k not in _REPLACE:
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _load_raw(path: Path) -> dict:
    with path.open() as fh:
        raw = yaml.safe_load(fh) or {}
    if "inherit" in raw:
        parent = _load_raw(path.parent / raw.pop("inherit"))
        parent.pop("_path", None)
        parent.get("region", {}).pop("all_counties", None)
        raw = _deep_merge(parent, raw)
    return raw


def load_config(path: str | Path, activate: bool = True) -> Cfg:
    """Load a region config.  ``inherit: other.yaml`` deep-merges this file over another
    (county maps, feeds and network definitions are replaced, not merged), so a region
    states only what differs from the method defaults.  ``activate`` binds the data paths
    to the config's region."""
    path = Path(path)
    raw = _load_raw(path)
    missing = [s for s in REQUIRED_SECTIONS if s not in raw]
    if missing:
        raise ValueError(f"{path}: missing config sections {missing}")
    raw["_path"] = str(path.resolve())
    region = raw["region"]
    region["all_counties"] = {**region["design_counties"], **(region.get("ring_counties") or {})}
    region.setdefault("metro_name", region.get("name", region["id"]))
    cfg = Cfg(raw)
    if activate:
        from . import paths

        paths.set_region(str(region["id"]))
    return cfg


# ---------------------------------------------------------------- network roles
def existing_key(cfg: Cfg) -> str:
    """Key of the existing-system network (built by ``remetro baseline``)."""
    return str(cfg["networks"]["existing"]["key"])


def committed_key(cfg: Cfg) -> str:
    """Key of the committed network (existing + projects under construction); the existing
    network itself when the region has no committed project."""
    c = cfg["networks"].get("committed") or {}
    return str(c["key"]) if c.get("projects") else existing_key(cfg)


def resolve_network(cfg: Cfg, name: str) -> str:
    """Translate the role names ``existing`` / ``committed`` into network keys."""
    if name == "existing":
        return existing_key(cfg)
    if name == "committed":
        return committed_key(cfg)
    return name


def comparator(cfg: Cfg, name: str) -> str | None:
    """The network a design is measured against (its 'do-minimum')."""
    ex, cm = existing_key(cfg), committed_key(cfg)
    if name == ex:
        return None
    if name == cm or name.startswith("greenfield"):
        return ex
    return cm  # expansions and user sketches build on the committed network


def is_replacement(cfg: Cfg, name: str) -> bool:
    """Networks costed at full replacement value (no sunk existing assets)."""
    return name == existing_key(cfg) or name.startswith("greenfield")


def baseline_keys(cfg: Cfg) -> list[str]:
    """The existing and (if any) committed network keys, in that order."""
    ex, cm = existing_key(cfg), committed_key(cfg)
    return [ex] if cm == ex else [ex, cm]
