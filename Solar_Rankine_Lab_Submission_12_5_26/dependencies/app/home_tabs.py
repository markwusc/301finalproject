"""
Home-page tabs of the Streamlit edition (Version 4), matching the website:

  Study results         what the nine parameter studies show (investigations/*.csv), with charts, findings and a
                        button that opens the Sandbox with that setting       (website: html_edition/src/findings.js)
  Analysis              the governing equations filled in with the numbers of a live run, and checks of the model
                                                                               (website: analysis.js)
  Cost and comparison   a levelised cost of electricity for the plant beside published costs and efficiencies
                                                                               (website: economics.js)

The text and the numbers quoted in it are the website's; they come from the same CSV files and baseline.txt.
If you rerun the studies (python investigations/run_investigations.py), check the numbers quoted here and in findings.js.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import game as G
from core import solar
from core.cycle import solve_cycle, first_law_residual
from core import properties as fp
from core.plant import simulate, cycle_at
from core.scenarios import SEASONS, CASES, Scenario

HERE = Path(__file__).resolve().parent
INV = HERE / "investigations"
REF_JSON = HERE.parent / "html_edition" / "src" / "reference.json"
SS = st.session_state

F_C = dict(blue="#257de0", orange="#f47230", aqua="#00b894", yellow="#f2a600", red="#c8332f", grey="#9aa3ad")


def base_sc(season="summer", case="best") -> Scenario:
    return Scenario(season, case, 40.0, ())


def subs(s: str) -> str:
    """T_e -> T<sub>e</sub> (as on the website)."""
    return re.sub(r"([A-Za-zηΔ])_([a-z0-9]+s?)", r"\1<sub>\2</sub>", s)


def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


# =================================================================================== study results
STUDIES = [
    dict(id="te", nav="1 Evaporating temperature", title="Evaporating temperature (boiler set point)",
         setup="Basic, start temperature kept at T_e + 7 K.", tri=("basic", dict(Te=63.0, T_start=70.0), {}), tryLabel="Try T_e = 63 °C",
         finds=["The cycle gains efficiency with T_e (3.4 % at 45 °C, 9.3 % at 87 °C), but the Carnot limit rises faster: the cycle reaches 73 % of Carnot at 45 °C and 59 % at 87 °C.",
                "Over a day the trade-off turns: a high T_e starts the plant later and leaves a narrow band below the 95 °C defocus limit. Day-1 work peaks at 63 °C (2238 Wh, 16 % above the 75 °C baseline) and day-2 work at 69 °C; at 87 °C the plant barely runs.",
                "The exhaust gets wetter as T_e rises (exit quality 1.0 down to 0.956)."]),
    dict(id="season", nav="2 Season and weather", title="Season and weather case",
         setup="The baseline design on all eight scenarios (best and worst case of each season), tank at 40 °C at sunrise.", tri=("basic", {}, dict(season="winter", case="worst")), tryLabel="Try winter, worst case",
         finds=["Day-1 work runs from zero (winter worst: the tank never reaches 82 °C) to 1921 Wh (summer best).",
                "The worst cases cost 46 to 100 % of the day-1 work but only 16 to 51 % of the day-2 work: a cold start magnifies bad weather.",
                "Cycle efficiency stays 8.18 % except on warm worst-case afternoons, when air above 27 °C pushes the condenser over its 30 °C set point (8.18 → 7.87 % in summer).",
                "The baseline design fails Survive 24 h in every scenario."]),
    dict(id="tank", nav="3 Tank volume", title="Storage tank volume",
         setup="Basic, 100 to 2000 L.", tri=("basic", dict(tank_L=1000.0), {}), tryLabel="Try 1000 L",
         finds=["Day 1 favours small tanks: 100 L reaches the start temperature first (2648 Wh); from 1100 L up the tank never reaches 82 °C on day 1.",
                "Once the tank is warm (day 2) storage pays: work rises to 3413 Wh at 1000 L, then falls as the largest tanks stay too cold.",
                "Operation after sunset peaks at about 2 h near 500 to 600 L."]),
    dict(id="tilt", nav="4 Tracking and tilt", title="Sun tracking against a fixed tilt",
         setup="Engineer model with the Basic efficiencies; summer and winter best cases; fixed collector facing south.", tri=("engineer", dict(tracking=False, tilt=0.0), {}), tryLabel="Try a fixed 0° tilt",
         finds=["Tracking catches 80.8 kWh of beam on the summer day; the best fixed tilt (0°) catches 30 % less. In winter the best fixed tilt (60°) catches 15 % less.",
                "Work suffers more than energy because a fixed collector heats the tank more slowly: on day 2 the best fixed tilts make 26 % (summer) and 19 % (winter) less than tracking.",
                "A 30° tilt is a poor compromise for this plant in both seasons."]),
    dict(id="pump", nav="5 Pump power", title="Pump power",
         setup="Basic, 5 to 100 W of pump input at full flow.", tri=("basic", dict(pump_W=50.0), {}), tryLabel="Try 50 W",
         finds=["With set-point temperatures every kilogram makes the same work, so more pump power means more work: 661 Wh at 5 W, 1921 Wh at 30 W, 2062 Wh at 40 W, then almost flat.",
                "Peak power grows with the pump until about 365 W above 50 W, where the plant draws the tank down to the evaporator limit and can only run as fast as the collector supplies heat.",
                "The price is the night: operation after sunset falls from 10 h at 5 W to none above 50 W. A 5 to 10 W pump leaves the tank at the defocus limit for 3 to 5 h."]),
    dict(id="turbine", nav="6 Turbine and superheat", title="Turbine efficiency and superheat",
         setup="Engineer model, T_e = 75 °C; for superheat the start temperature is 82 °C + SH.", tri=("engineer", dict(superheat=3.0, T_start=85.0), {}), tryLabel="Try 3 K of superheat",
         finds=["Work rises linearly with turbine efficiency: +76 % from 0.55 (1397 Wh) to 0.90 (2459 Wh); cycle efficiency 5.30 % to 9.33 %.",
                "3 K of superheat is enough for a dry exhaust (exit quality 0.983 → 1.0) and costs 4.3 % of the work.",
                "More superheat needs a hotter tank (T_e + SH + 5 K) close to the 95 °C defocus limit: −12 % at 6 K, −92 % at 12 K."]),
    dict(id="area", nav="7 Collector area", title="Collector area",
         setup="Basic, 2 to 20 m².", tri=("basic", dict(area=16.0), {}), tryLabel="Try 16 m²",
         finds=["Below 4 m² the tank never reaches 82 °C on day 1. Work then climbs steeply to 1921 Wh at 8 m² and slowly beyond (2832 Wh at 20 m²).",
                "Solar-to-work efficiency peaks at 8 m² (2.38 %) and falls to 1.40 % at 20 m²: a bigger collector runs hotter and loses more heat, and from 17 m² the tank reaches the defocus limit.",
                "Day-2 work grows only 9 % from 8 to 20 m², because the 30 W pump limits the charged plant."]),
    dict(id="strat", nav="8 Stratification and insulation", title="Stratification and insulation",
         setup="Same design and efficiencies; one uniform layer (Basic tank) against ten layers (Engineer tank); 0.5 to 20 cm of foam.", tri=("engineer", {}, {}), tryLabel="Try the stratified tank",
         finds=["The ten-layer tank makes 12 % more day-1 work (2155 against 1921 Wh) and 6 % more on day 2: the evaporator draws from the hot top, which reaches the start temperature 40 min sooner.",
                "The uniform tank runs a little longer after sunset (1.9 h against 1.5 h) because its whole mass stays above the evaporator limit together.",
                "Insulation has strong diminishing returns: 0.5 cm loses 15.5 kWh a day, 5 cm loses 2.4 kWh, 20 cm loses 0.6 kWh but adds only 2.3 % of work over 5 cm."]),
    dict(id="fail", nav="9 Equipment failures", title="Equipment failures",
         setup="One failure on day 1 of a 48 h baseline run, at the middle of its random timing and duration; the plant makes 5056 Wh over 48 h with no failure.", tryMode="fail_pump", tryLabel="Play Equipment Failure",
         finds=["Failures that waste sunlight cost the most: a blocked charging line (22.9 %) and a pump trip (19.0 %, the tank sits at the defocus limit for 4.2 h).",
                "A turbine trip (21.2 %) is worse per hour than a pump trip: the pump keeps draining the tank through the bypass throttle with no work in return.",
                "Evaporator backup flow costs exactly as much as a pump trip: a 20 K pinch needs a 95 °C tank, which the defocus limit never allows.",
                "A night power outage costs almost nothing: the heat waits in the tank for the morning. The plant recovered from every failure."]),
]

GLANCE = [
    ["Evaporating temperature T_e", "Cycle efficiency rises (3.4 → 9.3 %), but the plant starts later", "63 °C for day 1 (+16 %), 69 °C for day 2", "The tank must reach T_e + 7 K to start, and the band below the 95 °C defocus limit narrows", "1"],
    ["Hot air / condensing temperature", "Efficiency falls when the air pushes the condenser above its set point (8.18 → 7.87 %)", "T_c as low as the air allows (air + 3 K)", "A lower T_c widens the temperature lift; an air-cooled condenser cannot get closer than 3 K to the air", "2"],
    ["Collector area", "Work rises steeply to 8 m², then slowly", "8 m² for the best solar-to-work (2.38 %)", "A bigger collector runs hotter and loses more; from 17 m² the tank defocuses", "7"],
    ["Tank volume", "Day-1 work falls; day-2 work rises up to 1000 L", "Small for the scored day, about 1000 L once warm", "A cold tank must first heat to the start temperature; a warm, large tank stores more", "3"],
    ["Pump power", "Work rises to about 40 W, then levels off; night running falls", "40–50 W for daily work; smaller for the night", "Work per kg is fixed by the set points; the pump only sets how fast the tank is drawn down", "5"],
    ["Turbine efficiency", "Linear: +76 % work from 0.55 to 0.90", "As high as the plant allows", "w_t = η_t (h_3 − h_4s)", "6"],
    ["Superheat", "Dry exhaust from 3 K; work −4 % at 3 K, −92 % at 12 K", "0 to 3 K", "The tank must reach T_e + SH + 5 K, close to the defocus limit", "6"],
    ["Sun tracking", "+30 % beam in summer, +15 % in winter over the best fixed tilt", "Tracking; else 0° in summer, 60° in winter", "A fixed aperture loses the cosine of the incidence angle", "4"],
    ["Stratification", "+12 % day-1 work, +6 % day-2 work", "Ten-layer (Engineer) tank", "The hot top layer reaches the start temperature 40 min sooner", "8"],
    ["Insulation", "Large gain up to 5 cm, +2.3 % from 5 to 20 cm", "About 5 cm (standard)", "Tank loss: 15.5 kWh a day at 0.5 cm, 2.4 at 5 cm, 0.6 at 20 cm", "8"],
    ["Season and weather", "Day-1 work from 0 (winter worst) to 1921 Wh (summer best)", "-", "Daylight and clearness set the energy; a cold start magnifies bad days", "2"],
    ["Equipment failures", "Up to 23 % of 48 h work lost; a night outage costs nothing", "-", "Storage covers the night, not wasted sunlight or stored heat spent without work", "9"],
]


@st.cache_data(show_spinner=False)
def load_studies() -> dict:
    return {p.stem: pd.read_csv(p) for p in sorted(INV.glob("inv*.csv"))}


def _fig(title: str, xlabel: str, height: int = 260) -> go.Figure:
    f = go.Figure()
    f.update_layout(title=dict(text=title, font=dict(size=14)), height=height, margin=dict(l=50, r=10, t=40, b=45), xaxis_title=xlabel,
                    legend=dict(orientation="h", y=-0.3, x=0), hovermode="x unified", plot_bgcolor="white",
                    xaxis=dict(gridcolor="#eef1f5", linecolor="#d5dbe3"), yaxis=dict(gridcolor="#eef1f5", linecolor="#d5dbe3"))
    return f


def line(title, x, series, xlabel, vline=None, zero=False, points=(), unit=""):
    f = _fig(title, xlabel)
    for s in series:
        f.add_trace(go.Scatter(x=x, y=s["y"], name=s["name"], mode="lines+markers", line=dict(color=s["color"], width=2.2, dash=s.get("dash")),
                               marker=dict(size=5), hovertemplate="%{y:.4g}" + unit))
    for p in points:
        f.add_trace(go.Scatter(x=[p[0]], y=[p[1]], mode="markers+text", text=[p[3]], textposition="top center", marker=dict(size=10, color=p[2]),
                               showlegend=False, hoverinfo="skip", textfont=dict(color=p[2])))
    if vline is not None:
        f.add_vline(x=vline, line=dict(color="#bbbbbb", dash="dash", width=1.2))
    if zero:
        top = max([float(np.nanmax(np.asarray(sr["y"], dtype=float))) for sr in series] + [p[1] for p in points] + [1e-9])
        f.update_yaxes(range=[0, top * (1.18 if points else 1.06)])
    if len(series) == 1:
        f.update_layout(showlegend=False)
    return f


def hbars(title, labels, values, fmt, color, height=None):
    f = go.Figure(go.Bar(y=labels[::-1], x=values[::-1], orientation="h", marker_color=color, text=[fmt(v) for v in values[::-1]], textposition="outside", cliponaxis=False))
    f.update_layout(title=dict(text=title, font=dict(size=14)), height=height or 60 + 30 * len(labels), margin=dict(l=10, r=40, t=40, b=20),
                    xaxis=dict(visible=False, range=[0, max(values) * 1.25 if max(values) > 0 else 1]), plot_bgcolor="white")
    return f


def best(x, y):
    j = int(np.argmax(np.asarray(y)))
    return x[j], y[j]


def study_charts(sid: str, D: dict):
    wh = " Wh"
    if sid == "te":
        d = D["inv1_evaporating_temperature"]; x = d.x.tolist()
        b1, b2 = best(x, d.W_net_Wh.tolist()), best(x, d.W_net_day2_Wh.tolist())
        o = dict(xlabel="Evaporating temperature set point [°C]", vline=75)
        return [line("Efficiency [%]", x, [dict(name="Cycle (Tc = 30 °C)", y=d.eta_steady, color=F_C["blue"]), dict(name="Carnot limit", y=d.carnot, color=F_C["orange"])], unit=" %", **o),
                line("Net work [Wh]", x, [dict(name="Day 1 (scored)", y=d.W_net_Wh, color=F_C["blue"]), dict(name="Day 2", y=d.W_net_day2_Wh, color=F_C["aqua"])], zero=True, unit=wh,
                     points=[(b1[0], b1[1], F_C["blue"], f"best {b1[0]:g} °C"), (b2[0], b2[1], F_C["aqua"], f"best {b2[0]:g} °C")], **o),
                line("Run time [h]", x, [dict(name="Day 1", y=d.run_hours, color=F_C["blue"]), dict(name="After sunset", y=d.night_run_hours, color=F_C["orange"])], zero=True, unit=" h", **o)]
    if sid == "season":
        d = D["inv2_season_case"]
        lab = [f"{g.title()} {c}" for g, c in zip(d.group, d.case)]
        return [hbars("Beam energy on the aperture", lab, d.E_incident_kWh.tolist(), lambda v: f"{v:.1f} kWh", F_C["orange"]),
                hbars("Net work, day 1 (scored)", lab, d.W_net_Wh.tolist(), lambda v: f"{v:.0f} Wh", F_C["blue"]),
                hbars("Net work, day 2", lab, d.W_net_day2_Wh.tolist(), lambda v: f"{v:.0f} Wh", F_C["aqua"])]
    if sid == "tank":
        d = D["inv3_tank_volume"]; x = d.x.tolist(); o = dict(xlabel="Tank volume [L]", vline=500)
        return [line("Net work [Wh]", x, [dict(name="Day 1 (scored)", y=d.W_net_Wh, color=F_C["blue"]), dict(name="Day 2", y=d.W_net_day2_Wh, color=F_C["aqua"])], zero=True, unit=wh, **o),
                line("Run time, day 1 [h]", x, [dict(name="Total", y=d.run_hours, color=F_C["blue"]), dict(name="After sunset", y=d.night_run_hours, color=F_C["orange"])], zero=True, unit=" h", **o),
                line("Peak tank temperature [°C]", x, [dict(name="Tank", y=d.Ts_max, color=F_C["blue"])], unit=" °C", **o)]
    if sid == "tilt":
        d = D["inv4_tracking_tilt"]; x = d.x.tolist(); flat = lambda k: [d[k].iloc[0]] * len(x)
        four = lambda pre: [dict(name="Summer, fixed", y=d[f"{pre}_summer"], color=F_C["orange"]), dict(name="Summer, tracking", y=flat(f"{pre}_summer_tracking"), color=F_C["orange"], dash="dash"),
                            dict(name="Winter, fixed", y=d[f"{pre}_winter"], color=F_C["blue"]), dict(name="Winter, tracking", y=flat(f"{pre}_winter_tracking"), color=F_C["blue"], dash="dash")]
        o = dict(xlabel="Fixed tilt [°]")
        return [line("Beam on the aperture [kWh]", x, four("E"), unit=" kWh", **o), line("Net work, day 1 [Wh]", x, four("W"), zero=True, unit=wh, **o),
                line("Net work, day 2 [Wh]", x, four("W2"), zero=True, unit=wh, **o)]
    if sid == "pump":
        d = D["inv5_pump_power"]; x = d.x.tolist(); o = dict(xlabel="Pump input power at full flow [W]", vline=30)
        return [line("Net work [Wh]", x, [dict(name="Day 1 (scored)", y=d.W_net_Wh, color=F_C["blue"]), dict(name="Day 2", y=d.W_net_day2_Wh, color=F_C["aqua"])], zero=True, unit=wh, **o),
                line("Run time, day 1 [h]", x, [dict(name="Total", y=d.run_hours, color=F_C["blue"]), dict(name="After sunset", y=d.night_run_hours, color=F_C["orange"])], zero=True, unit=" h", **o),
                line("Peak net power [W]", x, [dict(name="Peak", y=d.peak_W_net, color=F_C["blue"])], zero=True, unit=" W", **o)]
    if sid == "turbine":
        a, b = D["inv6_turbine_efficiency"], D["inv6_superheat"]
        oa, ob = dict(xlabel="Turbine isentropic efficiency [-]"), dict(xlabel="Superheat [K] (start = 82 °C + SH)")
        return [line("Turbine efficiency: net work, day 1 [Wh]", a.x.tolist(), [dict(name="Work", y=a.W_net_Wh, color=F_C["blue"])], vline=0.8, unit=wh, **oa),
                line("Turbine efficiency: minimum exit quality [-]", a.x.tolist(), [dict(name="Exit quality", y=a.x4_min, color=F_C["orange"])], **oa),
                line("Superheat: net work, day 1 [Wh]", b.x.tolist(), [dict(name="Work", y=b.W_net_Wh, color=F_C["blue"])], zero=True, unit=wh, **ob),
                line("Superheat: minimum exit quality [-]", b.x.tolist(), [dict(name="Exit quality", y=b.x4_min, color=F_C["orange"])], **ob)]
    if sid == "area":
        d = D["inv7_collector_area"]; x = d.x.tolist(); o = dict(xlabel="Collector area [m²]", vline=8)
        return [line("Net work [Wh]", x, [dict(name="Day 1 (scored)", y=d.W_net_Wh, color=F_C["blue"]), dict(name="Day 2", y=d.W_net_day2_Wh, color=F_C["aqua"])], zero=True, unit=wh, **o),
                line("Solar to work, day 1 [%]", x, [dict(name="Solar to work", y=d.eta_daily_pct, color=F_C["blue"])], zero=True, unit=" %", **o),
                line("Hours, day 1 [h]", x, [dict(name="Run after sunset", y=d.night_run_hours, color=F_C["orange"]), dict(name="Defocused", y=d.defocus_hours, color=F_C["red"])], zero=True, unit=" h", **o)]
    if sid == "strat":
        d = D["inv8_stratification_insulation"]; x = d.x.tolist(); o = dict(xlabel="Insulation thickness [cm]", vline=5)
        two = lambda u, s_: [dict(name="Uniform (1 layer)", y=d[u], color=F_C["blue"]), dict(name="Stratified (10 layers)", y=d[s_], color=F_C["orange"])]
        return [line("Net work, day 1 [Wh]", x, two("W_uniform", "W_strat"), unit=wh, **o),
                line("Tank heat loss, day 1 [kWh]", x, two("loss_uniform", "loss_strat"), zero=True, unit=" kWh", **o),
                line("Run after sunset [h]", x, two("night_uniform", "night_strat"), zero=True, unit=" h", **o)]
    if sid == "fail":
        d = D["inv9_equipment_failures"]
        tbl = pd.DataFrame({"Failure": d.title, "Window (h after sunrise)": [f"{a:.1f} – {b:.1f}" for a, b in zip(d.t0_h, d.t1_h)],
                            "Work lost": [f"{w:.0f} Wh ({p:.1f} %)" for w, p in zip(d.lost_Wh, d.lost_pct)],
                            "Recovered": ["yes" if str(v) == "True" else "no" for v in d.recovered]})
        return [hbars("Net work lost over 48 h [%]", d.title.tolist(), d.lost_pct.tolist(), lambda v: f"{v:.1f} %", F_C["red"]), tbl]
    return []


def study_results(try_study, play_mode):
    D = load_studies()
    if not D:
        st.warning("The study data are missing. Run python investigations/run_investigations.py in app/.")
        return
    nav = ["Overview"] + [s["nav"] for s in STUDIES]
    pick = st.segmented_control("Study", nav, default=SS.get("study_pick") or "Overview", key="study_pick", label_visibility="collapsed") or "Overview"
    if pick == "Overview":
        html("Nine parameter studies were run with the same model this app uses, starting from the Sandbox default: Basic, summer best case, tank at 40 °C at sunrise, "
             "8 m² tracking collector, 500 L tank with 5 cm of foam, T<sub>e</sub> 75 °C, T<sub>c</sub> 30 °C, start at 82 °C, 30 W pump. Each point is a 48 h run. "
             "<b>Day 1</b> is the scored day, starting from the cold tank; <b>day 2</b> starts with the tank already charged.")
        st.markdown("#### Baseline day")
        c = st.columns(6)
        c[0].metric("Net work, day 1", "1.92 kWh", "the scored day", delta_color="off")
        c[1].metric("Net work, day 2", "3.14 kWh", "tank already charged", delta_color="off")
        c[2].metric("Net power", "238 W", "constant at full pump flow", delta_color="off")
        c[3].metric("Cycle efficiency", "8.18 %", "63 % of Carnot (12.9 %)", delta_color="off")
        c[4].metric("Run after sunset", "1.9 h", "223 Wh on stored heat", delta_color="off")
        c[5].metric("Solar to work", "2.38 %", "second law 45.6 %", delta_color="off")
        st.info("Half of the day-1 collector heat (23.6 of 49.4 kWh) only warms the tank from 40 °C; the plant starts at 11:43 solar time. Because the boiler and condenser temperatures "
                "are set points, every kilogram of R-134a makes the same work, so design choices act through the tank and the collector: how fast the plant can start, how long it can run, "
                "and how it rides through failures.")
        st.button("Open the baseline in the Sandbox", type="primary", on_click=try_study, args=("basic", {}, {}), key="try_base")
        st.markdown("#### Settings at a glance")
        rows = "".join(f"<tr><td><b>{subs(a)}</b></td><td>{subs(b)}</td><td>{subs(c_)}</td><td>{subs(d)}</td><td style='text-align:center'>{n}</td></tr>"
                       for a, b, c_, d, n in GLANCE)
        html("<table style='width:100%;border-collapse:collapse;font-size:0.9rem'><thead><tr style='text-align:left;border-bottom:2px solid #dfe4ea'>"
             "<th>Setting or design choice</th><th>Effect on performance</th><th>Best value found</th><th>Why</th><th>Study</th></tr></thead>"
             f"<tbody>{rows}</tbody></table>")
        st.caption("Engineer-only settings (tracking, superheat, turbine efficiency, stratification) were studied with the Basic efficiencies (turbine 0.80, pump 0.70, optics 0.75). "
                   "Pick a study above to see its charts. Full write-up: report Sections 6 and 7.")
        return
    s = next(x for x in STUDIES if x["nav"] == pick)
    a, b = st.columns([4, 1])
    a.markdown(f"#### {s['title']}")
    a.markdown(f"<span style='opacity:0.75;font-size:0.9rem'>{subs(s['setup'])}</span>", unsafe_allow_html=True)
    if "tryMode" in s:
        b.button(s["tryLabel"], type="primary", on_click=play_mode, args=(s["tryMode"],), key=f"try_{s['id']}")
    else:
        b.button(s["tryLabel"].replace("T_e", "Tₑ") + " in the Sandbox", type="primary", on_click=try_study, args=s["tri"], key=f"try_{s['id']}")
    charts = study_charts(s["id"], D)
    ncol = 2 if len(charts) in (2, 4) else 3
    for k in range(0, len(charts), ncol):
        cols = st.columns(ncol)
        for col, ch in zip(cols, charts[k:k + ncol]):
            with col:
                if isinstance(ch, pd.DataFrame):
                    st.markdown("**Each failure**")
                    st.dataframe(ch, hide_index=True, width="stretch")
                else:
                    st.plotly_chart(ch, width="stretch", config={"displayModeBar": False}, key=f"st_{s['id']}_{k}_{id(ch)}")
    st.markdown("#### What it shows")
    html("<ul>" + "".join(f"<li>{subs(t)}</li>" for t in s["finds"]) + "</ul>")
    st.caption("Baseline design throughout. Day 1 is the scored day; day 2 starts with the tank charged." if s["id"] in ("season", "fail")
               else "Dashed grey line: the baseline setting. Hover a chart to read the values. Day 1 is the scored day; day 2 starts with the tank charged.")


# =================================================================================== analysis
def _f(v, d=2):
    return f"{v:.{d}f}"


def _sign(v, d=1):
    return ("+" if v >= 0 else "−") + f"{abs(v):.{d}f}"


def _sci(v):
    if v == 0:
        return "0"
    m, e = f"{v:.1e}".split("e")
    return f"{m} × 10<sup>{int(e)}</sup>".replace("-", "−")


def eq_block(n, title, eqs, live, note=None):
    with st.container(border=True):
        st.markdown(f"**{n}. {title}**")
        html("".join(f"<div style='font-family:Cambria,Georgia,serif;font-size:1.02rem;margin:2px 0 4px 0'>{e}</div>" for e in eqs))
        if live:
            # a translucent blue tint and the theme's own text colour: readable on light and dark backgrounds
            html("<div style='background:rgba(37,125,224,0.13);border-left:3px solid #257de0;padding:6px 10px;margin:6px 0;font-size:0.93rem;color:inherit'>"
                 + "<br>".join(live) + "</div>")
        if note:
            html(f"<div style='opacity:0.75;font-size:0.85rem'>{note}</div>")


@st.cache_resource(show_spinner=False)
def _run(season, case, cfg_over=None, rtol=1e-6):
    sc = base_sc(season, case)
    cfg = G.default_config("basic", sc)
    if cfg_over:
        from dataclasses import replace
        cfg = replace(cfg, **dict(cfg_over))
    return simulate(cfg, sc, rtol)


def analysis():
    sub = st.segmented_control("Analysis", ["Equations with live numbers", "Verification"], default="Equations with live numbers", key="an_sub",
                               label_visibility="collapsed") or "Equations with live numbers"
    if sub == "Verification":
        verification()
    else:
        equations()


def equations():
    st.write("The plant model is a short chain of equations: sun → collector → tank → cycle → work. Each block below gives the equation, then the same equation with the numbers "
             "of a real run of this app's model (day 1, the scored day). Change the weather and the numbers update.")
    a, b, _ = st.columns([3, 2, 3])
    season = a.segmented_control("Season", list(SEASONS), default="summer", key="an_season", format_func=lambda k: SEASONS[k]["label"].split(" (")[0]) or "summer"
    case = b.segmented_control("Weather case", list(CASES), default="best", key="an_case", format_func=str.title) or "best"
    r = _run(season, case)
    c, S, k, sc = r.config, r.series, r.kpi, r.scenario
    n1 = int(np.searchsorted(r.t, 24 + 1e-9))
    sunset = 24 - sc.sunrise

    dec = solar.declination_deg(sc.day)
    aNoon = 90 - abs(sc.lat - dec)
    sNoon = math.sin(math.radians(aNoon))
    E0 = 1 + 0.033 * math.cos(2 * math.pi * sc.day / 365)
    dni = solar.beam_irradiance(sNoon, sc.day, sc.clearness)
    eq_block(1, "Sun position and beam irradiance",
             ["<i>δ</i> = 23.45° sin[ 360 (284 + <i>n</i>) / 365 ] &nbsp;&nbsp; <i>N</i> = (2/15) arccos(− tan <i>φ</i> tan <i>δ</i>)",
              "sin <i>α</i> = sin <i>φ</i> sin <i>δ</i> + cos <i>φ</i> cos <i>δ</i> cos <i>ω</i>, &nbsp; <i>ω</i> = 15° (<i>t</i> − 12 h)",
              "<i>G</i><sub>b</sub> = <i>c</i> · <i>I</i><sub>sc</sub> · <i>E</i><sub>0</sub> · 0.7<sup><i>AM</i><sup>0.678</sup></sup>, &nbsp; <i>AM</i> = 1 / sin <i>α</i>, &nbsp; <i>E</i><sub>0</sub> = 1 + 0.033 cos(360 <i>n</i> / 365)"],
             [f"<i>n</i> = {sc.day}, <i>φ</i> = {sc.lat}° N: &nbsp; <i>δ</i> = {_sign(dec)}°, &nbsp; <i>N</i> = {_f(sc.daylight, 1)} h (sunrise {_f(sc.sunrise, 1)} h, sunset {_f(sunset, 1)} h solar time)",
              f"Noon: <i>α</i> = 90° − |{sc.lat}° − {_f(dec, 1)}°| = {_f(aNoon, 1)}°, &nbsp; <i>AM</i> = {_f(1 / sNoon, 3)}, &nbsp; <i>E</i><sub>0</sub> = {_f(E0, 3)}, &nbsp; <i>c</i> = {_f(sc.clearness, 2)}",
              f"<i>G</i><sub>b</sub> = {_f(sc.clearness, 2)} · 1353 · {_f(E0, 3)} · 0.7<sup>{_f((1 / sNoon) ** 0.678, 3)}</sup> = <b>{_f(dni, 0)} W/m²</b> at noon"],
             "A tracking collector (Basic) keeps the beam normal to the aperture, so the irradiance on it is G = G<sub>b</sub> (cos θ = 1). Clear-sky model; the worst case scales it by the seasonal clearness c.")

    ip = int(np.argmax(S["Qcol"][:n1]))
    G_, Tb, Ta = S["G"][ip], S["T_bot"][ip], S["Ta"][ip]
    dT = Tb - Ta
    qh = c.area * max(0.0, c.eta0 * G_ - c.a1 * dT - c.a2 * dT * dT)
    eq_block(2, "Collector heat",
             ["<i>Q̇</i><sub>col</sub> = <i>A</i> · max[ 0, &nbsp;<i>η</i><sub>0</sub> <i>G</i> − <i>a</i><sub>1</sub> (<i>T</i><sub>col</sub> − <i>T</i><sub>a</sub>) − <i>a</i><sub>2</sub> (<i>T</i><sub>col</sub> − <i>T</i><sub>a</sub>)² ]"],
             [f"At the sample of peak collector output ({_f(S['clock'][ip], 2)} h): <i>G</i> = {_f(G_, 0)} W/m², <i>T</i><sub>col</sub> = {_f(Tb, 1)} °C (tank bottom), <i>T</i><sub>a</sub> = {_f(Ta, 1)} °C, Δ<i>T</i> = {_f(dT, 1)} K",
              f"<i>Q̇</i><sub>col</sub> = {c.area:g} · ( {c.eta0:g} · {_f(G_, 0)} − {c.a1:g} · {_f(dT, 1)} − {c.a2:g} · {_f(dT * dT, 0)} ) = <b>{_f(qh, 0)} W</b> &nbsp; (model output: {_f(S['Qcol'][ip], 0)} W)",
              f"Instantaneous collector efficiency <i>Q̇</i>/(<i>A G</i>) = {_f(qh / (c.area * G_) * 100, 1)} % &nbsp; (day mean: {_f(k['eta_collector'] * 100, 1)} %)"],
             f"The collector is fed by the cold bottom of the tank (T<sub>col</sub> = T<sub>bot</sub>), so a hot tank lowers the efficiency. Heat is tapered to zero as the top reaches the {c.T_max:g} °C defocus limit.")

    M, UA = c.tank_L * 1.0, r.balance["UA"]
    tau = M * 4186 / UA / 86400
    eq_block(3, "Storage tank energy balance",
             ["<i>M c</i><sub>p</sub> d<i>T</i> / d<i>t</i> = <i>Q̇</i><sub>col</sub> − <i>Q̇</i><sub>ev</sub> − <i>UA</i> (<i>T</i> − <i>T</i><sub>a</sub>)",
              "Over a day: &nbsp; Δ<i>U</i> = <i>E</i><sub>col</sub> − <i>E</i><sub>ev</sub> − <i>E</i><sub>loss</sub> &nbsp;&nbsp; (the Engineer tank applies this to 10 layers with mixing)"],
             [f"<i>M</i> = {M:g} kg of water, <i>c</i><sub>p</sub> = 4.186 kJ/kg·K, <i>UA</i> = {_f(UA, 2)} W/K ({_f(c.thickness_cm, 0)} cm foam) &nbsp;→&nbsp; <i>M c</i><sub>p</sub>/<i>UA</i> = {_f(tau, 1)} days",
              f"<i>E</i><sub>col</sub> − <i>E</i><sub>ev</sub> − <i>E</i><sub>loss</sub> = {_f(k['E_collector_Wh'] / 1000, 2)} − {_f(k['E_evaporator_Wh'] / 1000, 2)} − {_f(k['E_loss_Wh'] / 1000, 2)} = <b>{_f((k['E_collector_Wh'] - k['E_evaporator_Wh'] - k['E_loss_Wh']) / 1000, 3)} kWh</b>",
              f"Δ<i>U</i> of the tank = {_f(k['dU_tank_Wh'] / 1000, 3)} kWh &nbsp; → &nbsp; residual {_sci(abs(k['resid_tank_Wh']))} Wh ({_sci(r.balance['resid_tank_rel'])} of <i>E</i><sub>col</sub>)"],
             "The residual is round-off, as it should be: the integrated energies and the tank temperatures come from the same equations. This tests that the code conserves energy (in the Engineer tank the layer-to-layer flow and mixing terms must cancel), not that the model matches a real tank.")

    cy = solve_cycle(c.Te, c.Tc, c.superheat, c.eta_t, c.eta_p)
    h4s = cy.s3.h - cy.wt / c.eta_t
    eq_block(4, "Rankine cycle of R-134a",
             ["Pump: &nbsp; <i>w</i><sub>p</sub> = (<i>h</i><sub>2s</sub> − <i>h</i><sub>1</sub>) / <i>η</i><sub>p</sub> ≈ <i>v</i><sub>1</sub> (<i>P</i><sub>2</sub> − <i>P</i><sub>1</sub>) / <i>η</i><sub>p</sub>, &nbsp; <i>h</i><sub>2</sub> = <i>h</i><sub>1</sub> + <i>w</i><sub>p</sub>",
              "Evaporator: &nbsp; <i>q</i><sub>in</sub> = <i>h</i><sub>3</sub> − <i>h</i><sub>2</sub> &nbsp;&nbsp; Turbine: &nbsp; <i>w</i><sub>t</sub> = <i>η</i><sub>t</sub> (<i>h</i><sub>3</sub> − <i>h</i><sub>4s</sub>), &nbsp; <i>h</i><sub>4</sub> = <i>h</i><sub>3</sub> − <i>w</i><sub>t</sub>",
              "Condenser: &nbsp; <i>q</i><sub>out</sub> = <i>h</i><sub>4</sub> − <i>h</i><sub>1</sub> &nbsp;&nbsp; Net: &nbsp; <i>w</i><sub>net</sub> = <i>w</i><sub>t</sub> − <i>w</i><sub>p</sub> = <i>q</i><sub>in</sub> − <i>q</i><sub>out</sub>, &nbsp; <i>η</i> = <i>w</i><sub>net</sub> / <i>q</i><sub>in</sub>"],
             [f"<i>T</i><sub>e</sub> = {c.Te:g} °C ({_f(cy.Pe, 0)} kPa), <i>T</i><sub>c</sub> = {c.Tc:g} °C ({_f(cy.Pc, 0)} kPa), <i>η</i><sub>t</sub> = {c.eta_t:g}, <i>η</i><sub>p</sub> = {c.eta_p:g}",
              f"<i>w</i><sub>p</sub> = (<i>h</i><sub>2s</sub> − <i>h</i><sub>1</sub>) / <i>η</i><sub>p</sub> = {_f(cy.wp * c.eta_p, 3)} / {c.eta_p:g} = {_f(cy.wp, 3)} kJ/kg, &nbsp; <i>h</i><sub>2</sub> = {_f(cy.s1.h, 2)} + {_f(cy.wp, 2)} = {_f(cy.s2.h, 2)} kJ/kg",
              f"<i>q</i><sub>in</sub> = {_f(cy.s3.h, 2)} − {_f(cy.s2.h, 2)} = <b>{_f(cy.qin, 2)} kJ/kg</b>, &nbsp; <i>w</i><sub>t</sub> = {c.eta_t:g} · ({_f(cy.s3.h, 2)} − {_f(h4s, 2)}) = <b>{_f(cy.wt, 2)} kJ/kg</b>",
              f"<i>w</i><sub>net</sub> = {_f(cy.wt, 2)} − {_f(cy.wp, 2)} = <b>{_f(cy.wnet, 2)} kJ/kg</b>, &nbsp; <i>η</i> = {_f(cy.wnet, 2)} / {_f(cy.qin, 2)} = <b>{_f(cy.eta_th * 100, 2)} %</b> &nbsp; "
              f"(first-law check <i>q</i><sub>in</sub> − <i>q</i><sub>out</sub> − <i>w</i><sub>net</sub> = {_sci(abs(first_law_residual(cy)))} kJ/kg)"])
    q = lambda s: "liquid" if s.phase == "liquid" else ("vapour" if s.x is None else ("sat. vapour" if s.x == 1 else f"{s.x:.3f}"))
    st.dataframe(pd.DataFrame([["1", "condenser exit (sat. liquid)", cy.s1], ["2", "pump exit (compressed liquid)", cy.s2], ["3", "evaporator exit (sat. vapour)", cy.s3], ["4", "turbine exit", cy.s4]],
                              columns=["State", "Where", "s"]).assign(**{"T [°C]": lambda d: [round(x.T, 1) for x in d.s], "P [kPa]": lambda d: [round(x.P, 0) for x in d.s],
                                                                       "h [kJ/kg]": lambda d: [round(x.h, 1) for x in d.s], "s [kJ/kg·K]": lambda d: [round(x.s, 4) for x in d.s],
                                                                       "Quality": lambda d: [q(x) for x in d.s]}).drop(columns="s"), hide_index=True, width="stretch")
    st.caption("ASHRAE reference state (h = s = 0 for saturated liquid at −40 °C), so absolute h and s differ from tables that use another reference; differences, which are all the cycle uses, do not.")

    ipk = int(np.argmax(S["Wnet"][:n1]))
    cyk = cycle_at(c, S["Tc"][ipk])
    md = S["mdot"][ipk]
    live5 = ([f"At peak output ({_f(S['clock'][ipk], 2)} h, <i>T</i><sub>c</sub> = {_f(S['Tc'][ipk], 1)} °C): &nbsp; <i>ṁ</i> = {_f(S['frac'][ipk], 2)} · {c.pump_W:g} W / {_f(cyk.wp, 3)} kJ/kg = {_f(md * 1000, 2)} g/s",
               f"<i>Ẇ</i><sub>net</sub> = {_f(md * 1000, 2)} g/s · {_f(cyk.wnet, 2)} kJ/kg = <b>{_f(md * cyk.wnet * 1000, 0)} W</b> &nbsp; (model: {_f(S['Wnet'][ipk], 0)} W); &nbsp; <i>Q̇</i><sub>ev</sub> = {_f(S['Qev'][ipk], 0)} W"]
              if S["Wnet"][ipk] > 0 else ["The plant never ran in this scenario on day 1: the tank did not reach the start temperature."])
    eq_block(5, "Mass flow and power",
             ["<i>ṁ</i> = <i>f</i> · <i>Ẇ</i><sub>pump</sub> / <i>w</i><sub>p</sub> &nbsp;&nbsp; (<i>f</i> = 0 … 1 is the run fraction: it ramps up once the tank is hot enough to hold <i>T</i><sub>e</sub> + pinch)",
              "<i>Ẇ</i><sub>net</sub> = <i>ṁ</i> <i>w</i><sub>net</sub> &nbsp;&nbsp; <i>Q̇</i><sub>ev</sub> = <i>ṁ</i> <i>q</i><sub>in</sub> &nbsp;&nbsp; <i>Q̇</i><sub>cond</sub> = <i>ṁ</i> <i>q</i><sub>out</sub>"],
             live5, "Because T<sub>e</sub> and T<sub>c</sub> are set points, w<sub>net</sub> per kilogram is fixed; the pump power only decides how fast the tank is drawn down. That is why work rises with pump power and then flattens (Study results, study 5).")

    carnot = cy.carnot()
    store = k["E_evaporator_Wh"] / k["E_collector_Wh"] * 100 if k["E_collector_Wh"] > 0 else 0.0
    eq_block(6, "Efficiency chain and the second law",
             ["<i>η</i><sub>sys</sub> = <i>W</i><sub>net</sub> / <i>E</i><sub>in</sub> = <i>η</i><sub>col</sub> · <i>η</i><sub>store</sub> · <i>η</i><sub>cycle</sub>, &nbsp; with <i>η</i><sub>col</sub> = <i>E</i><sub>col</sub>/<i>E</i><sub>in</sub>, &nbsp; <i>η</i><sub>store</sub> = <i>E</i><sub>ev</sub>/<i>E</i><sub>col</sub>, &nbsp; <i>η</i><sub>cycle</sub> = <i>W</i><sub>net</sub>/<i>E</i><sub>ev</sub>",
              "<i>η</i><sub>Carnot</sub> = 1 − (<i>T</i><sub>c</sub> + 273.15) / (<i>T</i><sub>e</sub> + 273.15) &nbsp;&nbsp; <i>η</i><sub>II</sub> = <i>W</i><sub>net</sub> / Σ <i>Q̇</i><sub>ev</sub>(1 − <i>T</i><sub>a</sub>/<i>T</i><sub>tank</sub>)"],
             [f"<i>E</i><sub>in</sub> = {_f(k['E_incident_Wh'] / 1000, 1)} kWh, &nbsp; <i>E</i><sub>col</sub> = {_f(k['E_collector_Wh'] / 1000, 1)}, &nbsp; <i>E</i><sub>ev</sub> = {_f(k['E_evaporator_Wh'] / 1000, 1)}, &nbsp; "
              f"<i>W</i><sub>t</sub> = {_f(k['W_turbine_Wh'] / 1000, 2)}, &nbsp; <i>W</i><sub>net</sub> = {_f(k['W_net_Wh'] / 1000, 2)} kWh",
              f"<i>η</i><sub>sys</sub> = {_f(k['eta_collector'] * 100, 1)} % · {_f(store, 1)} % · {_f(k['eta_cycle'] * 100, 2)} % = <b>{_f(k['eta_daily'] * 100, 2)} %</b> of the beam energy becomes net work",
              f"<i>η</i><sub>Carnot</sub> = 1 − {_f(c.Tc + 273.15, 2)} / {_f(c.Te + 273.15, 2)} = <b>{_f(carnot * 100, 1)} %</b>; the cycle reaches {_f(cy.eta_th / carnot * 100, 0)} % of it. &nbsp; "
              f"<i>η</i><sub>II</sub> = {_f(k['eta_II'] * 100, 1)} % of the heat's exergy"],
             "The store term is below 100 % on day 1 because the first hours only warm the cold tank (heat that is later partly lost); on day 2 the same plant makes about 1.6 times more work.")
    st.plotly_chart(hbars("Where the energy goes, day 1 [kWh]", ["Beam on the aperture", "Collector heat", "Heat to the evaporator", "Turbine work", "Net work"],
                          [k["E_incident_Wh"] / 1000, k["E_collector_Wh"] / 1000, k["E_evaporator_Wh"] / 1000, k["W_turbine_Wh"] / 1000, k["W_net_Wh"] / 1000],
                          lambda v: f"{v:.2f} kWh", F_C["blue"]), width="stretch", config={"displayModeBar": False}, key="an_bars")
    st.markdown("#### How each setting enters the equations")
    rows = [["Collector area <i>A</i>", "Scales <i>Q̇</i><sub>col</sub> directly; a bigger collector runs the tank hotter, which lowers η<sub>col</sub> through the loss terms", "2, 3", "Work rises steeply to 8 m², then slowly"],
            ["Tank volume <i>M</i>", "Sets the heat capacity <i>M c</i><sub>p</sub> and the loss <i>UA</i>: a big tank warms slowly but holds more", "3", "Day 1 favours small tanks, day 2 large ones"],
            ["Insulation", "<i>UA</i> falls as 1/(thickness/k + 1/h) – strong gain at first, then little", "3", "5 cm loses 2.4 kWh a day, 20 cm 0.6"],
            ["Evaporating temperature <i>T</i><sub>e</sub>", "Moves <i>h</i><sub>3</sub>, <i>η</i> and the temperature the tank must reach to start", "4, 5, 6", "Efficiency rises, but the start moves later"],
            ["Condensing temperature <i>T</i><sub>c</sub>", "Sets <i>P</i><sub>1</sub>, <i>h</i><sub>1</sub>, <i>η</i><sub>Carnot</sub>; air above T<sub>c</sub> − 3 K raises it", "4, 6", "8.18 % → 7.87 % on hot afternoons"],
            ["Pump power <i>Ẇ</i><sub>pump</sub>", "Sets <i>ṁ</i> and so how fast the tank is drained; <i>w</i><sub>net</sub> per kg does not change", "5", "Work rises to ~40 W, night running falls"],
            ["Turbine efficiency <i>η</i><sub>t</sub>", "<i>w</i><sub>t</sub> = <i>η</i><sub>t</sub> (<i>h</i><sub>3</sub> − <i>h</i><sub>4s</sub>): linear in <i>η</i><sub>t</sub>, and <i>w</i><sub>net</sub> is the small difference of two large terms", "4", "+76 % work from 0.55 to 0.90"],
            ["Superheat, tracking, stratification", "Superheat raises <i>h</i><sub>3</sub> but needs a hotter tank; tracking raises <i>G</i> (block 1); stratification keeps the top hot for the evaporator", "1, 3, 4", "Study results, studies 4, 6, 8"]]
    html("<table style='width:100%;border-collapse:collapse;font-size:0.9rem'><thead><tr style='text-align:left;border-bottom:2px solid #dfe4ea'><th>Setting</th><th>Enters through</th><th>Block</th>"
         "<th>Effect (Study results tab)</th></tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in rows) + "</tbody></table>")


def verification():
    st.write("Four checks of the model behind this app. The first two compare it with independent CoolProp calculations; the last two test that energy is conserved and that the "
             "answer does not depend on the solver tolerance.")
    try:
        REF = json.loads(REF_JSON.read_text())
    except Exception:
        REF = None
    if REF is None:
        st.warning("The CoolProp reference data (html_edition/src/reference.json) were not found. Run python make_reference.py in html_edition/.")
        return
    worst_sat = 0.0
    sat_rows = []
    for qv in REF["sat"]:
        P, l, v = fp.p_sat(qv["T"]), fp.sat_state(qv["T"], 0), fp.sat_state(qv["T"], 1)
        dev = max(abs(P - qv["P"]) / qv["P"], abs(v.h - qv["hg"]) / abs(qv["hg"]), abs(v.s - qv["sg"]) / abs(qv["sg"]), abs(l.h - qv["hf"]) / abs(qv["hf"]))
        worst_sat = max(worst_sat, dev * 100)
        sat_rows.append([f"{qv['T']:.1f}", f"{P:.1f} / {qv['P']:.1f}", f"{v.h:.2f} / {qv['hg']:.2f}", f"{v.s:.4f} / {qv['sg']:.4f}", f"{dev * 1e6:.1e}"])
    worst_eta = worst_w = worst_first = 0.0
    cyc_rows = []
    for qv in REF["cycles"]:
        cc = solve_cycle(qv["Te"], qv["Tc"], qv["sh"], qv["et"], qv["ep"])
        res = abs(first_law_residual(cc))
        worst_eta = max(worst_eta, abs(cc.eta_th - qv["eta"]) * 100)
        worst_w = max(worst_w, abs(cc.wnet - qv["wnet"]) / qv["wnet"] * 100)
        worst_first = max(worst_first, res)
        xs = lambda v: "dry" if v is None else f"{v:.4f}"
        cyc_rows.append([f"{qv['Te']} / {qv['Tc']} / {qv['sh']}", f"{qv['et']} / {qv['ep']}", f"{cc.wnet:.3f} / {qv['wnet']:.3f}", f"{(cc.wnet - qv['wnet']) / qv['wnet'] * 100:.4f}",
                         f"{cc.eta_th * 100:.3f} / {qv['eta'] * 100:.3f}", f"{xs(cc.x4)} / {xs(qv['x4'])}", f"{res:.1e}"])
    m = st.columns(4)
    m[0].metric("Saturation properties", f"{worst_sat * 1e4:.2g} ppm", "worst P, h, s deviation, 8 temperatures", delta_color="off")
    m[1].metric("Cycle net work", f"{worst_w:.4f} %", "worst of 6 cycles against CoolProp", delta_color="off")
    m[2].metric("Cycle efficiency", f"{worst_eta:.4f} pts", "worst of 6 cycles against CoolProp", delta_color="off")
    m[3].metric("First-law residual", f"{worst_first:.1e} kJ/kg", "q_in − q_out − w_net, 6 cycles", delta_color="off")

    st.markdown("#### 1  R-134a properties")
    st.caption("This app calls CoolProp directly for every property (the website interpolates tables made from it), so this table checks the reference state (ASHRAE) and the units "
               "against the reference values the website is checked against. Cells give this app / reference.")
    st.dataframe(pd.DataFrame(sat_rows, columns=["T [°C]", "P [kPa]", "h_g [kJ/kg]", "s_g [kJ/kg·K]", "worst relative deviation"]), hide_index=True, width="stretch")

    st.markdown("#### 2  Cycle efficiency and work against CoolProp")
    st.caption("T_c = 30 °C, no superheat, η_t = 0.80, η_p = 0.70. Lines: this model (core/cycle.py); dots: the same cycle computed directly with CoolProp in make_reference.py, "
               "an independent script. Both use CoolProp and the same device equations, so they agree to round-off: this checks the cycle code (core/cycle.py), not CoolProp itself. "
               "The cycle sits under the Carnot limit everywhere, as the second law requires.")
    Te = list(range(40, 91))
    cs = [solve_cycle(T, 30, 0, 0.8, 0.7) for T in Te]
    cu = REF["curve"]
    a, b = st.columns(2)
    f1 = line("Cycle efficiency [%] against evaporating temperature", Te, [dict(name="This model", y=[x.eta_th * 100 for x in cs], color=F_C["blue"]),
                                                                          dict(name="Carnot limit", y=[x.carnot() * 100 for x in cs], color=F_C["orange"], dash="dash")],
              "Evaporating temperature [°C]", zero=True, unit=" %")
    f1.add_trace(go.Scatter(x=[x["Te"] for x in cu], y=[x["eta"] * 100 for x in cu], mode="markers", name="CoolProp", marker=dict(color=F_C["red"], size=8)))
    f2 = line("Net work per kg [kJ/kg] against evaporating temperature", Te, [dict(name="This model", y=[x.wnet for x in cs], color=F_C["blue"])], "Evaporating temperature [°C]", zero=True, unit=" kJ/kg")
    f2.add_trace(go.Scatter(x=[x["Te"] for x in cu], y=[x["wnet"] for x in cu], mode="markers", name="CoolProp", marker=dict(color=F_C["red"], size=8)))
    f2.update_layout(showlegend=True)
    a.plotly_chart(f1, width="stretch", config={"displayModeBar": False}, key="ver_f1")
    b.plotly_chart(f2, width="stretch", config={"displayModeBar": False}, key="ver_f2")
    st.dataframe(pd.DataFrame(cyc_rows, columns=["T_e / T_c / SH [°C]", "η_t / η_p", "w_net [kJ/kg]", "Δ [%]", "η [%]", "exit quality", "first-law residual [kJ/kg]"]), hide_index=True, width="stretch")
    st.caption("Cells give model / CoolProp. Exit quality “dry” means superheated vapour at the turbine exit.")

    st.markdown("#### 3  This model against the study data")
    st.caption("The Study results data were written by this Python model (investigations/run_investigations.py) and checked against the website's JavaScript model on the website's "
               "Analysis page. Here the same eight weather scenarios are run again (Basic design, tank at 40 °C at sunrise) and compared with the saved data.")
    if st.button("Run the 8-scenario check", type="primary", key="ver_x"):
        SS["ver_x_on"] = True
    if SS.get("ver_x_on"):
        d = load_studies().get("inv2_season_case")
        rows, mx1, mx2, mxc = [], 0.0, 0.0, 0.0
        for season in SEASONS:
            for case in CASES:
                r = _run(season, case)
                j = d[(d.group == season) & (d.case == case)].iloc[0]
                w1, w2 = r.kpi["W_net_Wh"], r.kpi_run["W_net_Wh"] - r.kpi["W_net_Wh"]
                mx1, mx2 = max(mx1, abs(w1 - j.W_net_Wh)), max(mx2, abs(w2 - j.W_net_day2_Wh))
                mxc = max(mxc, r.balance["resid_tank_rel"], r.balance["resid_cycle_rel"])
                rows.append([f"{season.title()} {case}", f"{w1:.1f} / {j.W_net_Wh:.1f}", f"{w1 - j.W_net_Wh:.2f}", f"{w2:.1f} / {j.W_net_day2_Wh:.1f}", f"{w2 - j.W_net_day2_Wh:.2f}",
                             f"{r.balance['resid_tank_rel']:.1e}", f"{r.balance['resid_cycle_rel']:.1e}"])
        m = st.columns(3)
        m[0].metric("Day-1 work, worst difference", f"{mx1:.2f} Wh")
        m[1].metric("Day-2 work, worst difference", f"{mx2:.2f} Wh")
        m[2].metric("Energy-balance residual, worst", f"{mxc:.1e}", "tank and cycle, relative", delta_color="off")
        st.dataframe(pd.DataFrame(rows, columns=["Scenario", "Day-1 work now / saved [Wh]", "Δ day 1 [Wh]", "Day-2 work now / saved [Wh]", "Δ day 2 [Wh]", "Tank balance residual",
                                                 "Cycle balance residual"]), hide_index=True, width="stretch")

    st.markdown("#### 4  Solver tolerance")
    st.caption("The 48 h simulation uses an adaptive Runge–Kutta solver (scipy solve_ivp, RK45). If the answer is real it must not change when the tolerance is tightened.")
    if st.button("Run the tolerance check", type="primary", key="ver_tol"):
        SS["ver_tol_on"] = True
    if SS.get("ver_tol_on"):
        ref = _run("summer", "best", None, 1e-9)
        rows, dflt = [], 0.0
        for tol in (1e-3, 1e-4, 1e-6, 1e-9):
            r = _run("summer", "best", None, tol)
            if tol == 1e-6:
                dflt = r.kpi["W_net_Wh"]
            rows.append([f"{tol:.0e}", f"{r.kpi['W_net_Wh']:.3f}", f"{r.kpi['W_net_Wh'] - ref.kpi['W_net_Wh']:.4f}", f"{r.balance['resid_tank_rel']:.1e}"])
        st.dataframe(pd.DataFrame(rows, columns=["Relative tolerance", "Day-1 net work [Wh]", "Difference from 1e-9 [Wh]", "Tank balance residual"]), hide_index=True, width="stretch")
        st.caption(f"The default (1e-6) differs from the tightest run by {abs(dflt - ref.kpi['W_net_Wh']):.3f} Wh "
                   f"({abs(dflt - ref.kpi['W_net_Wh']) / ref.kpi['W_net_Wh'] * 100:.4f} %), so the reported work is not a solver artefact.")

    st.markdown("#### What this does and does not show")
    st.info("The property calls, the cycle algebra and the agreement with the saved study data are checked. The collector curve (η₀ = 0.75, a₁ = 1.5, a₂ = 0.005), the tank and mixing model, "
            "the clear-sky model and the Los Angeles weather are modelling assumptions taken from textbook-style values; they were not compared with measurements from a real plant, and a "
            "real small R-134a plant would also lose work to pressure drops and heat-exchanger limits that this model leaves out.")


# =================================================================================== cost and comparison
EC_LCOE = [("Utility-scale solar PV", 40, 98, "L26"), ("Onshore wind", 37, 99, "L26"), ("Gas combined cycle", 51, 129, "L26"), ("Geothermal", 66, 109, "L25"),
           ("Coal", 71, 173, "L25"), ("Offshore wind", 105, 167, "L26"), ("Gas peaking", 144, 276, "L26"), ("Nuclear", 175, 255, "L26")]
EC_EFF = [("Gas combined cycle", 44), ("Nuclear", 33), ("Coal", 32), ("PV module (NREL benchmark)", 20.6)]
EC_SRC = [
    ("L26", "Lazard LCOE+ 2026, unsubsidised LCOE ranges for solar, wind, gas and nuclear (reported as US$/MWh)", "Diana DiGangi, “Renewables remain cheapest, but their LCOE is rising: Lazard”, Utility Dive, 16 July 2026", "https://utilitydive.com/news/renewables-remain-cheapest-lcoe-rising-lazard/825443/"),
    ("L25", "Lazard LCOE+ June 2025, unsubsidised: coal 71–173, geothermal 66–109 US$/MWh (not given in the 2026 summary)", "pv magazine, “Despite low gas prices, solar, wind remain cheapest sources of power in US”, 17 June 2025", "https://pv-magazine.com/2025/06/17/despite-low-gas-prices-solar-wind-remain-cheapest-sources-of-power-in-us"),
    ("ST", "Average US thermal efficiency: gas combined cycle 44 %, coal 32 %, nuclear 33 %", "Stanford University, “Electricity Generation”, Understand Energy Learning Hub", "https://understandenergy-prod.stanford.edu/energy-currencies/electricity-generation"),
    ("EI", "Efficiency = 3,412 Btu per kWh divided by the plant's heat rate", "U.S. EIA, FAQ: heat rate and efficiency", "https://eia.gov/tools/faqs/faq.php?id=107&t=3"),
    ("NR", "Benchmark module: 530 W, 2.57 m², 20.6 % efficient; PV system cost model", "U.S. DOE, “Solar Photovoltaic System Cost Benchmarks” (NREL PVSCM)", "https://energy.gov/eere/solar/solar-photovoltaic-system-cost-benchmarks"),
    ("ES", "Median US residential PV price US$2.48 per watt, first half of 2025 (default PV cost here)", "pv-tech, “US residential PV prices remain stable…”, citing EnergySage, 3 Sept 2025", "https://www.pv-tech.org/us-residential-pv-prices-remain-stable-but-industry-confidence-falters-energysage/"),
    ("LB", "Utility-scale PV installed cost, 2024 projects: US$1.61/W AC (US$1.22/W DC)", "Lawrence Berkeley National Laboratory, Utility-Scale Solar 2025 edition", "https://emp.lbl.gov/sites/default/files/2025-10/Utility%20Scale%20Solar%202025%20Edition%20Slides.pdf"),
    ("OR", "Small organic Rankine cycle: specific cost should not exceed 3500 €/kW at 5–10 kW; the technology is uncompetitive with wind or solar because of this cost (default power-block cost here, an optimistic figure for a 0.24 kW unit)", "Tocci, Pal, Pesmazoglou, Franchetti, “Small Scale Organic Rankine Cycle (ORC): A Techno-Economic Review”, Energies 10(4), 2017", "https://www.doi.org/10.3390/EN10040413"),
    ("PT", "Installed parabolic-trough solar field cost US$197/m² (large field) to US$297/m² (small field, 2023 dollars); default collector cost here is the small-field value, again optimistic for one 8 m² collector", "Akar and Kurup (NREL), EuroSun 2024, “Parabolic Trough Collector Cost Update for Industrial Process Heat in the United States”", "https://proceedings.ises.org/conference/eurosun2024/papers/eurosun2024-0042-Akar.pdf"),
    ("DR", "20-year life and 6.4 % discount rate used for a solar-heat levelised-cost comparison (default life and rate here)", "Solar Thermal World, “Cost comparison of industrial heat from solar thermal and PV”, 2025", "https://solarthermalworld.org/news/cost-comparison-of-industrial-heat-from-solar-thermal-and-pv/"),
]
EC_DEF = dict(area=8, collector=300, tank=1.0, power=3500, bop=20, om=2.0, life=20, rate=6.4, pvw=2.48, pveff=20.6, derate=85)


@st.cache_data(show_spinner="Running the eight weather scenarios…")
def ec_year(area: float) -> dict:
    """Mean day-2 work (plant already warm), mean beam energy and peak power over the eight scenarios, Basic design with this
    collector area. A year is 365 such days: 4 seasons x best and worst case, equally weighted."""
    w2 = ein = peak = w1 = 0.0
    n = 0
    for season in SEASONS:
        for case in CASES:
            r = _run(season, case, (("area", float(area)),))
            w2 += r.kpi_run["W_net_Wh"] - r.kpi["W_net_Wh"]
            w1 += r.kpi["W_net_Wh"]
            ein += r.kpi["E_incident_Wh"]
            peak = max(peak, r.kpi["peak_W_net"])
            n += 1
    return dict(day2_Wh=w2 / n, day1_Wh=w1 / n, in_Wh=ein / n, peak_W=peak)


def crf(r, n):
    return 1 / n if r == 0 else r * (1 + r) ** n / ((1 + r) ** n - 1)


def ec_compute(E: dict) -> dict:
    y = ec_year(float(E["area"]))
    c_, om = crf(E["rate"] / 100, E["life"]), E["om"] / 100
    capex = (E["area"] * E["collector"] + 500 * E["tank"] + y["peak_W"] / 1000 * E["power"]) * (1 + E["bop"] / 100)
    kwh = 365 * y["day2_Wh"] / 1000
    lcoe = capex * (c_ + om) / kwh * 1000
    pv_kw = E["area"] * E["pveff"] / 100
    pv_capex = pv_kw * 1000 * E["pvw"]
    pv_kwh = 365 * y["in_Wh"] / 1000 * E["pveff"] / 100 * E["derate"] / 100
    pv_lcoe = pv_capex * (c_ + om) / pv_kwh * 1000
    power_only = y["peak_W"] / 1000 * E["power"] * (1 + E["bop"] / 100) * (c_ + om) / kwh * 1000
    cap_max = 98 / 1000 * kwh / (c_ + om)
    return dict(y=y, crf=c_, capex=capex, kwh=kwh, lcoe=lcoe, pv_kw=pv_kw, pv_capex=pv_capex, pv_kwh=pv_kwh, pv_lcoe=pv_lcoe, power_only=power_only, cap_max=cap_max)


def cost():
    st.write("How does the plant compare with other ways of making electricity? This page turns the model's energy output into a levelised cost of electricity (LCOE: lifetime cost "
             "divided by lifetime energy) and sets it beside published costs and efficiencies. The cost inputs are yours to change; the published numbers are cited at the bottom.")
    st.warning("Cost inputs are assumptions. The sources give prices for larger systems or for other technologies, and no price list exists for a one-off 0.24 kW solar R-134a plant. "
               "The defaults are therefore optimistic: the LCOE shown is a floor, not a quote.")
    st.markdown("#### Cost inputs")
    E = dict(EC_DEF)
    cols = st.columns(3)
    spec = [("Collector area [m²] (re-runs the model)", "area", 2, 20, 1), ("Collector installed cost [$/m²]", "collector", 100, 800, 10), ("Tank cost [$/L, 500 L]", "tank", 0.2, 3.0, 0.1),
            ("Power block [$/kW of peak net power]", "power", 1000, 10000, 100), ("Installation and balance of plant [%]", "bop", 0, 50, 1),
            ("Operation and maintenance [% of capital per year]", "om", 0.0, 5.0, 0.5), ("Life [years]", "life", 10, 30, 1), ("Discount rate [%]", "rate", 2.0, 10.0, 0.1),
            ("Rooftop PV installed cost [$/W DC]", "pvw", 1.0, 4.0, 0.05)]
    for j, (lab, key, lo, hi, stp) in enumerate(spec):
        v = EC_DEF[key]
        isint = isinstance(v, int) and isinstance(stp, int)
        E[key] = cols[j % 3].slider(lab, lo if isint else float(lo), hi if isint else float(hi), v if isint else float(v), stp if isint else float(stp), key=f"ec_{key}")
    R = ec_compute(E)
    f0 = lambda v: f"{round(v):,}"
    st.markdown("#### Result at your inputs")
    m = st.columns(6)
    m[0].metric("Plant capital cost", "$" + f0(R["capex"]), f"collector, tank, power block, +{E['bop']} % installation", delta_color="off")
    m[1].metric("Energy per year", f0(R["kwh"]) + " kWh", f"{R['y']['day2_Wh'] / 1000:.2f} kWh a day (day-2 mean of 8 scenarios)", delta_color="off")
    m[2].metric("Plant LCOE", "$" + f0(R["lcoe"]) + "/MWh", f"{R['lcoe'] / 10:.0f} ¢/kWh", delta_color="off")
    m[3].metric(f"Same-area PV ({R['pv_kw']:.2f} kW)", "$" + f0(R["pv_lcoe"]) + "/MWh", f"{f0(R['pv_kwh'])} kWh a year for ${f0(R['pv_capex'])}", delta_color="off")
    m[4].metric("PV energy ÷ plant energy", f"{R['pv_kwh'] / R['kwh']:.1f} ×", "same sunlight on the same area", delta_color="off")
    m[5].metric("Plant LCOE ÷ PV LCOE", f"{R['lcoe'] / R['pv_lcoe']:.1f} ×", "same discount rate and life", delta_color="off")
    st.info(f"At these inputs the plant costs about {R['lcoe'] / 98:.1f} times the top of the published utility-solar range ($98/MWh) and {R['lcoe'] / R['pv_lcoe']:.1f} times a rooftop PV array "
            f"on the same area. Even if the collector and tank were free, the power block alone would cost ${f0(R['power_only'])}/MWh. To reach $98/MWh the whole plant would have to cost "
            f"${f0(R['cap_max'])}, not ${f0(R['capex'])}.")
    a, b = st.columns(2)
    rows = sorted(EC_LCOE, key=lambda x: x[1] + x[2])
    names = [x[0] for x in rows] + ["Same-area rooftop PV (your inputs)", "This plant (your inputs)"]
    f = go.Figure()
    f.add_trace(go.Bar(y=[x[0] for x in rows], x=[x[2] - x[1] for x in rows], base=[x[1] for x in rows], orientation="h", marker_color=F_C["blue"],
                       text=[f"{x[1]}–{x[2]}" for x in rows], textposition="outside", cliponaxis=False, name="Published range", hovertemplate="%{text} US$/MWh<extra></extra>"))
    f.add_trace(go.Scatter(y=names[-2:], x=[R["pv_lcoe"], R["lcoe"]], mode="markers+text", marker=dict(size=14, symbol="line-ns", line=dict(width=4, color=[F_C["aqua"], F_C["red"]])),
                           text=[f"{R['pv_lcoe']:.0f}", f"{R['lcoe']:.0f}"], textposition="middle right", name="Your inputs", hovertemplate="%{x:.0f} US$/MWh<extra></extra>"))
    f.update_layout(title=dict(text="Levelised cost of electricity, US$/MWh (published ranges and this plant)", font=dict(size=14)), height=420, showlegend=False,
                    margin=dict(l=10, r=40, t=40, b=40), xaxis=dict(range=[0, max(300, math.ceil(R["lcoe"] * 1.12 / 100) * 100)], title="US$/MWh", gridcolor="#eef1f5"),
                    yaxis=dict(categoryorder="array", categoryarray=names[::-1]), plot_bgcolor="white")
    a.plotly_chart(f, width="stretch", config={"displayModeBar": False}, key="ec_lcoe")
    eff_lab = [x[0] for x in EC_EFF] + ["Carnot limit, this plant (75/30 °C)", "This plant: cycle only", "This plant: sunlight to net work"]
    eff_val = [x[1] for x in EC_EFF] + [12.9, 8.18, R["y"]["day2_Wh"] / R["y"]["in_Wh"] * 100 if R["y"]["in_Wh"] > 0 else 0.0]
    fb = go.Figure(go.Bar(y=eff_lab[::-1], x=eff_val[::-1], orientation="h", marker_color=([F_C["orange"]] * 3 + [F_C["blue"]] * 4), text=[f"{v:.1f} %" for v in eff_val[::-1]],
                          textposition="outside", cliponaxis=False))
    fb.update_layout(title=dict(text="Efficiency, % (definitions differ: see note)", font=dict(size=14)), height=420, margin=dict(l=10, r=40, t=40, b=40),
                     xaxis=dict(visible=False, range=[0, 55]), plot_bgcolor="white")
    b.plotly_chart(fb, width="stretch", config={"displayModeBar": False}, key="ec_eff")
    st.caption("Conventional and nuclear efficiency is fuel (or reactor) heat to electricity. PV is sunlight to electricity at the module. For this plant, “cycle only” is net work over heat "
               "delivered to the evaporator (8.18 %, baseline); “sunlight to net work” is day-2 net work over the beam energy on the aperture, which also includes the collector and the tank. "
               "They are different ratios and should not be ranked as if they were one. Sunlight is free, so a low solar efficiency raises capital cost per kWh rather than fuel cost.")
    st.markdown("#### What the comparison leaves out")
    st.markdown("- Storage is worth something: the plant keeps running for about 1.9 hours after sunset on stored heat. LCOE does not price that; PV would need a battery to do the same, "
                "which adds cost the PV figure here does not include.\n"
                "- The published LCOE ranges are for utility-scale plants, which have economies of scale that a 0.24 kW plant lacks. This plant is a teaching model: its purpose is the "
                "thermodynamics, not cheap electricity.\n"
                "- Annual energy assumes every day is like the model's day 2 (tank already warm) for each of four seasons in Los Angeles, best and worst weather weighted equally. "
                "A plant shut down for maintenance, or a cloudier site, makes less.")
    st.markdown("#### Sources")
    html("<table style='width:100%;border-collapse:collapse;font-size:0.85rem'><thead><tr style='text-align:left;border-bottom:2px solid #dfe4ea'><th></th><th>What it gives</th><th>Source</th></tr></thead><tbody>"
         + "".join(f"<tr><td>{i}</td><td>{w}</td><td>{c} <a href='{u}' target='_blank'>link</a></td></tr>" for i, w, c, u in EC_SRC) + "</tbody></table>")
    st.caption("Assumptions with no source: tank cost ($1/L), installation and balance of plant (20 %), operation and maintenance (2 % of capital a year), PV module derating (85 %), and "
               "PV beam-only sunlight (the PV array is given the same beam energy the tracking collector receives, a conservative figure for PV, which also uses diffuse light). "
               "The plant's capital cost uses its peak net power (about 0.24 kW) for the power block.")
