// Scales the cutaway plant and T-s charts as one picture.
// Plotly keeps text at a fixed pixel size while the drawing shrinks to fit its column, so on a narrow window or a
// zoomed-in browser the labels crowd. app.py puts each chart in a container of fixed design width (st-key-fit_*,
// DESIGN_W px, so Streamlit draws the chart at that width) inside a wrapper (st-key-fitwrap_*). This script scales
// Plotly's drawing layer to the wrapper's width, so shapes and text shrink or grow together and the picture is
// never cut off at the side at any zoom level (at a very narrow width the text gets small). The page scrolls for
// its height. On very wide screens, where the scale reaches MAX_SCALE, the picture is centred in its space.
// The scale is written as stylesheet rules (one <style> element in the page head), not as inline styles: Plotly
// and Streamlit rewrite the inline styles of their elements when they redraw (for example on a tab switch), which
// would silently drop the scale. A stylesheet rule keeps applying to the redrawn elements.
// app.py renders this inside a zero-height component iframe, but Streamlit deletes and recreates that iframe on
// every rerun, and the browser stops running observers whose code belongs to a deleted iframe. So the iframe only
// installs the code as a <script> element in the main page, where it lives for as long as the page does (the same
// way tutorial_spot.js installs its controller).
(function () {
  const VERSION = 11;
  const P = window.parent, D = P.document;
  if (P.__fitCharts && P.__fitCharts.version === VERSION) return;
  if (P.__fitCharts) { try { P.__fitCharts.stop(); } catch (e) { /* an older copy whose iframe is gone */ } P.__fitCharts = null; }

  const code = function () {
    const DESIGN_W = 1100, MIN_SCALE = 0.05, MAX_SCALE = 1.5;    let sheet = document.getElementById("fit-chart-rules");
    if (!sheet) { sheet = document.createElement("style"); sheet.id = "fit-chart-rules"; document.head.appendChild(sheet); }

    function ruleFor(box) {
      const m = box.className.match(/st-key-(fit_[\w-]+)/);
      const wrap = box.closest('[class*="st-key-fitwrap_"]');
      if (!m || !wrap) return "";
      const avail = wrap.getBoundingClientRect().width;
      if (!avail) return null;                              // hidden: keep its previous rule until it is visible again
      const h = box.offsetHeight;                           // layout height = the chart's design height (the scaled drawing does not change it)
      // Fit the width only: the picture fills its column (text stays readable) and the page scrolls for its height.
      const s = Math.max(MIN_SCALE, Math.min(MAX_SCALE, avail / DESIGN_W));
      const dx = Math.max(0, (avail - DESIGN_W * s) / 2);   // centre it on very wide screens, where MAX_SCALE limits it
      const k = ".st-key-" + m[1];
      return `${k} .js-plotly-plot .plot-container{transform:translateX(${dx.toFixed(1)}px) scale(${s.toFixed(4)}) !important;transform-origin:0 0 !important}`
           + `${k}{margin-bottom:${(-h * (1 - s)).toFixed(1)}px !important}`;     // pull the content below up by the height the picture lost
    }
    const last = {};
    function fitAll() {
      document.querySelectorAll('[class*="st-key-fit_"]').forEach((box) => {
        const key = (box.className.match(/st-key-(fit_[\w-]+)/) || [])[1];
        const rule = ruleFor(box);
        if (key && rule !== null) last[key] = rule;
      });
      const css = Object.values(last).join("\n");
      if (sheet.textContent !== css) sheet.textContent = css;
    }

    let queued = false, settle = 0;
    const later = () => {
      if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; fitAll(); }); }
      clearTimeout(settle); settle = setTimeout(fitAll, 450);   // fit again once animations (the sidebar sliding in or out) have finished
    };
    const ro = new ResizeObserver(later), watched = new WeakSet();    // this copy's own record (an older copy may have marked elements)
    const mo = new MutationObserver(() => {
      document.querySelectorAll('[class*="st-key-fitwrap_"], [class*="st-key-fit_"]').forEach((w) => { if (!watched.has(w)) { watched.add(w); ro.observe(w); } });
      later();
    });
    mo.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", later);
    later();
    window.__fitCharts = { version: VERSION, stop() { clearTimeout(settle); mo.disconnect(); ro.disconnect(); window.removeEventListener("resize", later); } };
  };
  const s = D.createElement("script");
  s.textContent = "(" + code.toString().replace("version: VERSION", "version: " + VERSION) + ")();";
  D.head.appendChild(s);
})();
