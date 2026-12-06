"""Tests for the v4 cutaway plant and animated T-s diagram (core/cutaway.py) and the home-tab data (home_tabs.py)."""
from dataclasses import replace

import pytest

from core import cutaway as CW
from core.cycle import solve_cycle
from core.game import default_config, new_scenario
from core.plant import simulate
from core.scenarios import Scenario

SC = Scenario("summer", "best", 40.0, ())


@pytest.fixture(scope="module")
def run():
    return simulate(default_config("basic", SC), SC)


def peak(r):
    idx = [i for i in range(len(r.t)) if r.t[i] <= 24 and abs((r.t[i] * 60) % 15) < 1e-6]
    return max(idx, key=lambda i: r.series["Wnet"][i])


@pytest.mark.parametrize("sh, valve", [(0.0, True), (5.0, True), (0.0, False)])
def test_hx_fractions_fill_each_tube(sh, valve):
    c = solve_cycle(75.0, 30.0, sh, 0.8, 0.7, valve)
    fr = CW.hx_fractions(c)
    assert fr["eL"] + fr["eB"] + fr["eS"] == pytest.approx(1.0)
    assert fr["cS"] + fr["cB"] + fr["cL"] == pytest.approx(1.0)
    assert fr["eB"] > 0.5                          # most of the evaporator heat goes into boiling
    assert (fr["cS"] > 0) == (c.s4.x is None)      # a desuperheating section only for a superheated exhaust


@pytest.mark.parametrize("sh, valve", [(0.0, True), (5.0, True), (0.0, False)])
def test_ts_steps_follow_the_cycle(sh, valve):
    c = solve_cycle(75.0, 30.0, sh, 0.8, 0.7, valve)
    st = CW.ts_steps(c)
    ends = [(c.s1, c.s2), (c.s2, c.s3), (c.s3, c.s4), (c.s4, c.s1)]
    for poly, (a, b) in zip(st, ends):
        assert poly[0][0] == pytest.approx(a.s) and poly[-1][0] == pytest.approx(b.s)
        h = [p[2] for p in poly]
        assert all((h[k + 1] - h[k]) * (h[-1] - h[0]) >= -1e-9 for k in range(len(h) - 1))   # h monotonic along each process
        s0, T0 = CW.ts_at_h(poly, 0.0)
        s1, T1 = CW.ts_at_h(poly, 1.0)
        assert (s0, T0) == pytest.approx((a.s, a.T), abs=1e-6) and (s1, T1) == pytest.approx((b.s, b.T), abs=1e-6)


def test_step_cards_quote_this_cycle():
    c = solve_cycle(75.0, 30.0, 0.0, 0.8, 0.7)
    assert f"{c.wp:.2f} kJ/kg" in CW.step_card(c, 0)
    assert f"{c.qin:.1f} kJ/kg" in CW.step_card(c, 1)
    assert f"{c.wt:.2f} kJ/kg" in CW.step_card(c, 2)
    assert f"{c.eta_th * 100:.2f} %" in CW.step_card(c, 3)
    t = solve_cycle(75.0, 30.0, 0.0, 0.8, 0.7, False)
    assert "no work" in CW.step_card(t, 2) and "throttle" in CW.step_card(t, 2)


def test_parcel_phases():
    c = solve_cycle(75.0, 30.0, 0.0, 0.8, 0.7)
    fr = CW.hx_fractions(c)
    assert CW.parcel_phase(c, 0, 0.5) == "liquid"
    assert CW.parcel_phase(c, 2, fr["eL"] / 2) == "liquid"
    assert CW.parcel_phase(c, 2, fr["eL"] + fr["eB"] / 2) == "two-phase"
    assert CW.parcel_phase(c, 6, 0.5) == "two-phase" and CW.parcel_phase(c, 7, 0.5) == "liquid"   # condenses to saturated liquid at the coil exit


def test_wrap_ignores_tags():
    out = CW.wrap_html("a <b>bold</b> word " * 20, 30)
    assert all(len(CW._TAG.sub("", line)) <= 30 for line in out.split("<br>"))


def test_cycle_schedule_visits_every_piece_in_order():
    sched = CW.cycle_schedule([70, 200, 700, 130, 130, 250, 600, 110])
    pieces = [p for p, _ in sched]
    assert pieces == sorted(pieces) and set(pieces) == set(range(8))
    assert all(0 < u <= 1 for _, u in sched)


@pytest.mark.parametrize("layout", ["full", "ts"])
def test_figure_frames_keep_the_same_slots(run, layout):
    """Plotly merges frame shapes, annotations and traces slot by slot, so every frame must have the same number of each."""
    f = CW.plant_figure(run, 24.0, peak(run), layout=layout)
    fr = f.frames
    assert len(fr) > 40
    assert len({len(x.data) for x in fr}) == 1
    assert len({len(x.layout.annotations) for x in fr}) == 1
    if layout == "full":
        assert len({len(x.layout.shapes) for x in fr}) == 1
        assert len(f.layout.updatemenus) == 2 and len(f.layout.sliders[0].steps) == 97      # every 15 min of the day
    names = {x.name for x in fr}
    for menu in f.layout.updatemenus:
        for b in menu.buttons:
            if b.args[0] and b.args[0][0]:
                assert set(b.args[0]) <= names                                                  # buttons only name frames that exist


def test_idle_moment_and_turbine_trip():
    import random
    for seed in range(20):                                                                       # a random scenario in which the plant runs during the trip
        sc = new_scenario("fail_turbine", "basic", random.Random(seed))
        r = simulate(default_config("basic", sc), sc)
        tw = [w for w in r.windows if w[0] == "turbine"][0]
        run = [i for i in range(len(r.t)) if tw[1] <= r.t[i] < tw[2] and r.series["frac"][i] > 0.05 and abs((r.t[i] * 60) % 30) < 1e-6]
        if run:
            break
    i = run[len(run) // 2]
    f = CW.plant_figure(r, sc.hours, i)
    texts = " ".join(a.text or "" for a in f.layout.annotations)
    assert "TRIPPED" in texts and "FAILURE" in texts
    f0 = CW.plant_figure(r, sc.hours, 0)                                                         # sunrise: idle, no cycle to trace
    assert "idle" in " ".join(a.text or "" for a in f0.layout.annotations).lower()
    assert len(f0.layout.updatemenus) == 1


def test_study_data_have_every_column_the_charts_use():
    import home_tabs as HT
    D = HT.load_studies()
    for s in HT.STUDIES:
        charts = HT.study_charts(s["id"], D)
        assert len(charts) >= 2, s["id"]


def test_cost_page_matches_published_formula():
    import home_tabs as HT
    assert HT.crf(0.064, 20) == pytest.approx(0.064 * 1.064 ** 20 / (1.064 ** 20 - 1))
    assert HT.crf(0.0, 20) == pytest.approx(1 / 20)
