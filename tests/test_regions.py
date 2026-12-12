"""Region-generic machinery: configuration inheritance and network roles, the generic
GTFS parser's helpers, committed-project extensions and the rules that replaced
Washington-specific constants.  Synthetic inputs only; configs are loaded with
``activate=False`` so the tests never rebind the process's region paths."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from remetro import export, paths
from remetro.choice import Estimator, cv_folds
from remetro.config import (
    baseline_keys,
    committed_key,
    comparator,
    design_alternatives,
    design_mode,
    existing_key,
    is_replacement,
    load_config,
    network_mode,
    resolve_network,
    train_capacity,
    with_mode,
)
from remetro.network import geometry
from remetro.optimize import experiment
from remetro.report import _macro


@pytest.fixture(scope="module")
def dc():
    return load_config(paths.CONFIGS / "dc.yaml", activate=False)


@pytest.fixture(scope="module")
def bay():
    return load_config(paths.CONFIGS / "bayarea.yaml", activate=False)


# ------------------------------------------------------------------ paths & config
def test_set_region_rebinds_every_region_path():
    before = paths.REGION
    try:
        paths.set_region("xyz")
        assert paths.PROCESSED == paths.DATA / "processed" / "xyz"
        assert paths.OUTPUTS == paths.OUTPUTS_ROOT / "xyz"
        assert paths.REFERENCE == paths.REFERENCE_SHARED / "xyz"
        assert paths.RAW_REGION == paths.RAW / "xyz"
        assert paths.BENCHMARKS == paths.OUTPUTS_ROOT / "benchmarks"  # shared across regions
    finally:
        paths.set_region(before)
    with pytest.raises(ValueError):
        paths.set_region("../evil")


def test_region_configs_inherit_method_defaults(dc, bay):
    # method parameters come from defaults.yaml unless a region overrides them
    assert dc.optimize["evaluations"] == bay.optimize["evaluations"]
    assert dc.choice["bootstrap_draws"] == bay.choice["bootstrap_draws"]
    # documented region overrides
    assert dc.candidates["max_edge_km"] == 6.0 and bay.candidates["max_edge_km"] == "auto"
    assert dc.access["feeder_max_km"] == 40.0 and bay.access["feeder_max_km"] == "auto"
    assert bay.service["track_capacity_tph"] == 24
    # replace-not-merge keys: a region's county lists are its own
    assert set(dc.region["design_counties"]).isdisjoint(bay.region["design_counties"])
    assert bay.calibration["acs_rail_lines"] == [12, 13, 14] and dc.calibration["acs_rail_lines"] == [12]


def test_network_roles(dc, bay):
    assert (existing_key(dc), committed_key(dc)) == ("wmata", "wmata_purple")
    assert (existing_key(bay), committed_key(bay)) == ("bayrail", "bayrail_committed")
    for cfg in (dc, bay):
        ek, ck = existing_key(cfg), committed_key(cfg)
        assert baseline_keys(cfg) == [ek, ck]
        assert resolve_network(cfg, "existing") == ek and resolve_network(cfg, "committed") == ck
        assert comparator(cfg, ek) is None
        assert comparator(cfg, ck) == ek and comparator(cfg, "greenfield") == ek
        assert comparator(cfg, "expansion_25B") == ck
        assert is_replacement(cfg, ek) and is_replacement(cfg, "greenfield")
        assert not is_replacement(cfg, ck) and not is_replacement(cfg, "expansion_10B")


def test_region_without_committed_projects_falls_back_to_existing(bay):
    cfg = bay.override("networks.committed", None)
    assert committed_key(cfg) == existing_key(cfg)
    assert baseline_keys(cfg) == [existing_key(cfg)]
    assert comparator(cfg, "expansion_10B") == existing_key(cfg)


# ------------------------------------------------------------------ GTFS parser helpers
def test_distance_unit_detection():
    from remetro.network.baseline import MILE, detect_distance_unit

    crow = np.array([800.0, 1500.0, 2500.0, 4000.0])
    track_m = crow * 1.12
    assert detect_distance_unit(track_m, crow) == "m"
    assert detect_distance_unit(track_m / 1000, crow) == "km"
    assert detect_distance_unit(track_m / MILE, crow) == "mi"
    assert detect_distance_unit(track_m / 0.3048, crow) == "ft"


def test_route_selection_mode_and_name(bay):
    from remetro.network.baseline import _line_name, _mode_of, _route_selected

    bart = next(s for s in bay["networks"]["existing"]["systems"] if s["id"] == "bart")
    muni = next(s for s in bay["networks"]["existing"]["systems"] if s["id"] == "muni")
    r = pd.Series(
        {
            "route_id": "1",
            "route_short_name": "Yellow-N",
            "route_long_name": "Antioch to SFO",
            "route_type": 1,
        }
    )
    assert _route_selected(r, bart) and _mode_of(r, bart) == "heavy_rail"
    assert _line_name(r, bart) == "BART Yellow-N"
    oac = r.copy()
    oac["route_short_name"], oac["route_long_name"] = "Grey", "Coliseum to Oakland International Airport"
    assert _mode_of(oac, bart) == "people_mover"
    bridge = r.copy()
    bridge["route_long_name"] = "Bus Bridge"
    assert not _route_selected(bridge, bart)
    # Muni heritage streetcars (E, F) are excluded; Metro light rail kept; buses never
    f = pd.Series(
        {"route_id": "F", "route_short_name": "F", "route_long_name": "Market & Wharves", "route_type": 0}
    )
    n = pd.Series({"route_id": "N", "route_short_name": "N", "route_long_name": "Judah", "route_type": 0})
    bus = pd.Series({"route_id": "38", "route_short_name": "38", "route_long_name": "Geary", "route_type": 3})
    assert not _route_selected(f, muni) and _route_selected(n, muni) and not _route_selected(bus, muni)


def test_directional_routes_are_merged():
    from remetro.network.baseline import merge_directional

    a = {"id": "Y-N", "name": "Yellow-N Line", "stations": ["a", "b", "c"]}
    b = {"id": "Y-S", "name": "Yellow-S Line", "stations": ["c", "b", "a"]}
    c = {"id": "R", "name": "Red Line", "stations": ["a", "d"]}
    out = merge_directional([a, b, c])
    assert [x["id"] for x in out] == ["Y-N", "R"]
    assert out[0]["name"] == "Yellow Line" and out[0]["merged_routes"] == ["Y-N", "Y-S"]


# ------------------------------------------------------------------ committed extensions
def test_extension_appends_to_lines_ending_at_the_terminal(bay):
    from remetro.network.baseline import apply_extension

    net = {
        "stations": [
            {"id": "X_A", "name": "A", "lon": -121.95, "lat": 37.40},
            {"id": "X_B", "name": "B", "lon": -121.90, "lat": 37.37},
        ],
        "lines": [
            {
                "id": "X_1",
                "name": "One",
                "stations": ["X_A", "X_B"],
                "seg_time_s": [200.0],
                "track_m": [5000.0],
            },
            {
                "id": "X_2",
                "name": "Two",
                "stations": ["X_B", "X_A"],
                "seg_time_s": [200.0],
                "track_m": [5000.0],
            },
            {"id": "X_3", "name": "Three", "stations": ["X_A"], "seg_time_s": [], "track_m": []},
        ],
    }
    proj = {
        "id": "EXT",
        "kind": "extension",
        "system": "x",
        "extends_lines": "^X_(1|2)$",
        "from_station": "X_B",
        "circuity": 1.1,
        "kinematics": {"vmax_kmh": 100, "accel": 1.0, "dwell_s": 30},
        "stations": [
            {"name": "C", "lon": -121.88, "lat": 37.35},
            {"name": "D", "lon": -121.86, "lat": 37.33},
        ],
    }
    out = apply_extension(bay, net, proj)
    one, two, three = out["lines"]
    assert one["stations"] == ["X_A", "X_B", "EXT_00", "EXT_01"]
    assert two["stations"] == ["EXT_01", "EXT_00", "X_B", "X_A"]  # prepended, reversed
    assert three["stations"] == ["X_A"] and "extended_by" not in three
    assert len(one["seg_time_s"]) == len(one["track_m"]) == 3
    assert one["track_m"][1:] == two["track_m"][:2][::-1]
    assert len(net["stations"]) == 2  # input not mutated
    with pytest.raises(ValueError):
        apply_extension(bay, net, dict(proj, from_station="X_Z_missing", extends_lines="^nothing$"))


# ------------------------------------------------------------------ generic rules
def test_max_edge_rule_uses_longest_design_mode_hop(bay):
    from remetro.geo import haversine_m
    from remetro.network.candidates import max_edge_km

    st = [
        {"id": "a", "lon": -122.0, "lat": 37.0},
        {"id": "b", "lon": -122.0, "lat": 37.09},  # ~10 km north
        {"id": "c", "lon": -122.0, "lat": 37.29},  # ~22 km further, but commuter rail
    ]
    net = {
        "stations": st,
        "lines": [
            {"id": "h", "mode": "heavy_rail", "stations": ["a", "b"]},
            {"id": "c", "mode": "commuter_rail", "stations": ["b", "c"]},
        ],
    }
    hop = haversine_m(-122.0, 37.0, -122.0, 37.09) / 1000
    assert max_edge_km(bay, net) == pytest.approx(hop)
    short = {"stations": st, "lines": [{"id": "h", "mode": "heavy_rail", "stations": ["a", "b"]}]}
    assert max_edge_km(bay.override("candidates.max_edge_km_floor", 15.0), short) == 15.0
    assert max_edge_km(bay.override("candidates.max_edge_km", 6.0), net) == 6.0


def test_candidate_ids_are_not_confused_with_system_prefixes():
    from remetro.export import _is_candidate

    assert _is_candidate("C0000") and _is_candidate("C0612")
    assert not _is_candidate("CT_22nd_street") and not _is_candidate("CTR")


def test_sensitivity_cases_follow_the_region(dc, bay, monkeypatch):
    from remetro import sensitivity

    monkeypatch.setattr("remetro.network.candidates.feeder_max_km", lambda cfg: 40.0)
    dcc = {c["case"] for c in sensitivity._cases(dc)}
    bac = {c["case"] for c in sensitivity._cases(bay)}
    assert "no_worksite_supplement" in dcc and "no_worksite_supplement" not in bac
    assert "scale_target=FY2019 (610k)" in dcc
    assert any(c.startswith("scale_target=FY2019 sum") for c in bac)
    for cases in (dcc, bac):  # the chosen feeder range is the base case, not a sensitivity case
        assert "feeder_max_km=40" not in cases and "feeder_max_km=15" in cases


def test_station_names_match_across_sources():
    from remetro.choice import _norm_station

    assert _norm_station("San Bruno Caltrain Station", "caltrain") == _norm_station("San Bruno", "caltrain")
    assert _norm_station("Capitol Caltrain Station", "caltrain") == "capitol"
    assert (
        _norm_station("Gallery Pl-Chinatown") == "gallery pl chinatown"
    )  # no system: only 'station' dropped


# ------------------------------------------------------------- technologies (San Diego)
@pytest.fixture(scope="module")
def sd():
    return load_config(paths.CONFIGS / "sandiego.yaml", activate=False)


def test_alternative_technology_replaces_design_rules(sd, dc):
    assert design_mode(sd) == "light_rail" and set(design_alternatives(sd)) == {"heavy_rail"}
    metro = with_mode(sd, "heavy_rail")
    assert design_mode(metro) == "heavy_rail" and design_mode(sd) == "light_rail"  # a copy
    assert with_mode(sd, "light_rail") is sd
    with pytest.raises(ValueError):
        with_mode(dc, "light_rail")  # not listed there
    assert train_capacity(sd, "heavy_rail") > train_capacity(sd, "light_rail") > 0
    assert train_capacity(sd, "commuter_rail") is None  # no sourced planning load
    assert train_capacity(dc, "anything") == float(dc["service"]["train_capacity_pax"])


def test_network_mode_is_that_of_its_new_lines(sd):
    old = {"mode": "commuter_rail", "existing": True}
    assert network_mode(sd, {"lines": [old]}) == "light_rail"
    assert network_mode(sd, {"lines": [old, {"mode": "heavy_rail"}]}) == "heavy_rail"


def test_region_without_committed_projects(sd):
    assert existing_key(sd) == committed_key(sd) == "sdrail"
    assert baseline_keys(sd) == ["sdrail"]
    assert comparator(sd, "expansion_5B") == "sdrail"


def test_scenarios_include_the_alternative_technology(sd, monkeypatch):
    monkeypatch.setattr(experiment, "greenfield_max_line_km", lambda *a: 40.0)
    monkeypatch.setattr(paths, "PROCESSED", paths.DATA / "processed" / "sandiego")
    specs = {s["name"]: s for s in experiment.scenario_specs(sd)}
    assert specs["expansion_metro_10B"]["mode"] == "heavy_rail"
    assert specs["expansion_metro_10B"]["budget_musd"] == specs["expansion_10B"]["budget_musd"]
    assert "mode" not in specs["expansion_10B"]


# ------------------------------------------------------------------ choice-model rules
class _Fit(Estimator):
    """Quadratic likelihood with a known free optimum."""

    def __init__(self, best):
        self.best = np.asarray(best, float)

    def nll(self, beta, w=None):
        d = beta - self.best
        return float(d @ d), 2 * d


def test_sign_constraints_bind_only_when_violated():
    ok = [-5.0, -0.05, 0.4, 2.0, 0.9]
    np.testing.assert_allclose(_Fit(ok).fit(), ok, atol=1e-4)
    b = _Fit([-5.0, -0.05, 0.4, 2.0, -1.1]).fit()  # dense workplaces "repel" riders
    np.testing.assert_allclose(b, [-5.0, -0.05, 0.4, 2.0, 0.0], atol=1e-4)
    b = _Fit([-5.0, 0.02, 0.4, 2.0, 0.9]).fit()  # longer trips "attract" riders
    assert b[1] == 0.0 and b[4] == pytest.approx(0.9, abs=1e-4)


def test_cv_uses_counties_or_compact_blocks():
    rng = np.random.default_rng(0)
    n = 200
    zones = pd.DataFrame({"x_res": rng.uniform(0, 5e4, n), "y_res": rng.uniform(0, 5e4, n)})
    U = SimpleNamespace(zones=zones, cfg={"choice": {"min_cv_counties": 5}})
    own = np.arange(n)
    many = np.array([f"06{c:03d}{i:06d}" for i, c in enumerate(np.arange(n) % 6)])
    fold, scheme = cv_folds(U, many, own, np.ones(n, bool))
    assert scheme == "leave-one-county-out" and len(set(fold)) == 6
    one = np.array([f"06073{i:06d}" for i in range(n)])
    fold, scheme = cv_folds(U, one, own, np.ones(n, bool))
    assert "spatial-blocks" in scheme and 5 <= len(set(fold)) <= 10
    # blocks are compact: a tract is much closer to its own block than to the region's centre
    xy = zones.to_numpy()
    spread = np.mean([np.linalg.norm(xy[fold == f] - xy[fold == f].mean(0), axis=1).mean() for f in set(fold)])
    assert spread < 0.5 * np.linalg.norm(xy - xy.mean(0), axis=1).mean()


# ------------------------------------------------------------------ exports
def test_bundle_never_contains_nan():
    s = export._dump({"a": float("nan"), "b": [1.0, np.float64("inf")], "c": np.array([2.0, np.nan]), "d": np.int64(3)})
    assert json.loads(s) == {"a": None, "b": [1.0, None], "c": [2.0, None], "d": 3}


def test_latex_macro_names_have_no_digits():
    names = [f"expansion_{b}B" for b in (2, 5, 10, 20, 25, 35, 50)] + ["expansion_metro_10B"]
    macros = [_macro(n) for n in names]
    assert len(set(macros)) == len(names) and all(m.isalpha() for m in macros)
    assert macros[2] == "ExpansionTenB"  # used by the paper


def test_stations_are_placed_in_order_along_a_track():
    from shapely.geometry import LineString

    # out and back: the second visit must not snap to the first pass
    line = LineString([(0, 0), (1000, 0), (1000, 50), (0, 50)])
    pos = geometry._project(line, [(0, 0), (900, 0), (500, 50)])
    assert pos == sorted(pos) and pos[2] == pytest.approx(1550)
    assert geometry._project(line, [(0, 0), (500, 5000)]) is None  # not this track
    assert geometry.seg_key("b", "a") == geometry.seg_key("a", "b") == "a|b"
