"""
v3 welcome page text and the guided tutorial steps for the Streamlit edition.

Like the website, each step dims the page and spotlights the part it explains (SPOTS below, drawn by
tutorial_spot.js) in a floating step card; every step also says WHERE to look ("Sidebar > Collector > Collector area").
Text mirrors html_edition/src/tutorial.js; HTML tags are rendered with
st.markdown(unsafe_allow_html=True).
"""
from __future__ import annotations

from pathlib import Path

DIAGRAM_SVG = (Path(__file__).resolve().parent.parent / "docs" / "plant_diagram.svg")

WELCOME_LEAD = ("Design a small solar power plant, run it through a real Los Angeles day, and see the thermodynamics at every step. "
                "You choose the equipment sizes and operating temperatures; the lab simulates every 5 minutes and shows you what each device is doing.")
RANKINE_TEXT = ("It is how most of the world's electricity is made: a fluid is pumped to high pressure, boiled, expanded through a turbine and "
                "condensed back to liquid, over and over. Here the fluid is the refrigerant R-134a, which boils at a low enough temperature for "
                "sun-heated water to drive it. The numbers 1 to 4 are the four states the game reports (temperature, pressure, enthalpy, entropy).")
DEVICE_DEFS = [
    ("Solar collector", "", "A dark panel that absorbs sunlight and turns it into heat in the water flowing through it. It turns to follow the sun."),
    ("Storage tank", "", "An insulated tank of water that stores the collected heat so the plant can keep running after sunset."),
    ("Pump", "1 → 2", "Moves the liquid refrigerant around the loop and raises its pressure. Pressurising a liquid takes very little energy, so the pump uses only a small part of the power the plant makes."),
    ("Evaporator", "2 → 3", "A heat exchanger: hot tank water flows on one side and refrigerant on the other, without mixing. The heat boils the refrigerant into high-pressure vapour."),
    ("Turbine", "3 → 4", "The high-pressure vapour expands through a set of blades and spins a shaft. The shaft drives a generator: this is where the plant's useful work comes from."),
    ("Condenser", "4 → 1", "A second heat exchanger, cooled by outside air and a fan. It removes the leftover heat so the vapour turns back into liquid and the pump can send it around again. Every heat engine has to reject some heat; this is where it goes."),
]
GLOSSARY = [
    ("T", "°C", "Temperature: how hot the fluid is."),
    ("P", "kPa", "Pressure: how hard the fluid pushes on its pipe walls. The air around us is about 101 kPa."),
    ("ṁ", "kg/s (shown in g/s)", "Mass flow rate: how many kilograms of refrigerant pass a point in the loop each second."),
    ("h", "kJ/kg", "Enthalpy: the energy each kilogram of flowing fluid carries (its internal energy plus the energy needed to push it along the pipe). The change in h across a device tells how much heat or work that device added or removed."),
    ("s", "kJ/kg·K", "Entropy: a measure of how spread out, or disordered, the energy is. A perfect device keeps s constant; real devices always raise it, and that rise is work that has been lost for good."),
    ("x", "0 to 1", "Quality: the fraction of the refrigerant that is vapour. 0 is all liquid, 1 is all vapour, 0.5 is half and half."),
    ("Q, Q̇, q", "kWh, kW, kJ/kg", "Heat: energy that moves because of a temperature difference. Q is an amount (kWh), Q̇ is a rate (kW, energy each second) and q is per kilogram of refrigerant, so Q̇ = ṁ q."),
    ("W, Ẇ, w", "kWh, W, kJ/kg", "Work: useful mechanical energy, such as a spinning turbine shaft. W is an amount, Ẇ a rate (power, in watts) and w per kilogram, so Ẇ = ṁ w. Net work = turbine work − pump work."),
    ("η", "%", "Efficiency: what you get out divided by what you put in. Cycle efficiency η = W_net / Q_in."),
    ("1, 2, 3, 4", "", "Subscripts give the state: h₃ is the enthalpy at state 3 (turbine inlet). A dot over a letter means 'per second'; a lowercase letter means 'per kilogram'."),
]
DIFFICULTIES = [("Basic", "Start here. Fewer settings, fixed efficiencies, a simple tank. You size the collector, tank and insulation and pick the operating temperatures."),
                ("Engineer", "The full model: a stratified tank, sun tracking optional, efficiencies inside this plant's limits, superheat. Closer to a real design problem.")]
DIFF_TABLE = [("Storage tank", "One uniform temperature", "10 layers: hot water rises to the top (stratified)"),
              ("Collector", "Always faces the sun (tracking)", "Tracking on or off; a fixed tilt angle when off"),
              ("Device efficiencies", "Fixed: turbine 0.80, pump 0.70, optics 0.75", "You set them, inside random limits for each plant"),
              ("Extra settings", "Insulation level (poor / standard / good)", "Insulation thickness and superheat"),
              ("Equipment failures", "Shown in the briefing before you run", "Hidden until after the run")]
MODE_LIST = [("Tutorial", "A guided tour of the screen: what every part shows and why it matters. Start here."),
             ("Sandbox", "Free play: any season, every setting, switch the pump and valve. No score."),
             ("Highest Thermal Efficiency", "Get the most work out of each unit of heat (while still making at least 300 Wh)."),
             ("Max Total Output", "Make the most net work over one day."),
             ("Survive 24 h", "Once started, keep the net power positive for 24 hours, through the night."),
             ("Equipment Failure", "A pump, tracker, charging line, turbine or condenser fails, or the power goes out at night. Design a plant that "
                                   "rides through it, or face random breakdowns over three days.")]

# step: where (part of the screen), title, text, more (detail), try ("area" / "tc" / None)
# {P3}, {P4}, {P1} are filled with the pressures of the current run at its peak-power time.
STEPS = [
    dict(where="", title="Welcome to the tutorial",
         text="This is the Sandbox screen on a clear summer day, Basic difficulty, with no score. Each step names a part of the screen and explains it. "
              "A few steps say <b>Try it</b>: the Next button unlocks once you do it.",
         more="Use Back / Next in this panel. You can leave at any time with Exit tutorial and restart it from the main page."),
    dict(where="", title="How to read the numbers", glossary=True,
         text="The game reports a few physical quantities over and over. Here they are in plain words; the <b>Glossary of symbols</b> at the bottom of this panel keeps them at hand."),
    dict(where="Top of the page: Scenario briefing", title="Scenario briefing",
         text="The day you are designing for: season, how clear the sky is, the air temperature range and the tank temperature at sunrise. Every game draws a new one.",
         more="The air sets the coldest the condenser can be: heat only flows from hot to cold (second law), so the condenser must stay at least 3 K above the air."),
    dict(where="Left sidebar: Settings", title="Settings",
         text="Every setting, grouped by the device it belongs to. Nothing happens until you press <b>Run</b>: then the lab simulates the whole day in 5-minute steps."),
    dict(where="Sidebar > Collector > Collector area", title="Collector area",
         text="The size of the panel that absorbs sunlight. <b>Effect:</b> more area collects more heat, so the tank heats sooner and the plant runs longer.",
         more="Heat collected per second: Q̇<sub>col</sub> = A [η<sub>0</sub> G cos θ − a<sub>1</sub> ΔT − a<sub>2</sub> ΔT²]. Here A is the area (m²), G the sunlight per square metre (W/m²), η<sub>0</sub> the share of light the panel absorbs, cos θ how squarely the panel faces the sun, and ΔT how much hotter the water is than the air. The two minus terms are heat leaking back to the air: they grow as the tank gets hotter, so the panel keeps a smaller share of the sunlight later in the day."),
    dict(where="Sidebar > Collector > Collector defocus temperature", title="Defocus temperature",
         text="A safety limit: when the top of the tank reaches it, the collector turns away from the sun. <b>Effect:</b> a tank that hits it is throwing sunlight away.",
         more="It keeps the water below boiling and the R-134a well below its critical point (101 °C), above which it can no longer boil."),
    dict(where="Sidebar > Storage tank > Tank volume", title="Tank volume",
         text="Stores heat for later use. <b>Effect:</b> a bigger tank stores more energy for the night but heats up more slowly; a small tank gets hot quickly but overheats and defocuses.",
         more="Stored energy E = m c<sub>p</sub> ΔT: mass of water m (kg) × its specific heat c<sub>p</sub> (4.186 kJ to warm 1 kg by 1 K) × the temperature rise ΔT. So 500 L (500 kg) holds 0.58 kWh for every 1 K it warms."),
    dict(where="Sidebar > Storage tank > Insulation level", title="Insulation",
         text="Foam around the tank. <b>Effect:</b> thicker foam loses less heat, which matters most overnight when the tank is hot and nothing is charging it.",
         more="Heat lost per second: Q̇<sub>loss</sub> = UA (T<sub>tank</sub> − T<sub>air</sub>). U says how easily heat passes through the foam (thicker foam, smaller U), A is the tank's outer surface area, and the bracket is how much hotter the tank is than the air. UA together is the watts lost for every degree of difference."),
    dict(where="Sidebar > Power cycle > Evaporating temperature", title="Evaporating temperature",
         text="The temperature at which R-134a boils in the evaporator. It sets the high pressure of the cycle ({P3} now). <b>Effect:</b> higher means more work per kg, "
              "but the tank must be hotter to run, so the plant runs fewer hours.",
         more="The evaporator needs the water at least 5 K hotter than the boiling refrigerant; that minimum gap is called the pinch. The best possible efficiency between two temperatures is Carnot, "
              "1 − T<sub>c</sub>/T<sub>e</sub> in kelvin: 1 − 303/348 = 12.9 % for 75 °C and 30 °C."),
    dict(where="Sidebar > Power cycle > Condensing temperature", title="Condensing temperature",
         text="Where the vapour turns back into liquid; it sets the low pressure ({P1} now). <b>Effect:</b> colder means a bigger pressure drop across the turbine and more work, "
              "but it cannot be colder than the air allows.",
         more="When the air is too warm for your set point, the condenser 'floats' up to air + 3 K and the plant makes less work. The warnings under the results tell you how long that happened."),
    dict(where="Sidebar > Power cycle > Plant start temperature", title="Plant start temperature",
         text="The control rule: the pump starts once the top of the tank reaches this temperature. <b>Effect:</b> higher starts later but runs from a hotter tank; lower starts early and drains the tank sooner.",
         more="It must be at least the evaporating temperature + 5 K. That 5 K is the pinch: the smallest temperature gap a heat exchanger needs for heat to flow across it. Without it, the water could not boil the refrigerant. The game stops you with a pop-up if it is not."),
    dict(where="Sidebar > Power cycle > Pump input power at full flow", title="Pump power",
         text="Electrical power to the refrigerant pump at full flow. <b>Effect:</b> it sets how fast refrigerant circulates: more flow makes more power now but empties the tank faster.",
         more="Mass flow ṁ (kg of refrigerant per second) = pump power Ẇ<sub>pump</sub> ÷ pump work per kg w<sub>p</sub>. The pump work per kg is w<sub>p</sub> = v ΔP / η<sub>p</sub>: the liquid's volume per kg v × the pressure rise ΔP, divided by the pump's efficiency η<sub>p</sub>. A liquid's volume is tiny, so w<sub>p</sub> is small: the pump uses only a few percent of what the turbine makes."),
    dict(where="Sidebar: Collector area, then the Run button", title="Try it: a bigger collector",
         text="Drag <b>Collector area</b> to <b>14 m²</b> or more, then press <b>Run</b> at the bottom of the sidebar.", tri="area"),
    dict(where="Main area: the row of six numbers", title="Results",
         text="The day in six numbers: total and peak net work, heat collected and lost, hours run after sunset, and efficiencies.",
         more="Net work W<sub>net</sub> = turbine work − pump work: the useful energy actually delivered. Cycle efficiency η = W<sub>net</sub> / Q<sub>in</sub>: the share of the heat put into the refrigerant that came out as work. Solar to work = W<sub>net</sub> / all the sunlight that hit the collector. Second-law efficiency compares W<sub>net</sub> with the most work that heat could ever give in a perfect plant (its exergy): 100 % would mean no losses at all."),
    dict(where="Below the result tabs: Change summary", title="Change summary",
         text="Every run is compared with the previous one, device by device. ▲ went up, ▼ went down, and each line says why. Look at what your bigger collector changed.",
         more="Undo run in the sidebar brings back the previous settings and result if a change made things worse."),
    dict(where="Main area: the coloured notes under the numbers", title="Warnings and checks",
         text="Notes about the run: wet vapour that would erode turbine blades, sunlight thrown away, a condenser floating above its set point, and a check that energy is conserved.",
         more="The energy check adds up every joule in and out of the tank and the cycle; the residual is at round-off level, so no energy is created or lost by the model."),
    dict(where="Plant tab: the cutaway plant", title="The animated plant",
         text="The plant at the selected time, with each device cut open. Pipe colour shows the phase of the refrigerant, pipe width and the speed of the white dots show the mass flow, "
              "water pipes are coloured by temperature. Inside the evaporator the refrigerant tube turns from blue (liquid) to purple (boiling) to orange (vapour) in the hot-water shell; "
              "vapour jets spin the turbine; the fan blows air across the condenser coil. The yellow parcel follows the refrigerant around the loop."),
    dict(where="Plant tab: the boxes numbered 1 to 4", title="State tags",
         text="Each numbered tag is one state of the refrigerant. State 3 is the turbine inlet: temperature, pressure ({P3}), enthalpy h, entropy s and phase.",
         more="<b>h</b> (kJ/kg) is the energy carried by each kg of flowing fluid. <b>s</b> (kJ/kg·K) measures how spread out that energy is; real devices always generate entropy. "
              "<b>x</b> (quality) is the mass fraction that is vapour, from 0 (all liquid) to 1 (all vapour). Two independent properties fix the whole state."),
    dict(where="Plant tab: tags 3 and 4 beside the turbine", title="Pressure across the turbine",
         text="Compare state 3 ({P3}) with state 4 ({P4}). The turbine turns that pressure drop into work; the pump does the reverse for the liquid between states 1 and 2.",
         more="Energy balance (first law) for each device, per kg of refrigerant: what a device adds or removes equals the change in the energy the fluid carries, h. Turbine work out w<sub>t</sub> = h<sub>3</sub> − h<sub>4</sub>; pump work in w<sub>p</sub> = h<sub>2</sub> − h<sub>1</sub>; heat in at the evaporator q<sub>in</sub> = h<sub>3</sub> − h<sub>2</sub>; heat out at the condenser q<sub>out</sub> = h<sub>4</sub> − h<sub>1</sub>. Net work w<sub>net</sub> = w<sub>t</sub> − w<sub>p</sub> = q<sub>in</sub> − q<sub>out</sub>. Multiply any of these by ṁ to get watts: Ẇ<sub>t</sub> = ṁ w<sub>t</sub>."),
    dict(where="Plant tab: Play the day and the slider under the plant", title="Play the day",
         text="The slider under the plant picks the moment shown in the plant and the T-s diagram. Press <b>Play the day</b> to watch the day: the tank warms, the plant starts, "
              "and it stops when the tank runs out of heat."),
    dict(where="Plant tab: the T-s diagram and the card under the plant", title="Animated T-s diagram",
         text="The cycle on temperature-entropy axes at the selected time. Press <b>Trace the cycle</b>: a dot traces it one step at a time, in step with the yellow parcel in the plant: "
              "1→2 pump, 2→3 heating and boiling at constant pressure, 3→4 turbine, 4→1 condensing. The grey dome is where liquid and vapour coexist. The card beside it explains each step "
              "with this cycle's numbers; the step buttons hold one step, Pause stops it, and <b>Trace speed</b> above the plant changes its speed. The <b>T-s diagram</b> tab shows the same animation larger.",
         more="The dashed lines are the ideal pump and turbine: isentropic, meaning constant entropy, a perfect device with no friction or losses. The real turbine line leans right because friction generates entropy; the further it leans, the less work. "
              "For an ideal cycle the enclosed area is the net work per kg."),
    dict(where="Plant tab: the colour key under the plant", title="Phase colours",
         text="Blue: liquid. Purple: a two-phase mixture of liquid and vapour. Orange: saturated vapour (just boiled). Red: superheated vapour (hotter than its boiling point)."),
    dict(where="Devices tab", title="Devices",
         text="Every state in a table and every device's energy per kg at the chosen time, plus how much entropy each device generates.",
         more="Entropy generation measures lost work: the evaporator (heat across a temperature difference) and the turbine (friction) are usually the biggest."),
    dict(where="Energy balance tab", title="Energy balance",
         text="Where the day's sunlight went: into the collector, through the tank, into the cycle, out as work and as heat to the air.",
         more="First law (energy is never created or destroyed). For the tank: change in stored energy ΔU = heat from the collector Q<sub>col</sub> − heat sent to the evaporator Q<sub>evap</sub> − heat lost to the air Q<sub>loss</sub>. For the cycle: heat in Q<sub>in</sub> = net work W<sub>net</sub> + heat rejected Q<sub>out</sub>. Most of the heat has to leave through the condenser: that is the second law, which says no engine can turn all of its heat into work."),
    dict(where="Storage tab", title="Storage",
         text="How fast the tank gains energy (above zero) or loses it (below zero), and how much energy it holds compared with sunrise."),
    dict(where="Day plots tab", title="Day plots",
         text="Everything against time: sunlight, temperatures, heat rates, power and mass flow. Shaded bands are night. Hover to read values."),
    dict(where="Sidebar > Power cycle > Condensing temperature, then Run", title="Try it: colder condenser",
         text="Lower the <b>Condensing temperature</b> to <b>25 °C</b> or less and press <b>Run</b>. Then look at the cycle efficiency and the change summary.", tri="tc"),
    dict(where="", title="You're ready", final=True,
         text="That's the whole screen. Next, try a game mode: <b>Max Total Output</b> is a good first challenge, <b>Survive 24 h</b> needs a plant that runs all night, "
              "and <b>Equipment Failure</b> breaks something and asks you to ride it out. Switch to <b>Engineer</b> when you want the full model."),
]


_PLANT = ".st-key-fit_plant"
_TAG = _PLANT + " g.annotation|"
_TABS = [".st-key-tut_tabs [role=tablist]", ".st-key-tut_tabs [role=tabpanel]"]
_PLANT_TAB, _DEVICES_TAB, _TS_TAB, _ENERGY_TAB, _STORAGE_TAB, _DAY_TAB = 0, 1, 2, 3, 4, 5
# Spotlight for each step (by title): CSS selectors of the parts to light up ("selector|text" keeps only the
# elements containing that text) and the results tab to open first. No entry = dim the page, card only.
# The .st-key-* classes come from the keys given to containers and widgets in app.py.
SPOTS = {
    "Scenario briefing": ([".st-key-tut_brief"], None),
    "Settings": (['[data-testid="stSidebar"]'], None),
    "Collector area": ([".st-key-w_area"], None),
    "Defocus temperature": ([".st-key-w_T_max"], None),
    "Tank volume": ([".st-key-w_tank_L"], None),
    "Insulation": ([".st-key-w_insulation", ".st-key-w_ins_cm"], None),
    "Evaporating temperature": ([".st-key-w_Te"], None),
    "Condensing temperature": ([".st-key-w_Tc"], None),
    "Plant start temperature": ([".st-key-w_T_start"], None),
    "Pump power": ([".st-key-w_pump_W"], None),
    "Try it: a bigger collector": ([".st-key-w_area", ".st-key-run_btn"], None),
    "Results": ([".st-key-tut_results"], None),
    "Change summary": ([".st-key-tut_summary"], None),
    "Warnings and checks": ([".st-key-tut_warn"], None),
    "The animated plant": ([_PLANT], _PLANT_TAB),
    "State tags": ([_TAG + "Pump inlet", _TAG + "Evaporator inlet", _TAG + "Turbine inlet", _TAG + "Turbine exit"], _PLANT_TAB),
    "Pressure across the turbine": ([_TAG + "Turbine inlet", _TAG + "Turbine exit"], _PLANT_TAB),
    "Play the day": ([_PLANT + " .updatemenu-container", _PLANT + " .slider-container"], _PLANT_TAB),
    "Animated T-s diagram": ([_PLANT + " .subplot.x2y2", _PLANT + " .updatemenu-container"], _PLANT_TAB),
    "Phase colours": ([".st-key-tut_legend"], _PLANT_TAB),
    "Devices": (_TABS, _DEVICES_TAB),
    "Energy balance": (_TABS, _ENERGY_TAB),
    "Storage": (_TABS, _STORAGE_TAB),
    "Day plots": (_TABS, _DAY_TAB),
    "Try it: colder condenser": ([".st-key-w_Tc", ".st-key-run_btn"], None),
}


def spot_for(step: dict, index: int) -> dict:
    targets, tab = SPOTS.get(step["title"], ([], None))
    return {"step": index, "targets": targets, "tab": tab}


def try_done(kind: str, run, base_id) -> bool:
    """A Try-it step is done once a new run exists with the asked-for setting."""
    if run is None or id(run) == base_id:
        return False
    if kind == "area":
        return run.config.area >= 14.0
    if kind == "tc":
        return run.config.Tc <= 25.0
    return True
