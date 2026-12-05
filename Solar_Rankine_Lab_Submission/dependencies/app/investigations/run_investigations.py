"""Parameter investigations for the V3 model (the model behind the V3 website and Streamlit app).

Writes one CSV and one PNG per study into this folder, plus baseline.txt.
Run from solar_rankine_v3_game/app:   python investigations/run_investigations.py

Baseline = the sandbox default: Basic difficulty, summer (15 Jul) best case, tank at 40 C at sunrise,
8 m^2 tracking collector, 500 L tank with standard (5 cm) insulation, Te 75 C, Tc 30 C, start 82 C,
30 W pump, eta_t 0.80, eta_p 0.70, eta0 0.75. "Daily" values are the first 24 h after sunrise, the
day the website scores. Day 2 (24-48 h) starts with the tank already charged.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dataclasses import replace

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from core import cycle as cy
from core.plant import PlantConfig, simulate, simulate_windows
from core.scenarios import Scenario, SEASONS, CASES
from core.game import default_config, FAULTS
from core.properties import K

OUT = os.path.dirname(os.path.abspath(__file__))
SC = Scenario("summer", "best", 40.0)
BASE = default_config("basic", SC)
ENG = replace(BASE, difficulty="engineer")
BLUE, ORANGE, AQUA, YELLOW, GREY, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#8a8a8a", "#d63031"
INK, GRID = "#2b2b2b", "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#999", "axes.labelcolor": INK, "text.color": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False})


class Uniform(PlantConfig):
    """An Engineer-style config (any insulation thickness, any efficiency) with a one-layer tank."""

    @property
    def layers(self) -> int:
        return 1


def day2(r):
    """Net work and run hours from 24 to 48 h (tank already charged)."""
    m = (r.t >= 24.0 - 1e-9) & (r.t <= 48.0 + 1e-9)
    t, S = r.t[m], r.series
    return dict(W_net_day2_Wh=float(np.trapezoid(S["Wnet"][m], t)),
                run_hours_day2=float(np.trapezoid((S["frac"][m] > 0.05).astype(float), t)))


def kpi(c, sc=SC):
    r = simulate(c, sc)
    k = dict(r.kpi)
    k.update(day2(r))
    k["eta_cycle_pct"] = 100 * k["eta_cycle"]
    k["eta_daily_pct"] = 100 * k["eta_daily"]
    k["E_loss_kWh"] = k["E_loss_Wh"] / 1000
    k["survived"] = bool(r.survive["passed"])
    return k


def sweep(name, xs, fn):
    df = pd.DataFrame([{"x": x, **fn(x)} for x in xs])
    df.to_csv(os.path.join(OUT, f"{name}.csv"), index=False)
    return df


def panels(name, df, xlabel, specs, title, vline=None, xcol="x"):
    """specs: list of panels; each panel = (ylabel, [(column, label, color), ...])."""
    n = len(specs)
    fig, axes = plt.subplots(1, n, figsize=(4.2 * n, 3.4), dpi=150)
    axes = np.atleast_1d(axes)
    for ax, (yl, series) in zip(axes, specs):
        for col, lab, colr in series:
            ax.plot(df[xcol], df[col], color=colr, lw=2, marker="o", ms=4, mfc=colr, mec="white", mew=1, label=lab)
        if vline is not None:
            ax.axvline(vline, color="#bbb", lw=1, ls=":")
        ax.set_xlabel(xlabel)
        ax.set_ylabel(yl)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        if len(series) > 1:
            ax.legend(frameon=False, fontsize=8.5, loc="best")
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(OUT, f"{name}.png"))
    plt.close(fig)


def bars(name, df, groups, specs, title):
    """Grouped bars: df has columns 'group', 'case' and the values; specs = [(ylabel, column)]."""
    n = len(specs)
    fig, axes = plt.subplots(1, n, figsize=(4.2 * n, 3.4), dpi=150)
    cases = list(dict.fromkeys(df["case"]))
    w = 0.38
    for ax, (yl, col) in zip(np.atleast_1d(axes), specs):
        for j, (cs, colr) in enumerate(zip(cases, (BLUE, ORANGE))):
            v = [float(df[(df.group == g) & (df.case == cs)][col].iloc[0]) for g in groups]
            ax.bar(np.arange(len(groups)) + (j - 0.5) * w, v, w, color=colr, label=f"{cs} case")
        ax.set_xticks(np.arange(len(groups)), [g.capitalize() for g in groups])
        ax.set_ylabel(yl)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    np.atleast_1d(axes)[0].legend(frameon=False, fontsize=8.5)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(OUT, f"{name}.png"))
    plt.close(fig)


def main():
    # ---------------------------------------------------------------- baseline
    r = simulate(BASE, SC)
    k, d2 = r.kpi, day2(r)
    run = r.series["frac"] > 0.05
    i_pk = int(np.argmax(r.series["Wnet"][r.t <= 24.0]))
    hh = r.series["clock"][i_pk]
    T_hot = float(np.mean(r.series["T_top"][run & (r.t <= 24.0)]))
    carnot = 1 - (BASE.Tc + K) / (BASE.Te + K)
    lines = [
        f"Scenario: {SC.label}, tank {SC.T_tank0} C at sunrise; daylight {SC.daylight:.2f} h, sunrise {SC.sunrise:.2f} solar time",
        f"Air {SC.T_amb_min:.1f} to {SC.T_amb_max:.1f} C, clearness {SC.clearness}",
        f"Config: {BASE}",
        f"Beam on aperture       {k['E_incident_Wh']/1000:.1f} kWh",
        f"Collector heat         {k['E_collector_Wh']/1000:.1f} kWh  (eta_col {100*k['eta_collector']:.1f} %)",
        f"Heat to evaporator     {k['E_evaporator_Wh']/1000:.1f} kWh",
        f"Tank loss              {k['E_loss_Wh']/1000:.2f} kWh",
        f"Stored in tank (dU)    {k['dU_tank_Wh']/1000:.2f} kWh",
        f"Turbine / pump work    {k['W_turbine_Wh']/1000:.3f} / {k['W_pump_Wh']/1000:.3f} kWh  (pump {100*k['W_pump_Wh']/k['W_turbine_Wh']:.1f} % of turbine)",
        f"Net work               {k['W_net_Wh']/1000:.3f} kWh  (24 h average {k['W_net_Wh']/24:.1f} W)",
        f"Condenser heat         {k['Q_condenser_Wh']/1000:.2f} kWh  ({100*k['Q_condenser_Wh']/k['E_evaporator_Wh']:.1f} % of heat in)",
        f"Peak net power         {k['peak_W_net']:.1f} W at {int(hh):02d}:{int(round((hh % 1) * 60)) % 60:02d} solar time",
        f"Cycle efficiency       {100*k['eta_cycle']:.2f} %   Carnot(Te {BASE.Te}, Tc {BASE.Tc}) {100*carnot:.1f} %   ratio {k['eta_cycle']/carnot:.2f}",
        f"Solar to work          {100*k['eta_daily']:.2f} %   second-law {100*k['eta_II']:.1f} %",
        f"Run hours              {k['run_hours']:.2f} h, after sunset {k['night_run_hours']:.2f} h, work after sunset {k['W_after_sunset_Wh']:.0f} Wh",
        f"Tank range             {k['Ts_min']:.1f} to {k['Ts_max']:.1f} C (defocus {BASE.T_max} C), mean tank while running {T_hot:.1f} C",
        f"Exit quality min       {k['x4_min']:.4f};  Pe max {k['Pe_max']:.0f} kPa;  condenser floating {k['float_hours']:.2f} h",
        f"R-134a circulated      {k['mass_kg']*3600:.0f} kg  (kpi mass_kg is scaled by 1/3600 in plant.totals)",
        f"Residuals              tank {r.balance['resid_tank_Wh']:.2e} Wh, cycle {r.balance['resid_cycle_Wh']:.2e} Wh, UA {r.balance['UA']:.3f} W/K",
        f"Survive 24 h           passed={r.survive['passed']}, start {r.survive['start_h']:.2f} h, fails at {r.survive['fail_h']:.2f} h after sunrise",
        f"Day 2                  net work {d2['W_net_day2_Wh']:.0f} Wh, run {d2['run_hours_day2']:.2f} h",
        f"Engineer (10 layers), same design: {simulate(ENG, SC).kpi['W_net_Wh']:.0f} Wh",
    ]
    with open(os.path.join(OUT, "baseline.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))

    # ---------------------------------------------------------------- 1 Te set point
    def inv1(Te):
        c = cy.solve_cycle(Te, 30.0, 0.0, 0.8, 0.7)
        out = dict(eta_steady=100 * c.eta_th, carnot=100 * (1 - (30 + K) / (Te + K)), x4=c.x4 if c.x4 is not None else 1.0)
        kk = kpi(replace(BASE, Te=Te, T_start=Te + 7.0))
        out.update({n: kk[n] for n in ("W_net_Wh", "W_net_day2_Wh", "eta_cycle_pct", "run_hours", "night_run_hours", "Ts_max")})
        return out
    d1 = sweep("inv1_evaporating_temperature", np.arange(45.0, 88.0, 3.0), inv1)
    panels("inv1_evaporating_temperature", d1, "Evaporating temperature set point [C]",
           [("Efficiency [%]", [("eta_steady", "Cycle (Tc 30 C)", BLUE), ("carnot", "Carnot limit", ORANGE)]),
            ("Net work [Wh]", [("W_net_Wh", "Day 1 (scored)", BLUE), ("W_net_day2_Wh", "Day 2", AQUA)]),
            ("Run time [h]", [("run_hours", "Day 1", BLUE), ("night_run_hours", "After sunset", ORANGE)])],
           "1. Evaporating temperature (start = Te + 7 K)", vline=75)

    # ---------------------------------------------------------------- 2 season and case
    rows = []
    for s in SEASONS:
        for cs in CASES:
            sc = Scenario(s, cs, 40.0)
            kk = kpi(BASE, sc)
            rows.append(dict(group=s, case=cs, T_amb_min=sc.T_amb_min, T_amb_max=sc.T_amb_max, daylight=sc.daylight,
                             clearness=sc.clearness, **{n: kk[n] for n in ("E_incident_Wh", "W_net_Wh", "W_net_day2_Wh",
                                                                            "eta_cycle_pct", "run_hours", "night_run_hours",
                                                                            "float_hours", "Ts_max", "survived")}))
    d2s = pd.DataFrame(rows)
    d2s["E_incident_kWh"] = d2s["E_incident_Wh"] / 1000
    d2s.to_csv(os.path.join(OUT, "inv2_season_case.csv"), index=False)
    bars("inv2_season_case", d2s, list(SEASONS), [("Beam on aperture [kWh]", "E_incident_kWh"),
                                                  ("Day-1 net work [Wh]", "W_net_Wh"),
                                                  ("Day-2 net work [Wh]", "W_net_day2_Wh")],
         "2. Season and weather case (baseline design, tank 40 C at sunrise)")

    # ---------------------------------------------------------------- 3 tank volume
    d3 = sweep("inv3_tank_volume", np.arange(100.0, 2001.0, 100.0),
               lambda V: {n: v for n, v in kpi(replace(BASE, tank_L=V)).items()
                          if n in ("W_net_Wh", "W_net_day2_Wh", "run_hours", "night_run_hours", "Ts_max", "defocus_hours", "E_loss_kWh")})
    panels("inv3_tank_volume", d3, "Tank volume [L]",
           [("Net work [Wh]", [("W_net_Wh", "Day 1 (scored)", BLUE), ("W_net_day2_Wh", "Day 2", AQUA)]),
            ("Run time [h]", [("run_hours", "Day 1", BLUE), ("night_run_hours", "After sunset", ORANGE)]),
            ("Peak tank temperature [C]", [("Ts_max", "Tank", BLUE)])],
           "3. Storage tank volume", vline=500)

    # ---------------------------------------------------------------- 4 tracking vs fixed tilt (Engineer)
    def inv4(tilt):
        out = {}
        for s in ("summer", "winter"):
            sc = Scenario(s, "best", 40.0)
            kk = kpi(replace(ENG, tracking=False, tilt=tilt), sc)
            out[f"W_{s}"] = kk["W_net_Wh"]
            out[f"W2_{s}"] = kk["W_net_day2_Wh"]
            out[f"E_{s}"] = kk["E_incident_Wh"] / 1000
        return out
    d4 = sweep("inv4_tracking_tilt", np.arange(0.0, 81.0, 10.0), inv4)
    trk = {s: kpi(ENG, Scenario(s, "best", 40.0)) for s in ("summer", "winter")}
    for s in trk:
        d4[f"W_{s}_tracking"] = trk[s]["W_net_Wh"]
        d4[f"E_{s}_tracking"] = trk[s]["E_incident_Wh"] / 1000
        d4[f"W2_{s}_tracking"] = trk[s]["W_net_day2_Wh"]
    d4.to_csv(os.path.join(OUT, "inv4_tracking_tilt.csv"), index=False)
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 3.4), dpi=150)
    for ax, pre, yl in zip(axes, ("E", "W", "W2"), ("Beam on aperture [kWh]", "Day-1 net work [Wh]", "Day-2 net work [Wh]")):
        for s, colr in (("summer", ORANGE), ("winter", BLUE)):
            ax.plot(d4["x"], d4[f"{pre}_{s}"], color=colr, lw=2, marker="o", ms=4, mec="white", label=f"{s.capitalize()}, fixed")
            ax.axhline(d4[f"{pre}_{s}_tracking"].iloc[0], color=colr, lw=1.5, ls="--", label=f"{s.capitalize()}, tracking")
        ax.set_xlabel("Fixed tilt [deg]")
        ax.set_ylabel(yl)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    axes[1].legend(frameon=False, fontsize=8, loc="center right")
    fig.suptitle("4. Sun tracking against a fixed south-facing tilt (Engineer, best case)", x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(OUT, "inv4_tracking_tilt.png"))
    plt.close(fig)

    # ---------------------------------------------------------------- 5 pump power
    d5 = sweep("inv5_pump_power", np.arange(5.0, 101.0, 5.0),
               lambda P: {n: v for n, v in kpi(replace(BASE, pump_W=P)).items()
                          if n in ("W_net_Wh", "W_net_day2_Wh", "run_hours", "night_run_hours", "peak_W_net", "Ts_max", "defocus_hours")})
    panels("inv5_pump_power", d5, "Pump input power at full flow [W]",
           [("Net work [Wh]", [("W_net_Wh", "Day 1 (scored)", BLUE), ("W_net_day2_Wh", "Day 2", AQUA)]),
            ("Run time [h]", [("run_hours", "Day 1", BLUE), ("night_run_hours", "After sunset", ORANGE)]),
            ("Peak net power [W]", [("peak_W_net", "Peak", BLUE)])],
           "5. Pump power", vline=30)

    # ---------------------------------------------------------------- 6 turbine efficiency and superheat (Engineer)
    d6a = sweep("inv6_turbine_efficiency", np.round(np.arange(0.55, 0.901, 0.05), 2),
                lambda e: {n: v for n, v in kpi(replace(ENG, eta_t=e)).items() if n in ("W_net_Wh", "eta_cycle_pct", "x4_min")})
    d6b = sweep("inv6_superheat", np.arange(0.0, 12.1, 1.5),
                lambda sh: {n: v for n, v in kpi(replace(ENG, superheat=sh, T_start=82.0 + sh)).items()
                            if n in ("W_net_Wh", "eta_cycle_pct", "x4_min", "run_hours", "night_run_hours")})
    fig, axes = plt.subplots(1, 4, figsize=(15.5, 3.4), dpi=150)
    for ax, df, col, yl, xl in ((axes[0], d6a, "W_net_Wh", "Day-1 net work [Wh]", "Turbine isentropic efficiency [-]"),
                                (axes[1], d6a, "x4_min", "Min. turbine exit quality [-]", "Turbine isentropic efficiency [-]"),
                                (axes[2], d6b, "W_net_Wh", "Day-1 net work [Wh]", "Superheat [K] (start = 82 C + SH)"),
                                (axes[3], d6b, "x4_min", "Min. turbine exit quality [-]", "Superheat [K] (start = 82 C + SH)")):
        ax.plot(df["x"], df[col], color=BLUE, lw=2, marker="o", ms=4, mec="white")
        ax.set_xlabel(xl)
        ax.set_ylabel(yl)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    fig.suptitle("6. Turbine efficiency and superheat (Engineer, Te 75 C)", x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(OUT, "inv6_turbine_superheat.png"))
    plt.close(fig)

    # ---------------------------------------------------------------- 7 collector area
    d7 = sweep("inv7_collector_area", np.arange(2.0, 20.1, 1.0),
               lambda A: {n: v for n, v in kpi(replace(BASE, area=A)).items()
                          if n in ("W_net_Wh", "W_net_day2_Wh", "eta_daily_pct", "run_hours", "night_run_hours", "Ts_max", "defocus_hours")})
    panels("inv7_collector_area", d7, "Collector area [m$^2$]",
           [("Net work [Wh]", [("W_net_Wh", "Day 1 (scored)", BLUE), ("W_net_day2_Wh", "Day 2", AQUA)]),
            ("Solar to work [%]", [("eta_daily_pct", "Day 1", BLUE)]),
            ("Hours [h]", [("night_run_hours", "Run after sunset", ORANGE), ("defocus_hours", "Defocused", RED)])],
           "7. Collector area", vline=8)

    # ---------------------------------------------------------------- 8 stratification and insulation
    def inv8(cm):
        u = kpi(Uniform(**{**ENG.__dict__, "ins_cm": cm}))
        s = kpi(replace(ENG, ins_cm=cm))
        return dict(W_uniform=u["W_net_Wh"], W_strat=s["W_net_Wh"], W2_uniform=u["W_net_day2_Wh"], W2_strat=s["W_net_day2_Wh"],
                    loss_uniform=u["E_loss_kWh"], loss_strat=s["E_loss_kWh"],
                    night_uniform=u["night_run_hours"], night_strat=s["night_run_hours"])
    d8 = sweep("inv8_stratification_insulation", [0.5, 1, 2, 3, 5, 7.5, 10, 15, 20], inv8)
    panels("inv8_stratification_insulation", d8, "Insulation thickness [cm]",
           [("Day-1 net work [Wh]", [("W_uniform", "Uniform (1 layer)", BLUE), ("W_strat", "Stratified (10 layers)", ORANGE)]),
            ("Tank heat loss, day 1 [kWh]", [("loss_uniform", "Uniform", BLUE), ("loss_strat", "Stratified", ORANGE)]),
            ("Run after sunset [h]", [("night_uniform", "Uniform", BLUE), ("night_strat", "Stratified", ORANGE)])],
           "8. Stratification and insulation (same design and efficiencies)", vline=5)

    # ---------------------------------------------------------------- 9 equipment failures
    # One failure on day 1, middle of each kind's random range; 48 h run, score = net work over the run.
    dl = SC.daylight
    specs = {k: (k, ("start" if f["when"] == "run" else "clock"), 0,
                 (1.75 if f["when"] == "run" else 0.5 * (1.5 + max(1.5, dl - 0.5 * sum(f["dur"]) - 0.5)) if f["when"] == "day"
                  else dl + 1.75), 0.5 * sum(f["dur"]))
             for k, f in FAULTS.items()}
    rows = []
    for V in (500.0,):
        c = replace(BASE, tank_L=V)
        base = simulate(c, SC).kpi_run["W_net_Wh"]
        for k, spec in specs.items():
            r = simulate(c, replace(SC, fail=k, faults=(spec,)))
            got = r.kpi_run["W_net_Wh"]
            w = r.windows[0] if r.windows else (k, float("nan"), float("nan"))
            rows.append(dict(group=k, case=f"{V:.0f} L", title=FAULTS[k]["title"], t0_h=w[1], t1_h=w[2],
                             no_fail_Wh=base, got_Wh=got, lost_Wh=base - got, lost_pct=100 * (base - got) / base,
                             recovered=bool(r.recovery and r.recovery["recovered"]),
                             delay_h=r.recovery["delay_h"] if r.recovery else float("nan")))
    d9 = pd.DataFrame(rows)
    d9.to_csv(os.path.join(OUT, "inv9_equipment_failures.csv"), index=False)
    fig, ax = plt.subplots(figsize=(9.5, 3.6), dpi=150)
    kinds = list(FAULTS)
    w = 0.38
    v = [float(d9[d9.group == g]["lost_pct"].iloc[0]) for g in kinds]
    bb = ax.bar(np.arange(len(kinds)), v, 0.55, color=[RED if x > 15 else ORANGE if x > 5 else BLUE for x in v])
    ax.bar_label(bb, fmt="%.1f %%", fontsize=8, padding=2)
    ax.set_xticks(np.arange(len(kinds)), [FAULTS[g]["title"].replace(" ", "\n", 2) for g in kinds], fontsize=8)
    ax.set_ylabel("Net work lost over 48 h [%]")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylim(0, max(v) * 1.18)
    fig.suptitle("9. Cost of one equipment failure on day 1 (baseline design, summer best case, 48 h run)", x=0.01, ha="left", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(os.path.join(OUT, "inv9_equipment_failures.png"))
    plt.close(fig)

    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    for name, df in (("1", d1), ("2", d2s), ("3", d3), ("4", d4), ("5", d5), ("6a", d6a), ("6b", d6b), ("7", d7), ("8", d8), ("9", d9)):
        print(f"\n=== study {name}\n", df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
