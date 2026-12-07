"""
Game layer: modes, scoring, controls by difficulty, feasible random scenarios,
input checks (instant) and outcome checks (after Run), and before/after summaries.
"""
from __future__ import annotations

import math
import random
from dataclasses import replace, fields
from typing import Dict, List, Optional, Tuple

from .plant import (PlantConfig, PlantResult, simulate, basic_lock, PINCH, COND_APPROACH, MIN_LIFT, TE_MAX, INSULATION_LEVELS,
                    PINCH_FAIL, COND_APPROACH_FAIL, FAULT_KINDS, _r1)
from .scenarios import Scenario, random_scenario, BASIC_EFF

W_MIN_EFF = 300.0          # Wh: minimum daily net work for the efficiency mode

MODES = {
    "efficiency": dict(title="Highest Thermal Efficiency", unit="%",
                       goal=f"Reach the highest cycle thermal efficiency (net work / heat into the evaporator) "
                            f"while producing at least {W_MIN_EFF:.0f} Wh of net work over the day."),
    "output": dict(title="Max Total Output", unit="kWh",
                   goal="Produce as much net work as possible over the day (sunrise to the next sunrise)."),
    "survive": dict(title="Survive 24 h", unit="kWh",
                    goal="Once the plant starts, keep the net power positive for the next 24 hours, through the night "
                         "and into the next morning. Among runs that survive, more net work scores higher."),
}

# --------------------------------------------------------------------------
# v3: Equipment Failure modes (one per failure kind, grouped under one card, plus Random)
# --------------------------------------------------------------------------
FAULTS = {
    "pump": dict(device="Pump", title="Pump trip", when="run", dur=(3.0, 7.0),
                 what="The refrigerant pump motor trips. Nothing circulates, so the turbine stops; the tank keeps the heat it has and keeps collecting."),
    "collector": dict(device="Collector", title="Sun tracker loses power", when="day", dur=(3.0, 6.0),
                      what="The tracker motor loses power and the collector freezes at its last angle. As the sun moves on, less of the beam hits the aperture. A fixed-tilt collector has no tracker to lose."),
    "charging": dict(device="Storage tank", title="Tank charging line blocked", when="day", dur=(2.0, 5.0),
                     what="The collector loop is blocked. The collector still absorbs sunlight, but none of its heat reaches the tank."),
    "evaporator": dict(device="Evaporator", title="Evaporator circulator on backup", when="run", dur=(3.0, 7.0),
                       what=f"The hot-water circulator through the evaporator drops to backup flow, so the evaporator needs a {PINCH_FAIL:.0f} K pinch instead of {PINCH:.0f} K: the tank must be hotter to boil the refrigerant."),
    "turbine": dict(device="Turbine", title="Turbine trip", when="run", dur=(2.0, 6.0),
                    what="The turbine trip valve closes and the vapour goes through the bypass throttle. The pump keeps circulating, so the tank is still drained and the pump still uses power, but no work comes out."),
    "condenser": dict(device="Condenser", title="Condenser fan loses power", when="run", dur=(3.0, 7.0),
                      what=f"Natural convection only: the condenser must run {COND_APPROACH_FAIL:.0f} K above the air instead of {COND_APPROACH:.0f} K. A higher back pressure means less work per kg, or no run at all when the lift gets too small."),
    "outage": dict(device="Whole plant", title="Night power outage", when="night", dur=(4.0, 9.0),
                   what="The plant loses power at night: the pump, condenser fan and tracker stop, so the heat stored in the tank cannot be turned into work until power returns."),
}
FAIL_RANDOM_N = 3
FAIL_HOURS = {"single": 48.0, "random": 72.0}
FAILURE_CARD = dict(title="Equipment Failure",
                    text="Something breaks: a pump trip, a frozen tracker, a blocked charging line, a turbine or condenser fault, "
                         "or a night power outage. Design a plant that rides through it. Basic shows the failure in the briefing; "
                         "Engineer keeps it hidden until after the run.")


def _fail_goal(H: float) -> str:
    return (f"Keep the plant producing through the failure. The score is the net work over the whole {H:.0f} h run, "
            "and the plant must be making power again after the last failure clears.")


for _k in FAULT_KINDS:
    MODES["fail_" + _k] = dict(title=f"Failure: {FAULTS[_k]['title']}", short=FAULTS[_k]["title"], group="failure", fail=_k, unit="kWh",
                               goal=f"{FAULTS[_k]['what']} It strikes on day 1. {_fail_goal(FAIL_HOURS['single'])}")
MODES["fail_random"] = dict(title="Failure: Random breakdowns", short="Random breakdowns (3 days)", group="failure", fail="random", unit="kWh",
                            goal=f"{FAIL_RANDOM_N} different equipment failures strike at random times over three days, one per day. "
                                 f"{_fail_goal(FAIL_HOURS['random'])}")


def is_fail_mode(mode: Optional[str]) -> bool:
    return bool(mode and mode in MODES and MODES[mode].get("group") == "failure")


def draw_faults(kind: str, sc: Scenario, rng: random.Random) -> tuple:
    """Failure specs (kind, anchor, day, offset_h, duration_h); 'random' = FAIL_RANDOM_N kinds, one per day."""
    dl = sc.daylight

    def one(k, day):
        f = FAULTS[k]
        dur = _r1(f["dur"][0] + rng.random() * (f["dur"][1] - f["dur"][0]))
        if f["when"] == "run":
            return (k, "start", day, _r1(0.5 + rng.random() * 2.5), dur)
        lo, hi = (1.5, max(1.5, dl - dur - 0.5)) if f["when"] == "day" else (dl + 0.5, dl + 3.0)
        return (k, "clock", day, _r1(lo + rng.random() * (hi - lo)), dur)

    if kind != "random":
        return (one(kind, 0),)
    pool = list(FAULT_KINDS)
    return tuple(one(pool.pop(int(rng.random() * len(pool))), d) for d in range(FAIL_RANDOM_N))


def with_failures(sc: Scenario, mode: str, rng: random.Random) -> Scenario:
    kind = MODES[mode]["fail"]
    hours = FAIL_HOURS["random" if kind == "random" else "single"]
    return replace(sc, fail=kind, hours=hours, faults=draw_faults(kind, sc, rng))


def clock_of(sc: Scenario, th: float) -> str:
    """'day 2 13:05' for th hours after the first sunrise."""
    v = ((sc.sunrise + th) % 24.0 + 24.0) % 24.0
    hh, mm = int(v), int(math.floor((v - int(v)) * 60.0 + 0.5))
    if mm == 60:
        hh, mm = (hh + 1) % 24, 0
    return f"day {int((sc.sunrise + th) // 24) + 1} {hh:02d}:{mm:02d}"


def fault_list(r: PlantResult) -> List[Tuple[str, str, str, str]]:
    """(title, when, what, kind) for each resolved failure of a run."""
    out = []
    for k, t0, t1 in r.windows:
        a, b = clock_of(r.scenario, t0), clock_of(r.scenario, t1)
        if a.split(" ")[:2] == b.split(" ")[:2]:
            b = b.split(" ", 2)[2]
        out.append((FAULTS[k]["title"], f"{a} to {b} solar time ({t1 - t0:.1f} h)", FAULTS[k]["what"], k))
    return out


def failure_cost(r: PlantResult) -> dict:
    """The same design and day without the failures: what the failures cost."""
    b = simulate(r.config, replace(r.scenario, faults=()))
    base, got = b.kpi_run["W_net_Wh"], r.kpi_run["W_net_Wh"]
    return dict(base_Wh=base, got_Wh=got, lost_Wh=base - got, lost_frac=(base - got) / base if base > 0 else 0.0)

# (name, label, min, max, step, group); Engineer-only controls are flagged
CONTROLS = [
    ("area", "Collector area [m^2]", 2.0, 20.0, 0.5, "Collector", False),
    ("T_max", "Collector defocus temperature [C]", 80.0, 99.0, 0.5, "Collector", False),
    ("tracking", "Sun tracking", None, None, None, "Collector", True),
    ("tilt", "Fixed tilt from horizontal [deg]", 0.0, 80.0, 1.0, "Collector", True),
    ("eta0", "Optical efficiency [-]", None, None, 0.005, "Collector", True),
    ("tank_L", "Tank volume [L]", 100.0, 2000.0, 50.0, "Storage tank", False),
    ("insulation", "Insulation level", None, None, None, "Storage tank", False),
    ("ins_cm", "Insulation thickness [cm]", 0.5, 20.0, 0.5, "Storage tank", True),
    ("Te", "Evaporating temperature [C]", 40.0, 95.0, 0.5, "Power cycle", False),
    ("Tc", "Condensing temperature [C]", 10.0, 50.0, 0.5, "Power cycle", False),
    ("superheat", "Superheat [K]", 0.0, 15.0, 0.5, "Power cycle", True),
    ("T_start", "Plant start temperature (tank top) [C]", 45.0, 99.0, 0.5, "Power cycle", False),
    ("pump_W", "Pump input power at full flow [W]", 5.0, 100.0, 1.0, "Power cycle", False),
    ("eta_t", "Turbine isentropic efficiency [-]", None, None, 0.005, "Power cycle", True),
    ("eta_p", "Pump isentropic efficiency [-]", None, None, 0.005, "Power cycle", True),
]


def controls_for(difficulty: str, sc: Scenario) -> List[tuple]:
    """Controls visible in this difficulty, with scenario-specific limits filled in."""
    out = []
    for name, label, lo, hi, step, group, eng in CONTROLS:
        if difficulty == "basic" and (eng or name == "ins_cm"):
            continue
        if difficulty == "engineer" and name == "insulation":
            continue
        if name in ("eta0", "eta_t", "eta_p"):
            lim = sc.limit(name) or (BASIC_EFF[name], BASIC_EFF[name])
            lo, hi = lim
        out.append((name, label, lo, hi, step, group))
    return out


def default_config(difficulty: str, sc: Scenario) -> PlantConfig:
    c = PlantConfig(difficulty=difficulty)
    if difficulty == "engineer":
        mids = {n: round(0.5 * (lo + hi), 3) for n, lo, hi in sc.limits}
        c = replace(c, **mids)
    tc = max(c.Tc, math.ceil(sc.T_amb_min + COND_APPROACH + 1.0))
    return basic_lock(replace(c, Tc=float(tc)))


def clamp_config(c: PlantConfig, sc: Scenario) -> PlantConfig:
    """Keep efficiencies inside the scenario limits (Engineer) or fixed (Basic)."""
    if c.difficulty == "basic":
        return basic_lock(c)
    ch = {}
    for n, lo, hi in sc.limits:
        v = getattr(c, n)
        ch[n] = min(max(v, lo), hi)
    return replace(c, **ch)


# --------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------
def score(mode: str, r: PlantResult) -> dict:
    k, s = r.kpi, r.survive
    if is_fail_mode(mode):
        kr, rc, fc, H = r.kpi_run, r.recovery, failure_cost(r), r.scenario.hours
        ok = bool(kr["W_net_Wh"] > 0 and rc and rc["recovered"])
        val = kr["W_net_Wh"] / 1000.0 if ok else 0.0
        cost = (f" The failure{'s' if len(r.windows) > 1 else ''} cost {fc['lost_Wh']/1000:.3f} kWh ({fc['lost_frac']*100:.0f} % of the "
                f"{fc['base_Wh']/1000:.3f} kWh this design makes with no failure).") if fc["base_Wh"] > 0 else ""
        if ok:
            msg = (f"Rode it out: {val:.3f} kWh of net work over {H:.0f} h, making power again {rc['delay_h']:.1f} h after the last "
                   f"failure cleared.{cost}")
        elif not kr["W_net_Wh"] > 0:
            msg = f"No positive net work over the {H:.0f} h run.{cost}"
        else:
            msg = (f"The plant never made power again after the last failure cleared "
                   f"({clock_of(r.scenario, rc['last_end_h']) if rc else ''}).{cost}")
        return dict(mode=mode, passed=ok, score=val, unit=MODES[mode]["unit"], message=msg, cost=fc)
    if mode == "efficiency":
        ok = bool(k["W_net_Wh"] >= W_MIN_EFF)
        val = k["eta_cycle"] * 100.0 if ok else 0.0
        msg = (f"Cycle efficiency {k['eta_cycle']*100:.2f} % with {k['W_net_Wh']:.0f} Wh of net work."
               if ok else f"Only {k['W_net_Wh']:.0f} Wh of net work: at least {W_MIN_EFF:.0f} Wh is needed for the efficiency to count.")
    elif mode == "output":
        ok = bool(k["W_net_Wh"] > 0)
        val = k["W_net_Wh"] / 1000.0 if ok else 0.0
        msg = f"{k['W_net_Wh']/1000:.3f} kWh of net work over the day."
    else:
        ok = bool(s["passed"])
        val = s["w_W_net_Wh"] / 1000.0 if ok else 0.0
        if ok:
            msg = f"Survived: positive net power for 24 h from start-up at hour {s['start_h']:.1f}; {val:.3f} kWh."
        elif math.isnan(s["start_h"]):
            msg = "The plant never started, so it could not survive."
        else:
            msg = f"Net power dropped to zero {s['fail_h'] - s['start_h']:.1f} h after start-up."
    return dict(mode=mode, passed=ok, score=val, unit=MODES[mode]["unit"], message=msg)


def headline(r: PlantResult) -> dict:
    """The system parameters shown on the scoreboard (failure modes: over the whole run)."""
    k = r.kpi_run if r.windows else r.kpi
    return dict(peak_W=k["peak_W_net"], total_kWh=k["W_net_Wh"] / 1000.0,
                heat_in_kWh=k["E_collector_Wh"] / 1000.0, heat_lost_kWh=k["E_loss_Wh"] / 1000.0,
                net_heat_kWh=(k["E_collector_Wh"] - k["E_loss_Wh"]) / 1000.0,
                after_sunset_h=k["night_run_hours"], after_sunset_kWh=k["W_after_sunset_Wh"] / 1000.0,
                eta_cycle=k["eta_cycle"], eta_collector=k["eta_collector"], eta_daily=k["eta_daily"],
                eta_II=k["eta_II"])


# --------------------------------------------------------------------------
# feasible random scenarios
# --------------------------------------------------------------------------
def _reference(mode: str, difficulty: str, sc: Scenario) -> List[PlantConfig]:
    base = default_config(difficulty, sc)
    top = {n: hi for n, lo, hi in sc.limits}
    ins = dict(insulation="good") if difficulty == "basic" else dict(ins_cm=20.0)
    tc = float(math.ceil(sc.T_amb_min + COND_APPROACH + 1.0))
    if is_fail_mode(mode):
        return [replace(base, area=20.0, tank_L=1200.0, Te=60.0, Tc=tc, T_start=66.0, pump_W=15.0, T_max=97.0, **ins, **top),
                replace(base, area=20.0, tank_L=600.0, Te=70.0, Tc=tc, T_start=76.0, pump_W=30.0, T_max=97.0, **ins, **top)]
    if mode == "survive":
        return [replace(base, area=20.0, tank_L=2000.0, Te=te, Tc=tc, T_start=te + PINCH + 1.0,
                        pump_W=p, T_max=97.0, **ins, **top)
                for te, p in ((55.0, 8.0), (50.0, 6.0), (60.0, 10.0))]
    return [replace(base, area=20.0, tank_L=300.0, Te=70.0, Tc=tc, T_start=76.0, pump_W=40.0, **ins, **top)]


def feasible(mode: str, difficulty: str, sc: Scenario) -> bool:
    for c in _reference(mode, difficulty, sc):
        if score(mode, simulate(c, sc))["passed"]:
            return True
    return False


def new_scenario(mode: Optional[str], difficulty: str, rng: Optional[random.Random] = None,
                 tries: int = 40) -> Scenario:
    rng = rng or random.Random()
    for _ in range(tries):
        sc = random_scenario(difficulty, rng)
        if is_fail_mode(mode):
            sc = with_failures(sc, mode, rng)
        if mode is None or feasible(mode, difficulty, sc):
            return sc
    raise RuntimeError("No feasible scenario found")


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------
def input_problems(c: PlantConfig, sc: Scenario) -> List[dict]:
    """Physically impossible settings, caught before running (shown at once with Undo)."""
    p = []
    lift_need = c.Te - c.Tc
    if c.Tc < sc.T_amb_min + COND_APPROACH:
        p.append(dict(field="Tc", title="Condenser colder than the air",
                      what=f"A condensing temperature of {c.Tc:.1f} C is below the coldest air of the day plus {COND_APPROACH:.0f} K "
                           f"({sc.T_amb_min + COND_APPROACH:.1f} C). Heat cannot flow from the condenser into warmer air.",
                      impact="The condenser could never reject heat, so the vapour would not condense and the cycle would stop."))
    if lift_need < MIN_LIFT:
        p.append(dict(field="Te", title="Temperature lift too small",
                      what=f"The evaporating temperature ({c.Te:.1f} C) is only {lift_need:.1f} K above the condensing temperature; "
                           f"the turbine needs at least {MIN_LIFT:.0f} K.",
                      impact="There is almost no pressure difference across the turbine, so it cannot produce work."))
    need = c.Te + c.superheat + PINCH
    if c.T_start < need:
        p.append(dict(field="T_start", title="Evaporator hotter than the tank",
                      what=f"The plant would start with the tank at {c.T_start:.1f} C, but boiling at {c.Te:.1f} C"
                           + (f" with {c.superheat:.1f} K of superheat" if c.superheat > 0 else "")
                           + f" needs water at {need:.1f} C or more (5 K pinch).",
                      impact="Heat cannot flow from colder water into hotter refrigerant: the evaporator would not boil the fluid."))
    if c.T_start >= c.T_max - 0.5:
        p.append(dict(field="T_start", title="Start temperature above the collector limit",
                      what=f"The collector defocuses at {c.T_max:.1f} C, so the tank can never reach the {c.T_start:.1f} C start temperature.",
                      impact="The plant would never start."))
    if c.Te > TE_MAX:
        p.append(dict(field="Te", title="Too close to the critical point",
                      what=f"R-134a becomes supercritical at 101 C; boiling above {TE_MAX:.0f} C is not allowed.",
                      impact="The evaporator could not produce a two-phase boiling process."))
    return p


def outcome_problems(r: PlantResult, mode: Optional[str] = None) -> List[dict]:
    """Physically unrealistic or failed outcomes found after a run (pop-up with Undo).
    Failure modes judge the whole run, not only day 1."""
    multi = bool(r.windows)
    k, c = (r.kpi_run if multi else r.kpi), r.config
    p = []
    if c.pump_on and k["run_hours"] < 0.1:
        p.append(dict(title="Tank never got hot enough",
                      what=f"The top of the tank peaked at {k['Ts_max']:.1f} C, below the {c.T_start:.1f} C start temperature"
                           + (f" (over all {r.scenario.hours:.0f} h)." if multi else "."),
                      impact="The plant never started: no flow, no work. Add collector area, use a smaller tank or lower the start and evaporating temperatures."))
    elif c.pump_on and k["W_net_Wh"] <= 0:
        p.append(dict(title="Net work is not positive",
                      what=f"The pump used {k['W_pump_Wh']:.0f} Wh and the turbine produced {k['W_turbine_Wh']:.0f} Wh.",
                      impact="The plant consumes more work than it makes. Open the turbine valve, raise the evaporating temperature or lower the condensing temperature."))
    return p


def outcome_warnings(r: PlantResult) -> List[Tuple[str, str]]:
    k, c, b = r.kpi, r.config, r.balance
    w = []
    if not c.valve_open and c.pump_on:
        w.append(("warning", "Turbine valve closed: the vapour goes through the bypass throttle and no work is produced."))
    if k["run_hours"] >= 0.1 and k["x4_min"] < 0.88:
        w.append(("warning", f"Turbine exit quality fell to {k['x4_min']:.3f}. Below about 0.88 droplets erode the blades; superheat dries the exhaust."))
    if k["defocus_hours"] > 0.1:
        w.append(("warning", f"The tank reached the defocus temperature for {k['defocus_hours']:.1f} h: sunlight was thrown away."))
    if k["float_hours"] > 0.1:
        w.append(("warning", f"For {k['float_hours']:.1f} h the air was too warm for the condenser set point; the condenser floated up to air + 3 K."))
    if k["night_run_hours"] > 0.2:
        w.append(("success", f"The plant ran {k['night_run_hours']:.1f} h after sunset on stored heat ({k['W_after_sunset_Wh']:.0f} Wh)."))
    if r.windows and not c.tracking and any(w[0] == "collector" for w in r.windows):
        w.append(("info", "The tracker failure did nothing: a fixed-tilt collector has no tracker to lose."))
    if r.recovery and r.recovery["recovered"]:
        w.append(("success", f"Back to making power {r.recovery['delay_h']:.1f} h after the last failure cleared."))
    if b["resid_tank_rel"] < 1e-4 and b["resid_cycle_rel"] < 1e-6:
        w.append(("success", f"Energy is conserved: tank residual {b['resid_tank_rel']:.1e}, cycle residual {b['resid_cycle_rel']:.1e}."))
    return w


# --------------------------------------------------------------------------
# before / after summaries
# --------------------------------------------------------------------------
DEVICE_ROWS = [
    ("Collector", [("E_collector_Wh", "Heat collected", "Wh"), ("eta_collector", "Collector efficiency", "%")]),
    ("Storage tank", [("Ts_max", "Peak tank temperature", "C"), ("E_loss_Wh", "Heat lost to the air", "Wh")]),
    ("Evaporator", [("E_evaporator_Wh", "Heat into the cycle", "Wh"), ("Pe_max", "Boiler pressure", "kPa")]),
    ("Turbine", [("W_turbine_Wh", "Turbine work", "Wh"), ("x4_min", "Lowest exit quality", "-")]),
    ("Condenser", [("Q_condenser_Wh", "Heat rejected", "Wh"), ("float_hours", "Hours floating above set point", "h")]),
    ("Pump", [("W_pump_Wh", "Pump work", "Wh"), ("mass_kg", "Fluid circulated", "kg")]),
    ("Whole plant", [("W_net_Wh", "Net work", "Wh"), ("eta_cycle", "Cycle efficiency", "%"),
                     ("run_hours", "Run time", "h"), ("night_run_hours", "Run time after sunset", "h")]),
]


def changed_settings(a: PlantConfig, b: PlantConfig) -> List[Tuple[str, object, object]]:
    return [(f.name, getattr(a, f.name), getattr(b, f.name)) for f in fields(PlantConfig)
            if getattr(a, f.name) != getattr(b, f.name)]


def _why(device: str, key: str, d: float, changes: Dict[str, Tuple]) -> str:
    """One-line physical explanation of a device change."""
    ch = set(changes)
    up = d > 0
    if device == "Collector":
        if "area" in ch: return "More aperture collects more sunlight." if up else "Less aperture collects less sunlight."
        if ch & {"tracking", "tilt"}: return "The aperture angle to the sun changed, so the beam on it changed."
        if "eta0" in ch: return "The optical efficiency scales the absorbed sunlight."
        if ch & {"tank_L", "T_start", "Te", "pump_W"}: return "Collector losses grow with its inlet temperature, which follows the tank."
        return "Follows the tank temperature."
    if device == "Storage tank":
        if ch & {"insulation", "ins_cm"}: return "Insulation sets UA, the loss per kelvin above ambient."
        if "tank_L" in ch: return "A larger tank warms more slowly and stores more; a smaller one runs hotter."
        return "The tank temperature is the balance of heat collected, drawn and lost."
    if device == "Evaporator":
        if "pump_W" in ch: return "Pump power sets the refrigerant flow, which sets the heat drawn."
        if ch & {"Te", "superheat"}: return "The boiling temperature sets the boiler pressure and the heat per kg."
        return "Heat drawn follows how long the plant runs."
    if device == "Turbine":
        if ch & {"Te", "Tc", "superheat", "eta_t"}: return "Work per kg depends on the pressure ratio, the inlet state and the isentropic efficiency."
        return "Turbine work follows the flow and the run time."
    if device == "Condenser":
        if "Tc" in ch: return "A colder condenser lowers the back pressure and rejects heat at a lower temperature."
        return "Heat rejected = heat in - net work (first law)."
    if device == "Pump":
        if ch & {"pump_W", "eta_p"}: return "Pump input power and efficiency set the flow and the pump work."
        return "Pump work follows the run time."
    return "Net work = turbine work - pump work; efficiency = net work / heat in."


def summary(before: PlantResult, after: PlantResult) -> List[dict]:
    changes = {n: (a, b) for n, a, b in changed_settings(before.config, after.config)}
    rows = []
    for dev, items in DEVICE_ROWS:
        for key, label, unit in items:
            kb = before.kpi_run if before.windows else before.kpi      # failure modes compare whole runs
            ka = after.kpi_run if after.windows else after.kpi
            a, b = kb[key], ka[key]
            if unit == "%":
                a, b = a * 100.0, b * 100.0
            d = (b - a) if (math.isfinite(a) and math.isfinite(b)) else float("nan")
            w = _why(dev, key, d if math.isfinite(d) else 0.0, changes)
            if key == "eta_collector" and math.isfinite(d) and d < 0 and "area" in changes and after.config.area > before.config.area:
                w = "A bigger collector heats the tank more, and a hotter collector loses more heat, so a smaller share of the sunlight is kept."
            rows.append(dict(device=dev, label=label, unit=unit, before=a, after=b, delta=d, why=w))
    return rows
