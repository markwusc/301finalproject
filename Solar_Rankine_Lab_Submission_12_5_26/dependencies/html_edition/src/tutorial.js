// ===================================================================== v3: welcome page and guided tutorial
/* The welcome page opens every time the game starts, until the player ticks "Don't show this page again"
 * (remembered in this browser); the main page's "Welcome / How it works" button always reopens it.
 * The tutorial is a Sandbox run (Basic, a clear summer day, no score) with a spotlight walkthrough:
 * the screen dims except the part being explained, a box beside it gives the definition, its effect on
 * the plant and the key thermodynamics ("More detail"), and a few "Try it" steps wait for the player. */
const WELCOME_KEY = "srl_welcome_hidden_v3";   // set only by the "Don't show this page again" box
const welcomeSeen = () => { try { return localStorage.getItem(WELCOME_KEY) === "1"; } catch (e) { return false; } };
const setWelcomeSeen = (v) => { try { v ? localStorage.setItem(WELCOME_KEY, "1") : localStorage.removeItem(WELCOME_KEY); } catch (e) { /* storage unavailable */ } };
function goWelcome() { stopTutorial(); app.view = "welcome"; render(); }

/* Labeled plant diagram (static), drawn with the same shapes and colours as the animated plant. */
function welcomeDiagram() {
  const blue = PH.liquid, orange = PH.vapor, purple = PH["two-phase"], hot = "#d63031", warm = "#f6a845";
  const pipe = (d, c, w = 7) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const dot = (x, y, n) => `<circle cx="${x}" cy="${y}" r="13" fill="#191919"/><text x="${x}" y="${y + 5}" text-anchor="middle" class="wsnum">${n}</text>`;
  const lab = (x, y, t, anchor = "middle", cls = "wdl") => `<text x="${x}" y="${y}" text-anchor="${anchor}" class="${cls}">${t}</text>`;
  const note = (x, y, lines, anchor = "start") => `<text x="${x}" y="${y}" text-anchor="${anchor}" class="wnote">${lines.map((l, i) => `<tspan x="${x}" dy="${i ? 16 : 0}"${i ? "" : ' font-weight="700"'}>${l}</tspan>`).join("")}</text>`;
  return `<svg viewBox="0 0 1060 560" class="wdiagram" role="img" aria-label="Labeled diagram of the solar Rankine plant">
  <rect x="0" y="0" width="1060" height="200" fill="#dcecff"/><rect x="0" y="200" width="1060" height="360" fill="#f7f8fa"/><line x1="0" x2="1060" y1="200" y2="200" stroke="#cfd6de"/>
  <g transform="translate(330 70)"><circle r="24" fill="#f2b705"/>${[0, 45, 90, 135, 180, 225, 270, 315].map((a) => `<line x1="0" y1="-32" x2="0" y2="-42" stroke="#f2b705" stroke-width="3" transform="rotate(${a})"/>`).join("")}</g>
  <line x1="306" y1="90" x2="134" y2="153" stroke="#f2b705" stroke-width="3" stroke-dasharray="6 6"/>
  ${pipe("M 208 430 H 124 V 157", warm, 6)}${pipe("M 136 163 V 212 H 250 V 300", hot, 6)}
  <g transform="translate(130 160) rotate(28)"><rect x="-80" y="-8" width="160" height="16" rx="2" fill="#f47230" stroke="#191919" stroke-width="1.5"/></g>
  <line x1="130" x2="130" y1="165" y2="200" stroke="#8a8a8a" stroke-width="4"/>
  <rect x="200" y="300" width="100" height="160" rx="8" fill="#e8dcc4" stroke="#a99671"/><rect x="208" y="308" width="84" height="144" rx="4" fill="#e0703a" stroke="#191919" stroke-width="1.5"/>
  ${pipe("M 292 330 H 400 V 330", hot, 6)}${pipe("M 400 420 H 330 V 440 H 292", warm, 6)}
  <rect x="400" y="300" width="130" height="130" rx="8" fill="#fff3ea" stroke="#191919" stroke-width="1.5"/>
  <path d="M 415 335 q 17 -13 33 0 t 33 0 t 33 0 M 415 365 q 17 -13 33 0 t 33 0 t 33 0 M 415 395 q 17 -13 33 0 t 33 0 t 33 0" fill="none" stroke="#c8332f" stroke-width="2" opacity="0.6"/>
  ${pipe("M 530 320 H 700 V 260", orange)}${pipe("M 800 300 H 880 V 400", purple)}${pipe("M 860 470 H 640", blue)}${pipe("M 615 445 V 410 H 530", blue)}
  <path d="M 700 260 L 800 220 L 800 340 L 700 300 Z" fill="#eef4fc" stroke="#191919" stroke-width="1.5"/>
  <g transform="translate(750 280)">${[0, 60, 120, 180, 240, 300].map((a) => `<path d="M 0 0 L 6 -28 L -6 -28 Z" fill="#257de0" transform="rotate(${a})"/>`).join("")}<circle r="6" fill="#191919"/></g>
  <rect x="840" y="400" width="160" height="90" rx="8" fill="#e6f7f1" stroke="#191919" stroke-width="1.5"/>
  <g transform="translate(965 445)">${[0, 120, 240].map((a) => `<ellipse cx="0" cy="-12" rx="5" ry="12" fill="#0b9b77" transform="rotate(${a})"/>`).join("")}</g>
  <circle cx="615" cy="470" r="26" fill="#fff" stroke="#191919" stroke-width="1.5"/>
  <g transform="translate(615 470)">${[0, 90, 180, 270].map((a) => `<path d="M 0 0 Q 8 -10 4 -20" fill="none" stroke="#257de0" stroke-width="3" transform="rotate(${a})"/>`).join("")}</g>
  ${dot(660, 470, 1)}${dot(615, 425, 2)}${dot(700, 278, 3)}${dot(800, 322, 4)}
  ${lab(130, 100, "Solar collector")}${lab(250, 485, "Storage tank")}${lab(465, 290, "Evaporator")}${lab(750, 208, "Turbine")}${lab(920, 390, "Condenser")}${lab(615, 512, "Pump")}
  ${note(830, 236, ["3 → 4  Turbine", "vapour expands from high to low", "pressure and spins the turbine:", "work out, w_t = h3 − h4"])}
  ${note(894, 330, ["4 → 1  Condenser", "vapour condenses to liquid,", "heat goes to the air"])}
  ${note(700, 512, ["1 → 2  Pump", "raises the liquid to boiler", "pressure: small work in"])}
  ${note(465, 456, ["2 → 3  Evaporator", "hot tank water boils the", "refrigerant at high pressure"], "middle")}
  ${note(330, 140, ["Sun → collector → tank", "water stores the heat, so the", "plant can run after sunset"])}
  <g transform="translate(20 22)" class="wleg">${[[blue, "liquid"], [purple, "two-phase"], [orange, "vapour"], [hot, "hot water"]].map(([c, t], i) => `<rect x="${i * 120}" y="-8" width="24" height="7" rx="3" fill="${c}"/><text x="${i * 120 + 30}" y="0">${t}</text>`).join("")}</g>
</svg>`;
}

/* Short definitions of each part of the plant, for readers who are not engineers. */
const DEVICE_DEFS = [
  ["Solar collector", "", "A dark panel that absorbs sunlight and turns it into heat in the water flowing through it. It turns to follow the sun."],
  ["Storage tank", "", "An insulated tank of water that stores the collected heat so the plant can keep running after sunset."],
  ["Pump", "1 → 2", "Moves the liquid refrigerant around the loop and raises its pressure. Pressurising a liquid takes very little energy, so the pump uses only a small part of the power the plant makes."],
  ["Evaporator", "2 → 3", "A heat exchanger: hot tank water flows on one side and refrigerant on the other, without mixing. The heat boils the refrigerant into high-pressure vapour."],
  ["Turbine", "3 → 4", "The high-pressure vapour expands through a set of blades and spins a shaft. The shaft drives a generator: this is where the plant's useful work comes from."],
  ["Condenser", "4 → 1", "A second heat exchanger, cooled by outside air and a fan. It removes the leftover heat so the vapour turns back into liquid and the pump can send it around again. Every heat engine has to reject some heat; this is where it goes."],
];
/* Symbols used in the game, explained in plain language (tutorial glossary). */
const GLOSSARY = [
  ["T", "°C", "Temperature: how hot the fluid is."],
  ["P", "kPa", "Pressure: how hard the fluid pushes on its pipe walls. The air around us is about 101 kPa."],
  ["ṁ", "kg/s (shown in g/s)", "Mass flow rate: how many kilograms of refrigerant pass a point in the loop each second."],
  ["h", "kJ/kg", "Enthalpy: the energy each kilogram of flowing fluid carries (its internal energy plus the energy needed to push it along the pipe). The change in h across a device tells how much heat or work that device added or removed."],
  ["s", "kJ/kg·K", "Entropy: a measure of how spread out, or disordered, the energy is. A perfect device keeps s constant; real devices always raise it, and that rise is work that has been lost for good."],
  ["x", "0 to 1", "Quality: the fraction of the refrigerant that is vapour. 0 is all liquid, 1 is all vapour, 0.5 is half and half."],
  ["Q, Q̇, q", "kWh, kW, kJ/kg", "Heat: energy that moves because of a temperature difference. Q is an amount (kWh), Q̇ is a rate (kW, energy each second) and q is per kilogram of refrigerant, so Q̇ = ṁ q."],
  ["W, Ẇ, w", "kWh, W, kJ/kg", "Work: useful mechanical energy, such as a spinning turbine shaft. W is an amount, Ẇ a rate (power, in watts) and w per kilogram, so Ẇ = ṁ w. Net work = turbine work − pump work."],
  ["η", "%", "Efficiency: what you get out divided by what you put in. Cycle efficiency η = W_net / Q_in."],
  ["1, 2, 3, 4", "", "Subscripts give the state: h₃ is the enthalpy at state 3 (turbine inlet). A dot over a letter means 'per second'; a lowercase letter means 'per kilogram'."],
];
function glossaryTable() { return table(["Symbol", "Units", "Meaning"], GLOSSARY.map(([a, b, c]) => [h("b", null, a), b, c]), "gloss"); }
function showGlossary() { modal("Symbols and what they mean", h("div", null, h("p", { class: "cap" }, "Every quantity the game reports, in plain words."), glossaryTable()), [["Close", "primary", null]]); }

function welcomeView() {
  const root = h("div", { class: "welcome" });
  const sec = (title, ...kids) => h("section", { class: "wsec" }, h("h2", null, title), ...kids);
  root.append(h("h1", null, "Welcome to the Solar Rankine Lab"),
    h("p", { class: "lead" }, "Design a small solar power plant, run it through a real Los Angeles day, and see the thermodynamics at every step. You choose the equipment sizes and operating temperatures; the lab simulates every 5 minutes and shows you what each device is doing."));
  root.append(sec("What is a Rankine cycle?",
    h("p", { class: "wtext" }, "It is how most of the world's electricity is made: a fluid is pumped to high pressure, boiled, expanded through a turbine and condensed back to liquid, over and over. Here the fluid is the refrigerant R-134a, which boils at a low enough temperature for sun-heated water to drive it. The numbers 1 to 4 are the four states the game reports (temperature, pressure, enthalpy, entropy)."),
    h("div", { class: "wdiag", html: welcomeDiagram() }),
    h("h3", { class: "wsub" }, "What each part does"),
    h("div", { class: "cards wparts" }, DEVICE_DEFS.map(([t, st, d]) => h("div", { class: "card" }, h("h3", null, t, st ? h("span", { class: "wstate" }, st) : null), h("p", null, d))))));
  const cmp = [["Storage tank", "One uniform temperature", "10 layers: hot water rises to the top (stratified)"],
    ["Collector", "Always faces the sun (tracking)", "Tracking on or off; a fixed tilt angle when off"],
    ["Device efficiencies", "Fixed: turbine 0.80, pump 0.70, optics 0.75", "You set them, inside random limits for each plant"],
    ["Extra settings", "Insulation level (poor / standard / good)", "Insulation thickness and superheat"],
    ["Equipment failures", "Shown in the briefing before you run", "Hidden until after the run"]];
  root.append(sec("Two difficulties",
    h("div", { class: "cards wdiff" },
      h("div", { class: "card" }, h("h3", null, "Basic"), h("p", null, "Start here. Fewer settings, fixed efficiencies, a simple tank. You size the collector, tank and insulation and pick the operating temperatures.")),
      h("div", { class: "card" }, h("h3", null, "Engineer"), h("p", null, "The full model: a stratified tank, sun tracking optional, efficiencies inside this plant's limits, superheat. Closer to a real design problem."))),
    table(["", "Basic", "Engineer"], cmp, "wcmp"),
    h("p", { class: "cap" }, "You can switch difficulty at any time on the main page or at the top of a game.")));
  const modes = [["Tutorial", "A guided tour of the screen: what every part shows and why it matters. Start here."],
    ["Sandbox", "Free play: any season, every setting, switch the pump and valve. No score."],
    ["Highest Thermal Efficiency", "Get the most work out of each unit of heat (while still making at least 300 Wh)."],
    ["Max Total Output", "Make the most net work over one day."],
    ["Survive 24 h", "Once started, keep the net power positive for 24 hours, through the night."],
    ["Equipment Failure", "A pump, tracker, charging line, turbine or condenser fails, or the power goes out at night. Design a plant that rides through it, or face random breakdowns over three days."]];
  root.append(sec("Game modes", h("div", { class: "cards wmodes" }, modes.map(([t, d]) => h("div", { class: "card" }, h("h3", null, t), h("p", null, d)))),
    h("p", { class: "cap" }, "Every game draws a random season and weather; the scoreboard keeps your best run for each mode and difficulty.")));
  const skip = h("input", { type: "checkbox" }); skip.checked = welcomeSeen();
  skip.addEventListener("change", () => setWelcomeSeen(skip.checked));
  root.append(h("div", { class: "wfoot" }, h("label", { class: "wskip" }, skip, h("span", null, "Don't show this page again (reopen it from the main page)")),
    h("div", { class: "wbtns" }, h("button", { class: "btn primary big", onclick: () => startTutorial() }, "Start the tutorial"),
      h("button", { class: "btn big", onclick: () => { app.view = "home"; render(); } }, "Start game"))));
  return root;
}

// ---------------------------------------------------------------- tutorial steps
/* step: sel (element to spotlight; none = centred box), title, text, more (detail), tab (open first),
 * hour (move the time slider to this hour after sunrise), try { text, check, start }, final */
const openTab = (n) => { const b = document.querySelector(`.tab[data-n="${n}"]`); if (b && !b.classList.contains("on")) b.click(); };
const ctl = (n) => `[data-ctl="${n}"]`;
const runState = (k) => { const r = app.run, c = G.cycleAtSample ? (r ? G.cycleAtSample(r, defaultIdx(r)) : null) : null; return c ? c[k] : null; };
const kPa = (s) => (s ? `${s.P.toFixed(0)} kPa` : "-");
const TUT_STEPS = [
  { title: "Welcome to the tutorial", text: "This is the Sandbox screen on a clear summer day, Basic difficulty, with no score. I'll point at each part of the screen and explain what it means. A few steps say <b>Try it</b>: the Next button unlocks once you do it.",
    more: "Use the arrow keys or Back / Next to move, Esc to leave. You can reopen the tutorial from the main page at any time." },
  { title: "How to read the numbers", wide: true, text: "The game reports a few physical quantities over and over. Here they are in plain words; you can reopen this list at any time with the <b>Symbols</b> button in this box.",
    body: () => glossaryTable() },
  { sel: ".brief", title: "Scenario briefing", text: "The day you are designing for: season, how clear the sky is, the air temperature range and the tank temperature at sunrise. Every game draws a new one.",
    more: "The air sets the coldest the condenser can be: heat only flows from hot to cold (second law), so the condenser must stay at least 3 K above the air. A hot afternoon raises it." },
  { sel: ".controls", title: "Settings", text: "Every setting, grouped by the device it belongs to. Nothing happens until you press <b>Run</b>: then the lab simulates the whole day in 5-minute steps." },
  { sel: ctl("area"), title: "Collector area", text: "The size of the panel that absorbs sunlight. <b>Effect:</b> more area collects more heat, so the tank heats sooner and the plant runs longer.",
    more: "Heat collected per second: Q̇<sub>col</sub> = A [η<sub>0</sub> G cos θ − a<sub>1</sub> ΔT − a<sub>2</sub> ΔT²]. Here A is the area (m²), G the sunlight per square metre (W/m²), η<sub>0</sub> the share of light the panel absorbs, cos θ how squarely the panel faces the sun, and ΔT how much hotter the water is than the air. The two minus terms are heat leaking back to the air: they grow as the tank gets hotter, so the panel keeps a smaller share of the sunlight later in the day." },
  { sel: ctl("T_max"), title: "Defocus temperature", text: "A safety limit: when the top of the tank reaches it, the collector turns away from the sun. <b>Effect:</b> a tank that hits it is throwing sunlight away.",
    more: "It keeps the water below boiling and the R-134a well below its critical point (101 °C), above which it can no longer boil." },
  { sel: ctl("tank_L"), title: "Tank volume", text: "Stores heat for later use. <b>Effect:</b> a bigger tank stores more energy for the night but heats up more slowly; a small tank gets hot quickly but overheats and defocuses.",
    more: "Stored energy E = m c<sub>p</sub> ΔT: mass of water m (kg) × its specific heat c<sub>p</sub> (4.186 kJ to warm 1 kg by 1 K) × the temperature rise ΔT. So 500 L (500 kg) holds 0.58 kWh for every 1 K it warms." },
  { sel: ctl("insulation"), title: "Insulation", text: "Foam around the tank. <b>Effect:</b> thicker foam loses less heat, which matters most overnight when the tank is hot and nothing is charging it.",
    more: "Heat lost per second: Q̇<sub>loss</sub> = UA (T<sub>tank</sub> − T<sub>air</sub>). U says how easily heat passes through the foam (thicker foam, smaller U), A is the tank's outer surface area, and the bracket is how much hotter the tank is than the air. UA together is the watts lost for every degree of difference." },
  { sel: ctl("Te"), title: "Evaporating temperature", text: () => `The temperature at which R-134a boils in the evaporator. It sets the high pressure of the cycle (${kPa(runState("s3"))} now). <b>Effect:</b> higher means more work per kg, but the tank must be hotter to run, so the plant runs fewer hours.`,
    more: "The evaporator needs the water at least 5 K hotter than the boiling refrigerant; that minimum gap is called the pinch. The best possible efficiency between two temperatures is Carnot, 1 − T<sub>c</sub>/T<sub>e</sub> in kelvin: 1 − 303/348 = 12.9 % for 75 °C and 30 °C." },
  { sel: ctl("Tc"), title: "Condensing temperature", text: () => `Where the vapour turns back into liquid; it sets the low pressure (${kPa(runState("s1"))} now). <b>Effect:</b> colder means a bigger pressure drop across the turbine and more work, but it cannot be colder than the air allows.`,
    more: "When the air is too warm for your set point, the condenser 'floats' up to air + 3 K and the plant makes less work. The warnings under the results tell you how long that happened." },
  { sel: ctl("T_start"), title: "Plant start temperature", text: "The control rule: the pump starts once the top of the tank reaches this temperature. <b>Effect:</b> higher starts later but runs from a hotter tank; lower starts early and drains the tank sooner.",
    more: "It must be at least the evaporating temperature + 5 K. That 5 K is the pinch: the smallest temperature gap a heat exchanger needs for heat to flow across it. Without it, the water could not boil the refrigerant. The game stops you with a pop-up if it is not." },
  { sel: ctl("pump_W"), title: "Pump power", text: "Electrical power to the refrigerant pump at full flow. <b>Effect:</b> it sets how fast refrigerant circulates: more flow makes more power now but empties the tank faster.",
    more: "Mass flow ṁ (kg of refrigerant per second) = pump power Ẇ<sub>pump</sub> ÷ pump work per kg w<sub>p</sub>. The pump work per kg is w<sub>p</sub> = v ΔP / η<sub>p</sub>: the liquid's volume per kg v × the pressure rise ΔP, divided by the pump's efficiency η<sub>p</sub>. A liquid's volume is tiny, so w<sub>p</sub> is small: the pump uses only a few percent of what the turbine makes." },
  { sel: ".controls", title: "Try it: a bigger collector", text: "Drag <b>Collector area</b> to <b>14 m²</b> or more, then press <b>Run</b> at the bottom of the panel.",
    try: { text: "Collector area ≥ 14 m², then Run", start: () => app.run, check: (base) => app.run && app.run !== base && app.run.config.area >= 14 } },
  { sel: ".kpis", title: "Results", text: "The day in six numbers: total and peak net work, heat collected and lost, hours run after sunset, and efficiencies.",
    more: "Net work W<sub>net</sub> = turbine work − pump work: the useful energy actually delivered. Cycle efficiency η = W<sub>net</sub> / Q<sub>in</sub>: the share of the heat put into the refrigerant that came out as work. Solar to work = W<sub>net</sub> / all the sunlight that hit the collector. Second-law efficiency compares W<sub>net</sub> with the most work that heat could ever give in a perfect plant (its exergy): 100 % would mean no losses at all." },
  { sel: ".summary", title: "Change summary", text: "Every run is compared with the previous one, device by device. Green ▲ went up, red ▼ went down, and each line says why. Look at what your bigger collector changed.",
    more: "Undo last run brings back the previous settings and result if a change made things worse." },
  { sel: ".fb", title: "Warnings and checks", text: "Notes about the run: wet vapour that would erode turbine blades, sunlight thrown away, a condenser floating above its set point, and a check that energy is conserved.",
    more: "The energy check adds up every joule in and out of the tank and the cycle; the residual is at round-off level, so no energy is created or lost by the model." },
  { sel: ".scene", tab: "Plant", title: "The animated plant", text: "The plant at the selected time, with each device cut open. Pipe colour shows the phase of the refrigerant, pipe width and dash speed show the mass flow, water pipes are coloured by temperature. Inside the evaporator the refrigerant tube turns from blue (liquid) to purple (boiling) to orange (vapour) in the hot-water shell; vapour jets spin the turbine; the fan blows air across the condenser coil. The yellow parcel follows the refrigerant around the loop." },
  { sel: '[data-tut="tag3"]', tab: "Plant", title: "State tags", text: () => `Each numbered tag is one state of the refrigerant. State 3 is the turbine inlet: temperature, pressure (${kPa(runState("s3"))}), enthalpy h, entropy s and phase.`,
    more: "<b>h</b> (kJ/kg) is the energy carried by each kg of flowing fluid. <b>s</b> (kJ/kg·K) measures how spread out that energy is; real devices always generate entropy. <b>x</b> (quality) is the mass fraction that is vapour, from 0 (all liquid) to 1 (all vapour). Two independent properties fix the whole state." },
  { sel: '[data-tut="tag4"]', tab: "Plant", title: "Pressure across the turbine", text: () => `Compare state 3 (${kPa(runState("s3"))}) with state 4 (${kPa(runState("s4"))}). The turbine turns that pressure drop into work; the pump does the reverse for the liquid between states 1 and 2.`,
    more: "Energy balance (first law) for each device, per kg of refrigerant: what a device adds or removes equals the change in the energy the fluid carries, h. Turbine work out w<sub>t</sub> = h<sub>3</sub> − h<sub>4</sub>; pump work in w<sub>p</sub> = h<sub>2</sub> − h<sub>1</sub>; heat in at the evaporator q<sub>in</sub> = h<sub>3</sub> − h<sub>2</sub>; heat out at the condenser q<sub>out</sub> = h<sub>4</sub> − h<sub>1</sub>. Net work w<sub>net</sub> = w<sub>t</sub> − w<sub>p</sub> = q<sub>in</sub> − q<sub>out</sub>. Multiply any of these by ṁ to get watts: Ẇ<sub>t</sub> = ṁ w<sub>t</sub>." },
  { sel: ".pctl", tab: "Plant", title: "Try it: play the day", text: "The time slider picks the moment shown in the plant and the T-s diagram. Press <b>Play</b> to watch the day: the tank warms, the plant starts, and it stops when the tank runs out of heat.",
    try: { text: "Press Play (or drag the slider)", start: () => app.hourIdx, check: (base) => !!playTimer || app.hourIdx !== base } },
  { sel: ".tsmini", tab: "Plant", title: "Animated T-s diagram", text: "The cycle on temperature-entropy axes at the selected time. A dot traces it one step at a time, in step with the yellow parcel in the plant: 1→2 pump, 2→3 heating and boiling at constant pressure, 3→4 turbine, 4→1 condensing. The grey dome is where liquid and vapour coexist. The card beside it explains each step with this cycle's numbers; the buttons pause it, change its speed or hold one step.",
    more: "The dashed lines are the ideal pump and turbine: isentropic, meaning constant entropy, a perfect device with no friction or losses. The real turbine line leans right because friction generates entropy; the further it leans, the less work. For an ideal cycle the enclosed area is the net work per kg." },
  { sel: ".phaselegend", tab: "Plant", title: "Phase colours", text: "Blue: liquid. Purple: a two-phase mixture of liquid and vapour. Orange: saturated vapour (just boiled). Red: superheated vapour (hotter than its boiling point)." },
  { sel: ".tabs", tab: "Plant", title: "Try it: open the Devices tab", text: "The tabs show the same run in more detail. Click <b>Devices</b>.",
    try: { text: "Click the Devices tab", check: () => app.tab === "Devices" } },
  { sel: ".tabbody", tab: "Devices", title: "Devices", text: "Every state in a table and every device's energy per kg, at the selected time, plus how much entropy each device generates.",
    more: "Entropy generation measures lost work: the evaporator (heat across a temperature difference) and the turbine (friction) are usually the biggest." },
  { sel: ".tabbody", tab: "Energy balance", title: "Energy balance", text: "Where the day's sunlight went: into the collector, through the tank, into the cycle, out as work and as heat to the air.",
    more: "First law (energy is never created or destroyed). For the tank: change in stored energy ΔU = heat from the collector Q<sub>col</sub> − heat sent to the evaporator Q<sub>evap</sub> − heat lost to the air Q<sub>loss</sub>. For the cycle: heat in Q<sub>in</sub> = net work W<sub>net</sub> + heat rejected Q<sub>out</sub>. Most of the heat has to leave through the condenser: that is the second law, which says no engine can turn all of its heat into work." },
  { sel: ".tabbody", tab: "Storage", title: "Storage", text: "How fast the tank gains energy (above zero) or loses it (below zero), and how much energy it holds compared with sunrise." },
  { sel: ".tabbody", tab: "Day plots", title: "Day plots", text: "Everything against time: sunlight, temperatures, heat rates, power and mass flow. Shaded bands are night. Hover to read values." },
  { sel: ".controls", title: "Try it: colder condenser", text: "Lower the <b>Condensing temperature</b> to <b>25 °C</b> or less and press <b>Run</b>. Then look at the cycle efficiency and the change summary.",
    try: { text: "Condensing temperature ≤ 25 °C, then Run", start: () => app.run, check: (base) => app.run && app.run !== base && app.run.config.Tc <= 25 } },
  { title: "You're ready", final: true, text: "That's the whole screen. Next, try a game mode: <b>Max Total Output</b> is a good first challenge, <b>Survive 24 h</b> needs a plant that runs all night, and <b>Equipment Failure</b> breaks something and asks you to ride it out. Switch to <b>Engineer</b> when you want the full model." },
];

// ---------------------------------------------------------------- tutorial engine (spotlight + box)
const tut = { i: 0, on: false, base: undefined, raf: 0, el: null, spot: null, box: null };
function startTutorial() {
  app.difficulty = "basic"; app.tutorial = true;
  startPlay(null, { season: "summer", case: "best", T_tank0: 40, limits: [] });
  tut.on = true;
  if (!tut.el) {
    tut.spot = h("div", { class: "tut-spot" }); tut.box = h("div", { class: "tut-box", role: "dialog", "aria-live": "polite" });
    tut.el = h("div", { class: "tut-layer" }, tut.spot, tut.box);
    document.addEventListener("keydown", (e) => { if (!tut.on || document.querySelector(".modal-back")) return;
      if (e.key === "Escape") stopTutorial(); else if (e.key === "ArrowRight" && !tut.box.querySelector(".tut-next[disabled]")) tutGo(tut.i + 1); else if (e.key === "ArrowLeft") tutGo(tut.i - 1); });
  }
  document.body.append(tut.el);
  tutGo(0);
  const loop = () => { if (!tut.on) return; tutPlace(); tut.raf = requestAnimationFrame(loop); };
  cancelAnimationFrame(tut.raf); tut.raf = requestAnimationFrame(loop);
}
function stopTutorial() {
  if (!tut.on && !app.tutorial) return;
  tut.on = false; app.tutorial = false; cancelAnimationFrame(tut.raf);
  if (tut.el) tut.el.remove();
}
function tutGo(i) {
  if (i < 0 || i >= TUT_STEPS.length) return;
  tut.i = i; const st = TUT_STEPS[i];
  if (st.tab) openTab(st.tab);
  tut.base = st.try && st.try.start ? st.try.start() : undefined;
  const txt = typeof st.text === "function" ? st.text() : st.text;
  const next = h("button", { class: "btn primary tut-next", onclick: () => tutGo(i + 1) }, "Next");
  const tryBox = st.try ? h("div", { class: "tut-try" }, h("span", { class: "tut-tick" }, "…"), h("span", null, h("b", null, "Try it: "), st.try.text)) : null;
  if (st.try) next.disabled = true;
  const btns = st.final
    ? [h("button", { class: "btn", onclick: () => tutGo(i - 1) }, "Back"), h("span", { class: "tut-sp" }),
       h("button", { class: "btn", onclick: () => stopTutorial() }, "Keep exploring"), h("button", { class: "btn primary", onclick: () => { stopTutorial(); goHome(); } }, "Main page")]
    : [h("button", { class: "btn", onclick: () => tutGo(i - 1), disabled: i ? null : "" }, "Back"), h("span", { class: "tut-sp" }),
       h("button", { class: "btn ghost small", onclick: showGlossary, title: "What the symbols mean" }, "Symbols"),
       st.try ? h("button", { class: "btn ghost small", onclick: () => tutGo(i + 1) }, "Skip") : null, next];
  tut.box.replaceChildren(...[
    h("div", { class: "tut-head" }, h("span", { class: "tut-count" }, `Step ${i + 1} of ${TUT_STEPS.length}`), h("button", { class: "tut-x", "aria-label": "Leave the tutorial", onclick: () => stopTutorial() }, "×")),
    h("h3", null, st.title), h("p", { html: txt }), st.body ? h("div", { class: "tut-body" }, st.body()) : null,
    st.more ? h("details", { class: "tut-more" }, h("summary", null, "More detail"), h("p", { html: st.more })) : null,
    tryBox, h("div", { class: "tut-btns" }, btns)].filter(Boolean));
  tut.box.querySelector(".tut-btns .btn.primary, .tut-btns .btn").focus({ preventScroll: true });
  const el = st.sel && document.querySelector(st.sel);
  if (el) el.scrollIntoView({ block: "center", behavior: "smooth" });
  tutPlace();
}
function tutPlace() {
  const st = TUT_STEPS[tut.i], el = st.sel ? document.querySelector(st.sel) : null;
  if (st.try) { const ok = st.try.check(tut.base), nb = tut.box.querySelector(".tut-next"), tk = tut.box.querySelector(".tut-tick");
    if (nb && nb.disabled === ok) { nb.disabled = !ok; tk.textContent = ok ? "✓" : "…"; tut.box.querySelector(".tut-try").classList.toggle("done", ok); } }
  const vw = window.innerWidth, vh = window.innerHeight, bw = Math.min(st.wide ? 760 : 400, vw - 24), bh = tut.box.offsetHeight || 220, pad = 8, gap = 14;
  tut.box.style.width = bw + "px";
  let r = el ? el.getBoundingClientRect() : null;
  if (!r || (r.width === 0 && r.height === 0)) {               // no target: dim everything, centre the box
    Object.assign(tut.spot.style, { left: vw / 2 + "px", top: vh / 2 + "px", width: "0px", height: "0px" });
    Object.assign(tut.box.style, { left: (vw - bw) / 2 + "px", top: Math.max(12, (vh - bh) / 2) + "px" });
    return;
  }
  const x = Math.max(4, r.left - pad), y = Math.max(4, r.top - pad), w = Math.min(vw - 8, r.right + pad) - x, hh = Math.min(vh - 8, r.bottom + pad) - y;
  Object.assign(tut.spot.style, { left: x + "px", top: y + "px", width: w + "px", height: hh + "px" });
  let bx, by;
  if (x + w + gap + bw <= vw - 12) { bx = x + w + gap; by = y; }                 // right of the target
  else if (x - gap - bw >= 12) { bx = x - gap - bw; by = y; }                     // left
  else if (y + hh + gap + bh <= vh - 12) { bx = x; by = y + hh + gap; }           // below
  else if (y - gap - bh >= 12) { bx = x; by = y - gap - bh; }                     // above
  else { bx = vw - bw - 12; by = vh - bh - 12; }                                  // corner
  bx = Math.min(Math.max(12, bx), vw - bw - 12); by = Math.min(Math.max(12, by), vh - bh - 12);
  Object.assign(tut.box.style, { left: bx + "px", top: by + "px" });
}
