"""Screenshot the v3 welcome page and walk the tutorial: python shoot_tut.py OUTDIR"""
import json, sys, os
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
url = "file://" + os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "Solar_Rankine_Lab.html"))
errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1600, "height": 1000})
    pg.on("console", lambda m: errs.append(("console." + m.type, m.text)) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.goto(url); pg.wait_for_timeout(600)
    pg.screenshot(path=f"{out}/w01_welcome.png", full_page=True)
    pg.click("text=Start the tutorial"); pg.wait_for_timeout(1500)
    n = int(pg.inner_text(".tut-count").split("of")[1])
    for i in range(n):
        st = pg.inner_text(".tut-box h3")
        if pg.is_visible(".tut-more summary") and i in (7, 17, 19): pg.click(".tut-more summary")
        pg.wait_for_timeout(450)
        pg.screenshot(path=f"{out}/t{i+1:02d}.png")
        nxt = pg.locator(".tut-next")
        if nxt.count() and nxt.is_disabled():
            if "bigger collector" in st:
                pg.evaluate("""()=>{const r=document.querySelector('[data-ctl=area] input'); r.value=14; r.dispatchEvent(new Event('input',{bubbles:true})); r.dispatchEvent(new Event('change',{bubbles:true}));}""")
                pg.click(".btn.run")
            elif "play the day" in st: pg.click(".pctl .btn")
            elif "Devices" in st: pg.click('.tab[data-n="Devices"]')
            elif "colder condenser" in st:
                pg.evaluate("""()=>{const r=document.querySelector('[data-ctl=Tc] input'); r.value=25; r.dispatchEvent(new Event('input',{bubbles:true})); r.dispatchEvent(new Event('change',{bubbles:true}));}""")
                pg.click(".btn.run")
            pg.wait_for_timeout(900)
            print(f"  try '{st}': next enabled =", not nxt.is_disabled())
            pg.screenshot(path=f"{out}/t{i+1:02d}b.png")
        if i < n - 1:
            pg.click(".tut-next"); pg.wait_for_timeout(250)
    print("last step:", pg.inner_text(".tut-box h3"))
    pg.click(".tut-btns .btn.primary"); pg.wait_for_timeout(500)
    print("after finish: view has Tutorial card:", pg.is_visible(".tutcard"), "| overlay gone:", not pg.is_visible(".tut-box"))
    pg.screenshot(path=f"{out}/w02_home.png")
    pg.goto(url); pg.wait_for_timeout(500); print("second visit opens on:", "welcome" if pg.is_visible(".welcome") else "home")
    pg.check(".wskip input"); pg.goto(url); pg.wait_for_timeout(500); print("after ticking don't-show:", "welcome" if pg.is_visible(".welcome") else "home")
    pg.click("text=Welcome / How it works"); pg.wait_for_timeout(300); pg.uncheck(".wskip input"); pg.goto(url); pg.wait_for_timeout(500)
    print("after unticking:", "welcome" if pg.is_visible(".welcome") else "home")
    b.close()
print("errors:", json.dumps(errs, indent=1) if errs else "none")
