"""Screenshot the v3 failure modes: python shoot_v3.py OUTDIR"""
import json, sys, os
from playwright.sync_api import sync_playwright
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
page_url = "file://" + os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "Solar_Rankine_Lab.html"))
errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1600, "height": 1000})
    pg.on("console", lambda m: errs.append(("console." + m.type, m.text)) if m.type in ("error", "warning") else None)
    pg.on("pageerror", lambda e: errs.append(("pageerror", str(e))))
    pg.goto(page_url); pg.wait_for_timeout(600)
    if pg.is_visible(".welcome"): pg.click("text=Start game"); pg.wait_for_timeout(300)   # v3: first visit opens the welcome page
    pg.screenshot(path=f"{out}/01_home.png", full_page=True)
    def play(kind, diff):
        while pg.is_visible(".modal-back"): print("  pop-up:", pg.inner_text(".modal h2")); pg.click(".modal .btn >> nth=-1"); pg.wait_for_timeout(200)
        pg.click(".btn.ghost:text('< Main page')") if pg.is_visible(".btn.ghost:text('< Main page')") else None
        pg.wait_for_timeout(200)
        pg.click(f".home .segb:text-is('{diff}')"); pg.wait_for_timeout(200)
        pg.select_option(".failcard select", kind); pg.click(".failcard .btn.primary"); pg.wait_for_timeout(1500)
    def to_fault():   # move the time slider to the middle of the first failure
        pg.evaluate("""()=>{const r=document.querySelector('.pctl input[type=range]'); const t=window.__first; r.value=t; r.dispatchEvent(new Event('input',{bubbles:true}));}""")
    play("fail_pump", "Basic")
    pg.screenshot(path=f"{out}/02_briefing_basic_pump.png")
    pg.click(".modal .btn.primary"); pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{out}/03_results_pump.png", full_page=True)
    print("score:", pg.inner_text(".scorebar"))
    print("panel:", pg.inner_text(".failpanel"))
    # slider to the failure: find a sample index inside the band from the panel's data
    idx = pg.evaluate("""()=>{const r=document.querySelector('.pctl input[type=range]'); return +r.max;}""")
    for kind, name in [("fail_pump", "pump"), ("fail_turbine", "turbine"), ("fail_condenser", "condenser"), ("fail_collector", "collector"), ("fail_charging", "charging"), ("fail_evaporator", "evaporator"), ("fail_outage", "outage")]:
        if kind != "fail_pump":
            play(kind, "Basic"); pg.click(".modal .btn.primary"); pg.wait_for_timeout(1500)
        # find the first sample inside a failure using the red outline visibility while stepping
        found = pg.evaluate("""()=>{const r=document.querySelector('.pctl input[type=range]');
            for (let k=0;k<=+r.max;k++){ r.value=k; r.dispatchEvent(new Event('input',{bubbles:true}));
              const b=document.querySelector('.failbanner'); if (b && b.style.display!=='none'){ const k2=Math.min(+r.max,k+12); r.value=k2; r.dispatchEvent(new Event('input',{bubbles:true})); return k2;} } return -1;}""")
        pg.wait_for_timeout(300)
        pg.locator(".plantwrap").screenshot(path=f"{out}/10_plant_{name}.png")
        print(name, "| sample", found, "|", pg.inner_text(".scorebar").replace("\n", " "))
    pg.click(".tab:text('Day plots')"); pg.wait_for_timeout(400)
    pg.locator(".tabbody").screenshot(path=f"{out}/20_dayplots_outage.png")
    play("fail_random", "Engineer"); pg.screenshot(path=f"{out}/30_briefing_engineer_random.png")
    pg.click(".modal .btn.primary"); pg.wait_for_timeout(2500)
    pg.screenshot(path=f"{out}/31_results_engineer_random.png", full_page=True)
    pg.click(".tab:text('Day plots')"); pg.wait_for_timeout(400)
    pg.locator(".tabbody").screenshot(path=f"{out}/32_dayplots_random.png")
    print("random:", pg.inner_text(".scorebar").replace("\n", " "))
    while pg.is_visible(".modal-back"): print("  pop-up:", pg.inner_text(".modal h2")); pg.click(".modal .btn >> nth=-1"); pg.wait_for_timeout(200)
    pg.click(".btn.ghost:text('< Main page')"); pg.wait_for_timeout(400)
    pg.locator(".scoreboard").first.screenshot(path=f"{out}/40_scoreboard.png")
    b.close()
print("errors:", json.dumps(errs, indent=1) if errs else "none")
