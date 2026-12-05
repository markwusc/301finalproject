"""Tests for the v3 equipment-failure modes and the tutorial steps."""
import random

import pytest

from core import game as G
from core import tutorial as TUT
from core.plant import FAULT_KINDS, simulate, simulate_windows
from core.scenarios import Scenario

FAIL_MODES = [k for k in G.MODES if G.is_fail_mode(k)]


@pytest.mark.parametrize("mode", FAIL_MODES)
@pytest.mark.parametrize("diff", ["basic", "engineer"])
def test_failure_modes_conserve_energy_and_score(mode, diff):
    sc = G.new_scenario(mode, diff, random.Random(5))
    r = simulate(G.default_config(diff, sc), sc)
    assert r.windows, "failures must resolve into windows"
    assert r.balance["resid_tank_rel"] < 1e-6 and r.balance["resid_cycle_rel"] < 1e-6
    s = G.score(mode, r)
    assert s["passed"] and s["score"] > 0
    assert r.t[-1] == pytest.approx(sc.hours)
    assert s["cost"]["base_Wh"] >= s["cost"]["got_Wh"] - 1.0    # a failure never helps by more than round-off


@pytest.mark.parametrize("kind", FAULT_KINDS)
def test_each_failure_changes_the_plant(kind):
    """While a failure is active its mask bit is set and the expected device state follows."""
    sc = Scenario("summer", "best", 60.0, (), "x", 48.0)
    c = G.default_config("basic", sc)
    win = (12.0, 18.0) if kind == "outage" else (3.0, 9.0) if kind in ("collector", "charging") else (8.0, 11.0)
    r = simulate_windows(c, sc, [(kind, *win)])
    S, j = r.series, FAULT_KINDS.index(kind)
    on = (r.t >= win[0]) & (r.t < win[1])
    assert all(int(m) & (1 << j) for m in S["fmask"][on])
    if kind in ("pump", "outage"):
        assert S["frac"][on].max() == 0.0
    if kind == "charging":
        assert S["Qcol"][on].max() == 0.0
    if kind == "turbine":
        assert S["Wt"][on].max() == 0.0 and S["valve"][on].max() == 0.0
    if kind == "condenser":
        assert (S["Tc"][on] >= S["Ta"][on] + 25.0 - 1e-9).all()
    if kind == "collector":
        base = simulate_windows(c, sc, [])
        assert S["cos_i"][on].min() < base.series["cos_i"][on].min()


def test_random_mode_has_three_different_failures_one_per_day():
    sc = G.new_scenario("fail_random", "basic", random.Random(2))
    kinds = [f[0] for f in sc.faults]
    assert len(kinds) == 3 and len(set(kinds)) == 3 and sorted(f[2] for f in sc.faults) == [0, 1, 2]
    assert sc.hours == 72.0


def test_scenario_round_trip_keeps_failures():
    sc = G.new_scenario("fail_turbine", "engineer", random.Random(4))
    assert Scenario.from_dict(sc.to_dict()) == sc


def test_tutorial_steps_and_try_checks():
    assert len(TUT.STEPS) > 20 and TUT.STEPS[-1].get("final")
    sc = Scenario("summer", "best", 40.0)
    small = simulate(G.default_config("basic", sc), sc)
    from dataclasses import replace
    big = simulate(replace(G.default_config("basic", sc), area=14.0), sc)
    assert not TUT.try_done("area", small, id(small)) and TUT.try_done("area", big, id(small))
