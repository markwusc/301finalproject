"""
Cutaway plant and animated T-s diagram for the Streamlit app (Version 4, same drawing as the website's Plant tab).

One Plotly figure holds the plant (top), the T-s diagram (bottom left) and a step card (bottom right):
  - every device is drawn as a cutaway: the absorber tube in the collector, the layers and ports of the tank, a
    shell-and-tube evaporator (refrigerant tube turning from liquid to boiling to vapour inside the hot-water shell,
    water flowing the other way), nozzle jets on the turbine rotor, a finned condenser coil with the fan blowing air
    across it, and the pump impeller;
  - a yellow parcel of R-134a travels around the loop while a dot traces the same process on the T-s diagram; the
    process being traced is bold, and the card explains what happens to T, P, h and s in that step;
  - "Play the day" runs the day (frames every 15 or 30 min); "Trace the cycle" and the four step buttons animate one
    cycle at the chosen time, or hold one step.
The pipes run on fixed lanes (as on the website), so no two lines cross for any collector area, tank volume or tilt.
Coordinates follow the website's SVG (1100 x 670, y downwards); the plant axis is reversed in y.
"""
from __future__ import annotations

import math
import re
from typing import Dict, List, Optional, Tuple

import numpy as np
import plotly.graph_objects as go

from . import properties as fp
from .plant import PlantResult, PINCH_FAIL, FAULT_KINDS
from .visuals2 import cycle_at_sample, faults_at_sample, phase_of, phase_text, temp_colour, clock_str, FAULT_TITLES

PH = {"liquid": "#257de0", "two-phase": "#8e5cd9", "vapor": "#f47230", "superheated": "#c8332f", "off": "#c9ced6", "water": "#3aa0c8"}
STEP_COL = ["#257de0", "#d63031", "#0b8f6e", "#8e5cd9"]          # 1->2 pump, 2->3 evaporator, 3->4 turbine, 4->1 condenser
STEP_NAMES = ["1 → 2  Pump", "2 → 3  Evaporator", "3 → 4  Turbine", "4 → 1  Condenser"]
STEP_HEADS = ["", ": heating and boiling at constant pressure", ": expansion", ": condensing at constant pressure"]
INK, MUTED = "#191919", "#6b7480"
W, H = 1100.0, 670.0
DESIGN_W = 1100                       # figure width in px before the app scales it to the page

Pt = Tuple[float, float]


# ------------------------------------------------------------------ polyline helpers
def plen(pts: List[Pt]) -> float:
    return float(sum(math.dist(pts[k - 1], pts[k]) for k in range(1, len(pts))))


def p_at(pts: List[Pt], f: float) -> Pt:
    """Point at fraction f (0..1) of a polyline's length."""
    L = plen(pts)
    d = max(0.0, min(1.0, f)) * L
    for k in range(1, len(pts)):
        s = math.dist(pts[k - 1], pts[k])
        if d <= s or k == len(pts) - 1:
            u = d / s if s > 0 else 0.0
            return pts[k - 1][0] + u * (pts[k][0] - pts[k - 1][0]), pts[k - 1][1] + u * (pts[k][1] - pts[k - 1][1])
        d -= s
    return pts[-1]


def p_cut(pts: List[Pt], f0: float, f1: float) -> List[Pt]:
    """The part of a polyline between fractions f0 and f1."""
    L = plen(pts)
    a, b = f0 * L, f1 * L
    out = [p_at(pts, f0)]
    acc = 0.0
    for k in range(1, len(pts)):
        acc += math.dist(pts[k - 1], pts[k])
        if a < acc < b:
            out.append(pts[k])
    out.append(p_at(pts, f1))
    return out


def dots_on(pts: List[Pt], gap: float, shift: float) -> List[Pt]:
    """Points every `gap` units along a polyline, shifted by `shift` units (moving flow markers)."""
    L = plen(pts)
    if L <= 0:
        return []
    n = max(1, int(L // gap))
    g = L / n
    return [p_at(pts, ((q * g + shift) % L) / L) for q in range(n)]


def xy(pts: List[Optional[Pt]]):
    return [None if p is None else p[0] for p in pts], [None if p is None else p[1] for p in pts]


def _sc(**kw) -> dict:
    """A scatter trace as a plain dict (the figure is built without Plotly's per-property validation, which is slow for many frames)."""
    return dict(type="scatter", **kw)


def _tr(pts, **kw) -> dict:
    """A Scatter trace through a list of points (None breaks the line)."""
    x, y = xy(pts)
    return _sc(x=x, y=y, **kw)


def joined(polys: List[List[Pt]]) -> List[Optional[Pt]]:
    out: List[Optional[Pt]] = []
    for p in polys:
        if out:
            out.append(None)
        out += p
    return out


def rot(pts: List[Pt], deg: float, cx: float, cy: float) -> List[Pt]:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]


def qbez(p0: Pt, p1: Pt, p2: Pt, n: int = 10) -> List[Pt]:
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            for t in (k / n for k in range(n + 1))]


def rgba(hexcol: str, a: float) -> str:
    h = hexcol.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def _rgba4(col: str) -> Tuple[float, float, float, float]:
    """'#rrggbb', 'rgb(..)', 'rgba(..)' or 'white' as (r, g, b, a)."""
    col = col.strip()
    if col == "white":
        return 255.0, 255.0, 255.0, 1.0
    if col.startswith("#"):
        h = col.lstrip("#")
        return float(int(h[0:2], 16)), float(int(h[2:4], 16)), float(int(h[4:6], 16)), 1.0
    v = [float(x) for x in col[col.index("(") + 1: col.index(")")].split(",")]
    return v[0], v[1], v[2], (v[3] if len(v) > 3 else 1.0)


def mix(c_off: str, c_on: str, f: float) -> str:
    """Blend from c_off (f = 0) to c_on (f = 1)."""
    a, b = _rgba4(c_off), _rgba4(c_on)
    f = max(0.0, min(1.0, f))
    r_, g_, b_, al = (a[k] + (b[k] - a[k]) * f for k in range(4))
    return f"rgba({r_:.0f},{g_:.0f},{b_:.0f},{al:.2f})"


def fade(col: str, f: float) -> str:
    """The same colour with its opacity scaled by f."""
    r_, g_, b_, al = _rgba4(col)
    return f"rgba({r_:.0f},{g_:.0f},{b_:.0f},{al * max(0.0, min(1.0, f)):.2f})"


# Visual flow fade (the physics is unchanged): flow builds up over about 15 min at start-up and coasts down over about 40 min.
TAU_UP_H, TAU_DOWN_H = 15 / 60, 40 / 60
FLOW_MIN = 0.03                       # below this level a loop is drawn as stopped


def flow_levels(r: PlantResult) -> Dict[str, np.ndarray]:
    """0-1 drawing level per output sample for the refrigerant loop, the collector loop and the evaporator water loop."""
    S, t = r.series, r.t
    on = {"ref": np.asarray(S["frac"]) > 0.01, "col": np.asarray(S["Qcol"]) > 1, "ev": np.asarray(S["Qev"]) > 1}
    out = {}
    for key, o in on.items():
        L = np.zeros(len(t))
        L[0] = 1.0 if o[0] else 0.0
        for i in range(1, len(t)):
            tgt = 1.0 if o[i] else 0.0
            tau = TAU_UP_H if tgt > L[i - 1] else TAU_DOWN_H
            L[i] = tgt + (L[i - 1] - tgt) * math.exp(-(t[i] - t[i - 1]) / tau)
        out[key] = L
    last, j = np.full(len(t), -1), -1
    for i in range(len(t)):
        if on["ref"][i]:
            j = i
        last[i] = j
    out["last_run"] = last
    return out


def sky_rgb(day: float) -> Tuple[int, int, int]:
    return int(30 + 190 * day), int(40 + 196 * day), int(80 + 175 * day)


# fixed star field in the sky panel (x, y, size), clear of the collector, the moon and the night label (top-left corner);
# the website (viz.js) uses the same stars
STARS = [(52, 64, 2), (122, 52, 2), (196, 46, 3), (250, 86, 2.5), (318, 112, 2), (24, 108, 2), (66, 150, 2.5), (40, 196, 2), (100, 224, 2),
         (262, 160, 2), (300, 206, 2.5), (322, 24, 2), (214, 118, 2), (110, 94, 2), (236, 222, 2)]
MOON = (282.0, 52.0)


# ------------------------------------------------------------------ thermodynamics of the drawing
def hx_fractions(cyc) -> Dict[str, float]:
    """Where the heat goes inside the evaporator and condenser, as fractions of the tube length (by enthalpy)."""
    q = max(1e-6, cyc.s3.h - cyc.s2.h)
    hf, hg = fp.sat_state(cyc.Te, 0).h, fp.sat_state(cyc.Te, 1).h
    eL = max(0.0, min(1.0, (hf - cyc.s2.h) / q))
    eB = max(0.0, min(1.0 - eL, (hg - hf) / q))
    qo = max(1e-6, cyc.s4.h - cyc.s1.h)
    hgc, hfc = fp.sat_state(cyc.Tc, 1).h, fp.sat_state(cyc.Tc, 0).h
    cS = max(0.0, min(1.0, (cyc.s4.h - min(cyc.s4.h, hgc)) / qo))
    cB = max(0.0, min(1.0 - cS, (min(cyc.s4.h, hgc) - hfc) / qo))
    return dict(eL=eL, eB=eB, eS=max(0.0, 1 - eL - eB), cS=cS, cB=cB, cL=max(0.0, 1 - cS - cB))


def parcel_phase(cyc, piece: int, u: float, fr: Optional[Dict[str, float]] = None) -> str:
    """Phase of the fluid at fraction u of a piece of the loop (0 pump, 1 pipe, 2 evaporator, 3 pipe, 4 turbine, 5 pipe, 6 condenser, 7 pipe)."""
    fr = fr or hx_fractions(cyc)
    p3, p4 = phase_of(cyc.s3), phase_of(cyc.s4)
    if piece <= 1 or piece == 7:
        return "liquid"
    if piece == 2:
        return "liquid" if u < fr["eL"] else "two-phase" if u < fr["eL"] + fr["eB"] else p3
    if piece == 3:
        return p3
    if piece == 4:
        return p3 if u < 0.5 else p4
    if piece == 5:
        return p4
    return "superheated" if u < fr["cS"] else "two-phase" if u < fr["cS"] + fr["cB"] else "liquid"


def ts_steps(cyc) -> List[List[Tuple[float, float, float]]]:
    """The four processes as [s, T, h] polylines; h is monotonic along each."""
    s1, s2, s3, s4 = cyc.s1, cyc.s2, cyc.s3, cyc.s4
    steps = [[(s1.s, s1.T, s1.h), (s2.s, s2.T, s2.h)]]
    f2 = fp.sat_state(s2.T, 0)
    s_off, h_off = s2.s - f2.s, s2.h - f2.h
    ev = [(s2.s, s2.T, s2.h)]
    for k in range(1, 13):
        t = s2.T + (cyc.Te - 0.02 - s2.T) * k / 12
        f = fp.sat_state(t, 0)
        ev.append((f.s + s_off * (1 - k / 12), t, f.h + h_off * (1 - k / 12)))
    g = fp.sat_state(cyc.Te, 1)
    ev.append((g.s, cyc.Te, g.h))
    if cyc.superheat > 0:
        for k in range(1, 7):
            st = fp.state_PT(cyc.Pe, cyc.Te + cyc.superheat * k / 6)
            ev.append((st.s, st.T, st.h))
    ev.append((s3.s, s3.T, s3.h))
    steps.append(ev)
    steps.append([(s3.s, s3.T, s3.h), (s4.s, s4.T, s4.h)])
    cd = [(s4.s, s4.T, s4.h)]
    if s4.x is None:
        d4 = s4.T - cyc.Tc
        for k in range(1, 7):
            d = d4 * (1 - k / 6)
            st = fp.state_PT(cyc.Pc, cyc.Tc + d + 1e-3) if d > 0.01 else fp.sat_state(cyc.Tc, 1)
            cd.append((st.s, st.T, st.h))
    cd.append((s1.s, s1.T, s1.h))
    steps.append(cd)
    return steps


def ts_at_h(poly, u: float) -> Tuple[float, float]:
    """Point at the fraction u of the enthalpy change along a process."""
    h0, h1 = poly[0][2], poly[-1][2]
    ht = h0 + (h1 - h0) * u
    for k in range(1, len(poly)):
        a, b = poly[k - 1], poly[k]
        if (ht - a[2]) * (ht - b[2]) <= 0 or k == len(poly) - 1:
            t = 0.0 if b[2] == a[2] else max(0.0, min(1.0, (ht - a[2]) / (b[2] - a[2])))
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    return poly[-1][0], poly[-1][1]


def step_card(cyc, k: int) -> str:
    """What happens in step k, with this cycle's numbers (Plotly HTML subset)."""
    f1 = lambda v: f"{v:.1f}"
    f4 = lambda v: f"{v:.4f}"
    x4 = cyc.s4.x
    ph4 = f"superheated vapour at {f1(cyc.s4.T)} C" if x4 is None else f"a wet mixture with quality x<sub>4</sub> = {x4:.3f}"
    h4s = cyc.s3.h - cyc.wt / max(cyc.eta_t, 1e-9)
    if k == 0:
        return (f"Liquid R-134a is pumped from the condenser pressure ({cyc.Pc:.0f} kPa) up to the evaporator pressure ({cyc.Pe:.0f} kPa). The pump work is small, "
                f"w<sub>p</sub> = h<sub>2</sub> − h<sub>1</sub> = <b>{cyc.wp:.2f} kJ/kg</b>, because a liquid barely changes volume. The temperature hardly moves ({f1(cyc.s1.T)} → {f1(cyc.s2.T)} C). "
                f"An ideal pump would keep s constant (dashed line); friction (η<sub>p</sub> = {cyc.eta_p:.2f}) raises it slightly, {f4(cyc.s1.s)} → {f4(cyc.s2.s)} kJ/kg-K.")
    if k == 1:
        return (f"At constant pressure the hot tank water heats the liquid from {f1(cyc.s2.T)} C to its boiling point, boils it at <b>{f1(cyc.Te)} C</b> (the flat part: liquid and vapour together, quality 0 → 1)"
                + (f", then superheats the vapour to {f1(cyc.s3.T)} C" if cyc.superheat > 0 else "") + f". Heat in: q<sub>in</sub> = h<sub>3</sub> − h<sub>2</sub> = <b>{cyc.qin:.1f} kJ/kg</b>. "
                f"Entropy rises from {f4(cyc.s2.s)} to {f4(cyc.s3.s)} kJ/kg-K because heat enters the fluid (ds = δq / T): most of it during boiling, where T is constant.")
    if k == 2:
        if not cyc.valve_open:
            return (f"The turbine trip valve is closed, so the vapour bypasses the turbine through a throttle valve: the pressure falls from {cyc.Pe:.0f} to {cyc.Pc:.0f} kPa "
                    f"at constant enthalpy (h<sub>4</sub> = h<sub>3</sub> = {f1(cyc.s3.h)} kJ/kg), so <b>no work</b> is produced. Entropy still rises, {f4(cyc.s3.s)} → {f4(cyc.s4.s)} kJ/kg-K: "
                    f"a throttle is fully irreversible. It leaves as {ph4}.")
        return (f"The vapour expands through the turbine from {cyc.Pe:.0f} to {cyc.Pc:.0f} kPa and cools from {f1(cyc.s3.T)} to {f1(cyc.s4.T)} C, pushing the rotor blades: "
                f"w<sub>t</sub> = h<sub>3</sub> − h<sub>4</sub> = <b>{cyc.wt:.2f} kJ/kg</b>. An ideal turbine would follow the dashed vertical line to 4s (h<sub>4s</sub> = {f1(h4s)} kJ/kg); "
                f"friction (η<sub>t</sub> = {cyc.eta_t:.2f}) leaves {cyc.s4.s - cyc.s3.s:.4f} kJ/kg-K more entropy. It leaves as {ph4}.")
    return (f"The fan blows air across the coil: the exhaust {'cools to the saturation temperature, then ' if x4 is None else ''}condenses at <b>{f1(cyc.Tc)} C</b> back to saturated liquid. "
            f"Heat out: q<sub>out</sub> = h<sub>4</sub> − h<sub>1</sub> = <b>{cyc.qout:.1f} kJ/kg</b>. Entropy falls back to {f4(cyc.s1.s)} kJ/kg-K because heat leaves. "
            f"Net work = q<sub>in</sub> − q<sub>out</sub> = <b>{cyc.wnet:.2f} kJ/kg</b>, a cycle efficiency of <b>{cyc.eta_th * 100:.2f} %</b>.")


_TAG = re.compile(r"<[^>]+>")


def wrap_html(text: str, width: int) -> str:
    """Wrap Plotly HTML text at `width` visible characters (tags do not count), joining lines with <br>."""
    lines, cur, n = [], [], 0
    for w in text.split(" "):
        vis = len(_TAG.sub("", w))
        if cur and n + 1 + vis > width:
            lines.append(" ".join(cur))
            cur, n = [w], vis
        else:
            cur.append(w)
            n += vis + (1 if len(cur) > 1 else 0)
    if cur:
        lines.append(" ".join(cur))
    return "<br>".join(lines)


# ------------------------------------------------------------------ the figure
FAIL_SLOTS = ("pump", "collector", "charging", "evaporator", "turbine", "condenser")
_NOSHAPE = lambda: dict(type="rect", x0=0, x1=0, y0=0, y1=0, visible=False)
_NOANN = lambda: dict(x=0, y=0, xref="paper", yref="paper", text="", showarrow=False, visible=False)


class _Geo:
    """Website layout (fixed lanes)."""

    def __init__(self, r: PlantResult):
        c = r.config
        self.SKY_W, self.SUN_R = 340.0, 104.0
        self.colW = 60 + 7 * c.area
        self.px, self.colY = 170.0, 150.0
        self.tH, self.tW = 120 + 0.08 * c.tank_L, 70 + 0.03 * c.tank_L
        self.tX, self.tY = 330 - self.tW / 2, 555 - (120 + 0.08 * c.tank_L)
        self.insW = min(14.0, 1 + (c.thickness_cm or 1) * 0.9)
        self.eX, self.eY, self.eW, self.eH = 455.0, 300.0, 170.0, 120.0
        self.tbX, self.tbY, self.pX, self.pY, self.pR = 820.0, 322.0, 700.0, 560.0, 30.0
        self.cX, self.cY, self.cW, self.cH = 840.0, 490.0, 200.0, 110.0
        self.yHot, self.yLow, self.ySup, self.xJ = 256.0, self.tY + self.tH - 30, self.tY + 32, 432.0
        self.RX = 6.0
        self.angMax = min(85.0, math.degrees(math.acos(self.RX / (0.9 * self.colW / 2))))
        eX, eY, eW, eH, tbX, tbY, pX, pY, pR, cX, cY, cW, cH = (self.eX, self.eY, self.eW, self.eH, self.tbX, self.tbY,
                                                               self.pX, self.pY, self.pR, self.cX, self.cY, self.cW, self.cH)
        tX, tY, tW, tH = self.tX, self.tY, self.tW, self.tH
        self.eIn = [(tX + tW, self.ySup), (self.xJ, self.ySup), (self.xJ, eY + 22), (eX, eY + 22)]
        self.eOut = [(eX + eW - 25, eY + eH), (eX + eW - 25, self.yLow), (tX + tW, self.yLow)]
        self.r23 = [(pX, pY - pR), (pX, 400.0), (eX + eW, 400.0)]
        self.r3 = [(eX + eW, tbY), (tbX - 65, tbY)]
        self.r4 = [(tbX + 65, tbY + 35), (1000.0, tbY + 35), (1000.0, cY)]
        self.r1 = [(cX, pY), (pX + pR, pY)]
        self.eStreaks = [[(eX + eW - 10, y), (eX + 12, y)] if k % 2 else [(eX + 8, y), (eX + eW - 12, y)] for k, y in enumerate([311, 335, 361, 387, 411])]
        self.eTube = [(eX + eW, 400.0), (eX + 20, 400.0), (eX + 20, 374.0), (eX + eW - 20, 374.0), (eX + eW - 20, 348.0), (eX + 20, 348.0), (eX + 20, 322.0), (eX + eW, 322.0)]
        self.cTube = [(1000.0, cY), (1000.0, 512.0), (cX + 22, 512.0), (cX + 22, 536.0), (1000.0, 536.0), (1000.0, pY), (cX, pY)]
        self.air = [[(cX + cW - 36, y), (cX + 6, y)] for y in [500, 524, 548, 574, 592]]
        self.jets = [qbez((tbX - 62, tbY + y0), (tbX - 38, tbY + y0), (tbX - 18, tbY + y1)) for y0, y1 in [(-12, -26), (0, -8), (12, 12)]]
        self.exh = [[(tbX + 30, tbY + y0), (tbX + 62, tbY + y1)] for y0, y1 in [(-22, -44), (0, 0), (22, 40)]]
        spiral = []
        for k in range(25):
            th = (k / 24) * 1.5 * math.pi
            rr = 7 + (pR - 9) * k / 24
            spiral.append((pX + rr * math.cos(th), pY + rr * math.sin(th)))
        spiral.append((pX, pY - pR))
        self.pStreak = [(pX + pR, pY), (pX + 7, pY)] + spiral
        self.pieces = [self.pStreak, self.r23, self.eTube, self.r3,
                       [(tbX - 65, tbY), (tbX - 30, tbY), (tbX, tbY), (tbX + 30, tbY + 14), (tbX + 65, tbY + 35)], self.r4, self.cTube, self.r1]
        self.tags = [(pX + 48, 618.0), (pX + 24, 432.0), (eX + 105, 202.0), (tbX + 78, 262.0)]
        self.dots = [(pX + 46, pY), (pX, pY - 48), (tbX - 78, tbY), (tbX + 78, tbY + 35)]

    def sun_ang(self, f: float) -> float:
        return max(-1.05, min(1.05, 2 * f - 1)) * 80.0

    def risers(self, ang: float):
        tn = math.tan(math.radians(max(-self.angMax, min(self.angMax, ang))))
        cin = [(self.tX, self.yLow), (self.px - self.RX, self.yLow), (self.px - self.RX, self.colY - self.RX * tn)]
        cout = [(self.px + self.RX, self.colY + self.RX * tn), (self.px + self.RX, self.yHot), (self.tX + self.tW / 2, self.yHot), (self.tX + self.tW / 2, self.tY)]
        return cin, cout


def _durations(lengths: List[float]) -> List[float]:
    """Seconds per piece at 1x (as on the website): pipes by length, devices get time to read."""
    return [L / 130 if k % 2 else max(1.6 if k == 0 else 2.4, L / 130) for k, L in enumerate(lengths)]


def cycle_schedule(lengths: List[float], n_frames: int = 72) -> List[Tuple[int, float]]:
    """(piece, u) for each frame of one trip around the loop."""
    d = _durations(lengths)
    per = [max(1 if k % 2 else 4, round(n_frames * x / sum(d))) for k, x in enumerate(d)]
    out = []
    for k, n in enumerate(per):
        for j in range(n):
            out.append((k, (j + 1) / n))
    return out


class _Builder:
    """Builds the figure: static traces once, the dynamic traces and the layout per frame."""

    def __init__(self, r: PlantResult, layout: str = "full"):
        self.r, self.c, self.S = r, r.config, r.series
        self.g = _Geo(r)
        self.full = layout == "full"
        self.n = r.layers.shape[0]
        self.lv = flow_levels(r)
        self._coast = {}
        self.reset_motion()
        self.ts_xa, self.ts_ya = ("x2", "y2") if self.full else ("x", "y")

    def reset_motion(self):
        """Rotor angles and how far the flow dots have travelled (in frames at full flow)."""
        self.angle = [0.0, 0.0, 0.0]
        self.ph = {"col": 0.0, "ev": 0.0, "ref": 0.0}

    def coast_state(self, i: int):
        """The last running cycle before sample i, used to draw the refrigerant coasting down after a stop."""
        j = int(self.lv["last_run"][i])
        if j < 0:
            return None, None, -1
        if j not in self._coast:
            cyc = cycle_at_sample(self.r, j)
            self._coast[j] = (cyc, hx_fractions(cyc) if cyc else None)
        return self._coast[j] + (j,)

    # ---- per-sample state
    def state(self, i: int):
        cyc = cycle_at_sample(self.r, i)
        return cyc, (hx_fractions(cyc) if cyc else None), (ts_steps(cyc) if cyc else None)

    # ------------------------------------------------------------ static traces (never in frames)
    def static_traces(self) -> List[dict]:
        g, out = self.g, []
        L = dict(mode="lines", hoverinfo="skip", showlegend=False)
        if self.full:
            out.append(_sc(x=[g.px, g.px], y=[g.colY, 250], line=dict(color="#8a8a8a", width=4), **L))                    # collector stand
            out.append(_tr((g.eTube), line=dict(color="#3b3b3b", width=11), **L))                                       # evaporator tube wall
            out.append(_tr((g.cTube), line=dict(color="#3b3b3b", width=11), **L))                                       # condenser coil wall
            fins = joined([[(x, g.cY + 8), (x, g.cY + g.cH - 8)] for x in np.arange(g.cX + 14, g.cX + g.cW - 40, 9)])
            out.append(_tr((fins), line=dict(color="#c4d6cf", width=1.2), **L))                                         # condenser fins
            vanes = joined([[(g.tbX - 56, g.tbY + dy - 6), (g.tbX - 46, g.tbY + dy + 2)] for dy in (-16, 0, 16)])
            out.append(_tr((vanes), line=dict(color="#5b6575", width=3), **L))                                          # stator (nozzle) vanes
        T0 = self.ts_T0
        x, y = self.dome_xy(T0)
        out.append(_sc(x=x, y=y, fill="toself", fillcolor="rgba(142,92,217,0.06)", line=dict(color="#8a8f98", width=1.5),
                              xaxis=self.ts_xa, yaxis=self.ts_ya, **L))
        return out

    def dome_xy(self, T0):
        T, sf, sg = fp.saturation_dome(T0, fp.T_CRIT_C - 0.3, 60)
        return list(sf) + list(sg[::-1]), list(T) + list(T[::-1])

    # ------------------------------------------------------------ dynamic traces
    N_PLANT = 15

    def plant_traces(self, i: int, k: int, cyc, fr, parcel: Optional[Tuple[int, float]]) -> List[dict]:
        r, c, S, g = self.r, self.c, self.S, self.g
        run = cyc is not None
        alt = S["alt"][i]
        sc = r.scenario
        L = dict(mode="lines", hoverinfo="skip", showlegend=False)
        # sun and collector angle
        sunset = 24 - sc.sunrise
        frac = (S["clock"][i] - sc.sunrise) / (sunset - sc.sunrise)
        phi = math.radians(g.sun_ang(frac))
        sx, sy = g.px + g.SUN_R * math.sin(phi), g.colY - g.SUN_R * math.cos(phi)
        track = lambda j: g.sun_ang((S["clock"][j] - sc.sunrise) / (sunset - sc.sunrise)) if S["alt"][j] > 0 else 0.0
        frz = next((w for w in r.windows if w[0] in ("collector", "outage") and w[1] <= r.t[i] < w[2]), None) if c.tracking else None
        j_ang = int(np.argmin(np.abs(r.t - frz[1]))) if frz else i
        ang = track(j_ang) if c.tracking else c.tilt
        a = math.radians(ang)
        hw = g.colW / 2
        p0, p1 = (g.px - hw * math.cos(a), g.colY - hw * math.sin(a)), (g.px + hw * math.cos(a), g.colY + hw * math.sin(a))
        e = max(0.0, min(1.0, S["Qcol"][i] / max(1.0, 600 * c.area)))
        mc = S["Qcol"][i] > 1
        Tcol = min(99.0, r.layers[-1, i] + S["Qcol"][i] / (0.015 * c.area * 4186)) if mc else r.layers[-1, i]
        cin, cout = g.risers(ang)
        beam_on = alt > 0 and S["G"][i] > 1
        ev = S["Qev"][i] > 1
        Twin, Twout = r.layers[0, i], (c.Te + 5 if ev else r.layers[0, i])
        mf = S["mdot"][i] * 1000
        wref = 3 + min(9, mf / 2.2)
        valve = S["valve"][i] > 0.5
        F = faults_at_sample(r, i) if r.windows else []
        # visual flow levels (fade in at start-up, coast down after a stop) and the last running cycle while coasting
        lr, lc, le = (float(self.lv[q][i]) for q in ("ref", "col", "ev"))
        dcyc, dfr, j_run = (cyc, fr, i) if run else self.coast_state(i)
        if dcyc is None or lr < FLOW_MIN:
            dcyc, lr = None, 0.0
        flow = dcyc is not None
        mc = mc or lc >= FLOW_MIN
        ev = ev or le >= FLOW_MIN
        fan_on = flow and "condenser" not in F
        traces = []
        # night sky: stars and a crescent moon fade in as the sun goes down
        day = max(0.0, min(1.0, (alt + 6) / 20))
        night = 1.0 - day
        sk = sky_rgb(day)
        tw = [s * (0.75 + 0.25 * ((n_ + k) % 3) / 2) for n_, (_, _, s) in enumerate(STARS)]
        traces.append(_sc(x=[p[0] for p in STARS], y=[p[1] for p in STARS], mode="markers", opacity=night if alt <= 0 else 0.0,
                          marker=dict(size=tw, color="rgba(255,255,255,0.9)", line=dict(width=0)), hoverinfo="skip", showlegend=False))
        traces.append(_sc(x=[MOON[0], MOON[0] + 8], y=[MOON[1], MOON[1] - 5], mode="markers", opacity=night if alt <= 0 else 0.0,
                          marker=dict(size=[30, 26], color=["#f3eed8", f"rgb({sk[0]},{sk[1]},{sk[2]})"], line=dict(width=0)), hoverinfo="skip", showlegend=False))
        traces.append(_sc(x=[sx] if alt > 0 else [None], y=[sy] if alt > 0 else [None], mode="markers",
                          marker=dict(size=40, color="#f2b705", line=dict(color="rgba(242,183,5,0.45)", width=8)), hoverinfo="skip", showlegend=False))
        traces.append(_sc(x=[sx, g.px] if beam_on else [None], y=[sy, g.colY] if beam_on else [None], line=dict(color="#f2b705", width=3, dash="6px,6px"), **L))
        off = PH["off"]
        traces.append(_tr((cin), line=dict(color=mix(off, temp_colour(r.layers[-1, i]), lc) if mc else off, width=5), **L))
        traces.append(_tr((cout), line=dict(color=mix(off, temp_colour(Tcol), lc) if mc else off, width=5), **L))
        traces.append(_tr((g.eIn), line=dict(color=mix(off, temp_colour(Twin), le) if ev else off, width=5), **L))
        traces.append(_tr((g.eOut), line=dict(color=mix(off, temp_colour(Twout), le) if ev else off, width=5), **L))
        traces.append(_sc(x=[p0[0], p1[0]], y=[p0[1], p1[1]], line=dict(color=f"rgba(244,114,48,{0.25 + 0.75 * e:.2f})" if S["G"][i] > 1 else "#9aa3b2", width=16), **L))
        ab = [(g.px - (hw - 5) * math.cos(a) - 2 * math.sin(a), g.colY - (hw - 5) * math.sin(a) + 2 * math.cos(a)),
              (g.px + (hw - 5) * math.cos(a) - 2 * math.sin(a), g.colY + (hw - 5) * math.sin(a) + 2 * math.cos(a))]
        traces.append(_tr((ab), line=dict(color=mix("#6f7782", temp_colour(Tcol), lc) if mc else "#6f7782", width=3), **L))
        # refrigerant pipes and the two heat-exchanger tubes, each painted by phase (blended towards grey while the flow builds up or coasts down)
        if flow:
            mf_d = S["mdot"][j_run] * 1000
            wref = 4 + (min(9, mf_d / 2.2) - 1) * lr
            cols = [mix(off, PH[phase_of(s)], lr) for s in (dcyc.s2, dcyc.s3, dcyc.s4, dcyc.s1)]
        else:
            mf_d, cols, wref = 0.0, [off] * 4, 4
        for pts, col in zip([g.r23, g.r3, g.r4, g.r1], cols):
            traces.append(_tr((pts), line=dict(color=col, width=wref), **L))

        def tube(pts, frs, tcols):
            out, f0 = [], 0.0
            for f, col in zip(frs, tcols):
                seg = p_cut(pts, f0, min(1.0, f0 + f)) if f > 0.004 else []
                out.append(_tr((seg or [None]), line=dict(color=col, width=7), **L))
                f0 += f
            return out
        if flow:
            p3, p4 = PH[phase_of(dcyc.s3)], PH[phase_of(dcyc.s4)]
            ecols = [PH["liquid"], PH["two-phase"], p3]
            ccols = [PH["superheated"] if dcyc.s4.x is None else p4, PH["two-phase"], PH["liquid"]]
            traces += tube(g.eTube, [dfr["eL"], dfr["eB"], dfr["eS"]], [mix(off, x, lr) for x in ecols])
            traces += tube(g.cTube, [dfr["cS"], dfr["cB"], max(0.06, dfr["cL"])], [mix(off, x, lr) for x in ccols])
        else:
            traces += tube(g.eTube, [1, 0, 0], [off] * 3) + tube(g.cTube, [1, 0, 0], [off] * 3)
        # rotating parts: turbine rotor (8 blades), pump impeller (5), condenser fan (3); they spin up and coast down with the flow
        valve_d = S["valve"][j_run] > 0.5 if flow else False
        rate_t = min(1.6, S["Wt"][j_run] / 220) * lr if flow and valve_d else 0.0
        rate_p = min(1.6, S["Wp"][j_run] / 25) * lr if flow else 0.0
        rate_f = min(1.6, S["Qc"][j_run] / 2500) * lr if fan_on else 0.0
        self.angle = [self.angle[0] + 17 * rate_t, self.angle[1] + 23 * rate_p, self.angle[2] + 29 * rate_f]
        blade = [(-3, -6), (7, -38), (3.5, -40.5), (0, -41), (-3.5, -40.5), (-7, -38), (-3, -6)]
        rotor = joined([rot(blade, self.angle[0] + 45 * b, g.tbX, g.tbY) for b in range(8)])
        traces.append(_tr((rotor), fill="toself", fillcolor="#257de0", line=dict(color="#257de0", width=1), **L))
        imp_blade = qbez((0, 0), (10, -12), (5, -24), 8)
        imp = joined([rot(imp_blade, self.angle[1] + 72 * b, g.pX, g.pY) for b in range(5)])
        traces.append(_tr((imp), line=dict(color="rgba(37,125,224,0.85)", width=3), **L))
        fan_c = (g.cX + g.cW - 18, g.cY + g.cH / 2)
        ell = [(4.5 * math.cos(t), -8 + 8.5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 14)]
        fan = joined([rot(ell, self.angle[2] + 120 * b, *fan_c) for b in range(3)])
        traces.append(_tr((fan), fill="toself", fillcolor="#0b9b77", line=dict(color="#0b9b77", width=1), **L))
        # moving flow markers (one trace, colour and size per point)
        px_, py_, pc_, ps_ = [], [], [], []
        # distance travelled so far by each loop's dots, in frames at full flow; the dots slow down and fade with the flow level
        ph = dict(self.ph)
        self.ph = {"col": ph["col"] + (lc if mc else 0.0), "ev": ph["ev"] + (le if ev else 0.0), "ref": ph["ref"] + lr}
        lvl = {"col": lc, "ev": le, "ref": lr}

        def add(pts, gap, v, col, size, on=True, loop="ref"):
            if not on:
                return
            a_ = min(1.0, 0.15 + lvl[loop])
            for p in dots_on(pts, gap, ph[loop] * v):
                px_.append(p[0]); py_.append(p[1]); pc_.append(fade(col, a_)); ps_.append(size)
        w_col = "rgba(255,255,255,0.9)"
        add(cin, 34, 9, w_col, 5, mc, "col"); add(cout, 34, 9, w_col, 5, mc, "col"); add(ab, 26, 7, "rgba(255,255,255,0.85)", 4, mc, "col")
        add([(g.tX + 20, g.yLow), (g.tX + 2, g.yLow)], 9, 4, w_col, 4, mc, "col")
        add(g.eIn, 34, 9, w_col, 5, ev, "ev"); add(g.eOut, 34, 9, w_col, 5, ev, "ev")
        add([(g.tX + g.tW - 20, g.ySup), (g.tX + g.tW - 2, g.ySup)], 9, 4, w_col, 4, ev, "ev")
        add([(g.tX + g.tW - 2, g.yLow), (g.tX + g.tW - 20, g.yLow)], 9, 4, w_col, 4, ev, "ev")
        for j, st in enumerate(g.eStreaks):                              # hot water weaving down between the tube passes
            add(st, 22, 7, temp_colour(Twin + (Twout - Twin) * j / 4), 6, ev, "ev")
        if flow:
            v = max(4.0, min(14.0, mf_d / 1.2))
            for pts in (g.r23, g.r3, g.r4, g.r1):
                add(pts, 30, v, "rgba(255,255,255,0.85)", 4)
            f0 = 0.0
            for f, kind in zip([dfr["eL"], dfr["eB"], dfr["eS"]], ["l", "b", "v"]):
                if f > 0.004:
                    add(p_cut(g.eTube, f0, f0 + f), 11 if kind == "b" else 22, v * 0.8, "white", 5 if kind == "b" else 3.5)
                f0 += f
            f0 = 0.0
            for f, kind in zip([dfr["cS"], dfr["cB"], max(0.06, dfr["cL"])], ["v", "b", "l"]):
                if f > 0.004:
                    add(p_cut(g.cTube, f0, min(1.0, f0 + f)), 11 if kind == "b" else 22, v * 0.8, "white", 5 if kind == "b" else 3.5)
                f0 += f
            for j in g.jets:
                add(j, 12, 6, p3, 6, valve_d)
            for j in g.exh:
                add(j, 12, 5, p4, 5, valve_d)
            add(g.pStreak, 14, 5, PH["liquid"], 4.5)
        if fan_on:
            Tw = min(dcyc.Tc, S["Ta"][i] + 8)
            for st in g.air:                                             # fresh air from the fan (right) warms across the coil (left)
                for p in dots_on(st, 16, ph["ref"] * 6):
                    f = (st[0][0] - p[0]) / (st[0][0] - st[1][0])
                    px_.append(p[0]); py_.append(p[1]); pc_.append(fade(temp_colour(S["Ta"][i] + (Tw - S["Ta"][i]) * f, 0, 60), min(1.0, 0.15 + lr))); ps_.append(5)
        traces.append(_sc(x=px_ or [None], y=py_ or [None], mode="markers", marker=dict(color=pc_ or ["white"], size=ps_ or [1], line=dict(width=0)),
                                 hoverinfo="skip", showlegend=False))
        # state dots 1-4 and the parcel
        traces.append(_sc(x=[d[0] for d in g.dots], y=[d[1] for d in g.dots], mode="markers+text", text=["1", "2", "3", "4"], textfont=dict(color="white", size=12),
                                 marker=dict(size=21, color=INK, opacity=1 if run else 0.35), hoverinfo="skip", showlegend=False))
        if run and parcel is not None:
            piece, u = parcel
            x, y = p_at(g.pieces[piece], u)
            traces.append(_sc(x=[x, x], y=[y, y], mode="markers", marker=dict(size=[32, 17], color=["rgba(242,183,5,0.38)", PH[parcel_phase(cyc, piece, u, fr)]],
                                     line=dict(color=["rgba(0,0,0,0)", "white"], width=[0, 3])), hoverinfo="skip", showlegend=False))
        else:
            traces.append(_sc(x=[None], y=[None], mode="markers", hoverinfo="skip", showlegend=False))
        return traces

    # ---- T-s traces
    N_TS = 6

    def ts_traces(self, cyc, steps, tr: Optional[Tuple[int, float, float]]) -> List[dict]:
        """tr = (step k, u along the process, 0) or None for the whole cycle without a tracer dot."""
        A = dict(xaxis=self.ts_xa, yaxis=self.ts_ya, hoverinfo="skip", showlegend=False)
        if cyc is None:
            return [_sc(x=[None], y=[None], mode="lines", **A) for _ in range(8)]
        out = []
        iso = [(cyc.s3.s, cyc.s3.T), (cyc.s3.s, cyc.Tc), None, (cyc.s1.s, cyc.s1.T), (cyc.s1.s, cyc.s1.T + (cyc.s2.T - cyc.s1.T) * 0.6)]
        out.append(_tr((iso), mode="lines", line=dict(color="#888", width=1.3, dash="5px,5px"), **A))
        kk = tr[0] if tr else -1
        for j, st in enumerate(steps):
            on = j == kk
            col = STEP_COL[j] if (on or tr is None) else "#9fb3cc"
            out.append(_sc(x=[p[0] for p in st], y=[p[1] for p in st], mode="lines", line=dict(color=col, width=4.5 if on else (2.8 if tr is None else 2.2)),
                                  opacity=1 if on or tr is None else 0.8, **A))
        if tr:
            k, u = tr[0], tr[1]
            done = [ts_at_h(steps[k], u * q / 20) for q in range(21)]
            out.append(_sc(x=[p[0] for p in done], y=[p[1] for p in done], mode="lines", line=dict(color=rgba(STEP_COL[k], 0.35), width=9), **A))
        else:
            out.append(_sc(x=[None], y=[None], mode="lines", **A))
        pts = [(cyc.s1.s, cyc.s1.T), (cyc.s2.s, cyc.s2.T), (cyc.s3.s, cyc.s3.T), (cyc.s4.s, cyc.s4.T), (cyc.s3.s, cyc.Tc)]
        out.append(_sc(x=[p[0] for p in pts], y=[p[1] for p in pts], mode="markers+text", text=["1", "2", "3", "4", "4s"],
                              textposition=["bottom left", "top right", "top right", "bottom right", "bottom left"], textfont=dict(size=12, color=INK),
                              marker=dict(size=[9, 9, 9, 9, 7], color=[INK] * 4 + ["white"], line=dict(color=INK, width=1.5)), **A))
        if tr:
            s, T = ts_at_h(steps[tr[0]], tr[1])
            out.append(_sc(x=[s, s], y=[T, T], mode="markers", marker=dict(size=[26, 14], color=["rgba(242,183,5,0.38)", PH[tr[2]]], line=dict(color=["rgba(0,0,0,0)", INK], width=[0, 2])), **A))
        else:
            out.append(_sc(x=[None], y=[None], mode="markers", **A))
        return out

    # ------------------------------------------------------------ shapes and labels
    def plant_shapes(self, i: int, cyc, focus: int) -> List[dict]:
        r, c, S, g = self.r, self.c, self.S, self.g
        alt = S["alt"][i]
        day = max(0.0, min(1.0, (alt + 6) / 20))
        sh = [dict(type="rect", x0=0, x1=W, y0=0, y1=H, line=dict(width=0), layer="below", fillcolor="#f7f8fa"),
              dict(type="rect", x0=0, x1=g.SKY_W, y0=0, y1=250, line=dict(width=0), layer="below",
                   fillcolor=f"rgb({int(30 + 190 * day)},{int(40 + 196 * day)},{int(80 + 175 * day)})"),
              dict(type="line", x0=0, x1=g.SKY_W, y0=250, y1=250, line=dict(color="#cfd6de", width=1), layer="below")]
        if focus >= 0:                                                   # glow behind the device the parcel is in
            col = rgba(STEP_COL[focus], 0.22)
            box = [(g.pX - g.pR - 12, g.pY - g.pR - 12, g.pX + g.pR + 12, g.pY + g.pR + 12), (g.eX - 12, g.eY - 10, g.eX + g.eW + 12, g.eY + g.eH + 12),
                   (g.tbX - 78, g.tbY - 70, g.tbX + 78, g.tbY + 70), (g.cX - 12, g.cY - 10, g.cX + g.cW + 12, g.cY + g.cH + 12)][focus]
            sh.append(dict(type="circle" if focus == 0 else "rect", x0=box[0], y0=box[1], x1=box[2], y1=box[3], fillcolor=col, line=dict(width=0), layer="below"))
        else:
            sh.append(_NOSHAPE())
        # tank: insulation, layers coloured by temperature, outline
        sh.append(dict(type="rect", x0=g.tX - g.insW, x1=g.tX + g.tW + g.insW, y0=g.tY - g.insW, y1=g.tY + g.tH + g.insW, fillcolor="#e8dcc4", line=dict(color="#a99671", width=1), layer="below"))
        n = self.n
        for j in range(n):
            sh.append(dict(type="rect", x0=g.tX, x1=g.tX + g.tW, y0=g.tY + g.tH * j / n, y1=g.tY + g.tH * (j + 1) / n + 0.5, fillcolor=temp_colour(r.layers[j, i]), line=dict(width=0), layer="below"))
        sh.append(dict(type="rect", x0=g.tX, x1=g.tX + g.tW, y0=g.tY, y1=g.tY + g.tH, line=dict(color=INK, width=1.5), layer="below"))
        # evaporator shell: water temperature from inlet (top) to outlet (bottom)
        ev = S["Qev"][i] > 1
        Twin, Twout = r.layers[0, i], (c.Te + 5 if ev else r.layers[0, i])
        nb = 8
        for b in range(nb):
            sh.append(dict(type="rect", x0=g.eX, x1=g.eX + g.eW, y0=g.eY + g.eH * b / nb, y1=g.eY + g.eH * (b + 1) / nb + 0.5,
                           fillcolor=temp_colour(Twin + (Twout - Twin) * (b + 0.5) / nb), line=dict(width=0), layer="below", opacity=0.9))
        sh.append(dict(type="rect", x0=g.eX, x1=g.eX + g.eW, y0=g.eY, y1=g.eY + g.eH, line=dict(color=INK, width=1.5), layer="below"))
        # turbine casing, condenser casing, pump volute
        tb, tbY = g.tbX, g.tbY
        sh.append(dict(type="path", path=f"M {tb-65},{tbY-28} L {tb+65},{tbY-62} L {tb+65},{tbY+62} L {tb-65},{tbY+28} Z", fillcolor="#eef4fc", line=dict(color=INK, width=1.5), layer="below"))
        sh.append(dict(type="rect", x0=g.cX, x1=g.cX + g.cW, y0=g.cY, y1=g.cY + g.cH, fillcolor="#eef8f4", line=dict(color=INK, width=1.5), layer="below"))
        fx, fy = g.cX + g.cW - 18, g.cY + g.cH / 2
        sh.append(dict(type="circle", x0=fx - 17, x1=fx + 17, y0=fy - 17, y1=fy + 17, fillcolor="white", line=dict(color="#88aaaa", width=1), layer="below"))
        sh.append(dict(type="circle", x0=g.pX - g.pR, x1=g.pX + g.pR, y0=g.pY - g.pR, y1=g.pY + g.pR, fillcolor="#f4f8ff", line=dict(color=INK, width=1.5), layer="below"))
        sh.append(dict(type="circle", x0=tb - 8, x1=tb + 8, y0=tbY - 8, y1=tbY + 8, fillcolor=INK, line=dict(width=0), layer="above"))
        sh.append(dict(type="circle", x0=g.pX - 5, x1=g.pX + 5, y0=g.pY - 5, y1=g.pY + 5, fillcolor=INK, line=dict(width=0), layer="above"))
        # panels behind the top labels
        # failures: red dashed outline per failed device
        F = faults_at_sample(r, i) if r.windows else []
        fb = self.fail_boxes(F)
        for kf in FAIL_SLOTS:                                            # one slot per device, so every frame has the same shapes
            if kf in fb:
                x0, y0, x1, y1 = fb[kf][:4]
                sh.append(dict(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, line=dict(color="#c8332f", width=2.5, dash="6px,4px"), fillcolor="rgba(200,51,47,0.07)", layer="above"))
            else:
                sh.append(_NOSHAPE())
        return sh

    def fail_boxes(self, F: List[str]):
        g, c = self.g, self.c
        px, colX, colW = g.px, g.px - g.colW / 2, g.colW
        B = dict(pump=(g.pX - 42, g.pY - 42, g.pX + 42, g.pY + 42, "TRIPPED", g.pX - 48, g.pY - 12, "right"),
                 collector=(colX - 14, g.colY - 50, colX + colW + 14, g.colY + 35, "TRACKER FROZEN", px, g.colY - 56, "center"),
                 charging=(px - 4, g.yHot - 12, g.tX + g.tW / 2 + 12, g.yHot + 12, "CHARGING LINE BLOCKED", (px + g.tX + g.tW / 2) / 2, g.yHot - 18, "center"),
                 evaporator=(g.eX - 10, g.eY - 26, g.eX + g.eW + 10, g.eY + g.eH + 10, "BACKUP FLOW", g.eX + g.eW / 2, g.eY - 32, "center"),
                 turbine=(g.tbX - 74, g.tbY - 68, g.tbX + 70, g.tbY + 68, "TRIPPED", g.tbX, g.tbY + 84, "center"),
                 condenser=(g.cX - 10, g.cY - 26, g.cX + g.cW + 10, g.cY + g.cH + 10, "FAN OFF", g.cX + g.cW / 2, g.cY - 32, "center"))
        show = {}
        for kf in F:
            if kf == "outage":
                show.update(pump="NO POWER", condenser="NO POWER", **({"collector": "NO POWER"} if c.tracking else {}))
            elif kf != "collector" or c.tracking:
                show[kf] = B[kf][4]
        return {k: B[k][:4] + (lab,) + B[k][5:] for k, lab in show.items()}

    def plant_annotations(self, i: int, cyc) -> List[dict]:
        r, c, S, g = self.r, self.c, self.S, self.g
        run = cyc is not None
        n = self.n
        A = lambda x, y, text, **kw: dict(x=x, y=y, text=text, showarrow=False, xref="x", yref="y", **kw)
        mf = S["mdot"][i] * 1000
        inc = math.degrees(math.acos(max(-1.0, min(1.0, S["cos_i"][i])))) if S["alt"][i] > 0 else float("nan")
        col_txt = f"Collector {c.area:g} m^2: {S['Qcol'][i] / 1000:.2f} kW" + ((" (tracking)" if c.tracking else f", incidence {inc:.0f} deg") if S["alt"][i] > 0 else "")
        an = [A(g.SKY_W + 14, 22, col_txt, xanchor="left", font=dict(size=12, color=INK), bgcolor="rgba(255,255,255,0.88)", bordercolor="#e1e6ec", borderpad=4),
              A(W - 10, 22, f"<b>{clock_str(S['clock'][i])} solar time  ({r.t[i]:.1f} h after sunrise)</b>", xanchor="right", font=dict(size=12, color="white"),
                bgcolor="rgba(16,35,63,0.82)", borderpad=5)]
        night = S["alt"][i] <= 0
        # light label on the dark night sky, with a dark halo so it reads on any sky colour
        an.append(A(12, 12, "Night: sun below the horizon", xanchor="left", yanchor="top", font=dict(size=12, color="#eef2fb"),
                    bgcolor="rgba(10,18,40,0.55)", borderpad=3) if night else _NOANN())
        wide = g.tW >= 105
        an.append(A(g.tX + g.tW / 2, g.tY + 14, f"<b>{'top ' if n > 1 and wide else ''}{r.layers[0, i]:.1f} C</b>", font=dict(size=12, color="white")))
        an.append(_NOANN())
        if n > 1:
            an[-1] = (A(g.tX + g.tW / 2, g.tY + g.tH - 12, f"<b>{'bottom ' if wide else ''}{r.layers[-1, i]:.1f} C</b>", font=dict(size=12, color="white")))
        an.append(A(g.tX + g.tW / 2, 588, f"Tank {c.tank_L:g} L, {'stratified' if n > 1 else 'uniform'}: {S['E_tank_kWh'][i]:+.2f} kWh stored", font=dict(size=13, color=INK)))
        an.append(A(g.tX - g.insW - 6, g.tY + g.tH / 2, f"loss {S['Qloss'][i]:.0f} W", xanchor="right", font=dict(size=11, color=MUTED)))
        an += [A(g.eX + g.eW / 2, g.eY - 14, "<b>Evaporator</b>", font=dict(size=13, color=INK)),
               A(g.tbX, g.tbY - 76, "<b>Turbine</b>", font=dict(size=13, color=INK)),
               A(g.cX - 8, g.cY + 16, "<b>Condenser</b>", xanchor="right", font=dict(size=13, color=INK)),
               A(g.pX, g.pY + g.pR + 18, "<b>Pump</b>", font=dict(size=13, color=INK)),
               A(g.pX - 48, g.pY + 6, f"{S['Wp'][i]:.0f} W, {mf:.1f} g/s" if run else "off", xanchor="right", font=dict(size=11, color=MUTED)),
               A(W - 6, g.cY + g.cH + 24, (f"{S['Qc'][i] / 1000:.2f} kW to the air" if run else "idle") + f"<br>air {S['Ta'][i]:.1f} C", xanchor="right", align="right", font=dict(size=11, color=MUTED))]
        an.append(A(g.tbX + 80, g.tbY + 20, f"<b>W_net {S['Wnet'][i]:.0f} W</b>", xanchor="left", font=dict(size=14, color="#0b8f6e")) if run else _NOANN())
        names = ["Pump inlet", "Evaporator inlet", "Turbine inlet", "Turbine exit"]
        sts = [cyc.s1, cyc.s2, cyc.s3, cyc.s4] if run else [None] * 4
        for j, s in enumerate(sts):
            x, y = g.tags[j]
            txt = (f"<b>{j + 1}  {names[j]}</b><br>T {s.T:.1f} C   P {s.P:.0f} kPa<br>h {s.h:.1f} kJ/kg   s {s.s:.4f} kJ/kg-K<br>{phase_text(s)}"
                   if s else f"<b>{j + 1}  {names[j]}</b><br>idle")
            an.append(A(x - 6, y - 14, txt, xanchor="left", yanchor="top", align="left", font=dict(size=9.5, color=INK), bgcolor="rgba(255,255,255,0.94)",
                        bordercolor="#cfd6de", borderpad=3))
        F = faults_at_sample(r, i) if r.windows else []
        fb = self.fail_boxes(F)
        for kf in FAIL_SLOTS:
            if kf in fb:
                x0, y0, x1, y1, lab, lx, ly, anc = fb[kf]
                on_sky = night and lx < g.SKY_W and ly < 250                # a label drawn over the dark night sky
                an.append(A(lx, ly, f"<b>{lab}</b>", xanchor=anc, font=dict(size=12, color="#ffd2cf" if on_sky else "#c8332f"),
                            **(dict(bgcolor="rgba(120,20,20,0.75)", borderpad=3) if on_sky else {})))
            else:
                an.append(_NOANN())
        yb = 55
        an += [_NOANN(), _NOANN()]
        if F:
            an[-2] = (A(W - 14, yb, "<b>FAILURE: " + " + ".join(FAULT_TITLES[kf] for kf in F) + (" (bypassed, no work)" if "turbine" in F and run else "") + "</b>",
                        xanchor="right", font=dict(size=13, color="white"), bgcolor="#c8332f", borderpad=5))
            yb += 32
        if not run:
            why = ("Power outage: pump stopped" if "outage" in F else "Pump tripped" if "pump" in F
                   else f"Evaporator on backup: needs the tank above {c.Te + c.superheat + PINCH_FAIL:.1f} C" if "evaporator" in F and r.layers[0, i] < c.Te + c.superheat + PINCH_FAIL
                   else (f"Idle: tank top {r.layers[0, i]:.1f} C is below the {c.T_start:g} C start" if r.layers[0, i] < c.T_start else "Idle: lift too small") if c.pump_on
                   else "Pump off")
            an[-1] = (A(W - 14, yb, why, xanchor="right", font=dict(size=13, color="#c8332f"), bgcolor="rgba(255,255,255,0.94)", bordercolor="#c8332f", borderpad=5))
        return an

    # ------------------------------------------------------------ T-s labels and the step card
    def ts_annotations(self, cyc, i: int, tr) -> List[dict]:
        xa, ya = self.ts_xa, self.ts_ya
        dom = f"{xa} domain", f"{ya} domain"
        an = []
        if cyc is None:
            an.append(dict(x=0.5, y=0.5, xref=dom[0], yref=dom[1], text="The plant is idle at this time: no cycle", showarrow=False, font=dict(size=15, color=MUTED)))
            an += [_NOANN(), _NOANN()]
        else:
            an.append(dict(x=0.62, y=self.ts_T0 + 7, xref=xa, yref=ya, text="liquid + vapour (under the dome)", showarrow=False, font=dict(size=11, color=MUTED)))
            if tr:
                s, T = ts_at_h(self.steps_cur[tr[0]], tr[1])
                an.append(dict(x=0, y=1.0, xref=dom[0], yref=dom[1], xanchor="left", yanchor="bottom", showarrow=False, text=f"<b>{STEP_NAMES[tr[0]]}</b>", font=dict(size=15, color=STEP_COL[tr[0]])))
                an.append(dict(x=1, y=1.0, xref=dom[0], yref=dom[1], xanchor="right", yanchor="bottom", showarrow=False, text=f"T {T:.1f} C   s {s:.4f} kJ/kg-K", font=dict(size=12, color=INK)))
            else:
                an.append(dict(x=0, y=1.0, xref=dom[0], yref=dom[1], xanchor="left", yanchor="bottom", showarrow=False,
                               text=f"<b>Cycle at {clock_str(self.S['clock'][i])}</b>", font=dict(size=15, color=INK)))
                an.append(_NOANN())
        an.append(self.card(cyc, i, tr))
        return an

    def card(self, cyc, i: int, tr) -> dict:
        width = 58 if self.full else 46
        if cyc is None:
            body = wrap_html("The plant is idle at the selected time. Move the time slider to when it runs, or press Play the day, to trace the cycle.", width)
        elif tr is None:
            S = self.S
            head = f"<b>Cycle at {clock_str(S['clock'][i])}</b>"
            txt = (f"Boiling at {cyc.Te:.1f} C ({cyc.Pe:.0f} kPa), condensing at {cyc.Tc:.1f} C ({cyc.Pc:.0f} kPa). Net work {cyc.wnet:.2f} kJ/kg, "
                   f"cycle efficiency {cyc.eta_th * 100:.2f} % ({cyc.eta_th / cyc.carnot() * 100:.0f} % of Carnot). Mass flow {S['mdot'][i] * 1000:.1f} g/s, "
                   f"net power {S['Wnet'][i]:.0f} W. Press Trace the cycle (or one step) to follow one kilogram of R-134a around the loop.")
            body = head + "<br>" + wrap_html(txt, width)
        else:
            k, u, _ = tr
            head = f"<b><span style='color:{STEP_COL[k]}'>{STEP_NAMES[k]}{STEP_HEADS[k]}</span></b>"
            inside = self.parcel_cur[0] % 2 == 0
            cap = "The yellow parcel in the plant is inside this device." if inside else f"The parcel is in the pipe after this device, at state {[2, 3, 4, 1][k]}."
            body = head + "<br>" + wrap_html(step_card(cyc, k), width) + f"<br><span style='color:{MUTED}'><i>{cap}</i></span>"
        if self.full:
            pos = dict(x=0.505, y=self.card_top, xref="paper", yref="paper")
        else:
            pos = dict(x=0.6, y=0.9, xref="paper", yref="paper")
        return dict(**pos, xanchor="left", yanchor="top", align="left", showarrow=False, text=body, font=dict(size=11.5, color=INK),
                    bgcolor="white", bordercolor="#dfe4ea", borderwidth=1, borderpad=10)

    # ------------------------------------------------------------ one frame
    def frame(self, i: int, k: int, cyc, fr, steps, parcel=None):
        self.steps_cur = steps
        self.parcel_cur = parcel
        if cyc is not None and parcel is not None:
            piece, u = parcel
            step = piece >> 1
            u_ts = u if piece % 2 == 0 else 1.0
            tr = (step, u_ts, parcel_phase(cyc, piece, u, fr))
            focus = step if piece % 2 == 0 else -1
        else:
            tr, focus = None, -1
        data, shapes, ann = [], [], []
        if self.full:
            data += self.plant_traces(i, k, cyc, fr, parcel if cyc is not None else None)
            shapes += self.plant_shapes(i, cyc, focus)
            ann += self.plant_annotations(i, cyc)
        data += self.ts_traces(cyc, steps, tr)
        ann += self.ts_annotations(cyc, i, tr)
        for d in shapes + ann:                   # frames merge shapes and annotations slot by slot, so every slot says whether it shows
            d.setdefault("visible", True)
        return data, shapes, ann


def _ts_range(cycles) -> Tuple[float, float]:
    T0 = min([0.0] + [math.floor((c.Tc - 8) / 20) * 20 for c in cycles if c])
    S1 = max([1.0] + [math.ceil((max(c.s3.s, c.s4.s) + 0.05) * 10) / 10 for c in cycles if c])
    return T0, S1


class FastFramesFigure(go.Figure):
    """A Figure whose animation frames stay plain dicts.

    Plotly checks every property of every frame as a Figure is assembled: for the ~170 frames of the plant that is about
    95 % of the build time (several seconds). The frames are built by this module, so the checks are skipped: they are
    kept as dicts and added in to_dict(), which is what Streamlit and plotly.io read. .frames still returns Plotly
    Frame objects (checked when read), for tests and other code that inspect the frames."""

    def __init__(self, *args, raw_frames=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._raw_frames = raw_frames or []

    def to_dict(self):
        d = super().to_dict()
        d["frames"] = self._raw_frames
        return d

    @property
    def frames(self):
        return tuple(go.Frame(f) for f in self._raw_frames)


def plant_figure(r: PlantResult, hours: float, i0: int, speed: float = 1.0, layout: str = "full", height: Optional[int] = None) -> go.Figure:
    """The cutaway plant with the animated T-s diagram (layout 'full'), or the animated T-s diagram alone (layout 'ts').

    i0 is the output sample whose cycle "Trace the cycle" animates; "Play the day" (full layout) runs every 15 min
    (30 min for runs longer than a day)."""
    b = _Builder(r, layout)
    S = r.series
    every = 15.0 if hours <= 24 + 1e-9 else 30.0
    day_idx = [i for i in range(len(r.t)) if r.t[i] <= hours + 1e-9 and abs((r.t[i] * 60) % every) < 1e-6]
    if i0 not in day_idx:
        day_idx = sorted(set(day_idx) | {i0})
    cyc0, fr0, st0 = b.state(i0)
    cyc_day = {}
    if b.full:
        for i in day_idx:
            cyc_day[i] = b.state(i)
    b.ts_T0, S1 = _ts_range([v[0] for v in cyc_day.values()] + [cyc0])
    b.card_top = 0.33
    sched = cycle_schedule([plen(p) for p in b.g.pieces]) if cyc0 is not None else []
    frames = []
    names_c = []
    k = 0
    for j, (piece, u) in enumerate(sched):
        d, sh, an = b.frame(i0, k, cyc0, fr0, st0, (piece, u))
        nm = f"c{j}"
        names_c.append((nm, piece))
        frames.append(dict(data=d, layout=dict(shapes=sh, annotations=an), name=nm))
        k += 1
    names_d = []
    if b.full:
        b.reset_motion()
        for q, i in enumerate(day_idx):
            cyc, fr, st = cyc_day[i]
            d, sh, an = b.frame(i, q, cyc, fr, st, None)
            nm = f"d{i}"
            names_d.append(nm)
            frames.append(dict(data=d, layout=dict(shapes=sh, annotations=an), name=nm))
    # the starting picture: the parcel at the pump at i0 (or the day frame if the plant is idle then)
    b.reset_motion()
    d0, sh0, an0 = b.frame(i0, 0, cyc0, fr0, st0, sched[0] if sched else None)
    static = b.static_traces()
    n_static = len(static)
    idx_dyn = list(range(n_static, n_static + len(d0)))
    for f in frames:
        f["traces"] = idx_dyn
    fig = FastFramesFigure(data=static + d0, raw_frames=frames)
    dur_c = int(round(95 / max(0.25, speed)))
    anim = lambda names, dur: [names, dict(mode="immediate", frame=dict(duration=dur, redraw=True), transition=dict(duration=0), fromcurrent=False)]
    loops_all = [nm for nm, _ in names_c] * 4
    buttons_c = []
    if names_c:
        buttons_c.append(dict(label=f"⟳ Trace the cycle at {clock_str(S['clock'][i0])}", method="animate", args=anim(loops_all, dur_c)))
        for s in range(4):
            grp = [nm for nm, p in names_c if p >> 1 == s] * 6
            buttons_c.append(dict(label=STEP_NAMES[s].replace("  ", " "), method="animate", args=anim(grp, dur_c)))
    pause = dict(label="❚❚ Pause", method="animate", args=[[None], dict(mode="immediate", frame=dict(duration=0, redraw=False), transition=dict(duration=0))])
    menus = []
    if b.full:
        H_ = height or 1080
        plant_dom, ts_dom_y = [0.445, 1.0], [0.0, 0.30]
        fig.update_layout(
            xaxis=dict(range=[0, W], visible=False, fixedrange=True, domain=[0, 1]),
            yaxis=dict(range=[H, 0], visible=False, fixedrange=True, scaleanchor="x", domain=plant_dom),
            xaxis2=dict(range=[0.15, S1], domain=[0.065, 0.47], title=dict(text="Entropy s [kJ/kg-K]", font=dict(size=12)), anchor="y2", fixedrange=True,
                        showgrid=False, linecolor="#d5dbe3", mirror=True, dtick=0.2),
            yaxis2=dict(range=[b.ts_T0, 110], domain=ts_dom_y, title=dict(text="Temperature T [C]", font=dict(size=12)), anchor="x2", fixedrange=True,
                        gridcolor="#eef1f5", linecolor="#d5dbe3", mirror=True, dtick=20))
        menus.append(dict(type="buttons", direction="left", x=0.0, y=0.432, xanchor="left", yanchor="top", pad=dict(t=0, r=6), showactive=False,
                          buttons=[dict(label="▶ Play the day", method="animate", args=anim([n for n in names_d], 200)), pause]))
        if buttons_c:
            menus.append(dict(type="buttons", direction="left", x=0.0, y=0.345, xanchor="left", yanchor="bottom", pad=dict(t=0, r=6), showactive=True, active=0,
                              buttons=buttons_c, bgcolor="#f3f5f8"))
        k0 = day_idx.index(i0)
        steps = [dict(method="animate", label=clock_str(r.scenario.sunrise + r.t[i]),
                      args=[[f"d{i}"], dict(mode="immediate", frame=dict(duration=0, redraw=True), transition=dict(duration=0))]) for i in day_idx]
        fig.update_layout(sliders=[dict(active=k0, steps=steps, x=0.21, len=0.79, y=0.44, yanchor="top", pad=dict(t=22, b=0), ticklen=0, minorticklen=0,
                                        currentvalue=dict(visible=False), font=dict(size=1, color="rgba(0,0,0,0)"))])
    else:
        H_ = height or 600
        fig.update_layout(
            xaxis=dict(range=[0.15, S1], domain=[0.0, 0.56], title="Entropy s [kJ/kg-K]", fixedrange=True, showgrid=False, linecolor="#d5dbe3", mirror=True, dtick=0.2),
            yaxis=dict(range=[b.ts_T0, 110], domain=[0.0, 0.83], title="Temperature T [C]", fixedrange=True, gridcolor="#eef1f5", linecolor="#d5dbe3", mirror=True, dtick=20))
        if buttons_c:
            menus.append(dict(type="buttons", direction="left", x=0.0, y=1.0, xanchor="left", yanchor="top", pad=dict(t=0, r=6), showactive=True, active=0,
                              buttons=buttons_c + [pause], bgcolor="#f3f5f8"))
    # drawn at a fixed design size; the app scales the whole picture (text included) to fit the page, so labels never crowd
    fig.update_layout(width=DESIGN_W, height=H_, autosize=False, shapes=sh0, annotations=an0, updatemenus=menus, showlegend=False, margin=dict(l=8, r=8, t=8, b=44 if b.full else 8),
                      plot_bgcolor="white", paper_bgcolor="white", font=dict(family="Inter, Arial, sans-serif"),
                      dragmode=False, hovermode=False)
    return fig


def ts_figure_animated(r: PlantResult, i0: int, speed: float = 1.0, height: int = 560) -> go.Figure:
    return plant_figure(r, 24.0, i0, speed, layout="ts", height=height)


LEGEND_MD = ("<span style='display:inline-block;width:22px;height:6px;border-radius:3px;background:#257de0'></span> liquid &nbsp; "
             "<span style='display:inline-block;width:22px;height:6px;border-radius:3px;background:#8e5cd9'></span> two-phase (wet) &nbsp; "
             "<span style='display:inline-block;width:22px;height:6px;border-radius:3px;background:#f47230'></span> saturated vapour &nbsp; "
             "<span style='display:inline-block;width:22px;height:6px;border-radius:3px;background:#c8332f'></span> superheated vapour &nbsp; "
             "<span style='display:inline-block;width:22px;height:6px;border-radius:3px;background:linear-gradient(90deg,#3884d6,#f6c446,#d63031)'></span> water and air (colour = temperature)")
