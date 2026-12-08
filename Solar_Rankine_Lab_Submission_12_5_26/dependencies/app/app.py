"""
Solar Rankine Lab v4: an interactive thermodynamics virtual laboratory.

Run with:   streamlit run app.py

v4 adds the home tabs Study results, Analysis and Cost and comparison (home_tabs.py), and a cutaway plant
with an animated T-s diagram that traces each process (core/cutaway.py).
v3 adds the Equipment Failure modes (one card, a failure picker and Random).
One main page with a Sandbox, three game modes and a Basic / Engineer
difficulty switch, a scoreboard of best runs (saved to scores.json next to
this file), animated plant, analysis windows, pop-ups for physically
impossible settings and a before/after summary of every change.
All thermodynamics lives in core/ (plant.py, scenarios.py, game.py).
"""
from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from core import game as G
from core import tutorial as TUT
from core import visuals2 as V
from core import cutaway as CW
import home_tabs as HT
from core.plant import PlantConfig, simulate, INSULATION_LEVELS, tank_UA
from core.scenarios import SEASONS, CASES, Scenario, random_scenario

st.set_page_config(page_title="Solar Rankine Lab", layout="wide")
SCORES = Path(__file__).with_name("scores.json")
PREFS = Path(__file__).with_name("prefs.json")          # v3: remembers "don't show the welcome page again"
SS = st.session_state


def welcome_seen() -> bool:
    try:
        return bool(json.loads(PREFS.read_text()).get("welcome_hidden"))   # set only by the "Don't show" box
    except Exception:
        return False


def set_welcome_seen(v: bool):
    try:
        PREFS.write_text(json.dumps({"welcome_hidden": bool(v)}))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# scores (local file)
# ---------------------------------------------------------------------------
def load_scores() -> dict:
    try:
        return json.loads(SCORES.read_text())
    except Exception:
        return {}


def save_scores(s: dict):
    try:
        SCORES.write_text(json.dumps(s, indent=1))
    except Exception:
        pass


def record(mode, diff, sc: Scenario, cfg: PlantConfig, r, res) -> bool:
    if not res["passed"]:
        return False
    s = load_scores()
    key = f"{mode}|{diff}"
    if key in s and s[key]["score"] >= res["score"]:
        return False
    s[key] = dict(score=res["score"], scenario=sc.to_dict(), config=asdict(cfg), headline=G.headline(r),
                  date=dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    save_scores(s)
    return True


FMT = {"efficiency": lambda v: f"{v:.2f} %", "output": lambda v: f"{v:.3f} kWh", "survive": lambda v: f"{v:.3f} kWh"}
FMT.update({k: (lambda v: f"{v:.3f} kWh") for k in G.MODES if G.is_fail_mode(k)})


def hidden_faults() -> bool:
    """Engineer keeps the failures out of the briefing until after the run."""
    return G.is_fail_mode(SS.mode) and SS.difficulty == "engineer"


def span_h(r) -> float:
    """Hours shown in the plots: 48 for Survive, the whole run for failure modes, else the scored day."""
    return 48.0 if SS.mode == "survive" else (r.scenario.hours if r.windows else 24.0)


# ---------------------------------------------------------------------------
# state
# ---------------------------------------------------------------------------
SS.setdefault("view", "home" if welcome_seen() else "welcome")
SS.setdefault("tut_on", False)
SS.setdefault("tut", 0)
SS.setdefault("tut_base", None)
SS.setdefault("difficulty", "basic")
SS.setdefault("mode", None)
SS.setdefault("history", [])
SS.setdefault("popup", None)
SS.setdefault("run", None)
SS.setdefault("prev", None)
WIDGETS = ["area", "T_max", "tracking", "tilt", "eta0", "tank_L", "insulation", "ins_cm", "Te", "Tc", "superheat",
           "T_start", "pump_W", "eta_t", "eta_p", "pump_on", "valve_open", "collector_on"]


def load_widgets(cfg: PlantConfig):
    for n in WIDGETS:
        SS[f"w_{n}"] = getattr(cfg, n)
    SS["committed"] = {n: getattr(cfg, n) for n in WIDGETS}


def config_from_widgets() -> PlantConfig:
    vals = {n: SS[f"w_{n}"] for n in WIDGETS if f"w_{n}" in SS}
    return G.clamp_config(replace(PlantConfig(difficulty=SS.difficulty), **vals), SS.scenario)


def start_play(mode, scenario: Scenario = None, cfg: PlantConfig = None):
    SS.mode, SS.view, SS.tut_on = mode, "play", False
    if scenario is None and mode is None:          # sandbox opens on a friendly day
        lim = random_scenario("engineer").limits if SS.difficulty == "engineer" else ()
        scenario = Scenario("summer", "best", 40.0, lim)
    SS.scenario = scenario or G.new_scenario(mode, SS.difficulty)
    base = G.default_config(SS.difficulty, SS.scenario)
    if cfg is not None:
        base = G.clamp_config(replace(cfg, difficulty=SS.difficulty), SS.scenario)
    load_widgets(base)
    SS.run, SS.prev, SS.history, SS.popup = None, None, [], None
    SS.brief = mode is not None
    if mode is None:
        do_run()


def set_difficulty():
    d = SS["diff_pick"]
    if not d or d == SS.difficulty:
        return
    SS.difficulty = d
    if SS.view == "play":
        lim = random_scenario("engineer").limits if d == "engineer" else ()
        SS.scenario = replace(SS.scenario, limits=lim)          # keeps any failures
        cfg = replace(config_from_widgets(), difficulty=d)
        if d == "engineer":
            cfg = replace(cfg, **{n: round(0.5 * (lo + hi), 3) for n, lo, hi in lim})
        load_widgets(G.clamp_config(cfg, SS.scenario))
        SS.run, SS.prev, SS.history = None, None, []
        SS.brief = SS.mode is not None
        if SS.mode is None:
            do_run()


def on_widget(name: str):
    """Instant check: physically impossible settings open a pop-up with Undo."""
    cfg = config_from_widgets()
    probs = G.input_problems(cfg, SS.scenario)
    if probs:
        SS.popup = dict(kind="input", probs=probs, field=name, old=SS["committed"].get(name))
    else:
        SS["committed"][name] = SS[f"w_{name}"]


def do_run():
    cfg = config_from_widgets()
    probs = G.input_problems(cfg, SS.scenario)
    if probs:
        SS.popup = dict(kind="blocked", probs=probs)
        return
    r = simulate(cfg, SS.scenario)
    if SS.run is not None:
        SS.history.append((SS.run, SS.prev))
        SS.history = SS.history[-30:]
    SS.prev, SS.run = SS.run, r
    SS.committed = {n: getattr(cfg, n) for n in WIDGETS}
    SS.score = G.score(SS.mode, r) if SS.mode else None
    SS.new_best = record(SS.mode, SS.difficulty, SS.scenario, cfg, r, SS.score) if SS.mode else False
    out = G.outcome_problems(r)
    if out:
        SS.popup = dict(kind="outcome", probs=out, can_undo=bool(SS.history))


def undo_run():
    if not SS.history:
        return
    SS.run, SS.prev = SS.history.pop()
    load_widgets(SS.run.config)
    SS.score = G.score(SS.mode, SS.run) if SS.mode else None
    SS.new_best = False


def undo_field(name, old):
    SS[f"w_{name}"] = old
    SS.popup = None


def close_popup():
    SS.popup = None


@st.dialog("Physically impossible", width="large", on_dismiss=close_popup)
def popup_dialog():
    p = SS.popup
    if p is None:            # a button inside the dialog cleared the pop-up: redraw the whole page so it closes
        st.rerun()
    title = {"input": "This setting is not physically possible", "blocked": "Fix these settings before running",
             "outcome": "The run shows a problem"}[p["kind"]]
    st.subheader(title)
    for q in p["probs"]:
        st.error(f"**{q['title']}**\n\n**What was violated.** {q['what']}\n\n**Impact on the plant.** {q['impact']}")
    a, b = st.columns(2)
    if p["kind"] == "input":
        a.button("Undo change", type="primary", on_click=undo_field, args=(p["field"], p["old"]), width="stretch")
        b.button("Keep and edit", on_click=close_popup, width="stretch")
    elif p["kind"] == "outcome" and p.get("can_undo"):
        a.button("Undo (back to the previous run)", type="primary", on_click=lambda: (undo_run(), close_popup()), width="stretch")
        b.button("Keep this result", on_click=close_popup, width="stretch")
    else:
        a.button("Back to the settings", type="primary", on_click=close_popup, width="stretch")


@st.dialog("Scenario briefing", width="large")
def briefing_dialog():
    m = G.MODES[SS.mode]
    st.subheader(m["title"])
    st.write(m["goal"])
    st.table(pd.DataFrame(briefing_rows(SS.scenario), columns=["", "Value"]).set_index(""))
    st.caption("Basic: uniform tank, sun tracking, fixed efficiencies (turbine 0.80, pump 0.70, optics 0.75)." if SS.difficulty == "basic"
               else "Engineer: stratified tank; efficiencies are adjustable only inside the limits above.")
    if G.is_fail_mode(SS.mode):
        st.caption("Engineer: you will see what broke, and when, after the run. Build in margin." if hidden_faults()
                   else "Basic: the failure is listed above. Pump, evaporator, turbine and condenser failures strike while the plant is running, so their clock time follows your design.")
    if st.button("Start", type="primary"):
        SS.brief = False
        st.rerun()


def clock(h):
    return V.clock_str(h)


def briefing_rows(sc: Scenario):
    rows = [("Scenario", sc.label), ("Daylight", f"{sc.daylight:.1f} h (sunrise {clock(sc.sunrise)}, sunset {clock(24 - sc.sunrise)} solar time)"),
            ("Sky clearness", f"{sc.clearness*100:.0f} % of clear-sky sunlight"), ("Air temperature", f"{sc.T_amb_min:.1f} to {sc.T_amb_max:.1f} C (warmest at 15:00)"),
            ("Tank at sunrise", f"{sc.T_tank0:.1f} C")]
    names = dict(eta_t="Turbine efficiency", eta_p="Pump efficiency", eta0="Collector optical efficiency")
    for n, lo, hi in sc.limits:
        rows.append((names[n], f"between {lo:.3f} and {hi:.3f} (this plant's limits)"))
    if sc.faults:
        rows.append(("Run length", f"{sc.hours:.0f} h ({sc.hours / 24:.0f} days, the same weather every day)"))
        if hidden_faults():
            rows.append(("Failure", f"{len(sc.faults)} random equipment failures, one per day. Which devices and when stay hidden until after the run."
                         if sc.fail == "random" else f"{G.FAULTS[sc.fail]['title']} on day 1. The time and length stay hidden until after the run."))
        else:
            for k, at, day, off, dur in sc.faults:
                rows.append((f"Failure: {G.FAULTS[k]['title']}", f"{off:.1f} h after the plant starts on day {day + 1}, lasting {dur:.1f} h" if at == "start"
                             else f"day {day + 1} at {clock((sc.sunrise + off) % 24)} solar time, lasting {dur:.1f} h"))
    return rows


def diff_picker(where):
    SS["diff_pick"] = SS.difficulty
    opts = ["basic", "engineer"]
    try:
        where.segmented_control("Difficulty", opts, key="diff_pick", format_func=str.title, on_change=set_difficulty)
    except Exception:
        where.radio("Difficulty", opts, key="diff_pick", format_func=str.title, horizontal=True, on_change=set_difficulty)


# ---------------------------------------------------------------------------
# home
# ---------------------------------------------------------------------------
def board_modes(s):
    """Main modes always; a failure mode once it has a score or is being played."""
    return [(k, m) for k, m in G.MODES.items() if not m.get("group") or f"{k}|basic" in s or f"{k}|engineer" in s or k == SS.mode]


def scoreboard(compact=False):
    s = load_scores()
    rows = []
    for k, m in board_modes(s):
        row = {"Mode": m["title"]}
        for d in ("basic", "engineer"):
            e = s.get(f"{k}|{d}")
            row[d.title()] = f"{FMT[k](e['score'])}  ({Scenario.from_dict(e['scenario']).label}, {e['date']})" if e else "no score yet"
        rows.append(row)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    if compact:
        return
    det = []
    for k, m in board_modes(s):
        for d in ("basic", "engineer"):
            e = s.get(f"{k}|{d}")
            if not e:
                continue
            x = e["headline"]
            det.append({"Best run": f"{m['title']} ({d.title()})", "Peak power [W]": round(x["peak_W"]), "Total work [kWh]": round(x["total_kWh"], 3),
                        "Heat in [kWh]": round(x["heat_in_kWh"], 2), "Heat lost [kWh]": round(x["heat_lost_kWh"], 2), "Net heat [kWh]": round(x["net_heat_kWh"], 2),
                        "Run after sunset [h]": round(x["after_sunset_h"], 1), "Work after sunset [kWh]": round(x["after_sunset_kWh"], 3),
                        "Cycle eff. [%]": round(100 * x["eta_cycle"], 2), "Collector eff. [%]": round(100 * x["eta_collector"], 1),
                        "Solar to work [%]": round(100 * x["eta_daily"], 2), "Second law [%]": round(100 * x["eta_II"], 1)})
    if det:
        st.markdown("**System parameters of the best runs**")
        st.dataframe(pd.DataFrame(det), hide_index=True, width="stretch")
        cols = st.columns(len(det))
        i = 0
        for k, m in board_modes(s):
            for d in ("basic", "engineer"):
                e = s.get(f"{k}|{d}")
                if e:
                    cols[i].button(f"Replay: {m['title']} ({d.title()})", key=f"rep_{k}_{d}",
                                   on_click=replay, args=(k, d, e))
                    i += 1
    st.caption(f"Scores are saved on this computer in {SCORES.name}.")


def replay(mode, diff, e):
    SS.difficulty = diff
    start_play(mode, Scenario.from_dict(e["scenario"]), PlantConfig(**e["config"]))


def start_tutorial():
    """Tutorial: the Sandbox on a clear summer day in Basic, with the step card floating over the page."""
    SS.difficulty = "basic"
    start_play(None, Scenario("summer", "best", 40.0))
    SS.tut_on, SS.tut, SS.tut_base = True, 0, None


def tut_go(i: int):
    SS.tut = max(0, min(len(TUT.STEPS) - 1, i))
    SS.tut_base = id(SS.run)


def stop_tutorial(home: bool = False):
    SS.tut_on = False
    if home:
        SS.view = "home"


def tutorial_fill(text: str) -> str:
    """Fill {P1} {P3} {P4} with the pressures of the current run at its peak-power time."""
    r, P = SS.run, {"P1": "-", "P3": "-", "P4": "-"}
    if r is not None:
        cyc = V.cycle_at_sample(r, int(np.argmax(r.series["Wnet"][: int(np.searchsorted(r.t, 24.0))])))
        if cyc is not None:
            P = {"P1": f"{cyc.s1.P:.0f} kPa", "P3": f"{cyc.s3.P:.0f} kPa", "P4": f"{cyc.s4.P:.0f} kPa"}
    return text.format(**P)


SPOT_JS = (Path(__file__).parent / "core" / "tutorial_spot.js").read_text(encoding="utf-8")
# The step card floats over the dimmed page, like the website's tutorial (tutorial_spot.js picks the corner away from the spotlit part).
TUT_CSS = """<style>
.st-key-tut_panel { position: fixed !important; z-index: 1000060; width: min(410px, 92vw) !important; max-height: 64vh;
  overflow-y: auto; box-shadow: 0 10px 34px rgba(0,0,0,.45); border-radius: 12px; right: 18px; bottom: 18px; }
</style>"""


def tutorial_panel():
    i, n = SS.tut, len(TUT.STEPS)
    stp = TUT.STEPS[i]
    st.html(TUT_CSS)
    with st.container(border=True, key="tut_panel"):
        components.html("<script>" + SPOT_JS.replace("__SPEC__", json.dumps(TUT.spot_for(stp, i))) + "</script>", height=0)
        st.caption(f"Tutorial · step {i + 1} of {n}")
        st.markdown(f"#### {stp['title']}")
        if stp["where"]:
            st.markdown(f":blue[**Where:** {stp['where']}]")
        st.markdown(tutorial_fill(stp["text"]), unsafe_allow_html=True)
        if stp.get("glossary"):
            st.dataframe(pd.DataFrame(TUT.GLOSSARY, columns=["Symbol", "Units", "Meaning"]), hide_index=True, width="stretch")
        if stp.get("more"):
            with st.expander("More detail"):
                st.markdown(tutorial_fill(stp["more"]), unsafe_allow_html=True)
        done = True
        if stp.get("tri"):
            done = TUT.try_done(stp["tri"], SS.run, SS.tut_base)
            (st.success if done else st.warning)("Try it: done, press Next." if done else "Try it: waiting for you to do this and press Run.")
        a, b, c = st.columns(3)
        if stp.get("final"):
            a.button("Back", on_click=tut_go, args=(i - 1,), width="stretch")
            b.button("Keep exploring", on_click=stop_tutorial, width="stretch")
            c.button("Main page", type="primary", on_click=stop_tutorial, args=(True,), width="stretch")
        else:
            a.button("Back", on_click=tut_go, args=(i - 1,), disabled=i == 0, width="stretch")
            if stp.get("tri"):
                b.button("Skip", on_click=tut_go, args=(i + 1,), width="stretch")
            c.button("Next", type="primary", on_click=tut_go, args=(i + 1,), disabled=not done, width="stretch")
        with st.expander("Glossary of symbols"):
            st.dataframe(pd.DataFrame(TUT.GLOSSARY, columns=["Symbol", "Units", "Meaning"]), hide_index=True, width="stretch")
        st.button("Exit tutorial", on_click=stop_tutorial, type="tertiary")


def page_welcome():
    st.title("Welcome to the Solar Rankine Lab")
    st.write(TUT.WELCOME_LEAD)
    with st.container(border=True):
        st.subheader("What is a Rankine cycle?")
        st.write(TUT.RANKINE_TEXT)
        try:
            st.html(f'<div style="border:1px solid #e3e6ea;border-radius:10px;overflow:hidden">{TUT.DIAGRAM_SVG.read_text()}</div>')
        except Exception:
            st.image(str(TUT.DIAGRAM_SVG))
        st.markdown("##### What each part does")
        cols = st.columns(3)
        for j, (t, stt, d) in enumerate(TUT.DEVICE_DEFS):
            with cols[j % 3].container(border=True):
                st.markdown(f"**{t}**" + (f"  :gray[({stt})]" if stt else ""))
                st.write(d)
    with st.container(border=True):
        st.subheader("Two difficulties")
        for col, (t, d) in zip(st.columns(2), TUT.DIFFICULTIES):
            with col.container(border=True):
                st.markdown(f"**{t}**")
                st.write(d)
        st.dataframe(pd.DataFrame(TUT.DIFF_TABLE, columns=["", "Basic", "Engineer"]), hide_index=True, width="stretch")
        st.caption("You can switch difficulty at any time on the main page or at the top of a game.")
    with st.container(border=True):
        st.subheader("Game modes")
        cols = st.columns(3)
        for j, (t, d) in enumerate(TUT.MODE_LIST):
            with cols[j % 3].container(border=True):
                st.markdown(f"**{t}**")
                st.write(d)
        st.caption("Every game draws a random season and weather; the scoreboard keeps your best run for each mode and difficulty.")
    a, b, c = st.columns([3, 1, 1])
    if a.checkbox("Don't show this page again (reopen it from the main page)", value=welcome_seen()) != welcome_seen():
        set_welcome_seen(not welcome_seen())
    b.button("Start the tutorial", type="primary", on_click=start_tutorial, width="stretch")
    c.button("Start game", on_click=lambda: SS.update(view="home"), width="stretch")


def try_study(difficulty, changes, sc_over):
    """Open the Sandbox on the baseline day with some settings changed (Study results tab)."""
    SS.difficulty = difficulty
    sc = Scenario(sc_over.get("season", "summer"), sc_over.get("case", "best"), 40.0, ())
    start_play(None, sc, replace(G.default_config(difficulty, sc), **changes))


def page_home():
    t, w = st.columns([4, 1])
    t.title("Solar Rankine Lab")
    w.button("Welcome / How it works", on_click=lambda: SS.update(view="welcome"))
    st.write("A solar-driven R-134a Rankine power plant with thermal storage. Sunlight heats a collector, a water tank stores the heat, "
             "and a pump, evaporator, turbine and condenser turn it into work. Every day is a real Los Angeles season.")
    tabs = st.tabs(["Play", "Study results", "Analysis", "Cost and comparison"])
    with tabs[1]:
        HT.study_results(try_study, start_play)
    with tabs[2]:
        HT.analysis()
    with tabs[3]:
        HT.cost()
    with tabs[0]:
        page_play_cards()


def page_play_cards():
    diff_picker(st)
    st.caption({"basic": "Basic: uniform tank temperature, a collector that always faces the sun, fixed device efficiencies.",
                "engineer": "Engineer: stratified tank (10 layers), sun tracking on or off with a fixed tilt, device efficiencies inside this plant's random limits, superheat and insulation thickness."}[SS.difficulty])
    st.subheader("Choose a mode")
    main_modes = [(k, m) for k, m in G.MODES.items() if not m.get("group")]
    cols = st.columns(len(main_modes) + 3)
    with cols[0].container(border=True):
        st.markdown("**Tutorial**")
        st.write("A guided tour of the screen: the cutaway plant, the state tags, the time slider, the animated T-s diagram and every setting, with a few things to try. Start here.")
        st.button("Start tutorial", type="primary", on_click=start_tutorial)
    cols = cols[1:]
    with cols[0].container(border=True):
        st.markdown("**Sandbox**")
        st.write("Free play: any season and case, every setting, pump and valve switches. No score.")
        st.button("Open sandbox", type="primary", on_click=start_play, args=(None,))
    for col, (k, m) in zip(cols[1:], main_modes):
        with col.container(border=True):
            st.markdown(f"**{m['title']}**")
            st.write(m["goal"])
            st.button("Play", key=f"play_{k}", type="primary", on_click=start_play, args=(k,))
    with cols[-1].container(border=True):
        st.markdown(f"**{G.FAILURE_CARD['title']}**")
        st.write(G.FAILURE_CARD["text"])
        fail_modes = [k for k, m in G.MODES.items() if m.get("group") == "failure"]
        pick = st.selectbox("What fails", fail_modes, format_func=lambda k: G.MODES[k]["short"], key="fail_pick")
        st.button("Play", key="play_fail", type="primary", on_click=lambda: start_play(SS.fail_pick))
    st.subheader("Scoreboard")
    scoreboard()


# ---------------------------------------------------------------------------
# play
# ---------------------------------------------------------------------------
LABEL = {c[0]: c[1] for c in G.CONTROLS}


def controls():
    sc = SS.scenario
    sb = st.sidebar
    sb.header("Settings")
    groups = {}
    for name, label, lo, hi, step, group in G.controls_for(SS.difficulty, sc):
        groups.setdefault(group, []).append((name, label, lo, hi, step))
    for g in ("Collector", "Storage tank", "Power cycle"):
        with sb.expander(g, expanded=True):
            for name, label, lo, hi, step in groups.get(g, []):
                key = f"w_{name}"
                if name == "tracking":
                    st.toggle("Sun tracking", key=key, on_change=on_widget, args=(name,))
                    if not SS[key]:
                        st.slider("Fixed tilt from horizontal [deg]", 0.0, 80.0, step=1.0, key="w_tilt", on_change=on_widget, args=("tilt",))
                    else:
                        st.caption("Tracking: the aperture faces the sun all day (incidence angle 0 deg).")
                elif name == "tilt":
                    continue
                elif name == "insulation":
                    st.selectbox(label, list(INSULATION_LEVELS), key=key, on_change=on_widget, args=(name,))
                    lv = SS[key]
                    st.caption(f"{INSULATION_LEVELS[lv]:g} cm of foam: UA {tank_UA(SS['w_tank_L'], INSULATION_LEVELS[lv]):.2f} W/K at this volume")
                else:
                    SS[key] = float(min(max(SS[key], lo), hi))
                    st.slider(label, float(lo), float(hi), step=float(step), key=key, on_change=on_widget, args=(name,), disabled=lo == hi)
    if SS.mode is None:
        with sb.expander("Equipment operation", expanded=True):
            st.toggle("Pump running", key="w_pump_on", on_change=on_widget, args=("pump_on",))
            st.toggle("Turbine valve open (off = throttle bypass)", key="w_valve_open", on_change=on_widget, args=("valve_open",))
            st.toggle("Collector exposed to the sun", key="w_collector_on", on_change=on_widget, args=("collector_on",))
    cfg = config_from_widgets()
    if SS.run is not None:
        ch = [x for x in G.changed_settings(SS.run.config, cfg) if x[0] != "difficulty"]
        if ch:
            sb.info(f"{len(ch)} setting(s) changed. Press Run to see the effect.")
    a, b, c = sb.columns(3)
    a.button("Run", key="run_btn", type="primary", on_click=do_run, width="stretch")
    b.button("Undo run", on_click=undo_run, disabled=not SS.history, width="stretch")
    c.button("Reset", on_click=lambda: load_widgets(G.default_config(SS.difficulty, SS.scenario)), width="stretch")


def briefing_panel():
    sc = SS.scenario
    with st.container(key="tut_brief"), st.expander(f"Scenario briefing: {sc.label}", expanded=SS.mode is not None):
        st.table(pd.DataFrame(briefing_rows(sc), columns=["", "Value"]).set_index(""))
        if SS.mode:
            st.markdown(f"**Goal.** {G.MODES[SS.mode]['goal']}")
            st.button("New random scenario", on_click=start_play, args=(SS.mode,))
        else:
            a, b, c, d = st.columns(4)
            season = a.selectbox("Season", list(SEASONS), index=list(SEASONS).index(sc.season), format_func=lambda k: SEASONS[k]["label"])
            case = b.selectbox("Case", list(CASES), index=list(CASES).index(sc.case))
            t0 = c.slider("Tank temperature at sunrise [C]", 20.0, 70.0, float(sc.T_tank0), 1.0)
            if (season, case, t0) != (sc.season, sc.case, sc.T_tank0):
                SS.scenario = Scenario(season, case, t0, sc.limits)
                do_run()
                st.rerun()
            if d.button("Random scenario"):
                SS.scenario = random_scenario(SS.difficulty)
                do_run()
                st.rerun()


def summary_panel():
    st.markdown("#### Change summary")
    if SS.run is None or SS.prev is None:
        st.caption("Change some settings and press Run: this panel compares the new run with the previous one, device by device, and explains each change.")
        return
    ch = [x for x in G.changed_settings(SS.prev.config, SS.run.config) if x[0] != "difficulty"]
    st.info("You changed: " + ("; ".join(f"{LABEL.get(n, n)}: {a} -> {b}" for n, a, b in ch) if ch else "the scenario or nothing"))
    dev = None
    for row in G.summary(SS.prev, SS.run):
        if row["device"] != dev:
            dev = row["device"]
            st.markdown(f"**{dev}**")
        a, b, d = row["before"], row["after"], row["delta"]
        dig = 3 if row["unit"] == "-" else 2 if row["unit"] == "%" else 1 if row["unit"] in ("C", "h") else 0
        same = not math.isfinite(d) or abs(d) < max(1e-3, 0.002 * max(abs(a or 0), abs(b or 0)))
        arrow = "=" if same else ("▲" if d > 0 else "▼")
        fa = "-" if not math.isfinite(a) else f"{a:.{dig}f}"
        fb = "-" if not math.isfinite(b) else f"{b:.{dig}f}"
        st.markdown(f"{row['label']}: {fa} -> {fb} {'' if row['unit'] == '-' else row['unit']} {arrow}" + ("" if same else f"  \n<small>{row['why']}</small>"),
                    unsafe_allow_html=True)


def time_pick(r, key, label="Time of day (solar)"):
    H = span_h(r)
    idx = [i for i in range(len(r.t)) if r.t[i] <= H + 1e-9 and abs((r.t[i] * 60) % 15) < 1e-6]
    best = max(idx, key=lambda i: r.series["Wnet"][i])
    if SS.get(key) not in idx:
        SS.pop(key, None)
    return st.select_slider(label, options=idx, value=best, key=key,
                            format_func=lambda i: f"{clock(r.scenario.sunrise + r.t[i])} ({r.t[i]:.2f} h after sunrise)")


SPEEDS = {"½×": 0.5, "1×": 1.0, "2×": 2.0}


def cutaway_fig(r, H, i0, speed, layout):
    """The cutaway figure takes a few seconds to build; keep the last few in the session."""
    key = (id(r), round(H, 3), int(i0), speed, layout)
    cache = SS.setdefault("_cw_cache", {})
    if key not in cache:
        if len(cache) > 6:
            cache.pop(next(iter(cache)))
        cache[key] = CW.plant_figure(r, H, i0, speed, layout=layout)
    return cache[key]


def trace_controls(r, key):
    a, b = st.columns([4, 1])
    with a:
        i0 = time_pick(r, f"{key}_t", "Moment to trace on the T-s diagram (Trace the cycle)")
    # a dropdown fits the narrow column at any zoom (three buttons side by side were cut off)
    sp = b.selectbox("Trace speed", list(SPEEDS), index=1, key=f"{key}_speed") or "1×"
    return i0, SPEEDS[sp]


FIT_JS = (Path(__file__).parent / "core" / "fit_chart.js").read_text(encoding="utf-8")


FIT_CSS = f"""<style>
[class*="st-key-fit_"] {{ width: {CW.DESIGN_W}px !important; min-width: {CW.DESIGN_W}px; flex: 0 0 auto !important; transform-origin: 0 0; }}
[class*="st-key-fitwrap_"] {{ overflow: hidden; }}
</style>"""


def fitted_chart(fig, key):
    """A cutaway chart drawn at its design width and scaled as one picture (text included) to fit the column.

    Streamlit sizes a chart to its parent, so the chart sits in a parent of fixed design width (fit_*) and
    fit_chart.js scales that parent to the column (fitwrap_*)."""
    st.html(FIT_CSS)
    with st.container(key=f"fitwrap_{key}"):
        with st.container(key=f"fit_{key}"):
            st.plotly_chart(fig, width=CW.DESIGN_W, height=int(fig.layout.height), key=key, theme=None,
                            config={"displayModeBar": False, "responsive": False})
    components.html(f"<script>{FIT_JS}</script>", height=0)


def plant_tab(r, H):
    st.caption("Cutaway view: watch the refrigerant boil inside the evaporator's water shell, the vapour jets strike the turbine blades and the fan blow air across the condenser coil. "
               "Press **Trace the cycle** (or one step) to follow a yellow parcel of R-134a around the loop while the T-s diagram traces the same step; press **Play the day** to run the day. "
               "For a larger view, hover the chart and press the full-screen button at its top right.")
    i0, speed = trace_controls(r, "plant")
    fitted_chart(cutaway_fig(r, H, i0, speed, "full"), "plant")
    st.container(key="tut_legend").markdown(CW.LEGEND_MD, unsafe_allow_html=True)


def devices_tab(r):
    i = time_pick(r, "dev_t")
    S, c = r.series, r.config
    m = st.columns(5)
    m[0].metric("Sun", f"{S['alt'][i]:.0f} deg" if S["alt"][i] > 0 else "below horizon", f"beam {S['G'][i]:.0f} W/m^2", delta_color="off")
    m[1].metric("Collector", f"{S['Qcol'][i]/1000:.2f} kW", f"inlet {S['T_bot'][i]:.1f} C", delta_color="off")
    m[2].metric("Tank", f"{S['T_top'][i]:.1f} / {S['T_bot'][i]:.1f} C" if r.layers.shape[0] > 1 else f"{S['T_top'][i]:.1f} C",
                "top / bottom" if r.layers.shape[0] > 1 else "uniform", delta_color="off")
    m[3].metric("Tank losses", f"{S['Qloss'][i]:.0f} W", f"UA {r.balance['UA']:.2f} W/K", delta_color="off")
    m[4].metric("Stored since sunrise", f"{S['E_tank_kWh'][i]:.2f} kWh", f"{'charging' if S['Q_store'][i] >= 0 else 'discharging'} {abs(S['Q_store'][i]):.0f} W", delta_color="off")
    cyc = V.cycle_at_sample(r, i)
    if cyc is None:
        st.info("The power cycle is idle at this time: no refrigerant flow.")
        return
    st.markdown("**Refrigerant states (R-134a)**")
    rows = []
    for n, lab, s in [(1, "Pump inlet (condenser exit)", cyc.s1), (2, "Pump exit (evaporator inlet)", cyc.s2),
                      (3, "Turbine inlet (evaporator exit)", cyc.s3), (4, "Turbine exit (condenser inlet)", cyc.s4)]:
        rows.append({"State": n, "Location": lab, "T [C]": round(s.T, 2), "P [kPa]": round(s.P, 1), "h [kJ/kg]": round(s.h, 2),
                     "s [kJ/kg-K]": round(s.s, 4), "Phase": V.phase_text(s).split(",")[0], "Quality x": "-" if s.x is None else f"{s.x:.3f}"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    from core import cycle as cy
    g = cy.entropy_generation(cyc, S["T_top"][i], S["Ta"][i])
    mm = S["mdot"][i]
    dev = [("Pump", f"{S['Wp'][i]:.1f} W in", f"w_p = {cyc.wp:.3f} kJ/kg", g["pump"] * mm * 1000, "Raises the liquid from the condenser to the boiler pressure; liquid is nearly incompressible, so little work is needed."),
           ("Evaporator", f"{S['Qev'][i]/1000:.2f} kW in", f"q_in = {cyc.qin:.1f} kJ/kg", g["evaporator"] * mm * 1000, f"Hot tank water boils the refrigerant at {c.Te} C ({cyc.Pe:.0f} kPa)."),
           ("Turbine", f"{S['Wt'][i]:.1f} W out", f"w_t = {cyc.wt:.2f} kJ/kg", g["turbine"] * mm * 1000, f"Expands the vapour from {cyc.Pe:.0f} to {cyc.Pc:.0f} kPa; exit is {V.phase_text(cyc.s4)}."),
           ("Condenser", f"{S['Qc'][i]/1000:.2f} kW out", f"q_out = {cyc.qout:.1f} kJ/kg", g["condenser"] * mm * 1000, f"Rejects heat to the air at {S['Ta'][i]:.1f} C and returns saturated liquid at {cyc.Tc:.1f} C.")]
    st.markdown(f"**Devices** (mass flow {mm*1000:.2f} g/s)")
    st.dataframe(pd.DataFrame(dev, columns=["Device", "Rate", "Per kg", "Entropy generated [W/K]", "What happens"]), hide_index=True, width="stretch")


def ts_tab(r):
    i, speed = trace_controls(r, "ts")
    cyc = V.cycle_at_sample(r, i)
    fitted_chart(cutaway_fig(r, span_h(r), i, speed, "ts"), "tsfig")
    if cyc is None:
        st.info("The plant is idle at this time.")
        return
    st.caption("Press Trace the cycle: the dot follows one kilogram of R-134a around the cycle, one process at a time; the step buttons hold one step. "
               "The card explains what happens to T, P, h and s in that step, with the numbers of this cycle.")
    h4s = cyc.s3.h - cyc.wt / cyc.eta_t
    h2s = cyc.s1.h + cyc.wp * cyc.eta_p
    m1, m2, m3 = st.columns(3)
    m1.metric("Thermal efficiency / Carnot", f"{cyc.eta_th*100:.2f} % / {cyc.carnot()*100:.1f} %", f"{cyc.eta_th/cyc.carnot()*100:.0f} % of Carnot", delta_color="off")
    m2.metric(f"Turbine, eta_t = {cyc.eta_t:.3f}", f"{cyc.wt:.2f} kJ/kg", f"ideal {cyc.s3.h - h4s:.2f} kJ/kg", delta_color="off")
    m3.metric(f"Pump, eta_p = {cyc.eta_p:.3f}", f"{cyc.wp:.3f} kJ/kg", f"ideal {h2s - cyc.s1.h:.3f} kJ/kg", delta_color="off")
    st.info(f"An ideal turbine would follow the dashed vertical line (constant entropy) from 3 to 4s. Friction leaves the real exit at a higher enthalpy, "
           f"generating {cyc.s4.s - cyc.s3.s:.4f} kJ/kg-K of entropy. The loop area is the net work per kg; the evaporator at {cyc.Te:.1f} C sets the top and the condenser at {cyc.Tc:.1f} C the bottom.")


def energy_tab(r):
    k = r.kpi
    st.markdown("**Energy in and out of each device over the day**")
    st.plotly_chart(V.energy_by_device(r), width="stretch", key="edev")
    st.info(f"Of {k['E_incident_Wh']/1000:.1f} kWh of sunlight on the aperture the collector delivers {k['E_collector_Wh']/1000:.1f} kWh ({k['eta_collector']*100:.0f} %). "
            f"The tank loses {k['E_loss_Wh']/1000:.2f} kWh and changes its store by {k['dU_tank_Wh']/1000:+.2f} kWh. The cycle turns {k['E_evaporator_Wh']/1000:.2f} kWh of heat "
            f"into {k['W_turbine_Wh']/1000:.3f} kWh of turbine work and must reject {k['Q_condenser_Wh']/1000:.2f} kWh in the condenser (second law).")
    st.plotly_chart(V.waterfall(r), width="stretch", key="ewf")
    st.caption(f"Conservation: tank residual {r.balance['resid_tank_Wh']:.1e} Wh, cycle residual {r.balance['resid_cycle_Wh']:.1e} Wh.")


def storage_tab(r):
    H = span_h(r)
    st.info("The tank stores the plant's heat. Top: the instantaneous rate at which energy enters (charging) or leaves (discharging) the tank. "
            "Middle: its running total since sunrise. Bottom: the temperature of each layer.")
    st.plotly_chart(V.storage_figure(r, H), width="stretch", key="stfig")
    k = r.kpi
    a, b, c = st.columns(3)
    a.metric("Peak stored", f"{np.max(r.series['E_tank_kWh'][: int(np.searchsorted(r.t, H))]):.2f} kWh")
    b.metric("Losses over the day", f"{k['E_loss_Wh']/1000:.2f} kWh")
    c.metric("Net change over the day", f"{k['dU_tank_Wh']/1000:.2f} kWh")


def failure_panel(r):
    """What broke, when, and what it cost (revealed after the run in Engineer)."""
    cost = (SS.score or {}).get("cost") if SS.mode else None
    with st.container(border=True):
        head = "**What broke (revealed after the run)**" if hidden_faults() else "**What broke**"
        if cost and cost["base_Wh"] > 0:
            head += f" | lost to failures: **{cost['lost_Wh']/1000:.3f} kWh ({cost['lost_frac']*100:.0f} %)**"
        st.markdown(head)
        for title, when, what, kind in G.fault_list(r):
            st.markdown(f":red[**{G.FAULTS[kind]['device']}**] **{title}**, {when}  \n<small>{what}</small>", unsafe_allow_html=True)
        if cost and cost["base_Wh"] > 0:
            st.caption(f"Same design and weather with no failure: {cost['base_Wh']/1000:.3f} kWh over {r.scenario.hours:.0f} h. "
                       "Red bands on the day plots and red outlines in the plant mark each failure.")


def page_play():
    m = G.MODES.get(SS.mode) if SS.mode else None
    top = st.columns([1, 4, 2, 2])
    top[0].button("< Main page", on_click=lambda: SS.update(view="home", tut_on=False))
    top[1].title(m["title"] if m else "Tutorial" if SS.tut_on else "Sandbox")
    diff_picker(top[2])
    if SS.mode:
        best = load_scores().get(f"{SS.mode}|{SS.difficulty}")
        top[3].metric("Best", FMT[SS.mode](best["score"]) if best else "none yet")
    controls()
    briefing_panel()
    if SS.tut_on:
        tutorial_panel()                     # a floating card (fixed position), so where it is called does not matter
    # the results use the full page width (the plant gets ~1000 px instead of 720); the change summary and the
    # scoreboard follow below the result tabs
    main = st.container()
    with main:
        r = SS.run
        if r is None:
            st.info("Read the briefing, adjust the settings and press Run." if SS.mode else "Press Run to simulate the day.")
            below_results()
            return
        if SS.mode:
            s = SS.score
            (st.success if s["passed"] else st.error)(f"### {FMT[SS.mode](s['score']) if s['passed'] else 'No score'}\n{s['message']}"
                                                       + ("\n\n**New best score for this mode and difficulty!**" if SS.get("new_best") else ""))
        if r.windows:
            failure_panel(r)
        x = G.headline(r)
        c = st.container(key="tut_results").columns(6)
        c[0].metric("Total net work", f"{x['total_kWh']:.2f} kWh", f"whole {r.scenario.hours:.0f} h run" if r.windows else "sunrise to next sunrise", delta_color="off")
        c[1].metric("Peak net power", f"{x['peak_W']:.0f} W")
        c[2].metric("Heat collected", f"{x['heat_in_kWh']:.1f} kWh", f"lost {x['heat_lost_kWh']:.2f} kWh", delta_color="off")
        c[3].metric("After sunset", f"{x['after_sunset_h']:.1f} h", f"{x['after_sunset_kWh']:.2f} kWh", delta_color="off")
        c[4].metric("Cycle efficiency", f"{x['eta_cycle']*100:.2f} %", f"solar to work {x['eta_daily']*100:.2f} %", delta_color="off")
        c[5].metric("Collector / 2nd law", f"{x['eta_collector']*100:.0f} % / {x['eta_II']*100:.0f} %")
        warn_box = st.container(key="tut_warn")
        for lvl, txt in G.outcome_warnings(r):
            getattr(warn_box, lvl)(txt)
        H = span_h(r)
        # The tabs track which one is open and rerun when you switch, so only the open tab is drawn: a click or a
        # setting change then skips the six hidden tabs (and the large plant animation unless the Plant tab is open).
        tabs = st.container(key="tut_tabs").tabs(["Plant", "Devices", "T-s diagram", "Energy balance", "Storage", "Day plots", "Data"],
                                                 key="result_tab", on_change="rerun")
        draw = [lambda: plant_tab(r, H), lambda: devices_tab(r), lambda: ts_tab(r), lambda: energy_tab(r), lambda: storage_tab(r),
                lambda: day_plots_tab(r, H), lambda: data_tab(r)]
        for tab, fn in zip(tabs, draw):
            if tab.open:
                with tab:
                    fn()
    below_results()


def below_results():
    """The change summary (and in a game mode the scoreboard) under the results."""
    st.divider()
    if SS.mode:
        a, b = st.columns([3, 2], gap="large")
        with a, st.container(key="tut_summary"):
            summary_panel()
        with b:
            st.markdown("#### Scoreboard")
            scoreboard(compact=True)
    else:
        with st.container(key="tut_summary"):
            summary_panel()


def day_plots_tab(r, H):
    k = r.kpi_run if r.windows else r.kpi
    when = f"over the {r.scenario.hours:.0f} h run" if r.windows else "on the scored day"
    st.info(f"The sun sets how much heat the collector delivers; the tank warms until its top reaches the {r.config.T_start:g} C start temperature, then the pump starts and "
            f"the turbine produces power. The plant ran {k['run_hours']:.1f} h {when}, {k['night_run_hours']:.1f} h of it after sunset on stored heat. "
            "Net power = turbine - pump; it stays roughly constant at full flow because the boiler and condenser are held at their set points"
            + (f", except when warm air forces the condenser above its set point ({k['float_hours']:.1f} h)." if k["float_hours"] > 0.1 else "."))
    st.plotly_chart(V.day_plots(r, H), width="stretch", key="days")
    st.caption("Shaded bands: night" + ("; red bands: equipment failures." if r.windows else "."))


def data_tab(r):
    df = pd.DataFrame({"t_h_after_sunrise": r.t, **{k: v for k, v in r.series.items()}})
    for j in range(r.layers.shape[0] if r.layers.shape[0] > 1 else 0):
        df[f"T_layer{j+1}"] = r.layers[j]
    st.dataframe(df.iloc[::6].round(3), hide_index=True)
    st.download_button("Download full data (CSV)", df.to_csv(index=False), "solar_rankine_run.csv", "text/csv")


if SS.view == "welcome":
    page_welcome()
elif SS.view == "home":
    page_home()
else:
    page_play()
    if SS.get("brief") and SS.mode and SS.popup is None:
        briefing_dialog()
if SS.popup is not None:
    popup_dialog()
