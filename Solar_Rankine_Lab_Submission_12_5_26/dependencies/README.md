# Dependencies of the Solar Rankine Lab submission

Everything the three visible files were built from. You do not need anything here to open the website,
the report or the presentation.

- `app/`           Python model (`core/`), Streamlit app (`app.py`, `home_tabs.py`, `app_legacy.py`), 57 pytest tests (`tests/`),
                   and the nine parameter studies (`investigations/`: script, CSV data, plots, baseline.txt).
                   See `app/README.md` for how to run it.
- `html_edition/`  Sources of the website (`src/`: JavaScript model, game, charts, tutorial, study results,
                   analysis and verification page, cost and comparison page, styles, R-134a property tables,
                   CoolProp check values `reference.json`) and `build.py`, which packs them into
                   `../../Solar_Rankine_Lab.html` (run `python build.py` in this folder; Python 3 only).
                   `make_reference.py` regenerates `reference.json` (needs CoolProp; not needed to build).
- `matlab/`        `solar_rankine_R134a.m`, the MATLAB companion script. It carries the model of the first
                   version; the header of the file lists the differences from the website.
