/* Solar Rankine Lab v3 - plant model, scenarios, equipment failures and game rules (no interface code).
 * JavaScript port of app/core/scenarios.py, plant.py and game.py. Uses Lab (core.js) for
 * R-134a properties, the Rankine cycle and the solar functions.
 */
const Game = (function () {
"use strict";
const L = Lab, K = L.K;

// ===================================================================== scenarios
const LAT = 34.05;
// Downtown Los Angeles 1991-2020 normals averaged by season (see scenarios.py)
const SEASONS = {
  winter: { day: 15, label: "Winter (15 Jan)", t_max: 19.9, t_min: 9.5, sun: 0.71 },
  spring: { day: 105, label: "Spring (15 Apr)", t_max: 22.2, t_min: 12.8, sun: 0.71 },
  summer: { day: 196, label: "Summer (15 Jul)", t_max: 27.3, t_min: 17.7, sun: 0.77 },
  fall: { day: 288, label: "Fall (15 Oct)", t_max: 25.6, t_min: 15.0, sun: 0.73 },
};
const CASES = ["best", "worst"], CASE_DT = { best: -2.0, worst: 2.0 };
const EFF_RANGES = { eta_t: [[0.55, 0.65], [0.78, 0.88]], eta_p: [[0.40, 0.50], [0.65, 0.80]], eta0: [[0.55, 0.65], [0.72, 0.82]] };
const BASIC_EFF = { eta_t: 0.80, eta_p: 0.70, eta0: 0.75 };
const T_TANK0_RANGE = [25.0, 55.0];

function mulberry32(a) { return function () { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const r3 = (x) => Math.round(x * 1000) / 1000, r1 = (x) => Math.round(x * 10) / 10;

function scenarioInfo(sc) {
  const s = SEASONS[sc.season];
  const T_mean = 0.5 * (s.t_max + s.t_min) + CASE_DT[sc.case], T_swing = s.t_max - s.t_min;
  const daylight = L.daylight_hours(LAT, s.day), sunrise = 12.0 - 0.5 * daylight;
  return { day: s.day, lat: LAT, clearness: sc.case === "best" ? 1.0 : s.sun, T_mean, T_swing,
    T_amb_min: T_mean - 0.5 * T_swing, T_amb_max: T_mean + 0.5 * T_swing, daylight, sunrise, sunset: 24 - sunrise,
    label: `${s.label}, ${sc.case} case`, faults: sc.faults || [], hours: sc.hours || HOURS };
}
const limitOf = (sc, name) => { for (const [n, lo, hi] of sc.limits || []) if (n === name) return [lo, hi]; return null; };
function randomScenario(difficulty, rnd, season, kase) {
  rnd = rnd || Math.random;
  const seasons = Object.keys(SEASONS);
  const s = season || seasons[Math.floor(rnd() * seasons.length)], c = kase || CASES[Math.floor(rnd() * 2)];
  const T0 = r1(T_TANK0_RANGE[0] + rnd() * (T_TANK0_RANGE[1] - T_TANK0_RANGE[0]));
  const limits = difficulty === "engineer" ? Object.entries(EFF_RANGES).map(([n, [f, cl]]) =>
    [n, r3(f[0] + rnd() * (f[1] - f[0])), r3(cl[0] + rnd() * (cl[1] - cl[0]))]) : [];
  return { season: s, case: c, T_tank0: T0, limits };
}

// ===================================================================== plant model
const CP_W = 4186.0, K_INS = 0.025, H_OUT = 10.0, PINCH = 5.0, COND_APPROACH = 3.0, MIN_LIFT = 6.0, RAMP = 3.0, TE_MAX = 95.0;
const M_COL = 0.015, G_MIX = 2.0, G_INV = 200.0, HOURS = 48.0;
const PINCH_FAIL = 20.0, COND_APPROACH_FAIL = 25.0;   // degraded evaporator and condenser during a failure
const INSULATION_LEVELS = { poor: 1.0, standard: 5.0, good: 10.0 };
const DEFAULT_CONFIG = { difficulty: "basic", area: 8.0, T_max: 95.0, tracking: true, tilt: 30.0, eta0: 0.75, a1: 1.5, a2: 0.005,
  tank_L: 500.0, insulation: "standard", ins_cm: 5.0, Te: 75.0, Tc: 30.0, superheat: 0.0, T_start: 82.0, pump_W: 30.0,
  eta_t: 0.80, eta_p: 0.70, pump_on: true, valve_open: true, collector_on: true };
const layersOf = (c) => (c.difficulty === "engineer" ? 10 : 1);
const thicknessOf = (c) => (c.difficulty === "engineer" ? c.ins_cm : INSULATION_LEVELS[c.insulation]);
function basicLock(c) { c = Object.assign({}, DEFAULT_CONFIG, c);
  return c.difficulty === "basic" ? Object.assign(c, { tracking: true, superheat: 0.0 }, BASIC_EFF) : c; }

function tankGeometry(V_L) { const V = V_L / 1000, D = Math.pow(2 * V / Math.PI, 1 / 3), H = 2 * D;
  return { D, H, A_side: Math.PI * D * H, A_end: Math.PI * D * D / 4 }; }
const tankU = (cm) => 1.0 / (cm / 100.0 / K_INS + 1.0 / H_OUT);
function tankUA(V_L, cm) { const g = tankGeometry(V_L); return tankU(cm) * (g.A_side + 2 * g.A_end); }
function layerUA(V_L, cm, n) { const g = tankGeometry(V_L), U = tankU(cm), ua = new Array(n).fill(U * g.A_side / n);
  ua[0] += U * g.A_end; ua[n - 1] += U * g.A_end; return ua; }

const clip01 = (x) => (x < 0 ? 0 : x > 1 ? 1 : x);
const cycCache = new Map();
function cycleAt(c, Tc) {
  const key = `${c.Te}|${Tc.toFixed(4)}|${c.superheat}|${c.eta_t}|${c.eta_p}|${c.valve_open}`;
  let v = cycCache.get(key);
  if (!v) { v = L.solve_cycle(c.Te, Math.round(Tc * 1e4) / 1e4, c.superheat, c.eta_t, c.eta_p, c.valve_open);
    if (cycCache.size > 5000) cycCache.clear(); cycCache.set(key, v); }
  return v;
}
// ===================================================================== equipment failures (v3)
/* The scenario stores each failure as [kind, anchor, day, offset_h, duration_h]:
 *   anchor "start"  offset hours after the plant first starts on that day, kept inside that run (equipment fails while it runs;
 *                   if the plant never starts that day, offset + 4 h after sunrise)
 *   anchor "clock"  offset hours after that day's sunrise
 * simulate() resolves them into windows [kind, t0, t1] (hours after the first sunrise). While one is active:
 *   pump        refrigerant pump trips: no flow
 *   collector   sun tracker loses power: the aperture freezes at its last angle (a fixed collector is unaffected)
 *   charging    tank charging line blocked: the collector's heat never reaches the tank
 *   evaporator  hot-water circulator on backup flow: the evaporator needs a PINCH_FAIL pinch instead of PINCH
 *   turbine     turbine trips: the trip valve closes and the vapour goes through the bypass throttle
 *   condenser   condenser fan loses power: the condenser runs COND_APPROACH_FAIL above the air
 *   outage      power outage (placed at night): pump, fan and tracker stop                                  */
const FAULTS = {
  pump: { device: "Pump", title: "Pump trip", when: "run", dur: [3.0, 7.0],
    what: "The refrigerant pump motor trips. Nothing circulates, so the turbine stops; the tank keeps the heat it has and keeps collecting." },
  collector: { device: "Collector", title: "Sun tracker loses power", when: "day", dur: [3.0, 6.0],
    what: "The tracker motor loses power and the collector freezes at its last angle. As the sun moves on, less of the beam hits the aperture. A fixed-tilt collector has no tracker to lose." },
  charging: { device: "Storage tank", title: "Tank charging line blocked", when: "day", dur: [2.0, 5.0],
    what: "The collector loop is blocked. The collector still absorbs sunlight, but none of its heat reaches the tank." },
  evaporator: { device: "Evaporator", title: "Evaporator circulator on backup", when: "run", dur: [3.0, 7.0],
    what: `The hot-water circulator through the evaporator drops to backup flow, so the evaporator needs a ${PINCH_FAIL} K pinch instead of ${PINCH} K: the tank must be hotter to boil the refrigerant.` },
  turbine: { device: "Turbine", title: "Turbine trip", when: "run", dur: [2.0, 6.0],
    what: "The turbine trip valve closes and the vapour goes through the bypass throttle. The pump keeps circulating, so the tank is still drained and the pump still uses power, but no work comes out." },
  condenser: { device: "Condenser", title: "Condenser fan loses power", when: "run", dur: [3.0, 7.0],
    what: `Natural convection only: the condenser must run ${COND_APPROACH_FAIL} K above the air instead of ${COND_APPROACH} K. A higher back pressure means less work per kg, or no run at all when the lift gets too small.` },
  outage: { device: "Whole plant", title: "Night power outage", when: "night", dur: [4.0, 9.0],
    what: "The plant loses power at night: the pump, condenser fan and tracker stop, so the heat stored in the tank cannot be turned into work until power returns." },
};
const FAULT_KINDS = Object.keys(FAULTS), FAIL_RANDOM_N = 3, FAIL_HOURS = { single: 48.0, random: 72.0 };
function activeFaults(si, th) { const a = {}; for (const [k, t0, t1] of si.faults) if (th >= t0 && th < t1) a[k] = t0; return a; }
/* cos(incidence) of a tracker frozen at the sun direction of clock0 (same day: same declination) */
function frozenCos(si, clock, clock0, sin_alt) {
  if (sin_alt <= 0) return 0.0;
  const [s0] = L.sun_position(clock0, si.lat, si.day);
  if (s0 <= 0) return Math.max(0, sin_alt);                         // frozen at night: parked flat
  const d = L.declination_deg(si.day) * Math.PI / 180, dw = 15.0 * (clock - clock0) * Math.PI / 180;
  return Math.max(0, Math.sin(d) ** 2 + Math.cos(d) ** 2 * Math.cos(dw));
}
/* draw failure specs for a kind ("random" = FAIL_RANDOM_N different kinds, one per day) */
function drawFaults(kind, si, rnd) {
  const dl = si.daylight;
  const one = (k, day) => { const f = FAULTS[k], dur = r1(f.dur[0] + rnd() * (f.dur[1] - f.dur[0]));
    if (f.when === "run") return [k, "start", day, r1(0.5 + rnd() * 2.5), dur];
    const [lo, hi] = f.when === "day" ? [1.5, Math.max(1.5, dl - dur - 0.5)] : [dl + 0.5, dl + 3.0];
    return [k, "clock", day, r1(lo + rnd() * (hi - lo)), dur]; };
  if (kind !== "random") return [one(kind, 0)];
  const pool = FAULT_KINDS.slice(), out = [];
  for (let d = 0; d < FAIL_RANDOM_N; d++) out.push(one(pool.splice(Math.floor(rnd() * pool.length), 1)[0], d));
  return out;
}
/* resolve the specs into windows for this design; "start" anchors need a run without that failure first */
function resolveFaults(c, sc) {
  const specs = sc.faults || [], H = sc.hours || HOURS, done = [];
  if (specs.length && Array.isArray(specs[0]) && typeof specs[0][1] === "number") return specs.slice();   // already windows
  const fit = (k, t0, dur) => { const t1 = Math.min(H - 6.0, t0 + dur); return t1 > t0 ? [k, r1(t0), r1(t1)] : null; };
  for (const [k, at, day, off, dur] of specs) if (at === "clock") { const w = fit(k, 24 * day + off, dur); if (w) done.push(w); }
  for (const [k, at, day, off, dur] of specs.filter((x) => x[1] === "start").sort((a, b) => a[2] - b[2])) {
    const pre = simulate(c, Object.assign({}, sc, { faults: done.slice().sort((a, b) => a[1] - b[1]) })), lo = 24 * day, S = pre.series;
    // strike while it runs: offset after the first start that day, but inside that run (at most 60 % of the way through)
    let t0 = NaN; for (let i = 0; i < pre.t.length; i++) if (pre.t[i] >= lo && pre.t[i] < lo + 24 && S.frac[i] > 0.05) {
      let j = i; while (j + 1 < pre.t.length && S.frac[j + 1] > 0.05) j++;
      t0 = pre.t[i] + Math.min(off, 0.6 * (pre.t[j] - pre.t[i])); break; }
    const w = fit(k, Number.isFinite(t0) ? t0 : lo + 4.0 + off, dur); if (w) done.push(w);
  }
  return done.sort((a, b) => a[1] - b[1]);
}

function weather(si, clock, c) {
  const [sin_alt, alt] = L.sun_position(clock, si.lat, si.day);
  const dni = L.beam_irradiance(sin_alt, si.day, si.clearness);
  const cos_i = c.tracking ? (sin_alt > 0 ? 1.0 : 0.0) : L.cos_incidence(clock, si.lat, si.day, c.tilt);
  const Ta = L.ambient_temperature(clock, si.T_mean, si.T_swing);
  return { alt, dni, cos_i, Ta, sin_alt };
}
/* incidence angle of the beam on the aperture [deg] (0 = normal) */
const incidenceDeg = (cos_i) => (cos_i > 0 ? Math.acos(Math.min(1, cos_i)) * 180 / Math.PI : NaN);

function instant(c, si, t_s, T) {
  const n = T.length, th = t_s / 3600.0, clock = (si.sunrise + th) % 24.0;
  const w = weather(si, clock, c), F = si.faults.length ? activeFaults(si, th) : {};
  let fmask = 0; FAULT_KINDS.forEach((k, j) => { if (k in F) fmask |= 1 << j; });
  const frozen = c.tracking ? ("collector" in F ? F.collector : "outage" in F ? F.outage : null) : null;
  const cos_i = frozen === null ? w.cos_i : frozenCos(si, clock, (si.sunrise + frozen) % 24.0, w.sin_alt), G = w.dni * cos_i;
  const T_top = T[0], T_bot = T[n - 1];
  const taper = clip01((c.T_max - T_top) / 3.0);
  const Qcol = c.collector_on && !("charging" in F) ? L.collector_heat(G, T_bot, w.Ta, c.area, c.eta0, c.a1, c.a2) * taper : 0.0;
  const Tc = Math.max(c.Tc, w.Ta + ("condenser" in F ? COND_APPROACH_FAIL : COND_APPROACH));
  const pinch = "evaporator" in F ? PINCH_FAIL : PINCH, valve = c.valve_open && !("turbine" in F);
  let frac = 0.0;
  if (c.pump_on && !("pump" in F) && !("outage" in F)) { frac = clip01((T_top - c.T_start) / RAMP); frac *= clip01(T_top - (c.Te + c.superheat + pinch)); frac *= clip01((c.Te - Tc - MIN_LIFT) / 2.0); }
  let Tavg = 0; for (const v of T) Tavg += v; Tavg /= n;
  const out = { clock, alt: w.alt, dni: w.dni, cos_i, G, Ta: w.Ta, T_top, T_bot, T_avg: Tavg, Tc, Qcol, frac,
    mdot: 0, Qev: 0, Qc: 0, Wt: 0, Wp: 0, Wnet: 0, Ex: 0, Pe: NaN, Pc: NaN, x4: NaN, eta_th: 0, pinch, valve: valve ? 1 : 0, fmask };
  if (frac > 0) {
    const cyc = cycleAt(valve === c.valve_open ? c : Object.assign({}, c, { valve_open: valve }), Tc), m = frac * c.pump_W / 1000.0 / cyc.wp, Qev = m * cyc.qin * 1000.0;
    Object.assign(out, { mdot: m, Qev, Qc: m * cyc.qout * 1000.0, Wt: m * cyc.wt * 1000.0, Wp: m * cyc.wp * 1000.0,
      Wnet: m * cyc.wnet * 1000.0, Pe: cyc.Pe, Pc: cyc.Pc, x4: cyc.x4 !== null ? cyc.x4 : 1.0, eta_th: cyc.eta_th });
    out.Ex = Qev * (1.0 - (w.Ta + K) / (T_top + K));
  }
  return out;
}
function makeRhs(c, si, n, Mi, ua) {
  return (t, y) => {
    const T = y.slice(0, n), d = instant(c, si, t, T), Qcol = d.Qcol, Qev = d.Qev, Ta = d.Ta, Tret_set = c.Te + d.pinch;
    const mc = M_COL * c.area * clip01(Qcol / 20.0), Tco = T[n - 1] + (mc > 0 ? Qcol / (mc * CP_W) : 0);
    const dTev = Math.max(T[0] - Tret_set, 2.0), me = Qev / (CP_W * dTev), Tret = T[0] - dTev, F = mc - me;
    const out = new Array(n + 9); let loss = 0;
    for (let i = 0; i < n; i++) {
      let q = 0;
      if (i === 0) q += mc * CP_W * (Tco - T[0]);
      if (i === n - 1) q += me * CP_W * (Tret - T[n - 1]);
      if (i > 0 && F > 0) q += F * CP_W * (T[i - 1] - T[i]);
      if (i < n - 1 && F < 0) q += -F * CP_W * (T[i + 1] - T[i]);
      if (i > 0) q += (G_MIX + G_INV * Math.max(0, T[i] - T[i - 1])) * (T[i - 1] - T[i]);
      if (i < n - 1) q += (G_MIX + G_INV * Math.max(0, T[i + 1] - T[i])) * (T[i + 1] - T[i]);
      const ql = ua[i] * (T[i] - Ta); loss += ql;
      out[i] = (q - ql) / (Mi * CP_W);
    }
    out[n] = d.G * c.area; out[n + 1] = Qcol; out[n + 2] = Qev; out[n + 3] = loss; out[n + 4] = d.Wt; out[n + 5] = d.Wp;
    out[n + 6] = d.Qc; out[n + 7] = d.Ex; out[n + 8] = d.mdot;
    return out;
  };
}
// Dormand-Prince RK45 (scipy's pair and step controller), landing exactly on a uniform output grid.
const DP_C = [0, 1 / 5, 3 / 10, 4 / 5, 8 / 9, 1, 1];
const DP_A = [[], [1 / 5], [3 / 40, 9 / 40], [44 / 45, -56 / 15, 32 / 9], [19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729],
  [9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656], [35 / 384, 0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84]];
const DP_E = [71 / 57600, 0, -71 / 16695, 71 / 1920, -17253 / 339200, 22 / 525, -1 / 40];
function integrate(f, y0, tEnd, grid, rtol, atol, onGrid) {
  const n = y0.length; let t = 0, y = y0.slice(), h = 10.0, gi = 1, k1 = f(t, y), nfev = 1;
  onGrid(0, t, y);
  while (t < tEnd - 1e-9) {
    const tNext = Math.min(gi * grid, tEnd);
    let hUse = Math.min(h, grid, tNext - t), truncated = hUse < Math.min(h, grid) - 1e-12, ynew, k;
    for (;;) {
      k = [k1];
      for (let s = 1; s < 7; s++) {
        const ys = new Array(n);
        for (let i = 0; i < n; i++) { let a = 0; for (let j = 0; j < s; j++) a += DP_A[s][j] * k[j][i]; ys[i] = y[i] + hUse * a; }
        k.push(f(t + DP_C[s] * hUse, ys)); nfev++; if (s === 6) ynew = ys;
      }
      let sum = 0;
      for (let i = 0; i < n; i++) { let e = 0; for (let j = 0; j < 7; j++) e += DP_E[j] * k[j][i]; e *= hUse;
        const sc = atol[i] + Math.max(Math.abs(y[i]), Math.abs(ynew[i])) * rtol; sum += (e / sc) * (e / sc); }
      const norm = Math.sqrt(sum / n);
      if (norm < 1) { const fac = norm === 0 ? 10 : Math.min(10, 0.9 * Math.pow(norm, -0.2)), hn = hUse * fac; h = truncated ? Math.max(hn, h) : hn; break; }
      hUse *= Math.max(0.2, 0.9 * Math.pow(norm, -0.2)); truncated = false; h = hUse;
      if (hUse < 1e-6) throw new Error("step size too small");
    }
    t = Math.abs(t + hUse - tNext) < 1e-6 ? tNext : t + hUse; y = ynew; k1 = k[6];
    if (Math.abs(t - gi * grid) < 1e-6) { onGrid(gi, t, y); gi++; }
  }
  return nfev;
}

const simCache = new Map();
function simulate(cIn, sc, rtol = 1e-6, step_min = 5.0) {
  const c = basicLock(cIn), key = JSON.stringify([c, sc, rtol]);
  if (simCache.has(key)) return simCache.get(key);
  const si = scenarioInfo(sc), n = layersOf(c), Mi = c.tank_L / n, ua = layerUA(c.tank_L, thicknessOf(c), n);
  if (si.faults.length) si.faults = resolveFaults(c, sc);
  const HR = si.hours, tEnd = HR * 3600.0, grid = step_min * 60.0;
  const y0 = new Array(n).fill(sc.T_tank0).concat(new Array(9).fill(0));
  const atol = new Array(n).fill(1e-6).concat([1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-3, 1e-9]);
  const times = [], states = [];
  const nfev = integrate(makeRhs(c, si, n, Mi, ua), y0, tEnd, grid, rtol, atol, (gi, t, y) => { times.push(t); states.push(y.slice()); });
  const N = times.length, keys = ["clock", "alt", "dni", "cos_i", "G", "Ta", "T_top", "T_bot", "T_avg", "Tc", "Qcol", "frac", "mdot", "Qev", "Qc", "Wt", "Wp", "Wnet", "Pe", "Pc", "x4", "eta_th", "valve", "fmask"];
  const S = {}; keys.forEach((q) => (S[q] = new Float64Array(N)));
  S.Qloss = new Float64Array(N); S.E_tank_kWh = new Float64Array(N); S.Q_store = new Float64Array(N);
  const th = new Float64Array(N), layers = [];
  for (let j = 0; j < n; j++) layers.push(new Float64Array(N));
  for (let i = 0; i < N; i++) {
    const T = states[i].slice(0, n), d = instant(c, si, times[i], T);
    for (const q of keys) S[q][i] = d[q];
    th[i] = times[i] / 3600.0;
    let ql = 0, e = 0; for (let j = 0; j < n; j++) { layers[j][i] = T[j]; ql += ua[j] * (T[j] - d.Ta); e += Mi * CP_W * (T[j] - sc.T_tank0); }
    S.Qloss[i] = ql; S.E_tank_kWh[i] = e / 3.6e6; S.Q_store[i] = d.Qcol - d.Qev - ql;
  }
  const wh = 1 / 3600, running = Array.from(S.frac, (v) => v > 0.05), night = Array.from(S.alt, (v) => v <= 0);
  const dt = new Float64Array(N);
  for (let i = 0; i < N; i++) dt[i] = i === 0 ? th[1] - th[0] : i === N - 1 ? th[N - 1] - th[N - 2] : 0.5 * (th[i + 1] - th[i - 1]);
  function totals(a, b) {
    let i0 = 0; while (i0 < N && th[i0] < a - 1e-9) i0++;
    let i1 = N - 1; while (i1 > 0 && th[i1] > b + 1e-9) i1--;
    const D = states[i1].slice(n).map((v, q) => (v - states[i0][n + q]) * wh);
    const [E_in, E_col, E_ev, E_loss, Wt, Wp, Qc, Ex, mass] = [D[0], D[1], D[2], D[3], D[4], D[5], D[6], D[7], D[8] / wh];
    const Wn = Wt - Wp;
    let dU = 0; for (let j = 0; j < n; j++) dU += Mi * CP_W * (layers[j][i1] - layers[j][i0]); dU *= wh;
    let run = 0, nrun = 0, eNight = 0, peak = -Infinity, tmax = -Infinity, tmin = Infinity, x4 = NaN, pe = NaN, fl = 0, df = 0;
    for (let i = i0; i <= i1; i++) {
      const w = dt[i] * (i === i0 || i === i1 ? 0.5 : 1), after = night[i] && th[i] > 1.0;
      if (running[i]) { run += w; if (after) nrun += w; if (!(x4 <= S.x4[i])) x4 = S.x4[i]; if (!(pe >= S.Pe[i])) pe = S.Pe[i];
        if (S.Tc[i] > c.Tc + 1e-6) fl += w; }
      if (layers[0][i] > c.T_max - 1.0) df += w;
      if (i < i1) { const a2 = night[i + 1] && th[i + 1] > 1.0; eNight += 0.5 * ((after ? S.Wnet[i] : 0) + (a2 ? S.Wnet[i + 1] : 0)) * (th[i + 1] - th[i]); }
      if (S.Wnet[i] > peak) peak = S.Wnet[i];
      for (let j = 0; j < n; j++) { const v = layers[j][i]; if (v > tmax) tmax = v; if (v < tmin) tmin = v; }
    }
    return { E_incident_Wh: E_in, E_collector_Wh: E_col, E_evaporator_Wh: E_ev, E_loss_Wh: E_loss, W_turbine_Wh: Wt, W_pump_Wh: Wp,
      W_net_Wh: Wn, Q_condenser_Wh: Qc, dU_tank_Wh: dU, eta_collector: E_in > 0 ? E_col / E_in : 0, eta_cycle: E_ev > 0 ? Wn / E_ev : 0,
      eta_daily: E_in > 0 ? Wn / E_in : 0, eta_II: Ex > 0 ? Wn / Ex : 0, run_hours: run, night_run_hours: nrun, W_after_sunset_Wh: eNight,
      peak_W_net: peak, Ts_max: tmax, Ts_min: tmin, x4_min: x4, Pe_max: pe, float_hours: fl, defocus_hours: df, mass_kg: mass,
      resid_tank_Wh: dU - (E_col - E_ev - E_loss), resid_cycle_Wh: E_ev - Qc - Wn };
  }
  const kpi = totals(0, 24);
  let s0 = -1; for (let i = 0; i < N && th[i] <= 24; i++) if (running[i]) { s0 = i; break; }
  let survive;
  if (s0 >= 0) { const ts = th[s0]; let ok = ts + 24 <= HR, fail = NaN;
    for (let i = s0; i < N && th[i] <= ts + 24 + 1e-9; i++) if (!(S.Wnet[i] > 0)) { ok = false; fail = th[i]; break; }
    const w = totals(ts, ts + 24); survive = { start_h: ts, passed: ok, fail_h: fail, w_W_net_Wh: w.W_net_Wh, w_peak_W_net: w.peak_W_net, w_eta_cycle: w.eta_cycle };
  } else survive = { start_h: NaN, passed: false, fail_h: NaN, w_W_net_Wh: 0, w_peak_W_net: 0, w_eta_cycle: 0 };
  const balance = { resid_tank_Wh: kpi.resid_tank_Wh, resid_cycle_Wh: kpi.resid_cycle_Wh,
    resid_tank_rel: Math.abs(kpi.resid_tank_Wh) / Math.max(kpi.E_collector_Wh, 1e-9), resid_cycle_rel: Math.abs(kpi.resid_cycle_Wh) / Math.max(kpi.E_evaporator_Wh, 1e-9),
    UA: ua.reduce((a, b) => a + b, 0), layers: n };
  // failures: totals over the whole run, and whether the plant was making power again after the last one
  const kpiRun = totals(0, HR);
  let recovery = null;
  if (si.faults.length) { const end = Math.max(...si.faults.map((f) => f[2])); let back = NaN;
    for (let i = 0; i < N; i++) if (th[i] >= end && running[i] && S.Wnet[i] > 0) { back = th[i]; break; }
    recovery = { last_end_h: end, recovered: Number.isFinite(back), back_h: back, delay_h: back - end }; }
  const res = { config: c, scenario: sc, info: si, t: th, series: S, layers, kpi, kpiRun, recovery, survive, balance, nfev };
  if (simCache.size > 40) simCache.delete(simCache.keys().next().value);
  simCache.set(key, res);
  return res;
}
/* the cycle state points at output sample i (null when the plant is idle) */
function cycleAtSample(r, i) { const S = r.series; if (!(S.frac[i] > 0.01)) return null;
  const v = S.valve[i] > 0.5; return cycleAt(v === r.config.valve_open ? r.config : Object.assign({}, r.config, { valve_open: v }), S.Tc[i]); }
/* failures active at output sample i, as kinds */
const faultsAtSample = (r, i) => FAULT_KINDS.filter((k, j) => r.series.fmask[i] & (1 << j));

// ===================================================================== game rules
const W_MIN_EFF = 300.0;
const MODES = {
  efficiency: { title: "Highest Thermal Efficiency", unit: "%", fmt: (v) => v.toFixed(2) + " %",
    goal: `Reach the highest cycle thermal efficiency (net work / heat into the evaporator) while producing at least ${W_MIN_EFF} Wh of net work over the day.` },
  output: { title: "Max Total Output", unit: "kWh", fmt: (v) => v.toFixed(3) + " kWh",
    goal: "Produce as much net work as possible over the day (sunrise to the next sunrise)." },
  survive: { title: "Survive 24 h", unit: "kWh", fmt: (v) => v.toFixed(3) + " kWh",
    goal: "Once the plant starts, keep the net power positive for the next 24 hours, through the night and into the next morning. Among runs that survive, more net work scores higher." },
};
// Equipment Failure: one mode per failure kind (grouped on the main page under one card), plus Random
const FAIL_GOAL = (H) => `Keep the plant producing through the failure. The score is the net work over the whole ${H} h run, and the plant must be making power again after the last failure clears.`;
for (const k of FAULT_KINDS) MODES["fail_" + k] = { title: `Failure: ${FAULTS[k].title}`, short: FAULTS[k].title, group: "failure", fail: k, unit: "kWh",
  fmt: (v) => v.toFixed(3) + " kWh", goal: `${FAULTS[k].what} It strikes on day 1. ${FAIL_GOAL(FAIL_HOURS.single)}` };
MODES.fail_random = { title: "Failure: Random breakdowns", short: "Random breakdowns (3 days)", group: "failure", fail: "random", unit: "kWh", fmt: (v) => v.toFixed(3) + " kWh",
  goal: `${FAIL_RANDOM_N} different equipment failures strike at random times over three days, one per day. ${FAIL_GOAL(FAIL_HOURS.random)}` };
const FAILURE_CARD = { title: "Equipment Failure",
  text: "Something breaks: a pump trip, a frozen tracker, a blocked charging line, a turbine or condenser fault, or a night power outage. Design a plant that rides through it. Basic shows the failure in the briefing; Engineer keeps it hidden until after the run." };
const isFailMode = (mode) => !!(mode && MODES[mode] && MODES[mode].group === "failure");
const CONTROLS = [
  ["area", "Collector area [m^2]", 2.0, 20.0, 0.5, "Collector", false],
  ["T_max", "Collector defocus temperature [C]", 80.0, 99.0, 0.5, "Collector", false],
  ["tracking", "Sun tracking", null, null, null, "Collector", true],
  ["tilt", "Fixed tilt from horizontal [deg]", 0.0, 80.0, 1.0, "Collector", true],
  ["eta0", "Optical efficiency [-]", null, null, 0.005, "Collector", true],
  ["tank_L", "Tank volume [L]", 100.0, 2000.0, 50.0, "Storage tank", false],
  ["insulation", "Insulation level", null, null, null, "Storage tank", false],
  ["ins_cm", "Insulation thickness [cm]", 0.5, 20.0, 0.5, "Storage tank", true],
  ["Te", "Evaporating temperature [C]", 40.0, 95.0, 0.5, "Power cycle", false],
  ["Tc", "Condensing temperature [C]", 10.0, 50.0, 0.5, "Power cycle", false],
  ["superheat", "Superheat [K]", 0.0, 15.0, 0.5, "Power cycle", true],
  ["T_start", "Plant start temperature (tank top) [C]", 45.0, 99.0, 0.5, "Power cycle", false],
  ["pump_W", "Pump input power at full flow [W]", 5.0, 100.0, 1.0, "Power cycle", false],
  ["eta_t", "Turbine isentropic efficiency [-]", null, null, 0.005, "Power cycle", true],
  ["eta_p", "Pump isentropic efficiency [-]", null, null, 0.005, "Power cycle", true],
];
function controlsFor(difficulty, sc) {
  const out = [];
  for (let [name, label, lo, hi, step, group, eng] of CONTROLS) {
    if (difficulty === "basic" && (eng || name === "ins_cm")) continue;
    if (difficulty === "engineer" && name === "insulation") continue;
    if (name === "eta0" || name === "eta_t" || name === "eta_p") { const lim = limitOf(sc, name) || [BASIC_EFF[name], BASIC_EFF[name]]; lo = lim[0]; hi = lim[1]; }
    out.push([name, label, lo, hi, step, group]);
  }
  return out;
}
function defaultConfig(difficulty, sc) {
  const c = Object.assign({}, DEFAULT_CONFIG, { difficulty });
  if (difficulty === "engineer") for (const [n, lo, hi] of sc.limits) c[n] = r3(0.5 * (lo + hi));
  const si = scenarioInfo(sc);
  c.Tc = Math.max(c.Tc, Math.ceil(si.T_amb_min + COND_APPROACH + 1.0));
  return basicLock(c);
}
function clampConfig(c, sc) {
  if (c.difficulty === "basic") return basicLock(c);
  c = Object.assign({}, c); for (const [n, lo, hi] of sc.limits) c[n] = Math.min(Math.max(c[n], lo), hi); return c;
}
/* the same design and day without the failures: what the failures cost */
function failureCost(r) {
  const sc = Object.assign({}, r.scenario, { faults: [] }), b = simulate(r.config, sc);
  const base = b.kpiRun.W_net_Wh, got = r.kpiRun.W_net_Wh;
  return { base_Wh: base, got_Wh: got, lost_Wh: base - got, lost_frac: base > 0 ? (base - got) / base : 0 };
}
function score(mode, r) {
  const k = r.kpi, s = r.survive; let ok, val, msg;
  if (isFailMode(mode)) { const kr = r.kpiRun, rc = r.recovery, fc = failureCost(r), H = r.info.hours;
    ok = kr.W_net_Wh > 0 && !!(rc && rc.recovered); val = ok ? kr.W_net_Wh / 1000 : 0;
    const cost = fc.base_Wh > 0 ? ` The failure${r.info.faults.length > 1 ? "s" : ""} cost ${(fc.lost_Wh / 1000).toFixed(3)} kWh (${(fc.lost_frac * 100).toFixed(0)} % of the ${(fc.base_Wh / 1000).toFixed(3)} kWh this design makes with no failure).` : "";
    msg = ok ? `Rode it out: ${val.toFixed(3)} kWh of net work over ${H} h, making power again ${rc.delay_h.toFixed(1)} h after the last failure cleared.${cost}`
      : !(kr.W_net_Wh > 0) ? `No positive net work over the ${H} h run.${cost}`
      : `The plant never made power again after the last failure cleared (${r.info.faults.length ? clockOf(r.info, rc.last_end_h) : ""}).${cost}`;
    return { mode, passed: ok, score: val, unit: MODES[mode].unit, message: msg, cost: fc };
  }
  if (mode === "efficiency") { ok = k.W_net_Wh >= W_MIN_EFF; val = ok ? k.eta_cycle * 100 : 0;
    msg = ok ? `Cycle efficiency ${(k.eta_cycle * 100).toFixed(2)} % with ${k.W_net_Wh.toFixed(0)} Wh of net work.`
      : `Only ${k.W_net_Wh.toFixed(0)} Wh of net work: at least ${W_MIN_EFF} Wh is needed for the efficiency to count.`; }
  else if (mode === "output") { ok = k.W_net_Wh > 0; val = ok ? k.W_net_Wh / 1000 : 0; msg = `${(k.W_net_Wh / 1000).toFixed(3)} kWh of net work over the day.`; }
  else { ok = !!s.passed; val = ok ? s.w_W_net_Wh / 1000 : 0;
    msg = ok ? `Survived: positive net power for 24 h from start-up ${s.start_h.toFixed(1)} h after sunrise; ${val.toFixed(3)} kWh.`
      : Number.isNaN(s.start_h) ? "The plant never started, so it could not survive." : `Net power dropped to zero ${(s.fail_h - s.start_h).toFixed(1)} h after start-up.`; }
  return { mode, passed: ok, score: val, unit: MODES[mode].unit, message: msg };
}
function headline(r) { const k = r.info.faults.length ? r.kpiRun : r.kpi;   // failure modes: the whole run
  return { peak_W: k.peak_W_net, total_kWh: k.W_net_Wh / 1000, heat_in_kWh: k.E_collector_Wh / 1000, heat_lost_kWh: k.E_loss_Wh / 1000,
    net_heat_kWh: (k.E_collector_Wh - k.E_loss_Wh) / 1000, after_sunset_h: k.night_run_hours, after_sunset_kWh: k.W_after_sunset_Wh / 1000,
    eta_cycle: k.eta_cycle, eta_collector: k.eta_collector, eta_daily: k.eta_daily, eta_II: k.eta_II }; }

function references(mode, difficulty, sc) {
  const base = defaultConfig(difficulty, sc), top = {}; for (const [n, lo, hi] of sc.limits) top[n] = hi;
  const ins = difficulty === "basic" ? { insulation: "good" } : { ins_cm: 20.0 };
  const tc = Math.ceil(scenarioInfo(sc).T_amb_min + COND_APPROACH + 1.0);
  if (isFailMode(mode)) return [Object.assign({}, base, { area: 20, tank_L: 1200, Te: 60, Tc: tc, T_start: 66, pump_W: 15, T_max: 97 }, ins, top),
    Object.assign({}, base, { area: 20, tank_L: 600, Te: 70, Tc: tc, T_start: 76, pump_W: 30, T_max: 97 }, ins, top)];
  if (mode === "survive") return [[55, 8], [50, 6], [60, 10]].map(([te, p]) => Object.assign({}, base, { area: 20, tank_L: 2000, Te: te, Tc: tc, T_start: te + PINCH + 1, pump_W: p, T_max: 97 }, ins, top));
  return [Object.assign({}, base, { area: 20, tank_L: 300, Te: 70, Tc: tc, T_start: 76, pump_W: 40 }, ins, top)];
}
function feasible(mode, difficulty, sc) { for (const c of references(mode, difficulty, sc)) if (score(mode, simulate(c, sc)).passed) return true; return false; }
function newScenario(mode, difficulty, seed, tries = 40) {
  const rnd = mulberry32(seed == null ? (Math.random() * 2 ** 31) | 0 : seed);
  for (let i = 0; i < tries; i++) { const sc = randomScenario(difficulty, rnd);
    if (isFailMode(mode)) { const kind = MODES[mode].fail; sc.fail = kind; sc.hours = kind === "random" ? FAIL_HOURS.random : FAIL_HOURS.single; sc.faults = drawFaults(kind, scenarioInfo(sc), rnd); }
    if (!mode || feasible(mode, difficulty, sc)) return sc; }
  throw new Error("No feasible scenario found");
}
const clockOf = (si, th) => { const v = (((si.sunrise + th) % 24) + 24) % 24; let hh = Math.floor(v), mm = Math.round((v - hh) * 60); if (mm === 60) { hh = (hh + 1) % 24; mm = 0; }
  return `day ${Math.floor((si.sunrise + th) / 24) + 1} ${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`; };
/* plain-text list of the failures: [title, "day 1 13:20 to 17:05 (3.8 h)", what] */
const faultList = (si) => si.faults.map(([k, t0, t1]) => [FAULTS[k].title, `${clockOf(si, t0)} to ${clockOf(si, t1).replace(/^day \d+ /, (m) => (clockOf(si, t0).startsWith(m) ? "" : m))} solar time (${(t1 - t0).toFixed(1)} h)`, FAULTS[k].what, k]);
/* briefing lines; Engineer hides the failures (hidden = true) */
function briefing(sc, hidden) {
  const si = scenarioInfo(sc), clock = (h) => { const hh = Math.floor(h), mm = Math.round((h - hh) * 60); return `${String(hh).padStart(2, "0")}:${String(mm % 60).padStart(2, "0")}`; };
  const out = [["Scenario", si.label], ["Daylight", `${si.daylight.toFixed(1)} h (sunrise ${clock(si.sunrise)}, sunset ${clock(si.sunset)} solar time)`],
    ["Sky clearness", `${(si.clearness * 100).toFixed(0)} % of clear-sky sunlight`], ["Air temperature", `${si.T_amb_min.toFixed(1)} to ${si.T_amb_max.toFixed(1)} C (warmest at 15:00)`],
    ["Tank at sunrise", `${sc.T_tank0.toFixed(1)} C`]];
  const names = { eta_t: "Turbine efficiency", eta_p: "Pump efficiency", eta0: "Collector optical efficiency" };
  for (const [n, lo, hi] of sc.limits) out.push([names[n], `between ${lo.toFixed(3)} and ${hi.toFixed(3)} (this plant's limits)`]);
  if (si.faults.length) {
    out.push(["Run length", `${si.hours} h (${si.hours / 24} days, the same weather every day)`]);
    if (hidden) out.push(["Failure", sc.fail === "random" ? `${si.faults.length} random equipment failures, one per day. Which devices and when stay hidden until after the run.`
      : `${FAULTS[sc.fail].title} on day 1. The time and length stay hidden until after the run.`]);
    else for (const [k, at, day, off, dur] of sc.faults) out.push([`Failure: ${FAULTS[k].title}`, at === "start"
      ? `${off.toFixed(1)} h after the plant starts on day ${day + 1}, lasting ${dur.toFixed(1)} h`
      : `day ${day + 1} at ${clock((si.sunrise + off) % 24)} solar time, lasting ${dur.toFixed(1)} h`]);
  }
  return out;
}

// ===================================================================== checks
function inputProblems(c, sc) {
  const si = scenarioInfo(sc), p = [], need = c.Te + c.superheat + PINCH;
  if (c.Tc < si.T_amb_min + COND_APPROACH) p.push({ field: "Tc", title: "Condenser colder than the air",
    what: `A condensing temperature of ${c.Tc.toFixed(1)} C is below the coldest air of the day plus ${COND_APPROACH} K (${(si.T_amb_min + COND_APPROACH).toFixed(1)} C). Heat cannot flow from the condenser into warmer air.`,
    impact: "The condenser could never reject heat, so the vapour would not condense and the cycle would stop." });
  if (c.Te - c.Tc < MIN_LIFT) p.push({ field: "Te", title: "Temperature lift too small",
    what: `The evaporating temperature (${c.Te.toFixed(1)} C) is only ${(c.Te - c.Tc).toFixed(1)} K above the condensing temperature; the turbine needs at least ${MIN_LIFT} K.`,
    impact: "There is almost no pressure difference across the turbine, so it cannot produce work." });
  if (c.T_start < need) p.push({ field: "T_start", title: "Evaporator hotter than the tank",
    what: `The plant would start with the tank at ${c.T_start.toFixed(1)} C, but boiling at ${c.Te.toFixed(1)} C${c.superheat > 0 ? ` with ${c.superheat.toFixed(1)} K of superheat` : ""} needs water at ${need.toFixed(1)} C or more (5 K pinch).`,
    impact: "Heat cannot flow from colder water into hotter refrigerant: the evaporator would not boil the fluid." });
  if (c.T_start >= c.T_max - 0.5) p.push({ field: "T_start", title: "Start temperature above the collector limit",
    what: `The collector defocuses at ${c.T_max.toFixed(1)} C, so the tank can never reach the ${c.T_start.toFixed(1)} C start temperature.`, impact: "The plant would never start." });
  if (c.Te > TE_MAX) p.push({ field: "Te", title: "Too close to the critical point", what: `R-134a becomes supercritical at 101 C; boiling above ${TE_MAX} C is not allowed.`,
    impact: "The evaporator could not produce a two-phase boiling process." });
  return p;
}
function outcomeProblems(r) {
  const multi = r.info.faults.length > 0, k = multi ? r.kpiRun : r.kpi, c = r.config, p = [];   // failure modes judge the whole run
  if (c.pump_on && k.run_hours < 0.1) p.push({ title: "Tank never got hot enough", what: `The top of the tank peaked at ${k.Ts_max.toFixed(1)} C, below the ${c.T_start.toFixed(1)} C start temperature${multi ? ` (over all ${r.info.hours} h)` : ""}.`,
    impact: "The plant never started: no flow, no work. Add collector area, use a smaller tank or lower the start and evaporating temperatures." });
  else if (c.pump_on && k.W_net_Wh <= 0) p.push({ title: "Net work is not positive", what: `The pump used ${k.W_pump_Wh.toFixed(0)} Wh and the turbine produced ${k.W_turbine_Wh.toFixed(0)} Wh.`,
    impact: "The plant consumes more work than it makes. Open the turbine valve, raise the evaporating temperature or lower the condensing temperature." });
  return p;
}
function outcomeWarnings(r) {
  const k = r.kpi, c = r.config, b = r.balance, w = [];
  if (!c.valve_open && c.pump_on) w.push(["warning", "Turbine valve closed: the vapour goes through the bypass throttle and no work is produced."]);
  if (!c.pump_on) w.push(["info", "Pump switched off: no refrigerant flow. The tank only exchanges heat with the sun and the air."]);
  if (!c.collector_on) w.push(["info", "Collector shaded: the tank receives no solar heat."]);
  if (r.info.faults.length && c.tracking === false && r.info.faults.some((f) => f[0] === "collector")) w.push(["info", "The tracker failure did nothing: a fixed-tilt collector has no tracker to lose."]);
  if (r.recovery && r.recovery.recovered) w.push(["success", `Back to making power ${r.recovery.delay_h.toFixed(1)} h after the last failure cleared.`]);
  if (k.run_hours >= 0.1 && k.x4_min < 0.88) w.push(["warning", `Turbine exit quality fell to ${k.x4_min.toFixed(3)}. Below about 0.88 droplets erode the blades; superheat dries the exhaust.`]);
  if (k.defocus_hours > 0.1) w.push(["warning", `The tank reached the defocus temperature for ${k.defocus_hours.toFixed(1)} h: sunlight was thrown away.`]);
  if (k.float_hours > 0.1) w.push(["warning", `For ${k.float_hours.toFixed(1)} h the air was too warm for the condenser set point; the condenser floated up to air + 3 K.`]);
  if (k.night_run_hours > 0.2) w.push(["success", `The plant ran ${k.night_run_hours.toFixed(1)} h after sunset on stored heat (${k.W_after_sunset_Wh.toFixed(0)} Wh).`]);
  if (b.resid_tank_rel < 1e-4 && b.resid_cycle_rel < 1e-6) w.push(["success", `Energy is conserved: tank residual ${b.resid_tank_rel.toExponential(1)}, cycle residual ${b.resid_cycle_rel.toExponential(1)}.`]);
  return w;
}

// ===================================================================== before / after summary
const DEVICE_ROWS = [
  ["Collector", [["E_collector_Wh", "Heat collected", "Wh"], ["eta_collector", "Collector efficiency", "%"]]],
  ["Storage tank", [["Ts_max", "Peak tank temperature", "C"], ["E_loss_Wh", "Heat lost to the air", "Wh"]]],
  ["Evaporator", [["E_evaporator_Wh", "Heat into the cycle", "Wh"], ["Pe_max", "Boiler pressure", "kPa"]]],
  ["Turbine", [["W_turbine_Wh", "Turbine work", "Wh"], ["x4_min", "Lowest exit quality", "-"]]],
  ["Condenser", [["Q_condenser_Wh", "Heat rejected", "Wh"], ["float_hours", "Hours floating above set point", "h"]]],
  ["Pump", [["W_pump_Wh", "Pump work", "Wh"], ["mass_kg", "Fluid circulated", "kg"]]],
  ["Whole plant", [["W_net_Wh", "Net work", "Wh"], ["eta_cycle", "Cycle efficiency", "%"], ["run_hours", "Run time", "h"], ["night_run_hours", "Run time after sunset", "h"]]],
];
const changedSettings = (a, b) => Object.keys(DEFAULT_CONFIG).filter((k) => a[k] !== b[k]).map((k) => [k, a[k], b[k]]);
function why(device, d, ch) {
  const has = (...k) => k.some((x) => ch.has(x)), up = d > 0;
  switch (device) {
    case "Collector": if (has("area")) return up ? "More aperture collects more sunlight." : "Less aperture collects less sunlight.";
      if (has("tracking", "tilt")) return "The aperture angle to the sun changed, so the beam on it changed.";
      if (has("eta0")) return "The optical efficiency scales the absorbed sunlight.";
      if (has("tank_L", "T_start", "Te", "pump_W")) return "Collector losses grow with its inlet temperature, which follows the tank.";
      return "Follows the tank temperature.";
    case "Storage tank": if (has("insulation", "ins_cm")) return "Insulation sets UA, the loss per kelvin above ambient.";
      if (has("tank_L")) return "A larger tank warms more slowly and stores more; a smaller one runs hotter.";
      return "The tank temperature is the balance of heat collected, drawn and lost.";
    case "Evaporator": if (has("pump_W")) return "Pump power sets the refrigerant flow, which sets the heat drawn.";
      if (has("Te", "superheat")) return "The boiling temperature sets the boiler pressure and the heat per kg.";
      return "Heat drawn follows how long the plant runs.";
    case "Turbine": if (has("Te", "Tc", "superheat", "eta_t")) return "Work per kg depends on the pressure ratio, the inlet state and the isentropic efficiency.";
      return "Turbine work follows the flow and the run time.";
    case "Condenser": if (has("Tc")) return "A colder condenser lowers the back pressure and rejects heat at a lower temperature.";
      return "Heat rejected = heat in - net work (first law).";
    case "Pump": if (has("pump_W", "eta_p")) return "Pump input power and efficiency set the flow and the pump work.";
      return "Pump work follows the run time.";
    default: return "Net work = turbine work - pump work; efficiency = net work / heat in.";
  }
}
function summary(before, after) {
  const ch = new Set(changedSettings(before.config, after.config).map((x) => x[0])), rows = [];
  for (const [dev, items] of DEVICE_ROWS) for (const [key, label, unit] of items) {
    let a = (before.info.faults.length ? before.kpiRun : before.kpi)[key], b = (after.info.faults.length ? after.kpiRun : after.kpi)[key];   // failure modes compare whole runs
    if (unit === "%") { a *= 100; b *= 100; }
    const d = Number.isFinite(a) && Number.isFinite(b) ? b - a : NaN;
    const w = key === "eta_collector" && Number.isFinite(d) && d < 0 && ch.has("area") && after.config.area > before.config.area
      ? "A bigger collector heats the tank more, and a hotter collector loses more heat, so a smaller share of the sunlight is kept." : why(dev, Number.isFinite(d) ? d : 0, ch);
    rows.push({ device: dev, label, unit, before: a, after: b, delta: d, why: w });
  }
  return rows;
}

return { FAULTS, FAULT_KINDS, FAIL_HOURS, FAIL_RANDOM_N, PINCH_FAIL, COND_APPROACH_FAIL, FAILURE_CARD, isFailMode, drawFaults, activeFaults, frozenCos,
  faultsAtSample, faultList, clockOf, failureCost, resolveFaults, LAT, SEASONS, CASES, EFF_RANGES, BASIC_EFF, scenarioInfo, randomScenario, limitOf, mulberry32,
  CP_W, PINCH, COND_APPROACH, MIN_LIFT, TE_MAX, INSULATION_LEVELS, DEFAULT_CONFIG, basicLock, layersOf, thicknessOf,
  tankGeometry, tankU, tankUA, layerUA, cycleAt, cycleAtSample, incidenceDeg, instant, simulate,
  W_MIN_EFF, MODES, CONTROLS, controlsFor, defaultConfig, clampConfig, score, headline, references, feasible, newScenario, briefing,
  inputProblems, outcomeProblems, outcomeWarnings, DEVICE_ROWS, changedSettings, summary };
})();
if (typeof module !== "undefined") module.exports = Game;
