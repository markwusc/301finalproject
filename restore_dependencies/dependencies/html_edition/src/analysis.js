// ===================================================================== home tab: Analysis and Verification (v5)
/* Analysis: the governing equations of the plant model, each filled in with the numbers of a live run of the same
 *           model the Sandbox uses (pick a season and weather case; Basic design, 8 m2, 500 L, T_e 75, T_c 30).
 * Verification: checks of the model against independent references:
 *   - R-134a properties and whole cycles recomputed directly with CoolProp at points off the table grid (src/reference.json,
 *     made by make_reference.py);
 *   - this JavaScript model against the Python model of the Streamlit app on all eight weather scenarios (study data);
 *   - first-law closure of the tank and cycle balances, and solver tolerance.
 * It does not validate the collector, tank or weather models against measurements; the page says so. */
const REF = [/*__REFERENCE__*/][0] || null;       // filled in by build.py
const AN = { sub: "eq", season: "summer", kase: "best" };
const anf = (v, d = 2) => Number(v).toFixed(d);
const anArgmax = (a, n) => { let b = 0; for (let i = 1; i < n; i++) if (a[i] > a[b]) b = i; return b; };
const anSign = (v, d = 1) => (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d);
const anSci = (v) => (v === 0 ? "0" : v.toExponential(1).replace("e-", " × 10<sup>−").replace("e+", " × 10<sup>") + "</sup>");
const anPlain = (v) => (v === 0 ? "0" : v.toExponential(1));

function eqBlock(n, title, eqs, live, note) {
  return h("div", { class: "eqb" }, h("h4", null, `${n}. ${title}`),
    eqs.map((e) => h("div", { class: "eq", html: e })),
    live && live.length ? h("div", { class: "eqlive" }, live.map((e) => h("div", { html: e }))) : null,
    note ? h("p", { class: "cap", html: note }) : null);
}

function analysisView() {
  const root = h("div", { class: "findings analysis" });
  const nav = h("div", { class: "chips", role: "tablist", "aria-label": "Analysis" }), body = h("div", { class: "fbody" });
  let local = [];
  const show = (id) => {
    AN.sub = id;
    for (const b of nav.children) { const on = b.dataset.id === id; b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false"); }
    while (local.length) { try { local.pop()(); } catch (e) { /* ignore */ } }
    const before = app.disposers.length;
    body.replaceChildren(id === "eq" ? equationsPanel(() => show("eq")) : verificationPanel());
    local = app.disposers.splice(before);
  };
  for (const [id, lab] of [["eq", "Equations with live numbers"], ["ver", "Verification"]])
    nav.append(h("button", { class: "chip", role: "tab", "data-id": id, onclick: () => show(id) }, lab));
  app.disposers.push(() => { while (local.length) local.pop()(); });
  root.append(nav, body);
  show(AN.sub);
  return root;
}

/* ------------------------------------------------------------------ equations */
function equationsPanel(redo) {
  const sc = BASE_SC({ season: AN.season, case: AN.kase }), cfg = G.defaultConfig("basic", sc), r = G.simulate(cfg, sc);
  const c = r.config, S = r.series, k = r.kpi, info = r.info, N1 = r.t.findIndex((v) => v > 24 + 1e-9), n1 = N1 < 0 ? r.t.length : N1;
  const p = h("div", null);
  p.append(h("p", { class: "lead" }, "The plant model is a short chain of equations: sun → collector → tank → cycle → work. Each block below gives the equation, then the same equation with the numbers of a real run of this website's model (day 1, the scored day). Change the weather and the numbers update."),
    h("div", { class: "frow" }, h("span", { class: "dl" }, "Season"), segmented(Object.entries(G.SEASONS).map(([key, s]) => [key, s.label.split(" (")[0]]), AN.season, (v) => { AN.season = v; redo(); }),
      h("span", { class: "dl" }, "Weather case"), segmented([["best", "Best"], ["worst", "Worst"]], AN.kase, (v) => { AN.kase = v; redo(); })));

  // 1. sun and beam ---------------------------------------------------------------------------
  const dec = L.declination_deg(info.day), aNoon = 90 - Math.abs(info.lat - dec), sNoon = Math.sin(aNoon * Math.PI / 180), E0 = 1 + 0.033 * Math.cos(2 * Math.PI * info.day / 365);
  const dniNoon = L.beam_irradiance(sNoon, info.day, info.clearness);
  p.append(eqBlock(1, "Sun position and beam irradiance",
    ["<i>δ</i> = 23.45° sin[ 360 (284 + <i>n</i>) / 365 ] &nbsp;&nbsp; <i>N</i> = (2/15) arccos(− tan <i>φ</i> tan <i>δ</i>)",
      "sin <i>α</i> = sin <i>φ</i> sin <i>δ</i> + cos <i>φ</i> cos <i>δ</i> cos <i>ω</i>, &nbsp; <i>ω</i> = 15° (<i>t</i> − 12 h)",
      "<i>G</i><sub>b</sub> = <i>c</i> · <i>I</i><sub>sc</sub> · <i>E</i><sub>0</sub> · 0.7<sup><i>AM</i><sup>0.678</sup></sup>, &nbsp; <i>AM</i> = 1 / sin <i>α</i>, &nbsp; <i>E</i><sub>0</sub> = 1 + 0.033 cos(360 <i>n</i> / 365)"],
    [`<i>n</i> = ${info.day}, <i>φ</i> = ${info.lat}° N: &nbsp; <i>δ</i> = ${anSign(dec)}°, &nbsp; <i>N</i> = ${anf(info.daylight, 1)} h (sunrise ${anf(info.sunrise, 1)} h, sunset ${anf(info.sunset, 1)} h solar time)`,
      `Noon: <i>α</i> = 90° − |${info.lat}° − ${anf(dec, 1)}°| = ${anf(aNoon, 1)}°, &nbsp; <i>AM</i> = ${anf(1 / sNoon, 3)}, &nbsp; <i>E</i><sub>0</sub> = ${anf(E0, 3)}, &nbsp; <i>c</i> = ${anf(info.clearness, 2)}`,
      `<i>G</i><sub>b</sub> = ${anf(info.clearness, 2)} · 1353 · ${anf(E0, 3)} · 0.7<sup>${anf(Math.pow(1 / sNoon, 0.678), 3)}</sup> = <b>${anf(dniNoon, 0)} W/m²</b> at noon`],
    "A tracking collector (Basic) keeps the beam normal to the aperture, so the irradiance on it is G = G<sub>b</sub> (cos θ = 1). Clear-sky model; the worst case scales it by the seasonal clearness c."));

  // 2. collector --------------------------------------------------------------------------------
  const ip = anArgmax(S.Qcol, n1), G_ = S.G[ip], Tb = S.T_bot[ip], Ta = S.Ta[ip], dT = Tb - Ta;
  const qHand = c.area * Math.max(0, c.eta0 * G_ - c.a1 * dT - c.a2 * dT * dT);
  p.append(eqBlock(2, "Collector heat",
    ["<i>Q̇</i><sub>col</sub> = <i>A</i> · max[ 0, &nbsp;<i>η</i><sub>0</sub> <i>G</i> − <i>a</i><sub>1</sub> (<i>T</i><sub>col</sub> − <i>T</i><sub>a</sub>) − <i>a</i><sub>2</sub> (<i>T</i><sub>col</sub> − <i>T</i><sub>a</sub>)² ]"],
    [`At the sample of peak collector output (${anf(S.clock[ip], 2)} h): <i>G</i> = ${anf(G_, 0)} W/m², <i>T</i><sub>col</sub> = ${anf(Tb, 1)} °C (tank bottom), <i>T</i><sub>a</sub> = ${anf(Ta, 1)} °C, Δ<i>T</i> = ${anf(dT, 1)} K`,
      `<i>Q̇</i><sub>col</sub> = ${c.area} · ( ${c.eta0} · ${anf(G_, 0)} − ${c.a1} · ${anf(dT, 1)} − ${c.a2} · ${anf(dT * dT, 0)} ) = <b>${anf(qHand, 0)} W</b> &nbsp; (model output: ${anf(S.Qcol[ip], 0)} W)`,
      `Instantaneous collector efficiency <i>Q̇</i>/(<i>A G</i>) = ${anf(qHand / (c.area * G_) * 100, 1)} % &nbsp; (day mean: ${anf(k.eta_collector * 100, 1)} %)`],
    `The collector is fed by the cold bottom of the tank (T<sub>col</sub> = T<sub>bot</sub>), so a hot tank lowers the efficiency. Heat is tapered to zero as the top reaches the ${c.T_max} °C defocus limit.`));

  // 3. tank -------------------------------------------------------------------------------------
  const M = c.tank_L * 1.0, UA = r.balance.UA, tau = M * 4186 / UA / 86400;
  p.append(eqBlock(3, "Storage tank energy balance",
    ["<i>M c</i><sub>p</sub> d<i>T</i> / d<i>t</i> = <i>Q̇</i><sub>col</sub> − <i>Q̇</i><sub>ev</sub> − <i>UA</i> (<i>T</i> − <i>T</i><sub>a</sub>)",
      "Over a day: &nbsp; Δ<i>U</i> = <i>E</i><sub>col</sub> − <i>E</i><sub>ev</sub> − <i>E</i><sub>loss</sub> &nbsp;&nbsp; (the Engineer tank applies this to 10 layers with mixing)"],
    [`<i>M</i> = ${M} kg of water, <i>c</i><sub>p</sub> = 4.186 kJ/kg·K, <i>UA</i> = ${anf(UA, 2)} W/K (${anf(G.thicknessOf(c), 0)} cm foam) &nbsp;→&nbsp; <i>M c</i><sub>p</sub>/<i>UA</i> = ${anf(tau, 1)} days`,
      `<i>E</i><sub>col</sub> − <i>E</i><sub>ev</sub> − <i>E</i><sub>loss</sub> = ${anf(k.E_collector_Wh / 1000, 2)} − ${anf(k.E_evaporator_Wh / 1000, 2)} − ${anf(k.E_loss_Wh / 1000, 2)} = <b>${anf((k.E_collector_Wh - k.E_evaporator_Wh - k.E_loss_Wh) / 1000, 3)} kWh</b>`,
      `Δ<i>U</i> of the tank = ${anf(k.dU_tank_Wh / 1000, 3)} kWh &nbsp; → &nbsp; residual ${anSci(Math.abs(k.resid_tank_Wh))} Wh (${anSci(r.balance.resid_tank_rel)} of <i>E</i><sub>col</sub>)`],
    "The residual is round-off, as it should be: the integrated energies and the tank temperatures come from the same equations. This tests that the code conserves energy (in the Engineer tank the layer-to-layer flow and mixing terms must cancel), not that the model matches a real tank."));

  // 4. cycle ------------------------------------------------------------------------------------
  const cy = L.solve_cycle(c.Te, c.Tc, c.superheat, c.eta_t, c.eta_p), h4s = cy.s3.h - cy.wt / c.eta_t;
  const st = (n, loc, s) => [h("b", null, n), loc, anf(s.T, 1), anf(s.P, 0), anf(s.h, 1), anf(s.s, 4), s.phase === "liquid" ? "liquid" : (s.x === null || s.x === undefined ? "vapour" : (s.x === 1 ? "sat. vapour" : anf(s.x, 3)))];
  p.append(eqBlock(4, "Rankine cycle of R-134a",
    ["Pump: &nbsp; <i>w</i><sub>p</sub> = <i>v</i><sub>1</sub> (<i>P</i><sub>2</sub> − <i>P</i><sub>1</sub>) / <i>η</i><sub>p</sub>, &nbsp; <i>h</i><sub>2</sub> = <i>h</i><sub>1</sub> + <i>w</i><sub>p</sub>",
      "Evaporator: &nbsp; <i>q</i><sub>in</sub> = <i>h</i><sub>3</sub> − <i>h</i><sub>2</sub> &nbsp;&nbsp; Turbine: &nbsp; <i>w</i><sub>t</sub> = <i>η</i><sub>t</sub> (<i>h</i><sub>3</sub> − <i>h</i><sub>4s</sub>), &nbsp; <i>h</i><sub>4</sub> = <i>h</i><sub>3</sub> − <i>w</i><sub>t</sub>",
      "Condenser: &nbsp; <i>q</i><sub>out</sub> = <i>h</i><sub>4</sub> − <i>h</i><sub>1</sub> &nbsp;&nbsp; Net: &nbsp; <i>w</i><sub>net</sub> = <i>w</i><sub>t</sub> − <i>w</i><sub>p</sub> = <i>q</i><sub>in</sub> − <i>q</i><sub>out</sub>, &nbsp; <i>η</i> = <i>w</i><sub>net</sub> / <i>q</i><sub>in</sub>"],
    [`<i>T</i><sub>e</sub> = ${c.Te} °C (${anf(cy.Pe, 0)} kPa), <i>T</i><sub>c</sub> = ${c.Tc} °C (${anf(cy.Pc, 0)} kPa), <i>η</i><sub>t</sub> = ${c.eta_t}, <i>η</i><sub>p</sub> = ${c.eta_p}`,
      `<i>w</i><sub>p</sub> = ${anf(cy.wp * c.eta_p, 3)} / ${c.eta_p} = ${anf(cy.wp, 3)} kJ/kg, &nbsp; <i>h</i><sub>2</sub> = ${anf(cy.s1.h, 2)} + ${anf(cy.wp, 2)} = ${anf(cy.s2.h, 2)} kJ/kg`,
      `<i>q</i><sub>in</sub> = ${anf(cy.s3.h, 2)} − ${anf(cy.s2.h, 2)} = <b>${anf(cy.qin, 2)} kJ/kg</b>, &nbsp; <i>w</i><sub>t</sub> = ${c.eta_t} · (${anf(cy.s3.h, 2)} − ${anf(h4s, 2)}) = <b>${anf(cy.wt, 2)} kJ/kg</b>`,
      `<i>w</i><sub>net</sub> = ${anf(cy.wt, 2)} − ${anf(cy.wp, 2)} = <b>${anf(cy.wnet, 2)} kJ/kg</b>, &nbsp; <i>η</i> = ${anf(cy.wnet, 2)} / ${anf(cy.qin, 2)} = <b>${anf(cy.eta_th * 100, 2)} %</b> &nbsp; (first-law check <i>q</i><sub>in</sub> − <i>q</i><sub>out</sub> − <i>w</i><sub>net</sub> = ${anSci(Math.abs(L.first_law_residual(cy)))} kJ/kg)`],
    null));
  p.append(table(["State", "Where", "T [°C]", "P [kPa]", "h [kJ/kg]", "s [kJ/kg·K]", "Quality"],
    [st("1", "condenser exit (sat. liquid)", cy.s1), st("2", "pump exit (compressed liquid)", cy.s2), st("3", "evaporator exit (sat. vapour)", cy.s3), st("4", "turbine exit", cy.s4)], "num small"),
    h("p", { class: "cap" }, "ASHRAE reference state (h = s = 0 for saturated liquid at −40 °C), so absolute h and s differ from tables that use another reference; differences, which are all the cycle uses, do not."));

  // 5. flow and power ---------------------------------------------------------------------------
  const ipk = anArgmax(S.Wnet, n1), cyk = G.cycleAt(c, S.Tc[ipk]), mdot = S.mdot[ipk];
  p.append(eqBlock(5, "Mass flow and power",
    ["<i>ṁ</i> = <i>f</i> · <i>Ẇ</i><sub>pump</sub> / <i>w</i><sub>p</sub> &nbsp;&nbsp; (<i>f</i> = 0 … 1 is the run fraction: it ramps up once the tank is hot enough to hold <i>T</i><sub>e</sub> + pinch)",
      "<i>Ẇ</i><sub>net</sub> = <i>ṁ</i> <i>w</i><sub>net</sub> &nbsp;&nbsp; <i>Q̇</i><sub>ev</sub> = <i>ṁ</i> <i>q</i><sub>in</sub> &nbsp;&nbsp; <i>Q̇</i><sub>cond</sub> = <i>ṁ</i> <i>q</i><sub>out</sub>"],
    S.Wnet[ipk] > 0 ? [`At peak output (${anf(S.clock[ipk], 2)} h, <i>T</i><sub>c</sub> = ${anf(S.Tc[ipk], 1)} °C): &nbsp; <i>ṁ</i> = ${anf(S.frac[ipk], 2)} · ${c.pump_W} W / ${anf(cyk.wp, 3)} kJ/kg = ${anf(mdot * 1000, 2)} g/s`,
      `<i>Ẇ</i><sub>net</sub> = ${anf(mdot * 1000, 2)} g/s · ${anf(cyk.wnet, 2)} kJ/kg = <b>${anf(mdot * cyk.wnet * 1000, 0)} W</b> &nbsp; (model: ${anf(S.Wnet[ipk], 0)} W); &nbsp; <i>Q̇</i><sub>ev</sub> = ${anf(S.Qev[ipk], 0)} W`]
      : ["The plant never ran in this scenario on day 1: the tank did not reach the start temperature."],
    "Because T<sub>e</sub> and T<sub>c</sub> are set points, w<sub>net</sub> per kilogram is fixed; the pump power only decides how fast the tank is drawn down. That is why work rises with pump power and then flattens (Study results, tab 5)."));

  // 6. efficiency chain and second law ----------------------------------------------------------
  const carnot = cy.carnot();
  p.append(eqBlock(6, "Efficiency chain and the second law",
    ["<i>η</i><sub>sys</sub> = <i>W</i><sub>net</sub> / <i>E</i><sub>in</sub> = <i>η</i><sub>col</sub> · <i>η</i><sub>store</sub> · <i>η</i><sub>cycle</sub>, &nbsp; with <i>η</i><sub>col</sub> = <i>E</i><sub>col</sub>/<i>E</i><sub>in</sub>, &nbsp; <i>η</i><sub>store</sub> = <i>E</i><sub>ev</sub>/<i>E</i><sub>col</sub>, &nbsp; <i>η</i><sub>cycle</sub> = <i>W</i><sub>net</sub>/<i>E</i><sub>ev</sub>",
      "<i>η</i><sub>Carnot</sub> = 1 − (<i>T</i><sub>c</sub> + 273.15) / (<i>T</i><sub>e</sub> + 273.15) &nbsp;&nbsp; <i>η</i><sub>II</sub> = <i>W</i><sub>net</sub> / Σ <i>Q̇</i><sub>ev</sub>(1 − <i>T</i><sub>a</sub>/<i>T</i><sub>tank</sub>)"],
    [`<i>E</i><sub>in</sub> = ${anf(k.E_incident_Wh / 1000, 1)} kWh, &nbsp; <i>E</i><sub>col</sub> = ${anf(k.E_collector_Wh / 1000, 1)}, &nbsp; <i>E</i><sub>ev</sub> = ${anf(k.E_evaporator_Wh / 1000, 1)}, &nbsp; <i>W</i><sub>t</sub> = ${anf(k.W_turbine_Wh / 1000, 2)}, &nbsp; <i>W</i><sub>net</sub> = ${anf(k.W_net_Wh / 1000, 2)} kWh`,
      `<i>η</i><sub>sys</sub> = ${anf(k.eta_collector * 100, 1)} % · ${anf(k.E_collector_Wh > 0 ? k.E_evaporator_Wh / k.E_collector_Wh * 100 : 0, 1)} % · ${anf(k.eta_cycle * 100, 2)} % = <b>${anf(k.eta_daily * 100, 2)} %</b> of the beam energy becomes net work`,
      `<i>η</i><sub>Carnot</sub> = 1 − ${anf(c.Tc + 273.15, 2)} / ${anf(c.Te + 273.15, 2)} = <b>${anf(carnot * 100, 1)} %</b>; the cycle reaches ${anf(cy.eta_th / carnot * 100, 0)} % of it. &nbsp; <i>η</i><sub>II</sub> = ${anf(k.eta_II * 100, 1)} % of the heat's exergy`],
    "The store term is below 100 % on day 1 because the first hours only warm the cold tank (heat that is later partly lost); on day 2 the same plant makes about 1.6 times more work."));
  p.append(h("div", { class: "fchart wide" }, h("div", { class: "ctitle" }, "Where the energy goes, day 1 [kWh]"),
    fbars([["Beam on the aperture", k.E_incident_Wh / 1000], ["Collector heat", k.E_collector_Wh / 1000], ["Heat to the evaporator", k.E_evaporator_Wh / 1000],
      ["Turbine work", k.W_turbine_Wh / 1000], ["Net work", k.W_net_Wh / 1000]], (v) => anf(v, 2) + " kWh", F_C.blue)));

  // relationships ------------------------------------------------------------------------------
  p.append(h("h3", null, "How each setting enters the equations"),
    table(["Setting", "Enters through", "Block", "Effect (Study results tab)"],
      [["Collector area <i>A</i>", "Scales <i>Q̇</i><sub>col</sub> directly; a bigger collector runs the tank hotter, which lowers η<sub>col</sub> through the loss terms", "2, 3", "Work rises steeply to 8 m², then slowly"],
        ["Tank volume <i>M</i>", "Sets the heat capacity <i>M c</i><sub>p</sub> and the loss <i>UA</i>: a big tank warms slowly but holds more", "3", "Day 1 favours small tanks, day 2 large ones"],
        ["Insulation", "<i>UA</i> falls as 1/(thickness/k + 1/h) – strong gain at first, then little", "3", "5 cm loses 2.4 kWh a day, 20 cm 0.6"],
        ["Evaporating temperature <i>T</i><sub>e</sub>", "Moves <i>h</i><sub>3</sub>, <i>η</i> and the temperature the tank must reach to start", "4, 5, 6", "Efficiency rises, but the start moves later"],
        ["Condensing temperature <i>T</i><sub>c</sub>", "Sets <i>P</i><sub>1</sub>, <i>h</i><sub>1</sub>, <i>η</i><sub>Carnot</sub>; air above T<sub>c</sub> − 3 K raises it", "4, 6", "8.18 % → 7.87 % on hot afternoons"],
        ["Pump power <i>Ẇ</i><sub>pump</sub>", "Sets <i>ṁ</i> and so how fast the tank is drained; <i>w</i><sub>net</sub> per kg does not change", "5", "Work rises to ~40 W, night running falls"],
        ["Turbine efficiency <i>η</i><sub>t</sub>", "<i>w</i><sub>t</sub> = <i>η</i><sub>t</sub> (<i>h</i><sub>3</sub> − <i>h</i><sub>4s</sub>): linear in <i>η</i><sub>t</sub>, and <i>w</i><sub>net</sub> is the small difference of two large terms", "4", "+76 % work from 0.55 to 0.90"],
        ["Superheat, tracking, stratification", "Superheat raises <i>h</i><sub>3</sub> but needs a hotter tank; tracking raises <i>G</i> (block 1); stratification keeps the top hot for the evaporator", "1, 3, 4", "Study results tabs 4, 6, 8"]]
      .map((r) => r.map((x) => h("span", { html: x }))), "small"));
  return p;
}

/* ------------------------------------------------------------------ verification */
function verificationPanel() {
  const p = h("div", null);
  if (!REF) { p.append(callout("warning", "The CoolProp reference data were not built into this page. Run python make_reference.py in html_edition/, then python build.py.")); return p; }
  // saturation properties against CoolProp
  const worstSat = { P: 0, hf: 0, hg: 0, sf: 0, sg: 0 };
  const satRows = REF.sat.map((q) => {
    const m = { P: L.p_sat(q.T), hf: L.satProp("hf", q.T), hg: L.satProp("hg", q.T), sf: L.satProp("sf", q.T), sg: L.satProp("sg", q.T) };
    for (const key of Object.keys(worstSat)) worstSat[key] = Math.max(worstSat[key], Math.abs(m[key] - q[key]) / Math.abs(q[key]) * 100);
    const e = (a, b, d) => `${anf(a, d)} / ${anf(b, d)}`;
    return [anf(q.T, 1), e(m.P, q.P, 1), anPlain((m.P - q.P) / q.P * 1e6), e(m.hg, q.hg, 2), anPlain((m.hg - q.hg) * 1000), e(m.sg, q.sg, 4), anPlain((m.sg - q.sg) * 1000)];
  });
  const wsat = Math.max(...Object.values(worstSat));
  // whole cycles against CoolProp
  let worstEta = 0, worstW = 0, worstFirst = 0;
  const cyc = REF.cycles.map((q) => {
    const c = L.solve_cycle(q.Te, q.Tc, q.sh, q.et, q.ep), res = Math.abs(L.first_law_residual(c));
    worstEta = Math.max(worstEta, Math.abs(c.eta_th - q.eta) * 100); worstW = Math.max(worstW, Math.abs(c.wnet - q.wnet) / q.wnet * 100); worstFirst = Math.max(worstFirst, res);
    const xs = (v) => (v === null || v === undefined ? "dry" : anf(v, 4));
    return [`${q.Te} / ${q.Tc} / ${q.sh}`, `${q.et} / ${q.ep}`, `${anf(c.wnet, 3)} / ${anf(q.wnet, 3)}`, anf((c.wnet - q.wnet) / q.wnet * 100, 4), `${anf(c.eta_th * 100, 3)} / ${anf(q.eta * 100, 3)}`,
      `${xs(c.x4)} / ${xs(q.x4)}`, anSci(res)];
  });
  p.append(h("p", { class: "lead" }, "Four independent checks of the model behind this website. The first two compare it with CoolProp (an independent R-134a equation of state) and with the Python model of the Streamlit app; the last two test that energy is conserved and that the answer does not depend on the solver tolerance."),
    h("div", { class: "kpis" }, metric("Saturation properties", (wsat * 1e4).toPrecision(2) + " ppm", "worst P, h, s deviation from CoolProp, 8 off-grid T", wsat < 0.05 ? "ok" : ""),
      metric("Cycle net work", anf(worstW, 4) + " %", "worst of 6 cycles against CoolProp", worstW < 0.1 ? "ok" : ""),
      metric("Cycle efficiency", anf(worstEta, 4) + " pts", "worst of 6 cycles against CoolProp", worstEta < 0.01 ? "ok" : ""),
      metric("First-law residual", anPlain(worstFirst) + " kJ/kg", "q_in − q_out − w_net, 6 cycles", ""),
      metric("Python vs JavaScript", "run below", "8 weather scenarios"), metric("Solver tolerance", "run below", "work vs rtol")));

  p.append(h("h3", null, "1  R-134a properties against CoolProp"),
    h("p", { class: "cap" }, "The page interpolates property tables generated from CoolProp (0.5 K grid). These eight temperatures are not on that grid, so the comparison tests the interpolation. Cells give model / CoolProp."),
    table(["T [°C]", "P [kPa]", "ΔP [ppm]", "h_g [kJ/kg]", "Δh_g [J/kg]", "s_g [kJ/kg·K]", "Δs_g [J/kg·K]"], satRows, "num small"));

  // efficiency curve against CoolProp
  const Te = [], eta = [], carn = [], wn = [];
  for (let T = 40; T <= 90; T += 1) { const c = L.solve_cycle(T, 30, 0, 0.8, 0.7); Te.push(T); eta.push(c.eta_th * 100); carn.push(c.carnot() * 100); wn.push(c.wnet); }
  const cu = REF.curve;
  p.append(h("h3", null, "2  Cycle efficiency and work against CoolProp"),
    h("p", { class: "cap" }, "T_c = 30 °C, no superheat, η_t = 0.80, η_p = 0.70. Lines: this model; dots: the same cycle computed directly with CoolProp (no tables). The cycle sits under the Carnot limit everywhere, as the second law requires."),
    h("div", { class: "fgrid twoc" },
      line("Cycle efficiency [%] against evaporating temperature", Te, [{ name: "This model", y: eta, color: F_C.blue }, { name: "Carnot limit", y: carn, color: F_C.orange, dash: "6 4" }],
        { xlabel: "Evaporating temperature [°C]", xunit: "°C", tip: (v) => v.toFixed(2) + " %", includeZero: true, points: cu.map((q) => ({ x: q.Te, y: q.eta * 100, color: F_C.red, title: `CoolProp ${q.Te} °C: ${(q.eta * 100).toFixed(3)} %` })) }),
      line("Net work per kg [kJ/kg] against evaporating temperature", Te, [{ name: "This model", y: wn, color: F_C.blue }],
        { xlabel: "Evaporating temperature [°C]", xunit: "°C", tip: (v) => v.toFixed(2) + " kJ/kg", includeZero: true, points: cu.map((q) => ({ x: q.Te, y: q.wnet, color: F_C.red, title: `CoolProp ${q.Te} °C: ${q.wnet.toFixed(3)} kJ/kg` })) })),
    table(["T_e / T_c / SH [°C]", "η_t / η_p", "w_net [kJ/kg]", "Δ [%]", "η [%]", "exit quality", "first-law residual [kJ/kg]"], cyc.map((r) => r.map((x, i) => (i === 6 ? h("span", { html: x }) : x))), "num small"),
    h("p", { class: "cap" }, "Cells give model / CoolProp. Exit quality “dry” means superheated vapour at the turbine exit."));

  // python cross-check and solver check (on demand)
  const box = h("div", { class: "xbox" }), box2 = h("div", { class: "xbox" });
  p.append(h("h3", null, "3  JavaScript model against the Python model"),
    h("p", { class: "cap" }, "The Streamlit app (Python, CoolProp directly) produced the Study results data. Here the same eight weather scenarios are run again in this page's JavaScript model (Basic design, tank at 40 °C at sunrise) and compared. The two programs share the same equations, so agreement shows the port is faithful, not that the physics is right."),
    h("div", { class: "frow" }, h("button", { class: "btn primary", onclick: () => crossCheck(box) }, "Run the 8-scenario cross-check")), box,
    h("h3", null, "4  Solver tolerance"),
    h("p", { class: "cap" }, "The 48 h simulation uses an adaptive Runge–Kutta solver. If the answer is real it must not change when the tolerance is tightened."),
    h("div", { class: "frow" }, h("button", { class: "btn primary", onclick: () => tolCheck(box2) }, "Run the tolerance check")), box2,
    h("h3", null, "What this does and does not show"),
    callout("info", "The property tables, the cycle algebra and the Python port are checked. The collector curve (η₀ = 0.75, a₁ = 1.5, a₂ = 0.005), the tank and mixing model, the clear-sky model and the Los Angeles weather are modelling assumptions taken from textbook-style values; they were not compared with measurements from a real plant, and a real small R-134a plant would also lose work to pressure drops and heat-exchanger limits that this model leaves out."));
  return p;
}

function crossCheck(box) {
  if (!STUDIES || !STUDIES.inv2_season_case) { box.replaceChildren(callout("warning", "The study data are missing from this page.")); return; }
  const d = STUDIES.inv2_season_case, rows = []; let max1 = 0, max2 = 0, maxc = 0;
  for (const season of Object.keys(G.SEASONS)) for (const kase of G.CASES) {
    const sc = BASE_SC({ season, case: kase }), cfg = G.defaultConfig("basic", sc), r = G.simulate(cfg, sc);
    const i = d.group.findIndex((g, j) => g === season && d.case[j] === kase);
    const j1 = r.kpi.W_net_Wh, j2 = r.kpiRun.W_net_Wh - j1, p1 = d.W_net_Wh[i], p2 = d.W_net_day2_Wh[i];
    max1 = Math.max(max1, Math.abs(j1 - p1)); max2 = Math.max(max2, Math.abs(j2 - p2));
    maxc = Math.max(maxc, r.balance.resid_tank_rel, r.balance.resid_cycle_rel);
    rows.push([`${season[0].toUpperCase() + season.slice(1)} ${kase}`, `${anf(j1, 1)} / ${anf(p1, 1)}`, anf(j1 - p1, 2), `${anf(j2, 1)} / ${anf(p2, 1)}`, anf(j2 - p2, 2),
      h("span", { html: anSci(r.balance.resid_tank_rel) }), h("span", { html: anSci(r.balance.resid_cycle_rel) })]);
  }
  box.replaceChildren(h("div", { class: "kpis three" }, metric("Day-1 work, worst difference", anf(max1, 2) + " Wh", "of 0 – 1921 Wh", max1 < 1 ? "ok" : ""),
    metric("Day-2 work, worst difference", anf(max2, 2) + " Wh", "of 993 – 3135 Wh", max2 < 1 ? "ok" : ""), metric("Energy-balance residual, worst", anPlain(maxc), "tank and cycle, relative")),
    table(["Scenario", "Day-1 work JS / Python [Wh]", "Δ [Wh]", "Day-2 work JS / Python [Wh]", "Δ [Wh]", "Tank balance residual", "Cycle balance residual"], rows, "num small"));
}

function tolCheck(box) {
  const sc = BASE_SC(), cfg = G.defaultConfig("basic", sc), out = [];
  const ref = G.simulate(cfg, sc, 1e-9); let dflt = 0;
  for (const tol of [1e-3, 1e-4, 1e-6, 1e-9]) {
    const r = G.simulate(Object.assign({}, cfg), sc, tol); if (tol === 1e-6) dflt = r.kpi.W_net_Wh;
    out.push([tol.toExponential(0), anf(r.kpi.W_net_Wh, 3), anf(r.kpi.W_net_Wh - ref.kpi.W_net_Wh, 4), String(r.nfev), h("span", { html: anSci(r.balance.resid_tank_rel) })]);
  }
  box.replaceChildren(table(["Relative tolerance", "Day-1 net work [Wh]", "Difference from 1e-9 [Wh]", "Function evaluations", "Tank balance residual"], out, "num small"),
    h("p", { class: "cap" }, `The default (1e-6) differs from the tightest run by ${anf(Math.abs(dflt - ref.kpi.W_net_Wh), 3)} Wh (${anf(Math.abs(dflt - ref.kpi.W_net_Wh) / ref.kpi.W_net_Wh * 100, 4)} %), so the reported work is not a solver artefact. The residual here is round-off for the reason given in block 3 of the equations.`));
}
