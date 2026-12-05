// ===================================================================== home tab: Cost and comparison (v5)
/* A levelised-cost estimate for this plant, from the model's own energy output and cost inputs you can change, set beside
 * published costs and efficiencies of other generation. Every published number is cited in the table at the bottom.
 * The plant's cost inputs are ASSUMPTIONS taken from larger or cheaper systems (see the notes in the sources table); the
 * defaults are deliberately on the optimistic side, so the LCOE shown is a lower bound for a one-off 8 m2 plant. */
const EC = { area: 8, collector: 300, tank: 1.0, power: 3500, bop: 20, om: 2, life: 20, rate: 6.4, pvw: 2.48, pveff: 20.6, derate: 85 };

/* published LCOE ranges, unsubsidised, US$/MWh: [name, low, high, source id] */
const EC_LCOE = [["Utility-scale solar PV", 40, 98, "L26"], ["Onshore wind", 37, 99, "L26"], ["Gas combined cycle", 51, 129, "L26"], ["Geothermal", 66, 109, "L25"],
  ["Coal", 71, 173, "L25"], ["Offshore wind", 105, 167, "L26"], ["Gas peaking", 144, 276, "L26"], ["Nuclear", 175, 255, "L26"]];
/* efficiency of conventional plants (fuel heat to electricity) and of PV (sunlight to DC electricity at the module) */
const EC_EFF = [["Gas combined cycle", 44, "ST"], ["Nuclear", 33, "ST"], ["Coal", 32, "ST"], ["PV module (NREL benchmark)", 20.6, "NR"]];
const EC_SRC = [
  ["L26", "Lazard LCOE+ 2026, unsubsidised LCOE ranges for solar, wind, gas and nuclear (reported as US$/MWh)", "Diana DiGangi, “Renewables remain cheapest, but their LCOE is rising: Lazard”, Utility Dive, 16 July 2026", "https://utilitydive.com/news/renewables-remain-cheapest-lcoe-rising-lazard/825443/"],
  ["L25", "Lazard LCOE+ June 2025, unsubsidised: coal 71–173, geothermal 66–109 US$/MWh (not given in the 2026 summary)", "pv magazine, “Despite low gas prices, solar, wind remain cheapest sources of power in US”, 17 June 2025", "https://pv-magazine.com/2025/06/17/despite-low-gas-prices-solar-wind-remain-cheapest-sources-of-power-in-us"],
  ["ST", "Average US thermal efficiency: gas combined cycle 44 %, coal 32 %, nuclear 33 %", "Stanford University, “Electricity Generation”, Understand Energy Learning Hub", "https://understandenergy-prod.stanford.edu/energy-currencies/electricity-generation"],
  ["EI", "Efficiency = 3,412 Btu per kWh divided by the plant's heat rate", "U.S. EIA, FAQ: heat rate and efficiency", "https://eia.gov/tools/faqs/faq.php?id=107&t=3"],
  ["NR", "Benchmark module: 530 W, 2.57 m², 20.6 % efficient; PV system cost model", "U.S. DOE, “Solar Photovoltaic System Cost Benchmarks” (NREL PVSCM)", "https://energy.gov/eere/solar/solar-photovoltaic-system-cost-benchmarks"],
  ["ES", "Median US residential PV price US$2.48 per watt, first half of 2025 (default PV cost here)", "pv-tech, “US residential PV prices remain stable…”, citing EnergySage, 3 Sept 2025", "https://www.pv-tech.org/us-residential-pv-prices-remain-stable-but-industry-confidence-falters-energysage/"],
  ["LB", "Utility-scale PV installed cost, 2024 projects: US$1.61/W AC (US$1.22/W DC)", "Lawrence Berkeley National Laboratory, Utility-Scale Solar 2025 edition", "https://emp.lbl.gov/sites/default/files/2025-10/Utility%20Scale%20Solar%202025%20Edition%20Slides.pdf"],
  ["OR", "Small organic Rankine cycle: specific cost should not exceed 3500 €/kW at 5–10 kW; the technology is uncompetitive with wind or solar because of this cost (default power-block cost here, an optimistic figure for a 0.24 kW unit)", "Tocci, Pal, Pesmazoglou, Franchetti, “Small Scale Organic Rankine Cycle (ORC): A Techno-Economic Review”, Energies 10(4), 2017", "https://www.doi.org/10.3390/EN10040413"],
  ["PT", "Installed parabolic-trough solar field cost US$197/m² (large field) to US$297/m² (small field, 2023 dollars); default collector cost here is the small-field value, again optimistic for one 8 m² collector", "Akar and Kurup (NREL), EuroSun 2024, “Parabolic Trough Collector Cost Update for Industrial Process Heat in the United States”", "https://proceedings.ises.org/conference/eurosun2024/papers/eurosun2024-0042-Akar.pdf"],
  ["DR", "20-year life and 6.4 % discount rate used for a solar-heat levelised-cost comparison (default life and rate here)", "Solar Thermal World, “Cost comparison of industrial heat from solar thermal and PV”, 2025", "https://solarthermalworld.org/news/cost-comparison-of-industrial-heat-from-solar-thermal-and-pv/"]];

const ecCache = new Map();
/* Mean day-2 work (plant already warm), mean beam energy on the aperture and peak power over the eight scenarios,
 * for the Basic design with this collector area. A year is taken as 365 such days: 4 seasons x best and worst case, equally weighted. */
function ecYear(area) {
  if (ecCache.has(area)) return ecCache.get(area);
  let w2 = 0, ein = 0, peak = 0, w1 = 0, n = 0;
  for (const season of Object.keys(G.SEASONS)) for (const kase of G.CASES) {
    const sc = BASE_SC({ season, case: kase }), cfg = Object.assign(G.defaultConfig("basic", sc), { area }), r = G.simulate(cfg, sc);
    w2 += r.kpiRun.W_net_Wh - r.kpi.W_net_Wh; w1 += r.kpi.W_net_Wh; ein += r.kpi.E_incident_Wh; peak = Math.max(peak, r.kpi.peak_W_net); n++;
  }
  const v = { day2_Wh: w2 / n, day1_Wh: w1 / n, in_Wh: ein / n, peak_W: peak };
  ecCache.set(area, v); return v;
}
const ecCRF = (r, n) => (r === 0 ? 1 / n : r * Math.pow(1 + r, n) / (Math.pow(1 + r, n) - 1));

function ecCompute() {
  const y = ecYear(EC.area), crf = ecCRF(EC.rate / 100, EC.life), om = EC.om / 100;
  const capex = (EC.area * EC.collector + 500 * EC.tank + y.peak_W / 1000 * EC.power) * (1 + EC.bop / 100);
  const kwh = 365 * y.day2_Wh / 1000, lcoe = capex * (crf + om) / kwh * 1000;
  const pvKw = EC.area * EC.pveff / 100, pvCapex = pvKw * 1000 * EC.pvw, pvKwh = 365 * y.in_Wh / 1000 * EC.pveff / 100 * EC.derate / 100;
  const pvLcoe = pvCapex * (crf + om) / pvKwh * 1000;
  const powerOnly = y.peak_W / 1000 * EC.power * (1 + EC.bop / 100) * (crf + om) / kwh * 1000;
  const capMax = 98 / 1000 * kwh / (crf + om);
  return { y, crf, capex, kwh, lcoe, pvKw, pvCapex, pvKwh, pvLcoe, powerOnly, capMax };
}

function ecRangeChart(R) {
  const rows = EC_LCOE.map((r) => r.slice()).sort((a, b) => (a[1] + a[2]) - (b[1] + b[2]));
  const mx = Math.max(300, Math.ceil(R.lcoe * 1.08 / 100) * 100), pc = (v) => Math.min(100, v / mx * 100);
  const el = h("div", { class: "rchart" });
  for (const [name, lo, hi, src] of rows)
    el.append(h("div", { class: "rrow" }, h("span", { class: "blab" }, name), h("span", { class: "rtrack" }, h("span", { class: "rfill", style: `left:${pc(lo)}%;width:${pc(hi) - pc(lo)}%;background:${F_C.blue}` })),
      h("span", { class: "bval" }, `${lo}–${hi}`)));
  const mark = (name, v, color) => h("div", { class: "rrow" }, h("span", { class: "blab strong" }, name), h("span", { class: "rtrack" }, h("span", { class: "rmark", style: `left:calc(${pc(v)}% - 3px);background:${color}` })),
    h("span", { class: "bval strong" }, v.toFixed(0)));
  el.append(mark("Same-area rooftop PV (your inputs)", R.pvLcoe, F_C.aqua), mark("This plant (your inputs)", R.lcoe, F_C.red));
  const ax = h("div", { class: "rrow axis" }, h("span"), h("span", { class: "raxis" }, [0, 0.25, 0.5, 0.75, 1].map((f) => h("span", null, Math.round(f * mx)))), h("span", { class: "bval cap" }, "US$/MWh"));
  el.append(ax);
  return el;
}

function costView() {
  const root = h("div", { class: "findings cost" });
  root.append(h("p", { class: "lead" }, "How does the plant compare with other ways of making electricity? This page turns the model's energy output into a levelised cost of electricity (LCOE: lifetime cost divided by lifetime energy) and sets it beside published costs and efficiencies. The cost inputs are yours to change; the published numbers are cited at the bottom."),
    callout("warning", "Cost inputs are assumptions. The sources give prices for larger systems or for other technologies, and no price list exists for a one-off 0.24 kW solar R-134a plant. The defaults are therefore optimistic: the LCOE shown is a floor, not a quote."));
  const out = h("div", { class: "costout" });
  const upd = () => {
    const R = ecCompute(), f0 = (v) => Math.round(v).toLocaleString("en-US");
    out.replaceChildren(
      h("h3", null, "Result at your inputs"),
      h("div", { class: "kpis" }, metric("Plant capital cost", "$" + f0(R.capex), `collector, tank, power block, +${EC.bop} % installation`),
        metric("Energy per year", f0(R.kwh) + " kWh", `${anf(R.y.day2_Wh / 1000, 2)} kWh a day (day-2 mean of 8 scenarios)`),
        metric("Plant LCOE", "$" + f0(R.lcoe) + "/MWh", `${anf(R.lcoe / 10, 0)} ¢/kWh`, "warn"),
        metric(`Same-area PV (${anf(R.pvKw, 2)} kW)`, "$" + f0(R.pvLcoe) + "/MWh", `${f0(R.pvKwh)} kWh a year for $${f0(R.pvCapex)}`),
        metric("PV energy ÷ plant energy", anf(R.pvKwh / R.kwh, 1) + " ×", "same sunlight on the same area"),
        metric("Plant LCOE ÷ PV LCOE", anf(R.lcoe / R.pvLcoe, 1) + " ×", "same discount rate and life")),
      callout("info", `At these inputs the plant costs about ${anf(R.lcoe / 98, 1)} times the top of the published utility-solar range ($98/MWh) and ${anf(R.lcoe / R.pvLcoe, 1)} times a rooftop PV array on the same area. Even if the collector and tank were free, the power block alone would cost $${f0(R.powerOnly)}/MWh. To reach $98/MWh the whole plant would have to cost $${f0(R.capMax)}, not $${f0(R.capex)}.`),
      h("div", { class: "fgrid twoc" },
        h("div", { class: "fchart" }, h("div", { class: "ctitle" }, "Levelised cost of electricity, US$/MWh (published ranges and this plant)"), ecRangeChart(R)),
        h("div", { class: "fchart" }, h("div", { class: "ctitle" }, "Efficiency, % (definitions differ: see note)"),
          fbars(EC_EFF.map(([n, v]) => [n, v]), (v) => anf(v, 1) + " %", F_C.blue),
          fbars([["Carnot limit, this plant (75/30 °C)", 12.9], ["This plant: cycle only", 8.18], ["This plant: sunlight to net work", R.y.in_Wh > 0 ? R.y.day2_Wh / R.y.in_Wh * 100 : 0]], (v) => anf(v, 1) + " %", F_C.orange))),
      h("p", { class: "cap" }, "Conventional and nuclear efficiency is fuel (or reactor) heat to electricity. PV is sunlight to electricity at the module. For this plant, “cycle only” is net work over heat delivered to the evaporator (8.18 %, baseline); “sunlight to net work” is day-2 net work over the beam energy on the aperture, which also includes the collector and the tank. They are different ratios and should not be ranked as if they were one. Sunlight is free, so a low solar efficiency raises capital cost per kWh rather than fuel cost."),
      h("h3", null, "What the comparison leaves out"),
      h("ul", { class: "finds" },
        h("li", null, "Storage is worth something: the plant keeps running for about 1.9 hours after sunset on stored heat. LCOE does not price that; PV would need a battery to do the same, which adds cost the PV figure here does not include."),
        h("li", null, "The published LCOE ranges are for utility-scale plants, which have economies of scale that a 0.24 kW plant lacks. This plant is a teaching model: its purpose is the thermodynamics, not cheap electricity."),
        h("li", null, "Annual energy assumes every day is like the model's day 2 (tank already warm) for each of four seasons in Los Angeles, best and worst weather weighted equally. A plant shut down for maintenance, or a cloudier site, makes less.")));
  };
  const ctl = h("div", { class: "ecgrid" });
  const add = (label, key, min, max, step, onCommit) => ctl.append(slider(label, min, max, step, EC[key], (v) => { EC[key] = v; if (!onCommit) upd(); }, (v) => { EC[key] = v; if (onCommit) upd(); }));
  add("Collector area [m²] (re-runs the model)", "area", 2, 20, 1, true);
  add("Collector installed cost [$/m²]", "collector", 100, 800, 10);
  add("Tank cost [$/L, 500 L]", "tank", 0.2, 3, 0.1);
  add("Power block [$/kW of peak net power]", "power", 1000, 10000, 100);
  add("Installation and balance of plant [%]", "bop", 0, 50, 1);
  add("Operation and maintenance [% of capital per year]", "om", 0, 5, 0.5);
  add("Life [years]", "life", 10, 30, 1);
  add("Discount rate [%]", "rate", 2, 10, 0.1);
  add("Rooftop PV installed cost [$/W DC]", "pvw", 1, 4, 0.05);
  root.append(h("h3", null, "Cost inputs"), ctl, out,
    h("h3", null, "Sources"),
    table(["", "What it gives", "Source"], EC_SRC.map(([id, what, cite, url]) => [id, what, h("span", null, cite, " ", h("a", { href: url, target: "_blank", rel: "noopener" }, "link"))]), "small"),
    h("p", { class: "cap" }, "Assumptions with no source: tank cost ($1/L), installation and balance of plant (20 %), operation and maintenance (2 % of capital a year), PV module derating (85 %), and PV beam-only sunlight (the PV array is given the same beam energy the tracking collector receives, a conservative figure for PV, which also uses diffuse light). The plant's capital cost uses its peak net power (about 0.24 kW) for the power block."));
  upd();
  return root;
}
