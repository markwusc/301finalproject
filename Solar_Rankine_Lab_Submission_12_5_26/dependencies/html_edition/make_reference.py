"""Independent CoolProp reference values for the Verification section of the website.

    python make_reference.py     -> src/reference.json   (needs CoolProp; the website itself does not)

The website's R-134a model uses interpolation in tables generated once from CoolProp (src/tables.json). This script
recomputes a few properties and whole cycles *directly* with CoolProp at points that are not on the table grid, so
the page can compare the two. Reference state: ASHRAE (h = s = 0 for saturated liquid at -40 C).
"""
import json, os
import CoolProp.CoolProp as CP

F, K = "R134a", 273.15
CP.set_reference_state(F, "ASHRAE")
D = os.path.dirname(os.path.abspath(__file__))


def sat(T):
    t = T + K
    g = lambda out, q: CP.PropsSI(out, "T", t, "Q", q, F)
    return dict(T=T, P=g("P", 0) / 1e3, hf=g("H", 0) / 1e3, hg=g("H", 1) / 1e3, sf=g("S", 0) / 1e3, sg=g("S", 1) / 1e3)


def cycle(Te, Tc, sh, et, ep):
    Pe, Pc = CP.PropsSI("P", "T", Te + K, "Q", 0, F), CP.PropsSI("P", "T", Tc + K, "Q", 0, F)
    h1, s1 = CP.PropsSI("H", "T", Tc + K, "Q", 0, F), CP.PropsSI("S", "T", Tc + K, "Q", 0, F)
    wp = (CP.PropsSI("H", "P", Pe, "S", s1, F) - h1) / ep           # pump: isentropic compression / efficiency
    h2 = h1 + wp
    if sh > 0:
        h3, s3 = (CP.PropsSI(o, "P", Pe, "T", Te + sh + K, F) for o in ("H", "S"))
    else:
        h3, s3 = CP.PropsSI("H", "T", Te + K, "Q", 1, F), CP.PropsSI("S", "T", Te + K, "Q", 1, F)
    wt = et * (h3 - CP.PropsSI("H", "P", Pc, "S", s3, F))            # turbine: isentropic drop x efficiency
    h4 = h3 - wt
    hg = CP.PropsSI("H", "T", Tc + K, "Q", 1, F)
    return dict(Te=Te, Tc=Tc, sh=sh, et=et, ep=ep, wp=wp / 1e3, wt=wt / 1e3, qin=(h3 - h2) / 1e3, wnet=(wt - wp) / 1e3,
                eta=(wt - wp) / (h3 - h2), x4=(h4 - h1) / (hg - h1) if h4 < hg else None, h1=h1 / 1e3, h2=h2 / 1e3, h3=h3 / 1e3, h4=h4 / 1e3)


out = {
    "coolprop": CP.get_global_param_string("version"),
    "sat": [sat(T) for T in (7.3, 17.3, 34.6, 42.7, 58.1, 66.6, 83.9, 91.7)],
    "cycles": [cycle(*a) for a in ((75, 30, 0, .8, .7), (60, 25, 0, .8, .7), (85, 35, 0, .85, .75), (75, 30, 10, .8, .7), (90, 40, 15, .7, .6), (50, 20, 0, .6, .5))],
    "curve": [cycle(Te, 30, 0, .8, .7) for Te in range(40, 91, 5)],
}
json.dump(out, open(os.path.join(D, "src", "reference.json"), "w"), separators=(",", ":"))
print("src/reference.json", os.path.getsize(os.path.join(D, "src", "reference.json")), "bytes, CoolProp", out["coolprop"])
