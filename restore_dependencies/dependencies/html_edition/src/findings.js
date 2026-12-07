// ===================================================================== home tab: study results (v3)
/* What the parameter studies show: how each setting and design choice changes performance.
 * Data: app/investigations/*.csv (python investigations/run_investigations.py), embedded by build.py.
 * The numbers quoted in the text below come from the same CSV files and from baseline.txt; rerun the
 * studies and update the text together. */
const STUDIES = [/*__STUDIES__*/][0] || null;   // filled in by build.py

const F_C = { blue: "#257de0", orange: "#f47230", aqua: "#00b894", yellow: "#f2a600", red: "#c8332f", grey: "#9aa3ad" };
const BASE_SC = (over) => Object.assign({ season: "summer", case: "best", T_tank0: 40, limits: [] }, over || {});

/* open the Sandbox on the baseline day with some settings changed */
function tryStudy(difficulty, changes, scOver) {
  app.difficulty = difficulty;
  const sc = BASE_SC(scOver), cfg = Object.assign(G.defaultConfig(difficulty, sc), changes || {});
  startPlay(null, sc, cfg);
}

const S = [
  { id: "overview", nav: "Overview" },
  { id: "te", nav: "1 Evaporating temperature", title: "Evaporating temperature (boiler set point)",
    setup: "Basic, start temperature kept at T_e + 7 K.", try: ["basic", { Te: 63, T_start: 70 }], tryLabel: "Try T_e = 63 °C",
    finds: ["The cycle gains efficiency with T_e (3.4 % at 45 °C, 9.3 % at 87 °C), but the Carnot limit rises faster: the cycle reaches 73 % of Carnot at 45 °C and 59 % at 87 °C.",
      "Over a day the trade-off turns: a high T_e starts the plant later and leaves a narrow band below the 95 °C defocus limit. Day-1 work peaks at 63 °C (2238 Wh, 16 % above the 75 °C baseline) and day-2 work at 69 °C; at 87 °C the plant barely runs.",
      "The exhaust gets wetter as T_e rises (exit quality 1.0 down to 0.956)."] },
  { id: "season", nav: "2 Season and weather", title: "Season and weather case",
    setup: "The baseline design on all eight scenarios (best and worst case of each season), tank at 40 °C at sunrise.", try: ["basic", {}, { season: "winter", case: "worst" }], tryLabel: "Try winter, worst case",
    finds: ["Day-1 work runs from zero (winter worst: the tank never reaches 82 °C) to 1921 Wh (summer best).",
      "The worst cases cost 46 to 100 % of the day-1 work but only 16 to 51 % of the day-2 work: a cold start magnifies bad weather.",
      "Cycle efficiency stays 8.18 % except on warm worst-case afternoons, when air above 27 °C pushes the condenser over its 30 °C set point (8.18 → 7.87 % in summer).",
      "The baseline design fails Survive 24 h in every scenario."] },
  { id: "tank", nav: "3 Tank volume", title: "Storage tank volume",
    setup: "Basic, 100 to 2000 L.", try: ["basic", { tank_L: 1000 }], tryLabel: "Try 1000 L",
    finds: ["Day 1 favours small tanks: 100 L reaches the start temperature first (2648 Wh); from 1100 L up the tank never reaches 82 °C on day 1.",
      "Once the tank is warm (day 2) storage pays: work rises to 3413 Wh at 1000 L, then falls as the largest tanks stay too cold.",
      "Operation after sunset peaks at about 2 h near 500 to 600 L."] },
  { id: "tilt", nav: "4 Tracking and tilt", title: "Sun tracking against a fixed tilt",
    setup: "Engineer model with the Basic efficiencies; summer and winter best cases; fixed collector facing south.", try: ["engineer", { tracking: false, tilt: 0 }], tryLabel: "Try a fixed 0° tilt",
    finds: ["Tracking catches 80.8 kWh of beam on the summer day; the best fixed tilt (0°) catches 30 % less. In winter the best fixed tilt (60°) catches 15 % less.",
      "Work suffers more than energy because a fixed collector heats the tank more slowly: on day 2 the best fixed tilts make 26 % (summer) and 19 % (winter) less than tracking.",
      "A 30° tilt is a poor compromise for this plant in both seasons."] },
  { id: "pump", nav: "5 Pump power", title: "Pump power",
    setup: "Basic, 5 to 100 W of pump input at full flow.", try: ["basic", { pump_W: 50 }], tryLabel: "Try 50 W",
    finds: ["With set-point temperatures every kilogram makes the same work, so more pump power means more work: 661 Wh at 5 W, 1921 Wh at 30 W, 2062 Wh at 40 W, then almost flat.",
      "Peak power grows with the pump until about 365 W above 50 W, where the plant draws the tank down to the evaporator limit and can only run as fast as the collector supplies heat.",
      "The price is the night: operation after sunset falls from 10 h at 5 W to none above 50 W. A 5 to 10 W pump leaves the tank at the defocus limit for 3 to 5 h."] },
  { id: "turbine", nav: "6 Turbine and superheat", title: "Turbine efficiency and superheat",
    setup: "Engineer model, T_e = 75 °C; for superheat the start temperature is 82 °C + SH.", try: ["engineer", { superheat: 3, T_start: 85 }], tryLabel: "Try 3 K of superheat",
    finds: ["Work rises linearly with turbine efficiency: +76 % from 0.55 (1397 Wh) to 0.90 (2459 Wh); cycle efficiency 5.30 % to 9.33 %.",
      "3 K of superheat is enough for a dry exhaust (exit quality 0.983 → 1.0) and costs 4.3 % of the work.",
      "More superheat needs a hotter tank (T_e + SH + 5 K) close to the 95 °C defocus limit: −12 % at 6 K, −92 % at 12 K."] },
  { id: "area", nav: "7 Collector area", title: "Collector area",
    setup: "Basic, 2 to 20 m².", try: ["basic", { area: 16 }], tryLabel: "Try 16 m²",
    finds: ["Below 4 m² the tank never reaches 82 °C on day 1. Work then climbs steeply to 1921 Wh at 8 m² and slowly beyond (2832 Wh at 20 m²).",
      "Solar-to-work efficiency peaks at 8 m² (2.38 %) and falls to 1.40 % at 20 m²: a bigger collector runs hotter and loses more heat, and from 17 m² the tank reaches the defocus limit.",
      "Day-2 work grows only 9 % from 8 to 20 m², because the 30 W pump limits the charged plant."] },
  { id: "strat", nav: "8 Stratification and insulation", title: "Stratification and insulation",
    setup: "Same design and efficiencies; one uniform layer (Basic tank) against ten layers (Engineer tank); 0.5 to 20 cm of foam.", try: ["engineer", {}], tryLabel: "Try the stratified tank",
    finds: ["The ten-layer tank makes 12 % more day-1 work (2155 against 1921 Wh) and 6 % more on day 2: the evaporator draws from the hot top, which reaches the start temperature 40 min sooner.",
      "The uniform tank runs a little longer after sunset (1.9 h against 1.5 h) because its whole mass stays above the evaporator limit together.",
      "Insulation has strong diminishing returns: 0.5 cm loses 15.5 kWh a day, 5 cm loses 2.4 kWh, 20 cm loses 0.6 kWh but adds only 2.3 % of work over 5 cm."] },
  { id: "fail", nav: "9 Equipment failures", title: "Equipment failures",
    setup: "One failure on day 1 of a 48 h baseline run, at the middle of its random timing and duration; the plant makes 5056 Wh over 48 h with no failure.", tryMode: "fail_pump", tryLabel: "Play Equipment Failure",
    finds: ["Failures that waste sunlight cost the most: a blocked charging line (22.9 %) and a pump trip (19.0 %, the tank sits at the defocus limit for 4.2 h).",
      "A turbine trip (21.2 %) is worse per hour than a pump trip: the pump keeps draining the tank through the bypass throttle with no work in return.",
      "Evaporator backup flow costs exactly as much as a pump trip: a 20 K pinch needs a 95 °C tank, which the defocus limit never allows.",
      "A night power outage costs almost nothing: the heat waits in the tank for the morning. The plant recovered from every failure."] },
];

/* settings at a glance: [setting, effect on performance, best value found, why, study id] */
const GLANCE = [
  ["Evaporating temperature T_e", "Cycle efficiency rises (3.4 → 9.3 %), but the plant starts later", "63 °C for day 1 (+16 %), 69 °C for day 2", "The tank must reach T_e + 7 K to start, and the band below the 95 °C defocus limit narrows", "te"],
  ["Hot air / condensing temperature", "Efficiency falls when the air pushes the condenser above its set point (8.18 → 7.87 %)", "T_c as low as the air allows (air + 3 K)", "A lower T_c widens the temperature lift; an air-cooled condenser cannot get closer than 3 K to the air", "season"],
  ["Collector area", "Work rises steeply to 8 m², then slowly", "8 m² for the best solar-to-work (2.38 %)", "A bigger collector runs hotter and loses more; from 17 m² the tank defocuses", "area"],
  ["Tank volume", "Day-1 work falls; day-2 work rises up to 1000 L", "Small for the scored day, about 1000 L once warm", "A cold tank must first heat to the start temperature; a warm, large tank stores more", "tank"],
  ["Pump power", "Work rises to about 40 W, then levels off; night running falls", "40–50 W for daily work; smaller for the night", "Work per kg is fixed by the set points; the pump only sets how fast the tank is drawn down", "pump"],
  ["Turbine efficiency", "Linear: +76 % work from 0.55 to 0.90", "As high as the plant allows", "w_t = η_t (h_3 − h_4s)", "turbine"],
  ["Superheat", "Dry exhaust from 3 K; work −4 % at 3 K, −92 % at 12 K", "0 to 3 K", "The tank must reach T_e + SH + 5 K, close to the defocus limit", "turbine"],
  ["Sun tracking", "+30 % beam in summer, +15 % in winter over the best fixed tilt", "Tracking; else 0° in summer, 60° in winter", "A fixed aperture loses the cosine of the incidence angle", "tilt"],
  ["Stratification", "+12 % day-1 work, +6 % day-2 work", "Ten-layer (Engineer) tank", "The hot top layer reaches the start temperature 40 min sooner", "strat"],
  ["Insulation", "Large gain up to 5 cm, +2.3 % from 5 to 20 cm", "About 5 cm (standard)", "Tank loss: 15.5 kWh a day at 0.5 cm, 2.4 at 5 cm, 0.6 at 20 cm", "strat"],
  ["Season and weather", "Day-1 work from 0 (winter worst) to 1921 Wh (summer best)", "-", "Daylight and clearness set the energy; a cold start magnifies bad days", "season"],
  ["Equipment failures", "Up to 23 % of 48 h work lost; a night outage costs nothing", "-", "Storage covers the night, not wasted sunlight or stored heat spent without work", "fail"],
];

/* T_e -> T<sub>e</sub> style subscripts for the glance table and texts */
const subs = (s) => esc(s).replace(/([A-Za-zηΔ])_([a-z0-9]+s?)/g, "$1<sub>$2</sub>");
const rich = (tag, s, cls) => h(tag, { class: cls || null, html: subs(s) });

function findingsView() {
  const root = h("div", { class: "findings" });
  if (!STUDIES) { root.append(callout("warning", "The study data were not built into this page. Run python investigations/run_investigations.py in app/, then python build.py --web.")); return root; }
  const nav = h("div", { class: "chips", role: "tablist", "aria-label": "Studies" }), body = h("div", { class: "fbody" });
  let local = [];
  const show = (id) => {
    app.study = id;
    for (const b of nav.children) { const on = b.dataset.id === id; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); }
    while (local.length) { try { local.pop()(); } catch (e) { /* ignore */ } }
    const before = app.disposers.length;
    body.replaceChildren(id === "overview" ? overviewPanel(show) : studyPanel(S.find((s) => s.id === id)));
    local = app.disposers.splice(before);
  };
  for (const s of S) nav.append(h("button", { class: "chip", role: "tab", "data-id": s.id, onclick: () => show(s.id) }, s.nav));
  app.disposers.push(() => { while (local.length) local.pop()(); });
  root.append(nav, body);
  show(S.some((s) => s.id === app.study) ? app.study : "overview");
  return root;
}

function overviewPanel(show) {
  const p = h("div", null);
  p.append(h("p", { class: "lead" }, "Nine parameter studies were run with the same model this website uses, starting from the Sandbox default: Basic, summer best case, tank at 40 °C at sunrise, 8 m² tracking collector, 500 L tank with 5 cm of foam, T",
    h("sub", null, "e"), " 75 °C, T", h("sub", null, "c"), " 30 °C, start at 82 °C, 30 W pump. Each point is a 48 h run. ",
    h("b", null, "Day 1"), " is the scored day, starting from the cold tank; ", h("b", null, "day 2"), " starts with the tank already charged."),
  h("h3", null, "Baseline day"),
  h("div", { class: "kpis" }, metric("Net work, day 1", "1.92 kWh", "the scored day"), metric("Net work, day 2", "3.14 kWh", "tank already charged"),
    metric("Net power", "238 W", "constant at full pump flow"), metric("Cycle efficiency", "8.18 %", "63 % of Carnot (12.9 %)"),
    metric("Run after sunset", "1.9 h", "223 Wh on stored heat"), metric("Solar to work", "2.38 %", "second law 45.6 %")),
  callout("info", "Half of the day-1 collector heat (23.6 of 49.4 kWh) only warms the tank from 40 °C; the plant starts at 11:43 solar time. Because the boiler and condenser temperatures are set points, every kilogram of R-134a makes the same work, so design choices act through the tank and the collector: how fast the plant can start, how long it can run, and how it rides through failures."),
  h("div", { class: "frow" }, h("button", { class: "btn primary", onclick: () => tryStudy("basic", {}) }, "Open the baseline in the Sandbox")),
  h("h3", null, "Settings at a glance"));
  const rows = GLANCE.map(([set, eff, best, why, id]) => [rich("b", set), rich("span", eff), rich("span", best), rich("span", why),
    h("button", { class: "btn small ghost nowrap", onclick: () => show(id) }, "See study")]);
  p.append(table(["Setting or design choice", "Effect on performance", "Best value found", "Why", ""], rows, "glance"));
  p.append(h("p", { class: "cap" }, "Engineer-only settings (tracking, superheat, turbine efficiency, stratification) were studied with the Basic efficiencies (turbine 0.80, pump 0.70, optics 0.75). Full write-up: report Sections 6 and 7."));
  return p;
}

/* ---------------------------------------------------------------- charts */
const wh = (v) => v.toFixed(0) + " Wh";
function line(title, x, series, opt) {
  const el = h("div", { class: "fchart" });
  const xs = x, lo = Math.min(...xs), hi = Math.max(...xs);
  chart(el, Object.assign({ title, height: 230, xlim: [lo, hi], series: series.map((s) => Object.assign({ x: xs }, s)), legend: series.length > 1 ? undefined : false,
    xfmt: (v) => `${+v.toFixed(2)} ${opt.xunit || ""}`, tipfmt: (v) => (opt.tip ? opt.tip(v) : v.toPrecision(4)) }, opt));
  return el;
}
function fbars(rows, fmtv, color) {
  const mx = Math.max(...rows.map((r) => r[1]), 1e-9);
  return h("div", { class: "bars" }, rows.map(([lab, v]) => h("div", { class: "brow" },
    h("span", { class: "blab" }, lab), h("span", { class: "btrack" }, h("span", { class: "bfill", style: `width:${Math.max(0, v) / mx * 100}%;background:${color}` })),
    h("span", { class: "bval" }, fmtv(v)))));
}
const best = (x, y) => { let i = 0; y.forEach((v, j) => { if (v > y[i]) i = j; }); return { x: x[i], y: y[i] }; };

function studyCharts(id) {
  const D = STUDIES;
  if (id === "te") { const d = D.inv1_evaporating_temperature, b1 = best(d.x, d.W_net_Wh), b2 = best(d.x, d.W_net_day2_Wh);
    const o = { xlabel: "Evaporating temperature set point [°C]", xunit: "°C", vlines: [{ x: 75, color: "#bbb", dash: "4 4" }] };
    return [line("Efficiency [%]", d.x, [{ name: "Cycle (Tc = 30 °C)", y: d.eta_steady, color: F_C.blue }, { name: "Carnot limit", y: d.carnot, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(2) + " %" }, o)),
      line("Net work [Wh]", d.x, [{ name: "Day 1 (scored)", y: d.W_net_Wh, color: F_C.blue }, { name: "Day 2", y: d.W_net_day2_Wh, color: F_C.aqua }],
        Object.assign({ tip: wh, includeZero: true, points: [{ x: b1.x, y: b1.y, color: F_C.blue, text: `best ${b1.x} °C`, dy: 16 }, { x: b2.x, y: b2.y, color: F_C.aqua, text: `best ${b2.x} °C` }] }, o)),
      line("Run time [h]", d.x, [{ name: "Day 1", y: d.run_hours, color: F_C.blue }, { name: "After sunset", y: d.night_run_hours, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(2) + " h", includeZero: true }, o))]; }
  if (id === "season") { const d = D.inv2_season_case, lab = (i) => `${d.group[i][0].toUpperCase() + d.group[i].slice(1)} ${d.case[i]}`, idx = d.group.map((_, i) => i);
    const block = (t, col, fv, color) => h("div", { class: "fchart" }, h("div", { class: "ctitle" }, t), fbars(idx.map((i) => [lab(i), d[col][i]]), fv, color));
    return [block("Beam energy on the aperture", "E_incident_kWh", (v) => v.toFixed(1) + " kWh", F_C.orange), block("Net work, day 1 (scored)", "W_net_Wh", wh, F_C.blue),
      block("Net work, day 2", "W_net_day2_Wh", wh, F_C.aqua)]; }
  if (id === "tank") { const d = D.inv3_tank_volume, o = { xlabel: "Tank volume [L]", xunit: "L", vlines: [{ x: 500, color: "#bbb", dash: "4 4" }] };
    return [line("Net work [Wh]", d.x, [{ name: "Day 1 (scored)", y: d.W_net_Wh, color: F_C.blue }, { name: "Day 2", y: d.W_net_day2_Wh, color: F_C.aqua }], Object.assign({ tip: wh, includeZero: true }, o)),
      line("Run time, day 1 [h]", d.x, [{ name: "Total", y: d.run_hours, color: F_C.blue }, { name: "After sunset", y: d.night_run_hours, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(2) + " h", includeZero: true }, o)),
      line("Peak tank temperature [°C]", d.x, [{ name: "Tank", y: d.Ts_max, color: F_C.blue }], Object.assign({ tip: (v) => v.toFixed(1) + " °C", vlines: [{ x: 500, color: "#bbb", dash: "4 4" }] }, o))]; }
  if (id === "tilt") { const d = D.inv4_tracking_tilt, o = { xlabel: "Fixed tilt [°]", xunit: "°" }, flat = (k) => d.x.map(() => d[k][0]);
    const four = (pre, post) => [{ name: "Summer, fixed", y: d[`${pre}_summer`], color: F_C.orange }, { name: "Summer, tracking", y: flat(`${pre}_summer_tracking`), color: F_C.orange, dash: "6 4" },
      { name: "Winter, fixed", y: d[`${pre}_winter`], color: F_C.blue }, { name: "Winter, tracking", y: flat(`${pre}_winter_tracking`), color: F_C.blue, dash: "6 4" }];
    return [line("Beam on the aperture [kWh]", d.x, four("E"), Object.assign({ tip: (v) => v.toFixed(1) + " kWh" }, o)),
      line("Net work, day 1 [Wh]", d.x, four("W"), Object.assign({ tip: wh, includeZero: true }, o)), line("Net work, day 2 [Wh]", d.x, four("W2"), Object.assign({ tip: wh, includeZero: true }, o))]; }
  if (id === "pump") { const d = D.inv5_pump_power, o = { xlabel: "Pump input power at full flow [W]", xunit: "W", vlines: [{ x: 30, color: "#bbb", dash: "4 4" }] };
    return [line("Net work [Wh]", d.x, [{ name: "Day 1 (scored)", y: d.W_net_Wh, color: F_C.blue }, { name: "Day 2", y: d.W_net_day2_Wh, color: F_C.aqua }], Object.assign({ tip: wh, includeZero: true }, o)),
      line("Run time, day 1 [h]", d.x, [{ name: "Total", y: d.run_hours, color: F_C.blue }, { name: "After sunset", y: d.night_run_hours, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(2) + " h", includeZero: true }, o)),
      line("Peak net power [W]", d.x, [{ name: "Peak", y: d.peak_W_net, color: F_C.blue }], Object.assign({ tip: (v) => v.toFixed(0) + " W", includeZero: true }, o))]; }
  if (id === "turbine") { const a = D.inv6_turbine_efficiency, b = D.inv6_superheat, oa = { xlabel: "Turbine isentropic efficiency [-]", xunit: "" }, ob = { xlabel: "Superheat [K] (start = 82 °C + SH)", xunit: "K" };
    return [line("Turbine efficiency: net work, day 1 [Wh]", a.x, [{ name: "Work", y: a.W_net_Wh, color: F_C.blue }], Object.assign({ tip: wh, vlines: [{ x: 0.8, color: "#bbb", dash: "4 4" }] }, oa)),
      line("Turbine efficiency: minimum exit quality [-]", a.x, [{ name: "Exit quality", y: a.x4_min, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(3) }, oa)),
      line("Superheat: net work, day 1 [Wh]", b.x, [{ name: "Work", y: b.W_net_Wh, color: F_C.blue }], Object.assign({ tip: wh, includeZero: true }, ob)),
      line("Superheat: minimum exit quality [-]", b.x, [{ name: "Exit quality", y: b.x4_min, color: F_C.orange }], Object.assign({ tip: (v) => v.toFixed(3) }, ob))]; }
  if (id === "area") { const d = D.inv7_collector_area, o = { xlabel: "Collector area [m²]", xunit: "m²", vlines: [{ x: 8, color: "#bbb", dash: "4 4" }] };
    return [line("Net work [Wh]", d.x, [{ name: "Day 1 (scored)", y: d.W_net_Wh, color: F_C.blue }, { name: "Day 2", y: d.W_net_day2_Wh, color: F_C.aqua }], Object.assign({ tip: wh, includeZero: true }, o)),
      line("Solar to work, day 1 [%]", d.x, [{ name: "Solar to work", y: d.eta_daily_pct, color: F_C.blue }], Object.assign({ tip: (v) => v.toFixed(2) + " %", includeZero: true }, o)),
      line("Hours, day 1 [h]", d.x, [{ name: "Run after sunset", y: d.night_run_hours, color: F_C.orange }, { name: "Defocused", y: d.defocus_hours, color: F_C.red }], Object.assign({ tip: (v) => v.toFixed(2) + " h", includeZero: true }, o))]; }
  if (id === "strat") { const d = D.inv8_stratification_insulation, o = { xlabel: "Insulation thickness [cm]", xunit: "cm", vlines: [{ x: 5, color: "#bbb", dash: "4 4" }] };
    const two = (u, s) => [{ name: "Uniform (1 layer)", y: d[u], color: F_C.blue }, { name: "Stratified (10 layers)", y: d[s], color: F_C.orange }];
    return [line("Net work, day 1 [Wh]", d.x, two("W_uniform", "W_strat"), Object.assign({ tip: wh }, o)),
      line("Tank heat loss, day 1 [kWh]", d.x, two("loss_uniform", "loss_strat"), Object.assign({ tip: (v) => v.toFixed(2) + " kWh", includeZero: true }, o)),
      line("Run after sunset [h]", d.x, two("night_uniform", "night_strat"), Object.assign({ tip: (v) => v.toFixed(2) + " h", includeZero: true }, o))]; }
  if (id === "fail") { const d = D.inv9_equipment_failures, idx = d.group.map((_, i) => i);
    const bars = h("div", { class: "fchart" }, h("div", { class: "ctitle" }, "Net work lost over 48 h [%]"), fbars(idx.map((i) => [d.title[i], d.lost_pct[i]]), (v) => v.toFixed(1) + " %", F_C.red));
    const tbl = h("div", { class: "fchart" }, h("div", { class: "ctitle" }, "Each failure"), table(["Failure", "Window (h after sunrise)", "Work lost", "Recovered"],
      idx.map((i) => [d.title[i], `${d.t0_h[i].toFixed(1)} – ${d.t1_h[i].toFixed(1)}`, `${d.lost_Wh[i].toFixed(0)} Wh (${d.lost_pct[i].toFixed(1)} %)`, String(d.recovered[i]) === "True" ? "yes" : "no"]), "num small"));
    return [bars, tbl]; }
  return [];
}

function studyPanel(s) {
  const p = h("div", null);
  const btn = s.tryMode ? h("button", { class: "btn primary", onclick: () => startPlay(s.tryMode) }, s.tryLabel)
    : h("button", { class: "btn primary", onclick: () => tryStudy(...s.try), html: subs(s.tryLabel + " in the Sandbox") });
  p.append(h("div", { class: "fhead" }, h("div", null, h("h3", null, s.title), rich("p", s.setup, "cap")), btn));
  const charts = studyCharts(s.id);
  p.append(h("div", { class: "fgrid" + (charts.length === 4 ? " four" : charts.length === 2 ? " twoc" : "") }, charts));
  p.append(h("h3", null, "What it shows"), h("ul", { class: "finds" }, s.finds.map((t) => rich("li", t))));
  p.append(h("p", { class: "cap" }, (s.id === "season" || s.id === "fail") ? "Baseline design throughout. Day 1 is the scored day; day 2 starts with the tank charged."
    : "Dashed grey line: the baseline setting. Hover a chart to read the values. Day 1 is the scored day; day 2 starts with the tank charged."));
  return p;
}
