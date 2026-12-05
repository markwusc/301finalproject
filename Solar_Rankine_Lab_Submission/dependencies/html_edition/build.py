"""Build the standalone website (one self-contained HTML file) from the sources in src/.

    python build.py            -> ../../Solar_Rankine_Lab.html   (the submission layout: dependencies/html_edition -> top folder)
    python build.py out.html   -> writes the file you name

The page embeds the model (core.js, game.js, viz.js, tutorial.js ...), the R-134a property tables
(src/tables.json, generated once with CoolProp), independent CoolProp check values (src/reference.json, make_reference.py)
and the parameter-study data (../app/investigations/*.csv).
"""
import csv, glob, json, os, sys

D = os.path.dirname(os.path.abspath(__file__))
rd = lambda f: open(os.path.join(D, "src", f), encoding="utf-8").read()
tables = json.dumps(json.load(open(os.path.join(D, "src", "tables.json"))), separators=(",", ":"))


def studies_json():
    """Parameter-study results for the Study results tab (app/investigations/*.csv)."""
    files = sorted(glob.glob(os.path.join(D, "..", "app", "investigations", "inv*.csv")))
    if not files:
        sys.exit("No study data in app/investigations: run  python investigations/run_investigations.py  in app/ first.")

    def num(v):
        try:
            return float(f"{float(v):.5g}")
        except ValueError:
            return v
    out = {}
    for f in files:
        rows = list(csv.DictReader(open(f, encoding="utf-8")))
        out[os.path.splitext(os.path.basename(f))[0]] = {k: [num(r[k]) for r in rows] for k in rows[0]}
    return json.dumps(out, separators=(",", ":"))


reference = json.dumps(json.load(open(os.path.join(D, "src", "reference.json"))), separators=(",", ":"))   # make_reference.py (CoolProp)


def fill(html, tag, text):
    return html.replace(f"/*__{tag}__*/", text.replace("</script", "<\\/script"), 1)


html = rd("template2.html")
ui = (rd("ui2.js").replace("/*__STAGE3__*/", rd("viz.js"), 1).replace("/*__STAGE4__*/", rd("feedback.js"), 1)
      .replace("/*__STAGE5__*/", rd("tutorial.js"), 1).replace("/*__STAGE6__*/", rd("findings.js"), 1)
      .replace("/*__STAGE7__*/", rd("analysis.js").replace("/*__REFERENCE__*/", reference), 1).replace("/*__STAGE8__*/", rd("economics.js"), 1))
for tag, text in (("CSS", rd("style.css") + "\n" + rd("style2.css")), ("TABLES", tables), ("CORE", rd("core.js")),
                  ("GAME", rd("game.js")), ("CHARTS", rd("charts.js")), ("UI", ui), ("STUDIES", studies_json())):
    html = fill(html, tag, text)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(D, "..", "..", "Solar_Rankine_Lab.html")
open(out, "w", encoding="utf-8").write(html)
print(os.path.normpath(out), os.path.getsize(out) // 1024, "KB")
