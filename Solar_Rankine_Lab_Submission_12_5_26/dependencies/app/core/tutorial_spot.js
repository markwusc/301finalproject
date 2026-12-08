// Tutorial spotlight for the Streamlit edition (the website has its own in html_edition/src/tutorial.js).
// app.py renders this inside a zero-height component iframe on every tutorial step. The first time, it installs
// a small controller in the main page; each step then tells the controller which parts of the page to
// spotlight. The iframe sends a heartbeat: when the tutorial closes, Streamlit removes the iframe, the
// heartbeat stops and the controller removes the overlay, so nothing is left behind.
(function () {
  const P = window.parent, D = P.document, VERSION = 4;
  if (P.__tutSpot && P.__tutSpot.version !== VERSION) {     // an older copy is installed (the app was updated): replace it
    if (P.__tutSpot.stop) P.__tutSpot.stop();
    const old = D.getElementById("tut-spot"); if (old) old.remove();
    P.__tutSpot = null;
  }
  if (!P.__tutSpot) {
    const code = function () {
      const NS = "http://www.w3.org/2000/svg";
      const st = { spec: null, key: null, beat: 0, scrolled: false, t0: 0 };
      const ov = document.createElementNS(NS, "svg");
      ov.setAttribute("id", "tut-spot");
      Object.assign(ov.style, { position: "fixed", inset: "0", width: "100vw", height: "100vh", pointerEvents: "none", zIndex: "1000050", display: "none" });   // above Streamlit's sidebar (999991)
      ov.innerHTML = '<defs><mask id="tut-mask"><rect x="0" y="0" width="100%" height="100%" fill="white"/><g id="tut-holes"></g></mask></defs>'
        + '<rect x="0" y="0" width="100%" height="100%" fill="rgba(8,12,22,0.62)" mask="url(#tut-mask)"/><g id="tut-rings"></g>';
      document.body.appendChild(ov);
      const holes = ov.querySelector("#tut-holes"), rings = ov.querySelector("#tut-rings");
      const find = (t) => {
        const [sel, text] = t.split("|");
        let els = [];
        try { els = [...document.querySelectorAll(sel)]; } catch (e) { return []; }
        if (text) els = els.filter((e) => (e.textContent || "").includes(text));
        return els.filter((e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2; });
      };
      const needsSidebar = (spec) => (spec.targets || []).some((t) => t.includes("stSidebar") || t.includes(".st-key-w_") || t.includes("run_btn"));
      let lastOpen = 0;
      const openSidebar = () => {                               // the step explains a setting: make sure the sidebar is open
        const sb = document.querySelector('[data-testid="stSidebar"]');
        if (!sb || Date.now() - lastOpen < 1200) return;
        if (sb.getAttribute("data-collapsed") === "true" || sb.getAttribute("aria-expanded") === "false") {
          const b = document.querySelector('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button');
          if (b) { b.click(); lastOpen = Date.now(); st.scrolled = false; }
        }
      };
      function set(spec) {
        st.spec = spec;
        const key = JSON.stringify(spec);
        if (key === st.key) return;
        st.key = key; st.scrolled = false; st.t0 = Date.now();
        if (spec.tab !== null && spec.tab !== undefined) {
          const tabs = document.querySelectorAll('.st-key-tut_tabs [role="tab"]');
          if (tabs[spec.tab] && tabs[spec.tab].getAttribute("aria-selected") !== "true") tabs[spec.tab].click();
        }
      }
      function tick() {
        const live = Date.now() - st.beat < 1500 && st.spec;
        if (!live || document.querySelector('[role="dialog"]')) { ov.style.display = "none"; return; }
        ov.style.display = "";
        if (needsSidebar(st.spec)) openSidebar();
        const pad = 6, els = [];
        for (const t of st.spec.targets || []) els.push(...find(t));
        if (els.length && !st.scrolled) {                     // bring the first target into view once per step
          const r0 = els[0].getBoundingClientRect();
          els[0].scrollIntoView({ block: r0.height > innerHeight * 0.7 ? "start" : "center", behavior: "smooth" });
          st.scrolled = true;
        }
        const rs = els.map((e) => e.getBoundingClientRect());
        holes.replaceChildren(); rings.replaceChildren();
        for (const r of rs) {
          const a = { x: r.left - pad, y: r.top - pad, width: r.width + 2 * pad, height: r.height + 2 * pad, rx: 10 };
          const h = document.createElementNS(NS, "rect"); for (const k in a) h.setAttribute(k, a[k]); h.setAttribute("fill", "black"); holes.append(h);
          const g = document.createElementNS(NS, "rect"); for (const k in a) g.setAttribute(k, a[k]);
          g.setAttribute("fill", "none"); g.setAttribute("stroke", "#f2b705"); g.setAttribute("stroke-width", "3"); rings.append(g);
        }
        // the step box floats in the corner away from what it explains, on the page's own background colour
        const box = document.querySelector(".st-key-tut_panel");
        if (box) {
          const app = document.querySelector(".stApp");
          if (app) box.style.background = getComputedStyle(app).backgroundColor;
          let cx = innerWidth / 2, cy = innerHeight / 2;
          if (rs.length) { cx = rs.reduce((s, r) => s + r.left + r.width / 2, 0) / rs.length; cy = rs.reduce((s, r) => s + r.top + r.height / 2, 0) / rs.length; }
          const right = !rs.length || cx < innerWidth / 2, bottom = !rs.length || cy < innerHeight / 2;
          Object.assign(box.style, right ? { right: "18px", left: "auto" } : { left: "18px", right: "auto" }, bottom ? { bottom: "18px", top: "auto" } : { top: "64px", bottom: "auto" });
        }
      }
      const timer = setInterval(tick, 80);
      window.__tutSpot = { version: VERSION, set, beat: (t) => { st.beat = t; }, stop: () => { clearInterval(timer); ov.remove(); } };
    };
    const s = D.createElement("script");
    s.textContent = "(" + code.toString().replace("version: VERSION", "version: " + VERSION) + ")();";
    D.head.appendChild(s);
  }
  const spec = __SPEC__;
  const go = () => { P.__tutSpot.beat(Date.now()); P.__tutSpot.set(spec); };
  go();
  setInterval(() => P.__tutSpot.beat(Date.now()), 300);
})();
