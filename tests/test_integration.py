"""Integration tests on the committed processed data of the Washington case study
(skipped if it is absent).  Region-generic checks live in test_regions.py."""

from __future__ import annotations

import json
import re

import numpy as np
import pytest

from remetro import paths

pytestmark = pytest.mark.skipif(
    not (paths.PROCESSED / "universe" / "access.npz").exists()
    or not (paths.PROCESSED / "choice_params.json").exists(),
    reason="processed data not built",
)


@pytest.fixture(scope="module")
def U():
    from remetro.config import load_config
    from remetro.model import Universe

    return Universe(load_config(paths.ROOT / "configs" / "dc.yaml"))  # binds paths to region dc


@pytest.fixture(scope="module")
def P():
    from remetro.model import ChoiceParams

    return ChoiceParams.load()


def test_baseline_reproduces_calibration_target(U, P):
    import yaml

    net = json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text())
    target = yaml.safe_load((paths.REFERENCE / "calibration_targets.yaml").read_text())["rail_weekday"][
        "weekday_entries"
    ]
    trips, _ = U.trips_fast(U.compile_json(net), P)
    assert trips == pytest.approx(target, rel=1e-3)


def test_fast_and_numpy_paths_agree(U, P):
    net = U.compile_json(json.loads((paths.PROCESSED / "networks" / "wmata_purple.json").read_text()))
    fast, _ = U.trips_fast(net, P)
    slow = float(U.flow @ U.rail_prob(U.od_gc(net), P.beta)) * P.scale_trips
    assert fast == pytest.approx(slow, rel=1e-5)


def test_adding_a_line_never_reduces_access():
    """With the full choice set GC is a shortest-path minimum, so adding service can
    only lower it.  (With the calibrated restricted choice set, k_active=2, a new
    nearer station on a slower line can legitimately draw riders away.)"""
    from remetro.config import load_config
    from remetro.model import Universe

    U = Universe(load_config(paths.ROOT / "configs" / "dc.yaml").override("access.k_active", 32))
    base = json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text())
    g0 = U.od_gc(U.compile_json(base))
    extra = {"id": "X", "stations": U.stations["id"].iloc[200:206].tolist(), "headway_peak_min": 6}
    net = U.compile(base["lines"] + [extra])
    g1 = U.od_gc(net)
    fin = np.isfinite(g0)
    assert np.all(g1[fin] <= g0[fin] + 1e-4)


def test_assignment_conserves_trips(U, P):
    from remetro.evaluate import assign

    net = U.compile_json(json.loads((paths.PROCESSED / "networks" / "wmata.json").read_text()))
    a = assign(U, net, P)
    assert a.entries.sum() == pytest.approx(a.trips, rel=1e-6)
    assert a.line_boardings.sum() >= a.trips - 1e-6  # boardings = trips + transfers


def test_adding_committed_line_gains_riders(U, P):
    """Face validity: adding the Purple Line to Metrorail must not lose riders.
    (Restricted station choice sets fail this; see docs/VALIDATION.md §4.)"""
    nets = paths.PROCESSED / "networks"
    t0, _ = U.trips_fast(U.compile_json(json.loads((nets / "wmata.json").read_text())), P)
    t1, _ = U.trips_fast(U.compile_json(json.loads((nets / "wmata_purple.json").read_text())), P)
    assert t1 > t0


def test_station_names_unique_for_candidates():
    names = json.loads((paths.PROCESSED / "universe" / "station_names.json").read_text())
    cand = [v.lower() for k, v in names.items() if re.fullmatch(r"C\d+", k)]
    assert len(cand) == len(set(cand))
