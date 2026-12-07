# Solar Rankine Lab, Version 4 (AME 310 interactive thermodynamics project)

Virtual laboratory for a solar-driven R-134a Rankine power plant:
sun -> collector -> storage tank -> evaporator -> turbine -> condenser -> pump.

## Run
Website (nothing to install): open `Solar_Rankine_Lab.html`, the file next to the `dependencies` folder, in a current browser.
Rebuild it after editing anything in `html_edition/src` or `app/investigations`:

    cd html_edition
    python build.py            # writes ../../Solar_Rankine_Lab.html

Python/Streamlit edition (same model and game):

    cd app
    pip install -r requirements.txt
    streamlit run app.py            # main page, sandbox, game modes, scoreboard
    streamlit run app_legacy.py     # first interface (missions, comparison, validation pages)
    python -m pytest -q             # 57 tests
    python investigations/run_investigations.py   # repeats the nine parameter studies

MATLAB companion: `matlab/solar_rankine_R134a.m` (see the note at the top of the file: it carries the
first version's model).

## Version 4, final revision (cutaway plant, animated T-s diagram; Streamlit brought level with the website)
- Plant tab: every device is drawn as a cutaway (absorber tube in the collector, tank layers and ports, a shell-and-tube
  evaporator with the refrigerant tube turning from liquid to boiling to vapour inside the hot-water shell, nozzle jets on
  the turbine rotor, the fan blowing air across a finned condenser coil, the pump impeller). A yellow parcel of R-134a
  travels around the loop while an animated T-s diagram traces the same process, with a step card that explains what
  happens to T, P, h and s in that step. Website: `html_edition/src/viz.js`; Streamlit: `core/cutaway.py` (one Plotly
  figure: "Play the day", "Trace the cycle" and the four step buttons; trace speed and the traced moment above it; the
  chart's own full-screen button gives a larger view). The T-s diagram tab shows the same animation larger.
- Streamlit main page now has the website's tabs: Play, Study results, Analysis (equations with live numbers and
  verification) and Cost and comparison (`home_tabs.py`). The Verification tab of the Streamlit edition checks the
  Python model; the website's checks its JavaScript model.
- Tutorial (both editions): steps for the cutaway plant, the animated T-s diagram and the phase colours.

## Version 4 (study results, pipe layout)
- Study results tab on the website's main page (next to Play): the baseline day, a "settings at a glance"
  table of how each setting changes performance, and one page per parameter study with interactive charts,
  findings and a button that opens the Sandbox with that setting. Data: `investigations/*.csv`, written by
  `python investigations/run_investigations.py` and embedded by `html_edition/build.py`
  (source `html_edition/src/findings.js`). If you rerun the studies, check the numbers quoted in findings.js.
- Plant animation and welcome-page diagram: the water pipes run on fixed lanes so no two lines cross for any
  collector area, tank volume or tilt, and the risers attach to the panel.

## Version 3 (welcome page, tutorial, equipment failures)
- Welcome page every time the game opens, until "Don't show this page again" is ticked (labeled plant diagram, Rankine cycle, Basic vs Engineer, game modes) with
  Start the tutorial / Start game; reopen it from the main page ("Welcome / How it works").
- Tutorial mode: the Sandbox on a clear summer day (Basic, no score) with a step-by-step guide. The website
  dims the screen and spotlights each part (settings, plant animation, state tags, time slider, T-s diagram,
  results tabs) with a definition, its effect and "More detail" thermodynamics; four "Try it" steps wait for
  the player. Streamlit shows the same steps in a side panel that names where to look.
- Equipment Failure mode (one card with a failure picker): pump trip, sun tracker loses power, tank charging
  line blocked, evaporator circulator on backup (20 K pinch), turbine trip (bypass throttle), condenser fan
  off (air + 25 K), night power outage, or Random (three different failures over 72 h). Pump, evaporator,
  turbine and condenser failures strike while the plant runs; the others at a daytime or night clock time.
  Basic shows the failure in the briefing, Engineer reveals it after the run. Score = net work over the run,
  provided the plant makes power again after the last failure; the result shows what the failure cost against
  the same design with no failure. Red bands on the plots and red outlines in the plant mark each failure.
- Self-contained: app/core holds every model file and html_edition/src holds the website sources, so this
  folder builds and runs on its own.

## Version 2 (main page and game modes)
- One main page: Sandbox, three game modes (Highest Thermal Efficiency, Max Total Output,
  Survive 24 h) and a Basic / Engineer difficulty switch.
- Every game draws a random scenario: a Los Angeles season (Downtown LA 1991-2020 normals),
  best or worst case, a random tank temperature at sunrise and, in Engineer, random floors and
  ceilings for the turbine, pump and optical efficiencies. Scenarios that no design can pass are
  rejected before the player sees them. Each game opens with a scenario briefing.
- Basic: uniform tank, sun tracking, fixed efficiencies (turbine 0.80, pump 0.70, optics 0.75),
  insulation level (poor / standard / good). Engineer: 10-layer stratified tank, tracking on or
  off with a fixed tilt, efficiencies inside the scenario limits, superheat, insulation thickness.
- The scoreboard keeps the best run for each mode and difficulty with its system parameters
  (browser storage on the website, `app/scores.json` in Streamlit) and can replay its scenario.
- Settings take effect when you press Run; a side panel compares the run with the previous one,
  device by device, and explains each change. Physically impossible settings open a pop-up at
  once with Undo; problems found after a run (tank never hot enough, no net work) do the same.
- Analysis windows: animated plant (phase-coloured pipes, flow, spinning turbine and pump, collector
  and tank sized by the settings, state tags with T, P, h, s, phase and quality), device states,
  T-s diagram with isentropic references, energy balance by device, tank charge/discharge rate
  against stored energy, day plots and data.

v2 model files: `core/scenarios.py`, `core/plant.py`, `core/game.py`, `core/visuals2.py`
(website: `html_edition/src/game.js`, `ui2.js`, `viz.js`, `feedback.js`, `style2.css`).

## Layout
    app.py                 Streamlit interface (no thermodynamics)
    home_tabs.py           v4 main-page tabs: Study results, Analysis, Cost and comparison
    app_legacy.py          Streamlit interface v1
    core/scenarios.py      seasonal LA scenarios, random device limits
    core/plant.py          v2 plant: stratified/uniform tank, tracking, set-point cycle, 48 h run
    core/game.py           game modes (incl. v3 failure modes), scoring, feasibility, pop-up checks, change summaries
    core/tutorial.py       v3 welcome page text and tutorial steps (Streamlit)
    core/cutaway.py        v4 cutaway plant and animated T-s diagram (Plant and T-s diagram tabs)
    core/visuals2.py       v2 Plotly figures (T-s, storage, energy by device, day plots; the v2 plant animation is kept but no longer shown)
    core/properties.py     R-134a properties (CoolProp)
    core/cycle.py          pump, evaporator, turbine, condenser, entropy generation
    core/solar.py          sun position, irradiance, collector heat
    core/storage.py        storage tank
    core/simulation.py     24 h transient simulation (tank ODE + quasi-steady cycle)
    core/steady.py         steady-state calculator (hours of sun, sun angle, pump power -> W_out)
    core/missions.py       mission definitions and engineering criteria
    core/validation.py     mass / energy / second-law / solver checks
    core/visuals.py        Plotly figures and the animated plant
    docs/assumptions.md    modelling assumptions
    tests/                 pytest suite  (python -m pytest -q)
    investigations/        parameter studies (run_investigations.py)
    (../matlab)            MATLAB companion script
