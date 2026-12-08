// ===================================================================== stage 3: animations and analysis windows
const PH = { liquid: "#257de0", "two-phase": "#8e5cd9", vapor: "#f47230", superheated: "#c8332f", off: "#c9ced6", water: "#3aa0c8" };
const phaseOf = (s) => (s.phase === "vapor" ? (s.x === null || s.x === undefined ? "superheated" : "vapor") : s.phase === "two-phase" ? "two-phase" : s.x === 1 ? "vapor" : s.phase);
function phaseText(s) {
  if (s.phase === "two-phase") return `two-phase, x = ${s.x.toFixed(3)}`;
  if (s.phase === "liquid") return s.x === 0 ? "saturated liquid (x = 0)" : "compressed liquid";
  return s.x === 1 ? "saturated vapor (x = 1)" : "superheated vapor";
}
const tempColour = (T, lo = 15, hi = 98) => { const f = Math.max(0, Math.min(1, (T - lo) / (hi - lo))), a = [56, 132, 214], b = [214, 48, 49], m = [246, 196, 70];
  const mix = (p, q, u) => p.map((v, i) => Math.round(v + u * (q[i] - v)));
  const c = f < 0.5 ? mix(a, m, f * 2) : mix(m, b, (f - 0.5) * 2); return `rgb(${c.join(",")})`; };

/* colours as [r, g, b]; mixColour blends from cOff (f = 0) to cOn (f = 1) */
const rgbOf = (col) => col.startsWith("#") ? [1, 3, 5].map((k) => parseInt(col.slice(k, k + 2), 16)) : col.slice(col.indexOf("(") + 1, col.indexOf(")")).split(",").slice(0, 3).map(Number);
const mixColour = (cOff, cOn, f) => { const a = rgbOf(cOff), b = rgbOf(cOn), u = Math.max(0, Math.min(1, f)); return `rgb(${a.map((v, k) => Math.round(v + u * (b[k] - v))).join(",")})`; };

/* Visual flow fade (the physics is unchanged): each loop's drawing level eases towards 1 while it runs and towards 0 when
 * it stops, building up over about 15 min at start-up and coasting down over about 40 min. Below FLOW_MIN a loop is drawn stopped.
 * last[i] is the latest running sample at or before i, so a coasting loop keeps the colours of its last running cycle. */
const TAU_UP_H = 15 / 60, TAU_DOWN_H = 40 / 60, FLOW_MIN = 0.03;
function flowLevels(r) {
  const S = r.series, t = r.t, N = t.length, on = { ref: (i) => S.frac[i] > 0.01, col: (i) => S.Qcol[i] > 1, ev: (i) => S.Qev[i] > 1 }, out = {};
  for (const key in on) {
    const L = new Float64Array(N), last = new Int32Array(N);
    let j = -1;
    for (let i = 0; i < N; i++) {
      const o = on[key](i);
      if (o) j = i;
      last[i] = j;
      if (i === 0) { L[0] = o ? 1 : 0; continue; }
      const tgt = o ? 1 : 0, tau = tgt > L[i - 1] ? TAU_UP_H : TAU_DOWN_H;
      L[i] = tgt + (L[i - 1] - tgt) * Math.exp(-(t[i] - t[i - 1]) / tau);
    }
    out[key] = L; out[key + "Last"] = last;
  }
  return out;
}

/* One plant SVG built once; update(i) moves it to output sample i without rebuilding (animations keep running). */
/* ---------------------------------------------------------------- the animated plant (v6: cutaway devices, travelling fluid parcel)
 * Cutaways: collector absorber tube; tank inlets/outlets; shell-and-tube evaporator (refrigerant tube changing from liquid to
 * boiling to vapour inside the hot-water shell, water flowing the other way); turbine (nozzle jets striking the rotor blades,
 * exhaust leaving); air-cooled condenser (finned coil, fan air blowing across it); centrifugal pump (impeller, liquid flowing
 * outward to the outlet). Pipes run on fixed lanes so no two pipes cross for any collector area, tank volume or tilt.
 * scene.parcel(piece, u) puts the highlighted fluid parcel at fraction u of one of the 8 pieces of the refrigerant loop
 * (pump, pipe, evaporator, pipe, turbine, pipe, condenser, pipe) and outlines the device it is in; the cycle tracer drives it. */
let sceneSeq = 0;
const STEP_COL = ["#257de0", "#d63031", "#0b8f6e", "#8e5cd9"];          // 1->2 pump, 2->3 evaporator, 3->4 turbine, 4->1 condenser
const plen = (pts) => { let L = 0; for (let k = 1; k < pts.length; k++) L += Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); return L; };
function pAt(pts, f) {                                                   // point at fraction f of a polyline's length
  const L = plen(pts); let d = Math.max(0, Math.min(1, f)) * L;
  for (let k = 1; k < pts.length; k++) { const a = pts[k - 1], b = pts[k], s = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (d <= s || k === pts.length - 1) { const t = s ? Math.min(1, d / s) : 0; return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; } d -= s; }
  return pts[pts.length - 1];
}
function pCut(pts, f0, f1) {                                             // the part of a polyline between fractions f0 and f1
  const L = plen(pts), out = [pAt(pts, f0)]; let acc = 0;
  for (let k = 1; k < pts.length; k++) { acc += Math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1]); const f = acc / L; if (f > f0 && f < f1) out.push(pts[k]); }
  out.push(pAt(pts, f1)); return out;
}
const pD = (pts) => pts.map((p, k) => `${k ? "L" : "M"} ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");

/* where the heat goes inside the evaporator and condenser, as fractions of the tube length (by enthalpy) */
function hxFractions(cyc) {
  const q = Math.max(1e-6, cyc.s3.h - cyc.s2.h), hf = L.satProp("hf", cyc.Te), hg = L.satProp("hg", cyc.Te);
  const eL = Math.max(0, Math.min(1, (hf - cyc.s2.h) / q)), eB = Math.max(0, Math.min(1 - eL, (hg - hf) / q));
  const qo = Math.max(1e-6, cyc.s4.h - cyc.s1.h), hgc = L.satProp("hg", cyc.Tc), hfc = L.satProp("hf", cyc.Tc);
  const cS = Math.max(0, Math.min(1, (cyc.s4.h - Math.min(cyc.s4.h, hgc)) / qo)), cB = Math.max(0, Math.min(1 - cS, (Math.min(cyc.s4.h, hgc) - hfc) / qo));
  return { eL, eB, eS: Math.max(0, 1 - eL - eB), cS, cB, cL: Math.max(0, 1 - cS - cB) };
}

function plantScene(r) {
  const c = r.config, si = r.info, n = r.balance.layers, uid = "ps" + (++sceneSeq);
  const W = 1100, H = 670, NS = "http://www.w3.org/2000/svg";
  const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.append(e); return e; };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "plantsvg2", role: "img", "aria-label": "Animated plant with cutaway views of each device" });
  const defs = el("defs", {}, svg);
  const grad = (id, a) => { const g = el("linearGradient", Object.assign({ id: `${uid}-${id}` }, a), defs); return [el("stop", { offset: "0%" }, g), el("stop", { offset: "100%" }, g)]; };
  const shellGrad = grad("shell", { x1: 0, y1: 0, x2: 0, y2: 1 });
  // the sky is a window around the collector only (x < SKY_W); it ends at the ground line, well clear of every device and label
  const SKY_W = 340;
  el("rect", { x: 0, y: 0, width: W, height: H, fill: "#f7f8fa" }, svg);
  const sky = el("rect", { x: 0, y: 0, width: SKY_W, height: 250, fill: "#dcecff" }, svg);
  el("line", { x1: 0, x2: SKY_W, y1: 250, y2: 250, stroke: "#cfd6de" }, svg);
  // night sky: twinkling stars and a crescent moon (the second circle is painted the sky colour), and a light label in the
  // empty top-left corner, clear of the collector and its pipes
  const nightG = el("g", { class: "nightsky" }, svg);
  [[52, 64, 2], [122, 52, 2], [196, 46, 3], [250, 86, 2.5], [318, 112, 2], [24, 108, 2], [66, 150, 2.5], [40, 196, 2], [100, 224, 2],
   [262, 160, 2], [300, 206, 2.5], [322, 24, 2], [214, 118, 2], [110, 94, 2], [236, 222, 2]]
    .forEach(([x, y, rr], k) => { const s = el("circle", { cx: x, cy: y, r: rr / 2 + 0.4, fill: "#fff", class: "star" }, nightG); s.style.animationDelay = `${(k * 0.37) % 2.4}s`; });
  el("circle", { cx: 282, cy: 52, r: 15, fill: "#f3eed8" }, nightG);
  const moonCut = el("circle", { cx: 290, cy: 47, r: 13 }, nightG);
  const nightLab = el("g", { class: "nightlab" }, svg);
  el("rect", { x: 8, y: 8, width: 214, height: 24, rx: 6, fill: "rgba(10,18,40,0.55)" }, nightLab);
  el("text", { x: 16, y: 25 }, nightLab).textContent = "Night: sun below the horizon";
  const focusLayer = el("g", { class: "focuslayer" }, svg);             // glow behind the device the cycle tracer is in
  const sunG = el("g", {}, svg);
  el("circle", { r: 20, fill: "#f2b705" }, sunG);
  for (let i = 0; i < 8; i++) el("line", { x1: 0, y1: -28, x2: 0, y2: -36, stroke: "#f2b705", "stroke-width": 3, transform: `rotate(${i * 45})`, class: "ray" }, sunG);
  // ---- layout (fixed lanes, see the header)
  //   collector loop  : two risers beside the collector stand; cold supply along y = yLow, hot return just below the ground line (yHot)
  //   evaporator loop : hot supply from the upper tank wall via x = xJ into the shell's upper left; return from the shell's lower right
  //   refrigerant     : entirely to the right of the evaporator shell
  //   sun             : on an arc around the collector, inside the sky window, so its ray never meets a pipe
  const colW = 60 + 7 * c.area, px = 170, colX = px - colW / 2, colY = 150;
  const tH = 120 + 0.08 * c.tank_L, tW = 70 + 0.03 * c.tank_L, tX = 330 - tW / 2, tY = 555 - tH;
  const insW = Math.min(14, 1 + (G.thicknessOf(c) || 1) * 0.9);
  const eX = 455, eY = 300, eW = 170, eH = 120;
  const tbX = 820, tbY = 322, pX = 700, pY = 560, pR = 30, cX = 840, cY = 490, cW = 200, cH = 110;
  const yHot = 256, yLow = tY + tH - 30, ySup = tY + 32, xJ = 432;
  const SUN_R = 104;
  const sunAng = (f) => Math.max(-1.05, Math.min(1.05, 2 * f - 1)) * 80;
  const water = (d) => el("path", { d, fill: "none", "stroke-width": 5, "stroke-linecap": "round", "stroke-linejoin": "round", class: "flow" }, svg);
  const stream = (d, parent, cls = "flow stream") => el("path", { d, fill: "none", class: cls }, parent || svg);

  // ---- collector: stand, risers, panel (cutaway: the absorber tube runs along the panel)
  el("line", { x1: px, x2: px, y1: colY, y2: 250, stroke: "#8a8a8a", "stroke-width": 4 }, svg);
  const RX = 6, angMax = Math.min(85, Math.acos(RX / (0.9 * colW / 2)) * 180 / Math.PI);
  const risers = (ang) => { const tn = Math.tan(Math.max(-angMax, Math.min(angMax, ang)) * Math.PI / 180);
    cIn.setAttribute("d", `M ${tX} ${yLow} H ${px - RX} V ${(colY - RX * tn).toFixed(1)}`);
    cOut.setAttribute("d", `M ${px + RX} ${(colY + RX * tn).toFixed(1)} V ${yHot} H ${tX + tW / 2} V ${tY}`); };
  const cIn = water(""), cOut = water("");
  risers(0);
  const colG = el("g", {}, svg);
  const colPanel = el("rect", { x: -colW / 2, y: -8, width: colW, height: 16, rx: 2, fill: "#f47230", stroke: "#191919", "stroke-width": 1.5 }, colG);
  el("line", { x1: -colW / 2 + 3, x2: colW / 2 - 3, y1: -5.5, y2: -5.5, stroke: "rgba(255,255,255,0.75)", "stroke-width": 1.5 }, colG);   // glazing
  const absorber = stream(`M ${-colW / 2 + 5} 2 H ${colW / 2 - 5}`, colG, "flow absorber");
  const beam = el("line", { stroke: "#f2b705", "stroke-width": 3, "stroke-dasharray": "6 6", class: "flow", opacity: 0.9 }, svg);
  el("rect", { x: SKY_W + 12, y: 8, width: 360, height: 28, rx: 8, fill: "rgba(255,255,255,0.85)", stroke: "#e1e6ec" }, svg);
  const colLab = el("text", { x: SKY_W + 22, y: 27, class: "slab" }, svg);

  // ---- tank (cutaway: layers coloured by temperature, flow at each port)
  const eIn = water(`M ${tX + tW} ${ySup} H ${xJ} V ${eY + 22} H ${eX}`);
  const eOut = water(`M ${eX + eW - 25} ${eY + eH} V ${yLow} H ${tX + tW}`);
  el("rect", { x: tX - insW, y: tY - insW, width: tW + 2 * insW, height: tH + 2 * insW, rx: 10, fill: "#e8dcc4", stroke: "#a99671" }, svg);
  const layerRects = [];
  for (let j = 0; j < n; j++) layerRects.push(el("rect", { x: tX, y: tY + tH * j / n, width: tW, height: tH / n + 0.5, fill: "#888" }, svg));
  el("rect", { x: tX, y: tY, width: tW, height: tH, rx: 4, fill: "none", stroke: "#191919", "stroke-width": 1.5 }, svg);
  const tankIO = { colOut: stream(`M ${tX + 20} ${yLow} H ${tX + 2}`), evOut: stream(`M ${tX + tW - 20} ${ySup} H ${tX + tW - 2}`), evIn: stream(`M ${tX + tW - 2} ${yLow} H ${tX + tW - 20}`) };
  const tankTop = el("text", { x: tX + tW / 2, y: tY + 18, "text-anchor": "middle", class: "tlab" }, svg);
  const tankBot = el("text", { x: tX + tW / 2, y: tY + tH - 8, "text-anchor": "middle", class: "tlab" }, svg);
  const tankLab = el("text", { x: tX + tW / 2, y: 585, "text-anchor": "middle", class: "slab" }, svg);
  const lossTxt = el("text", { x: tX - insW - 6, y: tY + tH / 2, "text-anchor": "end", class: "slab small" }, svg);

  // ---- evaporator (cutaway: shell-and-tube, counterflow). Water: in at the upper left, out at the lower right, weaving down
  // between the tube passes. Refrigerant: in at the lower right, up through four passes, out at the upper right.
  el("rect", { x: eX, y: eY, width: eW, height: eH, rx: 10, fill: `url(#${uid}-shell)`, stroke: "#191919", "stroke-width": 1.5 }, svg);
  const eStreaks = [311, 335, 361, 387, 411].map((y, k) => stream(k % 2 ? `M ${eX + eW - 10} ${y} H ${eX + 12}` : `M ${eX + 8} ${y} H ${eX + eW - 12}`));
  const eTube = [[eX + eW, 400], [eX + 20, 400], [eX + 20, 374], [eX + eW - 20, 374], [eX + eW - 20, 348], [eX + 20, 348], [eX + 20, 322], [eX + eW, 322]];
  el("path", { d: pD(eTube), fill: "none", stroke: "#3b3b3b", "stroke-width": 11, "stroke-linejoin": "round" }, svg);
  const eSeg = [0, 1, 2].map(() => el("path", { fill: "none", "stroke-width": 7, "stroke-linejoin": "round" }, svg));
  const eFlow = [0, 1, 2].map((k) => el("path", { fill: "none", class: "flow " + ["dashl", "bubbles", "dashv"][k], "stroke-linejoin": "round" }, svg));
  el("text", { x: eX + eW / 2, y: eY - 12, "text-anchor": "middle", class: "dlab" }, svg).textContent = "Evaporator";

  // ---- refrigerant pipes between the devices
  const ref = (d) => el("path", { d, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", class: "flow" }, svg);
  const r23 = ref(`M ${pX} ${pY - pR} V 400 H ${eX + eW}`);                   // pump -> evaporator (compressed liquid)
  const r3 = ref(`M ${eX + eW} ${tbY} H ${tbX - 65}`);                          // evaporator -> turbine (vapour)
  const r4 = ref(`M ${tbX + 65} ${tbY + 35} H 1000 V ${cY}`);                   // turbine -> condenser
  const r1 = ref(`M ${cX} ${pY} H ${pX + pR}`);                                 // condenser -> pump (liquid)

  // ---- turbine (cutaway: nozzle jets strike the rotor blades; the expanded vapour leaves to the right)
  el("path", { d: `M ${tbX - 65} ${tbY - 28} L ${tbX + 65} ${tbY - 62} L ${tbX + 65} ${tbY + 62} L ${tbX - 65} ${tbY + 28} Z`, fill: "#eef4fc", stroke: "#191919", "stroke-width": 1.5 }, svg);
  for (const dy of [-16, 0, 16]) el("line", { x1: tbX - 56, y1: tbY + dy - 6, x2: tbX - 46, y2: tbY + dy + 2, stroke: "#5b6575", "stroke-width": 3, "stroke-linecap": "round" }, svg);   // stator (nozzle) vanes
  const jets = [[-12, -26], [0, -8], [12, 12]].map(([y0, y1]) => stream(`M ${tbX - 62} ${tbY + y0} Q ${tbX - 38} ${tbY + y0} ${tbX - 18} ${tbY + y1}`, null, "flow jet"));
  const exh = [[-22, -44], [0, 0], [22, 40]].map(([y0, y1]) => stream(`M ${tbX + 30} ${tbY + y0} L ${tbX + 62} ${tbY + y1}`, null, "flow exhaust"));
  const rotor = el("g", { transform: `translate(${tbX} ${tbY})` }, svg), rotorSpin = el("g", { class: "spin" }, rotor);
  for (let i = 0; i < 8; i++) el("path", { d: "M -3 -6 L 7 -38 Q 0 -41 -7 -38 Z", fill: "#257de0", transform: `rotate(${i * 45})` }, rotorSpin);
  el("circle", { r: 8, fill: "#191919" }, rotor);
  el("text", { x: tbX, y: tbY - 72, "text-anchor": "middle", class: "dlab" }, svg).textContent = "Turbine";
  const gen = el("text", { x: tbX + 80, y: tbY + 16, class: "wlab" }, svg);

  // ---- condenser (cutaway: finned coil, fan blowing air across it from right to left)
  el("rect", { x: cX, y: cY, width: cW, height: cH, rx: 8, fill: "#eef8f4", stroke: "#191919", "stroke-width": 1.5 }, svg);
  for (let x = cX + 14; x < cX + cW - 40; x += 9) el("line", { x1: x, x2: x, y1: cY + 8, y2: cY + cH - 8, stroke: "#c4d6cf", "stroke-width": 1.2 }, svg);   // fins
  const airGrad = grad("air", { gradientUnits: "userSpaceOnUse", x1: cX + 6, y1: 0, x2: cX + cW - 36, y2: 0 });   // left (warmed air out) to right (fresh air in)
  const air = [500, 524, 548, 574, 592].map((y) => stream(`M ${cX + cW - 36} ${y} H ${cX + 6}`, null, "flow air"));
  air.forEach((a) => a.setAttribute("stroke", `url(#${uid}-air)`));
  const cTube = [[1000, cY], [1000, 512], [cX + 22, 512], [cX + 22, 536], [1000, 536], [1000, pY], [cX, pY]];
  el("path", { d: pD(cTube), fill: "none", stroke: "#3b3b3b", "stroke-width": 11, "stroke-linejoin": "round" }, svg);
  const cSeg = [0, 1, 2].map(() => el("path", { fill: "none", "stroke-width": 7, "stroke-linejoin": "round" }, svg));
  const cFlow = [0, 1, 2].map((k) => el("path", { fill: "none", class: "flow " + ["dashv", "bubbles", "dashl"][k], "stroke-linejoin": "round" }, svg));
  const fan = el("g", { transform: `translate(${cX + cW - 18} ${cY + cH / 2})` }, svg);
  el("circle", { r: 17, fill: "#fff", stroke: "#8aa", "stroke-width": 1 }, fan);
  const fanSpin = el("g", { class: "spin" }, fan);
  for (let i = 0; i < 3; i++) el("ellipse", { cx: 0, cy: -8, rx: 4.5, ry: 8.5, fill: "#0b9b77", transform: `rotate(${i * 120})` }, fanSpin);
  el("text", { x: cX + cW, y: cY - 8, "text-anchor": "end", class: "dlab" }, svg).textContent = "Condenser";
  const heatOut = el("text", { x: cX + cW, y: cY + cH + 18, "text-anchor": "end", class: "slab small" }, svg);

  // ---- pump (cutaway: liquid enters the eye, the impeller flings it outward to the outlet at the top)
  el("circle", { cx: pX, cy: pY, r: pR, fill: "#f4f8ff", stroke: "#191919", "stroke-width": 1.5 }, svg);
  const spiral = []; for (let k = 0; k <= 24; k++) { const th = (k / 24) * 1.5 * Math.PI, rr = 7 + (pR - 9) * k / 24; spiral.push([pX + rr * Math.cos(th), pY + rr * Math.sin(th)]); }
  spiral.push([pX, pY - pR]);
  const pStreak = stream(pD([[pX + pR, pY], [pX + 7, pY]].concat(spiral)), null, "flow pumpflow");
  const imp = el("g", { transform: `translate(${pX} ${pY})` }, svg), impSpin = el("g", { class: "spin" }, imp);
  for (let i = 0; i < 5; i++) el("path", { d: "M 0 0 Q 10 -12 5 -24", fill: "none", stroke: "#257de0", "stroke-width": 3, opacity: 0.85, transform: `rotate(${i * 72})` }, impSpin);
  el("circle", { cx: pX, cy: pY, r: 5, fill: "#191919" }, svg);
  el("text", { x: pX, y: pY + pR + 20, "text-anchor": "middle", class: "dlab" }, svg).textContent = "Pump";
  const pumpLab = el("text", { x: pX - 48, y: pY + 8, "text-anchor": "end", class: "slab small" }, svg);

  // ---- glow behind the device the parcel is in (drawn first, so no outline crosses a pipe or a label)
  const focusBox = (x, y, w, hh, rx = 16) => { const g = el("rect", { x, y, width: w, height: hh, rx, class: "focusglow" }, focusLayer); g.style.display = "none"; return g; };
  const FOCUS = [el("circle", { cx: pX, cy: pY, r: pR + 12, class: "focusglow" }, focusLayer), focusBox(eX - 12, eY - 10, eW + 24, eH + 22),
    focusBox(tbX - 78, tbY - 70, 156, 140, 24), focusBox(cX - 12, cY - 10, cW + 24, cH + 22)];
  FOCUS[0].style.display = "none";
  // the fluid parcel, travelling through 8 pieces: pump, pipe, evaporator, pipe, turbine, pipe, condenser, pipe
  const PIECES = [[[pX + pR, pY], [pX + 7, pY]].concat(spiral), [[pX, pY - pR], [pX, 400], [eX + eW, 400]], eTube, [[eX + eW, tbY], [tbX - 65, tbY]],
    [[tbX - 65, tbY], [tbX - 30, tbY], [tbX, tbY], [tbX + 30, tbY + 14], [tbX + 65, tbY + 35]], [[tbX + 65, tbY + 35], [1000, tbY + 35], [1000, cY]], cTube, [[cX, pY], [pX + pR, pY]]];
  const parcelG = el("g", { class: "parcel" }, svg);
  el("circle", { r: 16, fill: "rgba(242,183,5,0.35)" }, parcelG);
  const parcelDot = el("circle", { r: 8.5, fill: "#fff", stroke: "#fff", "stroke-width": 3 }, parcelG);
  parcelG.style.display = "none";

  // ---- state tags 1-4 and the state dots
  const tag = (x, y, anchor) => { const g = el("g", {}, svg); const bg = el("rect", { rx: 6, fill: "rgba(255,255,255,0.94)", stroke: "#cfd6de" }, g); const t = el("text", { x, y, class: "stag", "text-anchor": anchor }, g); return { g, bg, t, x, y, anchor }; };
  const tags = [tag(pX + 48, 618, "start"), tag(pX + 24, 432, "start"), tag(eX + 105, 202, "start"), tag(tbX + 78, 262, "start")];
  tags.forEach((T, j) => T.g.setAttribute("data-tut", "tag" + (j + 1)));                   // tutorial hooks
  const dots = [[pX + 46, pY], [pX, pY - 48], [tbX - 78, tbY], [tbX + 78, tbY + 35]].map(([x, y], i) => { const g = el("g", {}, svg); el("circle", { cx: x, cy: y, r: 10, fill: "#191919" }, g);
    el("text", { x, y: y + 4, "text-anchor": "middle", class: "snum" }, g).textContent = String(i + 1); return g; });
  el("rect", { x: W - 330, y: 8, width: 322, height: 28, rx: 8, fill: "rgba(16,35,63,0.78)" }, svg);
  const clockTxt = el("text", { x: W - 18, y: 27, "text-anchor": "end", class: "clock" }, svg);
  const idleG = el("g", { class: "idlepill" }, svg), idleRect = el("rect", { x: W - 330, y: 42, width: 322, height: 26, rx: 8, fill: "rgba(255,255,255,0.94)", stroke: "#c8332f" }, idleG);
  const idle = el("text", { x: W - 18, y: 60, "text-anchor": "end", class: "idle" }, idleG);
  // failure overlays: a red dashed outline and label per device, and a banner
  const failBox = (x, y, w, hh, lab, below, at) => { const g = el("g", { class: "failbox" }, svg); el("rect", { x, y, width: w, height: hh, rx: 10 }, g);
    const t = el("text", at ? { x: at[0], y: at[1], "text-anchor": "end", class: "faillab" } : { x: x + w / 2, y: below ? y + hh + 16 : y - 6, "text-anchor": "middle", class: "faillab" }, g);
    t.textContent = lab; g.style.display = "none"; return g; };
  const FB = { pump: failBox(pX - 42, pY - 42, 84, 84, "TRIPPED", false, [pX - 48, pY - 12]), collector: failBox(colX - 14, colY - 50, colW + 28, 85, "TRACKER FROZEN"),
    charging: failBox(px - 4, yHot - 12, tX + tW / 2 + 16 - px, 24, "CHARGING LINE BLOCKED"), evaporator: failBox(eX - 10, eY - 26, eW + 20, eH + 36, "BACKUP FLOW"),
    turbine: failBox(tbX - 74, tbY - 68, 144, 136, "TRIPPED", true), condenser: failBox(cX - 10, cY - 26, cW + 20, cH + 36, "FAN OFF") };
  const FBLAB = Object.fromEntries(Object.entries(FB).map(([k, g]) => [k, g.lastChild.textContent]));
  const banner = el("g", { class: "failbanner" }, svg), bRect = el("rect", { x: W - 330, y: 42, width: 322, height: 26, rx: 8 }, banner), bTxt = el("text", { x: W - 18, y: 60, "text-anchor": "end" }, banner);
  banner.style.display = "none";

  function setTag(T, s, i, title) {
    const lines = s ? [`${i}  ${title}`, `T ${s.T.toFixed(1)} C   P ${s.P.toFixed(0)} kPa`, `h ${s.h.toFixed(1)} kJ/kg   s ${s.s.toFixed(4)} kJ/kg-K`, phaseText(s)] : [`${i}  ${title}`, "idle"];
    T.t.replaceChildren(...lines.map((l, j) => { const ts = document.createElementNS(NS, "tspan"); ts.setAttribute("x", T.x); ts.setAttribute("dy", j ? 15 : 0); if (!j) ts.setAttribute("font-weight", "700"); ts.textContent = l; return ts; }));
    const bb = T.t.getBBox ? (() => { try { return T.t.getBBox(); } catch (e) { return null; } })() : null;
    if (bb && bb.width) { T.bg.setAttribute("x", bb.x - 6); T.bg.setAttribute("y", bb.y - 4); T.bg.setAttribute("width", bb.width + 12); T.bg.setAttribute("height", bb.height + 8); }
  }
  function stroke(p, colour, width, speed) {
    p.setAttribute("stroke", colour); p.setAttribute("stroke-width", width);
    p.setAttribute("stroke-dasharray", speed > 0 ? "10 8" : "none");
    p.style.animationDuration = speed > 0 ? `${Math.max(0.25, 2.2 / speed).toFixed(2)}s` : "0s";
    p.style.animationPlayState = speed > 0 ? "running" : "paused";
  }
  function flowOn(p, on, speed = 1) { p.style.display = on ? "" : "none"; p.style.animationDuration = `${Math.max(0.2, 1.6 / Math.max(0.05, speed)).toFixed(2)}s`; }
  function spin(g, rate) { g.style.animationDuration = rate > 0 ? `${Math.max(0.15, 1.8 / rate).toFixed(2)}s` : "0s"; g.style.animationPlayState = rate > 0 ? "running" : "paused"; }
  // paint a heat-exchanger tube as three coloured portions with their own flow patterns
  function paintTube(pts, seg, flow, fr, cols, on, speed) {
    let f0 = 0;
    fr.forEach((f, k) => { const d = f > 0.004 ? pD(pCut(pts, f0, Math.min(1, f0 + f))) : "";
      seg[k].setAttribute("d", d); seg[k].setAttribute("stroke", cols[k]); flow[k].setAttribute("d", d); flowOn(flow[k], on && !!d, speed); f0 += f; });
  }

  let cur = null;                                   // the cycle at the selected time (for the parcel colour)
  const LV = flowLevels(r), coastCyc = {};          // visual flow levels, and the last running cycle while the refrigerant coasts down
  const cycOf = (j) => (j in coastCyc ? coastCyc[j] : (coastCyc[j] = G.cycleAtSample(r, j)));
  function update(i) {
    const S = r.series, alt = S.alt[i], clock = S.clock[i], cyc = G.cycleAtSample(r, i), run = !!cyc;
    cur = cyc;
    // sky and sun
    const day = Math.max(0, Math.min(1, (alt + 6) / 20));
    const skyCol = `rgb(${Math.round(30 + 190 * day)},${Math.round(40 + 196 * day)},${Math.round(80 + 175 * day)})`;
    sky.setAttribute("fill", skyCol);
    const frac = (clock - si.sunrise) / (si.sunset - si.sunrise);
    const phi = sunAng(frac) * Math.PI / 180, sx = px + SUN_R * Math.sin(phi), sy = colY - SUN_R * Math.cos(phi);
    sunG.setAttribute("transform", `translate(${sx.toFixed(1)} ${sy.toFixed(1)})`); sunG.style.display = alt > 0 ? "" : "none";
    nightG.style.opacity = alt > 0 ? 0 : (1 - day).toFixed(2); moonCut.setAttribute("fill", skyCol);
    nightLab.style.display = alt > 0 ? "none" : "";
    FB.collector.classList.toggle("onsky", alt <= 0);                     // its label sits over the sky: make it light at night
    // collector angle: tracking faces the sun; fixed shows the tilt; a tracker without power stays where it was
    const trackAng = (k) => (S.alt[k] > 0 ? sunAng((S.clock[k] - si.sunrise) / (si.sunset - si.sunrise)) : 0);
    const frz = c.tracking ? r.info.faults.find(([k, a0, b0]) => (k === "collector" || k === "outage") && r.t[i] >= a0 && r.t[i] < b0) : null;
    const ang = c.tracking ? trackAng(frz ? idxAt(r, frz[1]) : i) : c.tilt;
    colG.setAttribute("transform", `translate(${px} ${colY}) rotate(${ang.toFixed(1)})`);
    risers(ang);
    const e = Math.max(0, Math.min(1, S.Qcol[i] / Math.max(1, 600 * c.area)));
    colPanel.setAttribute("fill", S.G[i] > 1 ? `rgba(244,114,48,${(0.25 + 0.75 * e).toFixed(2)})` : "#9aa3b2");
    if (alt > 0 && S.G[i] > 1) { beam.setAttribute("x1", sx); beam.setAttribute("y1", sy); beam.setAttribute("x2", px); beam.setAttribute("y2", colY); beam.style.display = ""; } else beam.style.display = "none";
    const inc = G.incidenceDeg(S.cos_i[i]);
    colLab.textContent = `Collector ${c.area} m^2: ${(S.Qcol[i] / 1000).toFixed(2)} kW` + (alt > 0 ? (c.tracking ? " (tracking)" : `, incidence ${Number.isFinite(inc) ? inc.toFixed(0) : "-"} deg`) : "");
    // tank
    for (let j = 0; j < n; j++) layerRects[j].setAttribute("fill", tempColour(r.layers[j][i]));
    const wide = tW >= 105;
    tankTop.textContent = n > 1 && wide ? `top ${r.layers[0][i].toFixed(1)} C` : `${r.layers[0][i].toFixed(1)} C`;
    tankBot.textContent = n > 1 ? `${wide ? "bottom " : ""}${r.layers[n - 1][i].toFixed(1)} C` : "";
    tankLab.textContent = `Tank ${c.tank_L} L, ${n > 1 ? "stratified" : "uniform"}: ${S.E_tank_kWh[i] >= 0 ? "+" : ""}${S.E_tank_kWh[i].toFixed(2)} kWh stored`;
    lossTxt.textContent = `loss ${S.Qloss[i].toFixed(0)} W`;
    // flow levels: each loop fades in at start-up and coasts down after a stop (colours blend from grey, dashes slow down)
    const lc = LV.col[i], le = LV.ev[i], lr = LV.ref[i];
    const fadeOn = (p, on, speed, lvl) => { flowOn(p, on, speed); p.style.opacity = on ? Math.min(1, 0.15 + lvl).toFixed(2) : ""; };
    // collector loop
    const mc = S.Qcol[i] > 1 || lc >= FLOW_MIN, Tcol = Math.min(99, r.layers[n - 1][i] + S.Qcol[i] / (0.015 * c.area * 4186));
    stroke(cIn, mc ? mixColour(PH.off, tempColour(r.layers[n - 1][i]), lc) : PH.off, 5, mc ? lc : 0);
    stroke(cOut, mc ? mixColour(PH.off, tempColour(Tcol), lc) : PH.off, 5, mc ? lc : 0);
    absorber.setAttribute("stroke", mc ? mixColour("#6f7782", tempColour(Tcol), lc) : "#6f7782"); flowOn(absorber, true, mc ? lc : 0); absorber.style.animationPlayState = mc ? "running" : "paused";
    fadeOn(tankIO.colOut, mc, lc, lc);
    // evaporator water side (while coasting, at the last running sample's speed, slowed by the level)
    const jEv = LV.evLast[i], evOn = S.Qev[i] > 1 || (le >= FLOW_MIN && jEv >= 0);
    const ev = evOn ? Math.min(2.5, S.Qev[S.Qev[i] > 1 ? i : jEv] / 1500) * le : 0, Twin = r.layers[0][i], Twout = S.Qev[i] > 1 ? c.Te + 5 : Twin;
    stroke(eIn, evOn ? mixColour(PH.off, tempColour(Twin), le) : PH.off, 5, ev);
    stroke(eOut, evOn ? mixColour(PH.off, tempColour(Twout), le) : PH.off, 5, ev);
    shellGrad[0].setAttribute("stop-color", tempColour(Twin)); shellGrad[1].setAttribute("stop-color", tempColour(Twout));
    eStreaks.forEach((s) => fadeOn(s, evOn, ev, le));
    fadeOn(tankIO.evOut, evOn, ev, le); fadeOn(tankIO.evIn, evOn, ev, le);
    // refrigerant: colour by phase, width by mass flow, dash speed by mass flow; after a stop it keeps the last cycle's colours while coasting
    const jr = run ? i : LV.refLast[i], dcyc = run ? cyc : (lr >= FLOW_MIN && jr >= 0 ? cycOf(jr) : null), flow = !!dcyc;
    const mf = flow ? S.mdot[jr] * 1000 : 0, w = flow ? 4 + (Math.min(9, mf / 2.2) - 1) * lr : 4, sp = flow ? Math.max(0.3, mf / 6) * lr : 0;
    const valve = flow && S.valve[jr] > 0.5, mx = (col) => mixColour(PH.off, col, lr);
    if (flow) {
      stroke(r23, mx(PH[phaseOf(dcyc.s2)]), w, sp); stroke(r3, mx(PH[phaseOf(dcyc.s3)]), w, sp); stroke(r4, mx(PH[phaseOf(dcyc.s4)]), w, sp); stroke(r1, mx(PH[phaseOf(dcyc.s1)]), w, sp);
      const fr = hxFractions(dcyc), p3 = PH[phaseOf(dcyc.s3)], p4 = PH[phaseOf(dcyc.s4)];
      paintTube(eTube, eSeg, eFlow, [fr.eL, fr.eB, fr.eS], [PH.liquid, PH["two-phase"], p3].map(mx), true, sp);
      paintTube(cTube, cSeg, cFlow, [fr.cS, fr.cB, Math.max(0.06, fr.cL)], [dcyc.s4.x === null ? PH.superheated : p4, PH["two-phase"], PH.liquid].map(mx), true, sp);
      [...eFlow, ...cFlow].forEach((p) => (p.style.opacity = Math.min(1, 0.15 + lr).toFixed(2)));
      jets.forEach((j) => { j.setAttribute("stroke", p3); fadeOn(j, valve, sp * 1.6, lr); });
      exh.forEach((j) => { j.setAttribute("stroke", p4); fadeOn(j, valve, sp * 1.2, lr); });
      pStreak.setAttribute("stroke", PH.liquid); fadeOn(pStreak, true, sp, lr);
    } else {
      for (const p of [r23, r3, r4, r1]) stroke(p, PH.off, 4, 0);
      paintTube(eTube, eSeg, eFlow, [1, 0, 0], [PH.off, PH.off, PH.off], false, 0);
      paintTube(cTube, cSeg, cFlow, [1, 0, 0], [PH.off, PH.off, PH.off], false, 0);
      [...jets, ...exh, pStreak].forEach((j) => flowOn(j, false));
    }
    // rotors spin up and coast down with the flow
    const fanOn = flow && !(S.fmask[i] & (1 << G.FAULT_KINDS.indexOf("condenser")));
    airGrad[1].setAttribute("stop-color", tempColour(S.Ta[i], 0, 60)); airGrad[0].setAttribute("stop-color", tempColour(flow ? Math.min(dcyc.Tc, S.Ta[i] + 8) : S.Ta[i], 0, 60));
    air.forEach((a) => fadeOn(a, fanOn, Math.max(0.6, S.Qc[jr] / 1500) * lr, lr));
    spin(rotorSpin, valve ? S.Wt[jr] / 60 * lr : 0); spin(impSpin, flow ? S.Wp[jr] / 10 * lr : 0); spin(fanSpin, fanOn ? S.Qc[jr] / 800 * lr : 0);
    gen.textContent = run ? `W_net ${S.Wnet[i].toFixed(0)} W` : "";
    heatOut.replaceChildren(...[run ? `${(S.Qc[i] / 1000).toFixed(2)} kW to the air` : "idle", `air ${S.Ta[i].toFixed(1)} C`].map((l, j) => { const ts = document.createElementNS(NS, "tspan"); ts.setAttribute("x", cX + cW); ts.setAttribute("dy", j ? 15 : 0); ts.textContent = l; return ts; }));
    pumpLab.textContent = run ? `${S.Wp[i].toFixed(0)} W, ${mf.toFixed(1)} g/s` : "off";
    const names = ["Pump inlet", "Evaporator inlet", "Turbine inlet", "Turbine exit"];
    [cyc && cyc.s1, cyc && cyc.s2, cyc && cyc.s3, cyc && cyc.s4].forEach((s, j) => setTag(tags[j], s, j + 1, names[j]));
    dots.forEach((d) => (d.style.opacity = run ? 1 : 0.35));
    if (!run) { parcelG.style.display = "none"; FOCUS.forEach((f) => (f.style.display = "none")); }
    clockTxt.textContent = `${clockStr(clock)} solar time  (${r.t[i].toFixed(1)} h after sunrise)`;
    const F = r.info.faults.length ? G.faultsAtSample(r, i) : [];
    const show = {};
    for (const k of F) if (k === "outage") { show.pump = "NO POWER"; show.condenser = "NO POWER"; if (c.tracking) show.collector = "NO POWER"; }
      else if (k !== "collector" || c.tracking) show[k] = FBLAB[k];
    for (const k in FB) { FB[k].style.display = k in show ? "" : "none"; if (k in show) FB[k].lastChild.textContent = show[k]; }
    banner.style.display = F.length ? "" : "none";
    if (F.length) { bTxt.textContent = "FAILURE: " + F.map((k) => G.FAULTS[k].title).join(" + ") + (F.includes("turbine") && run ? " (bypassed, no work)" : ""); try { const bb = bTxt.getBBox(); bRect.setAttribute("x", bb.x - 12); bRect.setAttribute("width", bb.width + 24); } catch (e) { /* not rendered */ } }
    const why = F.includes("outage") ? "Power outage: pump stopped" : F.includes("pump") ? "Pump tripped" : F.includes("evaporator") && r.layers[0][i] < r.config.Te + r.config.superheat + G.PINCH_FAIL ? `Evaporator on backup: needs the tank above ${(r.config.Te + r.config.superheat + G.PINCH_FAIL).toFixed(1)} C` : null;
    idle.textContent = run ? "" : why || (r.config.pump_on ? (r.layers[0][i] < r.config.T_start ? `Idle: tank top ${r.layers[0][i].toFixed(1)} C is below the ${r.config.T_start} C start` : "Idle: lift too small") : "Pump off");
    idleG.style.display = run ? "none" : "";
    if (!run) { const y0 = F.length ? 74 : 42; idleRect.setAttribute("y", y0); idle.setAttribute("y", y0 + 18);
      try { const bb = idle.getBBox(); idleRect.setAttribute("x", bb.x - 12); idleRect.setAttribute("width", bb.width + 24); } catch (e) { /* not rendered */ } }
  }
  /* the fluid parcel: piece 0..7, fraction u. Device pieces (0, 2, 4, 6) also outline their device. */
  function parcel(piece, u) {
    if (!cur || piece < 0) { parcelG.style.display = "none"; FOCUS.forEach((f) => (f.style.display = "none")); return; }
    const [x, y] = pAt(PIECES[piece], u);
    parcelG.style.display = ""; parcelG.setAttribute("transform", `translate(${x.toFixed(1)} ${y.toFixed(1)})`);
    parcelDot.setAttribute("fill", PH[parcelPhase(cur, piece, u)]);
    FOCUS.forEach((f, k) => { f.style.display = piece === 2 * k ? "" : "none"; f.style.fill = STEP_COL[k]; });
  }
  return { svg, update, parcel, pieceLengths: PIECES.map(plen) };
}

/* phase of the fluid at fraction u of a piece of the loop (used for the parcel colour) */
function parcelPhase(cyc, piece, u) {
  const fr = hxFractions(cyc), p3 = phaseOf(cyc.s3), p4 = phaseOf(cyc.s4);
  if (piece <= 1 || piece === 7) return "liquid";
  if (piece === 2) return u < fr.eL ? "liquid" : u < fr.eL + fr.eB ? "two-phase" : p3;
  if (piece === 3) return p3;
  if (piece === 4) return u < 0.5 ? p3 : p4;
  if (piece === 5) return p4;
  return u < fr.cS ? "superheated" : u < fr.cS + fr.cB ? "two-phase" : "liquid";
}

/* ---------------------------------------------------------------- cycle tracer: an animated T-s diagram
 * A dot runs around the cycle on T-s axes, in step with the parcel in the plant: it moves along each process while the
 * parcel is inside a device and waits at the state point while the parcel travels along a pipe. The process being traced is
 * drawn bold in its colour; a card explains what happens to T, P, h and s in that step, with the numbers of this cycle. */
const STEP_NAMES = ["1 → 2  Pump", "2 → 3  Evaporator", "3 → 4  Turbine", "4 → 1  Condenser"];
function tsSteps(cyc) {                       // the four processes as [s, T, h] polylines; h is monotonic along each
  const steps = [[[cyc.s1.s, cyc.s1.T, cyc.s1.h], [cyc.s2.s, cyc.s2.T, cyc.s2.h]]];
  const ev = [[cyc.s2.s, cyc.s2.T, cyc.s2.h]], sOff = cyc.s2.s - L.satProp("sf", cyc.s2.T), hOff = cyc.s2.h - L.satProp("hf", cyc.s2.T);
  for (let k = 1; k <= 12; k++) { const t = cyc.s2.T + (cyc.Te - cyc.s2.T) * k / 12; ev.push([L.satProp("sf", t) + sOff * (1 - k / 12), t, L.satProp("hf", t) + hOff * (1 - k / 12)]); }
  ev.push([L.satProp("sg", cyc.Te), cyc.Te, L.satProp("hg", cyc.Te)]);
  if (cyc.superheat > 0) for (let k = 1; k <= 6; k++) { const d = cyc.superheat * k / 6; ev.push([L.satProp("sg", cyc.Te) + L.shDs(cyc.Te, d), cyc.Te + d, L.satProp("hg", cyc.Te) + L.shDh(cyc.Te, d)]); }
  ev.push([cyc.s3.s, cyc.s3.T, cyc.s3.h]); steps.push(ev);
  steps.push([[cyc.s3.s, cyc.s3.T, cyc.s3.h], [cyc.s4.s, cyc.s4.T, cyc.s4.h]]);
  const cd = [[cyc.s4.s, cyc.s4.T, cyc.s4.h]];
  if (cyc.s4.x === null) { const d4 = cyc.s4.T - cyc.Tc; for (let k = 1; k <= 6; k++) { const d = d4 * (1 - k / 6); cd.push([L.satProp("sg", cyc.Tc) + L.shDs(cyc.Tc, d), cyc.Tc + d, L.satProp("hg", cyc.Tc) + L.shDh(cyc.Tc, d)]); } }
  cd.push([cyc.s1.s, cyc.s1.T, cyc.s1.h]); steps.push(cd);
  return steps;
}
function tsAtH(poly, u) {                     // point at the fraction u of the enthalpy change along a process
  const h0 = poly[0][2], h1 = poly[poly.length - 1][2], ht = h0 + (h1 - h0) * u;
  for (let k = 1; k < poly.length; k++) { const a = poly[k - 1], b = poly[k];
    if ((ht - a[2]) * (ht - b[2]) <= 0 || k === poly.length - 1) { const t = b[2] === a[2] ? 0 : Math.max(0, Math.min(1, (ht - a[2]) / (b[2] - a[2]))); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; } }
  return poly[poly.length - 1];
}
function stepCard(cyc, k) {
  const f1 = (v) => v.toFixed(1), f4 = (v) => v.toFixed(4), x4 = cyc.s4.x;
  const ph4 = x4 === null ? `superheated vapour at ${f1(cyc.s4.T)} C` : `a wet mixture with quality x<sub>4</sub> = ${x4.toFixed(3)}`;
  const h4s = cyc.s3.h - cyc.wt / Math.max(cyc.eta_t, 1e-9);
  return [
    `Liquid R-134a is pumped from the condenser pressure (${cyc.Pc.toFixed(0)} kPa) up to the evaporator pressure (${cyc.Pe.toFixed(0)} kPa). The pump work is small, `
      + `w<sub>p</sub> = h<sub>2</sub> − h<sub>1</sub> = <b>${cyc.wp.toFixed(2)} kJ/kg</b>, because a liquid barely changes volume. The temperature hardly moves (${f1(cyc.s1.T)} → ${f1(cyc.s2.T)} C). `
      + `An ideal pump would keep s constant (dashed line); friction (η<sub>p</sub> = ${cyc.eta_p.toFixed(2)}) raises it slightly, ${f4(cyc.s1.s)} → ${f4(cyc.s2.s)} kJ/kg-K.`,
    `At constant pressure the hot tank water heats the liquid from ${f1(cyc.s2.T)} C to its boiling point, boils it at <b>${f1(cyc.Te)} C</b> (the flat part: liquid and vapour together, quality 0 → 1)`
      + (cyc.superheat > 0 ? `, then superheats the vapour to ${f1(cyc.s3.T)} C` : "") + `. Heat in: q<sub>in</sub> = h<sub>3</sub> − h<sub>2</sub> = <b>${cyc.qin.toFixed(1)} kJ/kg</b>. `
      + `Entropy rises from ${f4(cyc.s2.s)} to ${f4(cyc.s3.s)} kJ/kg-K because heat enters the fluid (ds = δq / T): most of it during boiling, where T is constant.`,
    !cyc.valve_open ? `The turbine trip valve is closed, so the vapour bypasses the turbine through a throttle valve: the pressure falls from ${cyc.Pe.toFixed(0)} to ${cyc.Pc.toFixed(0)} kPa `
      + `at constant enthalpy (h<sub>4</sub> = h<sub>3</sub> = ${f1(cyc.s3.h)} kJ/kg), so <b>no work</b> is produced. Entropy still rises, ${f4(cyc.s3.s)} → ${f4(cyc.s4.s)} kJ/kg-K: a throttle is fully irreversible. It leaves as ${ph4}.` :
    `The vapour expands through the turbine from ${cyc.Pe.toFixed(0)} to ${cyc.Pc.toFixed(0)} kPa and cools from ${f1(cyc.s3.T)} to ${f1(cyc.s4.T)} C, pushing the rotor blades: `
      + `w<sub>t</sub> = h<sub>3</sub> − h<sub>4</sub> = <b>${cyc.wt.toFixed(2)} kJ/kg</b>. An ideal turbine would follow the dashed vertical line to 4s (h<sub>4s</sub> = ${f1(h4s)} kJ/kg); `
      + `friction (η<sub>t</sub> = ${cyc.eta_t.toFixed(2)}) leaves ${(cyc.s4.s - cyc.s3.s).toFixed(4)} kJ/kg-K more entropy. It leaves as ${ph4}.`,
    `The fan blows air across the coil: the exhaust ${x4 === null ? `cools to the saturation temperature, then ` : ""}condenses at <b>${f1(cyc.Tc)} C</b> back to saturated liquid. `
      + `Heat out: q<sub>out</sub> = h<sub>4</sub> − h<sub>1</sub> = <b>${cyc.qout.toFixed(1)} kJ/kg</b>. Entropy falls back to ${f4(cyc.s1.s)} kJ/kg-K because heat leaves. `
      + `Net work = q<sub>in</sub> − q<sub>out</sub> = <b>${cyc.wnet.toFixed(2)} kJ/kg</b>, a cycle efficiency of <b>${(cyc.eta_th * 100).toFixed(2)} %</b>.`][k];
}

function cycleTracer(opts = {}) {
  const NS = "http://www.w3.org/2000/svg", VW = 560, VH = 420, x0 = 62, x1 = VW - 16, y0 = 44, y1 = VH - 52;
  const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.append(e); return e; };
  const svg = el("svg", { viewBox: `0 0 ${VW} ${VH}`, class: "tracer", role: "img", "aria-label": "Animated T-s diagram of the cycle" });
  const card = h("div", { class: "stepcard", "aria-live": "polite" });
  const S0 = 0.15;
  let S1 = 1.0, T0 = 0, T1 = 110;
  const X = (s) => x0 + (s - S0) / (S1 - S0) * (x1 - x0), Y = (T) => y1 - (T - T0) / (T1 - T0) * (y1 - y0);
  const axes = el("g", {}, svg), dome = el("path", { fill: "rgba(142,92,217,0.06)", stroke: "#8a8f98", "stroke-width": 1.5 }, svg);
  const domeLab = el("text", { class: "tslab muted", "text-anchor": "middle" }, svg);
  const iso = [el("path", { fill: "none", stroke: "#888", "stroke-width": 1.3, "stroke-dasharray": "5 5" }, svg), el("path", { fill: "none", stroke: "#888", "stroke-width": 1.3, "stroke-dasharray": "5 5" }, svg)];
  const procs = [0, 1, 2, 3].map(() => el("path", { fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round" }, svg));
  const trail = el("path", { fill: "none", "stroke-width": 6, "stroke-linecap": "round", "stroke-linejoin": "round", opacity: 0.35 }, svg);
  const marks = [1, 2, 3, 4, "4s"].map((t) => { const g = el("g", {}, svg); el("circle", { r: t === "4s" ? 3.5 : 5, fill: t === "4s" ? "#fff" : "#191919", stroke: "#191919", "stroke-width": 1.5 }, g);
    el("text", { class: "tslab", "font-weight": 700 }, g).textContent = String(t); return g; });
  const dotG = el("g", {}, svg); el("circle", { r: 13, fill: "rgba(242,183,5,0.35)" }, dotG); const dot = el("circle", { r: 7, fill: "#fff", stroke: "#191919", "stroke-width": 2 }, dotG);
  const title = el("text", { x: x0, y: 22, class: "tstitle" }, svg), readout = el("text", { x: x1, y: 22, "text-anchor": "end", class: "tslab" }, svg);
  const idleTxt = el("text", { x: (x0 + x1) / 2, y: (y0 + y1) / 2, "text-anchor": "middle", class: "tstitle muted" }, svg);
  // controls: pause, speed, hold one step
  const playB = h("button", { class: "btn small" }, "Pause");
  const spB = h("button", { class: "btn small ghost", title: "Animation speed" }, "1×");
  const stepBs = STEP_NAMES.map((nm, k) => h("button", { class: "btn small ghost stepb", title: "Hold on this step", style: `--sc:${STEP_COL[k]}` }, nm.replace("  ", " ")));
  const allB = h("button", { class: "btn small ghost stepb on" }, "Whole cycle");
  const ctl = h("div", { class: "tracerctl" }, playB, spB, h("span", { class: "sep" }), allB, ...stepBs);
  let cyc = null, steps = null, piece = 0, tp = 0, paused = !!(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches), hold = -1, speed = 1, raf = 0, last = 0, shown = -1;
  playB.textContent = paused ? "Play" : "Pause";
  const lens = opts.lengths || [70, 200, 700, 130, 130, 250, 600, 110];
  const dur = (k) => { const d = lens[k] / 130; return k % 2 ? d : Math.max(k === 0 ? 1.6 : 2.4, d); };    // seconds at 1x; devices get time to read
  playB.onclick = () => { paused = !paused; playB.textContent = paused ? "Play" : "Pause"; };
  spB.onclick = () => { speed = speed === 1 ? 2 : speed === 2 ? 0.5 : 1; spB.textContent = speed === 0.5 ? "½×" : `${speed}×`; };
  const setHold = (k) => { hold = k; [allB, ...stepBs].forEach((b, j) => b.classList.toggle("on", j === k + 1)); if (k >= 0) { piece = 2 * k; tp = 0; } draw(true); };
  allB.onclick = () => setHold(-1); stepBs.forEach((b, k) => (b.onclick = () => setHold(k)));

  function drawAxes() {
    axes.replaceChildren();
    el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0, fill: "#fff", stroke: "#d5dbe3" }, axes);
    for (let T = Math.ceil(T0 / 20) * 20; T <= T1; T += 20) { el("line", { x1: x0, x2: x1, y1: Y(T), y2: Y(T), stroke: "#eef1f5" }, axes);
      el("text", { x: x0 - 8, y: Y(T) + 4, "text-anchor": "end", class: "tstick" }, axes).textContent = T; }
    for (let s = 0.2; s <= S1 + 1e-4; s += 0.2) { el("text", { x: X(s), y: y1 + 18, "text-anchor": "middle", class: "tstick" }, axes).textContent = s.toFixed(1); }
    el("text", { x: (x0 + x1) / 2, y: VH - 12, "text-anchor": "middle", class: "tslab" }, axes).textContent = "Entropy s [kJ/kg-K]";
    el("text", { x: 16, y: (y0 + y1) / 2, "text-anchor": "middle", class: "tslab", transform: `rotate(-90 16 ${(y0 + y1) / 2})` }, axes).textContent = "Temperature T [C]";
  }
  const poly = (pts) => pts.map((p, k) => `${k ? "L" : "M"} ${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join(" ");
  function setCycle(c) {
    cyc = c; steps = c ? tsSteps(c) : null;
    const tmin = Math.min(0, c ? Math.floor((c.Tc - 8) / 20) * 20 : 0);
    const smax = c ? Math.max(1.0, Math.ceil((Math.max(c.s3.s, c.s4.s) + 0.05) * 10) / 10) : 1.0;   // room for a superheated exhaust (e.g. a turbine bypass)
    if (tmin !== T0 || smax !== S1 || !axes.childNodes.length) { T0 = tmin; S1 = smax; drawAxes(); }
    const dm = L.saturation_dome(T0, L.T_CRIT_C - 0.3, 60);
    dome.setAttribute("d", poly(dm.sf.map((s, k) => [s, dm.T[k]]).concat(dm.sg.map((s, k) => [s, dm.T[k]]).reverse())));
    domeLab.setAttribute("x", X(0.62)); domeLab.setAttribute("y", Y(T0 + 8)); domeLab.textContent = "liquid + vapour (under the dome)";
    const vis = c ? "" : "none";
    [...procs, trail, dotG, ...iso, ...marks].forEach((e) => (e.style.display = vis));
    idleTxt.textContent = c ? "" : "The plant is idle at this time: no cycle";
    title.textContent = c ? "" : "T-s diagram"; readout.textContent = "";
    if (!c) { card.replaceChildren(callout("info", "The plant is idle at the selected time. Move the time slider to when it runs (or press Play) to trace the cycle.")); shown = -1; return; }
    steps.forEach((st, k) => procs[k].setAttribute("d", poly(st)));
    iso[0].setAttribute("d", poly([[c.s3.s, c.s3.T], [c.s3.s, c.Tc]])); iso[1].setAttribute("d", poly([[c.s1.s, c.s1.T], [c.s1.s, c.s1.T + (c.s2.T - c.s1.T) * 0.6]]));
    const pts = [[c.s1.s, c.s1.T, -16, 16], [c.s2.s, c.s2.T, 8, -8], [c.s3.s, c.s3.T, 8, -6], [c.s4.s, c.s4.T, 8, 16], [c.s3.s, c.Tc, -22, 16]];
    marks.forEach((m, k) => { m.setAttribute("transform", `translate(${X(pts[k][0]).toFixed(1)} ${Y(pts[k][1]).toFixed(1)})`); m.lastChild.setAttribute("x", pts[k][2]); m.lastChild.setAttribute("y", pts[k][3]); });
    shown = -1; draw(true);
  }
  function draw(force) {
    if (!cyc) { if (opts.onFrame) opts.onFrame(-1, 0); return; }
    const k = piece >> 1, inDev = piece % 2 === 0, u = inDev ? Math.min(1, tp / dur(piece)) : 1;
    procs.forEach((p, j) => { const on = j === k; p.setAttribute("stroke", on ? STEP_COL[j] : "#9fb3cc"); p.setAttribute("stroke-width", on ? 4.5 : 2.2); p.setAttribute("opacity", on ? 1 : 0.8); });
    const [s, T] = tsAtH(steps[k], u);
    dotG.setAttribute("transform", `translate(${X(s).toFixed(1)} ${Y(T).toFixed(1)})`);
    dot.setAttribute("fill", PH[parcelPhase(cyc, piece, u)]);
    // the trail: the part of this process already traced
    const done = []; for (let q = 0; q <= 20; q++) done.push(tsAtH(steps[k], u * q / 20));
    trail.setAttribute("d", poly(done)); trail.setAttribute("stroke", STEP_COL[k]);
    readout.textContent = `T ${T.toFixed(1)} C   s ${s.toFixed(4)} kJ/kg-K`;
    if (k !== shown || force) { shown = k; title.textContent = STEP_NAMES[k]; title.setAttribute("fill", STEP_COL[k]);
      card.replaceChildren(h("div", { class: "stephead", style: `color:${STEP_COL[k]}` }, STEP_NAMES[k] + ["", ": heating and boiling at constant pressure", ": expansion", ": condensing at constant pressure"][k]),
        h("p", { html: stepCard(cyc, k) }), h("p", { class: "cap" }, inDev ? "The yellow parcel in the plant is inside this device." : `The parcel is in the pipe after this device, at state ${[2, 3, 4, 1][k]}.`)); }
    if (opts.onFrame) opts.onFrame(piece, u);
  }
  function tick(now) {
    raf = requestAnimationFrame(tick);
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0; last = now;
    if (!cyc || paused) return;
    tp += dt * speed;
    while (tp >= dur(piece)) { tp -= dur(piece);
      if (hold >= 0) { piece = piece === 2 * hold ? 2 * hold + 1 : 2 * hold; } else piece = (piece + 1) % 8; }
    draw(false);
  }
  raf = requestAnimationFrame(tick);
  const stop = () => cancelAnimationFrame(raf);
  app.disposers.push(stop);
  drawAxes();
  return { svg, card, ctl, setCycle, stop };
}

let playTimer = null;
function stopPlay() { if (playTimer) { clearInterval(playTimer); playTimer = null; } }
function timeControl(r, onIdx) {
  const H = span(r), last = Math.max(0, r.t.findIndex((v) => v > H + 1e-9) - 1) || r.t.length - 1;
  let i = Math.min(defaultIdx(r), last);
  const lab = h("span", { class: "hl" }), sl = h("input", { type: "range", min: 0, max: last, step: 1, value: i, "aria-label": "Time of day" });
  const play = h("button", { class: "btn" }, "Play");
  const set = (k) => { i = k; app.hourIdx = k; sl.value = k; lab.textContent = `${clockStr(r.info.sunrise + r.t[k])} solar time`; onIdx(k); };
  play.onclick = () => { if (playTimer) { stopPlay(); play.textContent = "Play"; return; } play.textContent = "Pause"; playTimer = setInterval(() => set((i + 1) % (last + 1)), 110); };
  sl.addEventListener("input", () => set(parseInt(sl.value, 10)));
  app.disposers.push(() => { stopPlay(); });
  const box = h("div", { class: "pctl" }, play, sl, lab);
  box.start = () => set(i);
  return box;
}

/* full screen for the plant stage; falls back to a fixed overlay where the Fullscreen API is not allowed */
function fullScreenButton(stage) {
  const b = h("button", { class: "btn small ghost fsbtn", title: "Show the plant and the T-s diagram on the whole screen" }, "⤢ Full screen");
  const isFs = () => document.fullscreenElement === stage || stage.classList.contains("fsfallback");
  const sync = () => { b.textContent = isFs() ? "✕ Exit full screen" : "⤢ Full screen"; stage.classList.toggle("isfs", isFs()); };
  b.onclick = () => {
    if (isFs()) { if (document.fullscreenElement) document.exitFullscreen(); stage.classList.remove("fsfallback"); sync(); return; }
    const p = stage.requestFullscreen ? stage.requestFullscreen() : null;
    if (p && p.catch) p.catch(() => { stage.classList.add("fsfallback"); sync(); }); else if (!p) { stage.classList.add("fsfallback"); sync(); }
  };
  const onEsc = (e) => { if (e.key === "Escape" && stage.classList.contains("fsfallback")) { stage.classList.remove("fsfallback"); sync(); } };
  document.addEventListener("fullscreenchange", sync); document.addEventListener("keydown", onEsc);
  app.disposers.push(() => { document.removeEventListener("fullscreenchange", sync); document.removeEventListener("keydown", onEsc); if (document.fullscreenElement === stage) document.exitFullscreen(); });
  return b;
}

function plantTab(r) {
  const sc = plantScene(r), stage = h("div", { class: "plantwrap plantstage" });
  const tr = cycleTracer({ lengths: sc.pieceLengths, onFrame: (p, u) => sc.parcel(p, u) });
  const tsBox = h("div", { class: "tsmini" }, tr.svg);
  const legend = h("div", { class: "phaselegend" }, [["liquid", "liquid"], ["two-phase", "two-phase (wet)"], ["vapor", "saturated vapor"], ["superheated", "superheated vapor"], ["water", "water loops (colour = temperature)"]]
    .map(([k, t]) => h("span", null, h("i", { style: `background:${PH[k] || "linear-gradient(90deg,#3884d6,#f6c446,#d63031)"}` }), t)));
  const tc = timeControl(r, (k) => { sc.update(k); tr.setCycle(G.cycleAtSample(r, k)); });
  stage.append(h("div", { class: "stagebar" }, h("div", { class: "cap" }, "Cutaway view: watch the refrigerant boil inside the evaporator's water shell, the vapour jets strike the turbine blades and the fan blow air across the condenser coil. "
      + "The yellow parcel follows one kilogram of R-134a around the loop while the T-s diagram below traces the same step. Press Play to run the day."), fullScreenButton(stage)),
    h("div", { class: "scene" }, sc.svg), tc,
    h("div", { class: "tracerrow" }, h("div", null, tsBox, tr.ctl), tr.card), legend);
  setTimeout(() => tc.start(), 0);
  return stage;
}

// ---------------------------------------------------------------- T-s diagram with isentropic references (static; used for comparisons)

function tsConfig(cycles, labels, height, compact) {
  let tmin = 0; for (const c of cycles) tmin = Math.min(tmin, c.Tc - 3);
  const dome = L.saturation_dome(tmin, L.T_CRIT_C - 0.3, 60);
  const series = [{ name: "Saturation dome", x: dome.sf.concat(dome.sg.slice().reverse()), y: dome.T.concat(dome.T.slice().reverse()), color: GREY, width: 1.5 }];
  const points = [], cols = [BLUE, ORANGE, AQUA, "#8e5cd9"];
  cycles.forEach((c, i) => {
    const path = L.cycle_path(c), col = cols[i % cols.length];
    series.push({ name: labels[i] || "Cycle", x: path.S, y: path.T, color: col, width: 2.5 });
    // isentropic references: 1 -> 2s (vertical) and 3 -> 4s (vertical)
    const h4s = c.s3.h - c.wt / Math.max(c.eta_t, 1e-9);
    series.push({ name: i === 0 ? "Isentropic (ideal)" : "", x: [c.s3.s, c.s3.s], y: [c.s3.T, c.Tc], color: col, width: 1.2, dash: "4 4" });
    series.push({ name: "", x: [c.s1.s, c.s1.s], y: [c.s1.T, c.s1.T + (c.s2.T - c.s1.T) * 0.6], color: col, width: 1.2, dash: "4 4" });
    void h4s;
    const off = [[-14, 16], [8, 16], [8, -8], [8, 16]];
    path.ms.forEach((s, j) => points.push({ x: s, y: path.mt[j], color: col, text: compact && i ? "" : String(j + 1), dx: off[j][0], dy: off[j][1],
      title: `State ${j + 1}: T ${path.mt[j].toFixed(1)} C, s ${s.toFixed(4)} kJ/kg-K` }));
    if (!compact) points.push({ x: c.s3.s, y: c.Tc, color: col, text: "4s", dx: -24, dy: 16, title: "Turbine exit if it were isentropic" });
  });
  return { height, xlim: [0.15, 1.0], ylim: [Math.min(0, Math.floor((tmin - 4) / 20) * 20), 108], xlabel: "Entropy s [kJ/kg-K]", ylabel: "Temperature [C]",
    series, points, hover: false, legend: !compact, xticks: [0.2, 0.4, 0.6, 0.8, 1.0], title: compact ? "Cycle at this time" : null };
}
function tsTab(r) {
  const box = h("div"), info = h("div", { class: "side" });
  const tr = cycleTracer({});
  const tc = timeControl(r, (k) => {
    const cyc = G.cycleAtSample(r, k), S = r.series;
    tr.setCycle(cyc);
    if (!cyc) { info.replaceChildren(); return; }
    const carnot = cyc.carnot(), h4s = cyc.s3.h - cyc.wt / Math.max(cyc.eta_t, 1e-9), h2s = cyc.s1.h + cyc.wp * cyc.eta_p;
    info.replaceChildren(
      metric("Thermal efficiency / Carnot", `${(cyc.eta_th * 100).toFixed(2)} % / ${(carnot * 100).toFixed(1)} %`, `${(cyc.eta_th / carnot * 100).toFixed(0)} % of the Carnot limit`),
      metric("Turbine, eta_t = " + cyc.eta_t.toFixed(3), `${cyc.wt.toFixed(2)} kJ/kg`, `ideal ${(cyc.s3.h - h4s).toFixed(2)} kJ/kg (h4s = ${h4s.toFixed(1)})`),
      metric("Pump, eta_p = " + cyc.eta_p.toFixed(3), `${cyc.wp.toFixed(3)} kJ/kg`, `ideal ${(h2s - cyc.s1.h).toFixed(3)} kJ/kg`),
      metric("Pressures", `${cyc.Pe.toFixed(0)} / ${cyc.Pc.toFixed(0)} kPa`, `ratio ${(cyc.Pe / cyc.Pc).toFixed(2)}`),
      h("p", { class: "explain" }, `The dot traces the cycle one step at a time. The area enclosed by the loop is close to the net work per kg. Raising the evaporating temperature lifts the top of the loop and the efficiency; `
        + `the condenser at ${cyc.Tc.toFixed(1)} C sets the bottom${S.Tc[k] > r.config.Tc + 0.01 ? " (floating above its set point because the air is warm)" : ""}.`));
  });
  box.append(h("div", { class: "tstabgrid" }, h("div", { class: "tsmini big" }, tr.svg, tr.ctl), h("div", null, tr.card, info)), tc);
  setTimeout(() => tc.start(), 0);
  return box;
}
function devicesTab(r) {
  const box = h("div"), body = h("div");
  const tc = timeControl(r, (k) => {
    const S = r.series, cyc = G.cycleAtSample(r, k), c = r.config;
    const parts = [];
    parts.push(h("div", { class: "kpis five" }, metric("Sun", S.alt[k] > 0 ? `${S.alt[k].toFixed(0)} deg up` : "below horizon", `beam ${S.G[k].toFixed(0)} W/m^2 on aperture`),
      metric("Collector", `${(S.Qcol[k] / 1000).toFixed(2)} kW`, `inlet ${S.T_bot[k].toFixed(1)} C, air ${S.Ta[k].toFixed(1)} C`),
      metric("Tank", r.layers.length > 1 ? `${S.T_top[k].toFixed(1)} / ${S.T_bot[k].toFixed(1)} C` : `${S.T_top[k].toFixed(1)} C`, r.layers.length > 1 ? "top / bottom" : "uniform"),
      metric("Tank losses", `${S.Qloss[k].toFixed(0)} W`, `UA ${r.balance.UA.toFixed(2)} W/K`),
      metric("Stored since sunrise", `${S.E_tank_kWh[k].toFixed(2)} kWh`, S.Q_store[k] >= 0 ? `charging ${S.Q_store[k].toFixed(0)} W` : `discharging ${(-S.Q_store[k]).toFixed(0)} W`)));
    if (!cyc) { parts.push(callout("info", "The power cycle is idle at this time: no refrigerant flow, so the device states are not defined.")); body.replaceChildren(...parts); return; }
    const st = [[1, "Pump inlet (condenser exit)", cyc.s1], [2, "Pump exit (evaporator inlet)", cyc.s2], [3, "Turbine inlet (evaporator exit)", cyc.s3], [4, "Turbine exit (condenser inlet)", cyc.s4]];
    parts.push(h("h3", null, "Refrigerant states (R-134a)"), table(["State", "Location", "T [C]", "P [kPa]", "h [kJ/kg]", "s [kJ/kg-K]", "Phase", "Quality x"],
      st.map(([n, lab, s]) => [String(n), lab, s.T.toFixed(2), s.P.toFixed(1), s.h.toFixed(2), s.s.toFixed(4), h("span", { class: "phchip", style: `background:${PH[phaseOf(s)]}` }, phaseText(s).split(",")[0]),
        s.x === null || s.x === undefined ? "-" : s.x.toFixed(3)]), "num"));
    const m = S.mdot[k], g = L.entropy_generation(cyc, S.T_top[k], S.Ta[k]);
    const dev = [["Pump", `${S.Wp[k].toFixed(1)} W in`, `w_p = (h2s - h1)/eta_p = ${cyc.wp.toFixed(3)} kJ/kg`, g.pump * m * 1000, "Raises the saturated liquid from the condenser pressure to the boiler pressure. Little work is needed because liquid is nearly incompressible."],
      ["Evaporator", `${(S.Qev[k] / 1000).toFixed(2)} kW in`, `q_in = h3 - h2 = ${cyc.qin.toFixed(1)} kJ/kg`, g.evaporator * m * 1000, `Hot tank water boils the refrigerant at ${c.Te} C (${cyc.Pe.toFixed(0)} kPa)${c.superheat > 0 ? ` and superheats it by ${c.superheat} K` : ""}. Most of the entropy is generated here, by the temperature difference between water and refrigerant.`],
      ["Turbine", `${S.Wt[k].toFixed(1)} W out`, `w_t = eta_t (h3 - h4s) = ${cyc.wt.toFixed(2)} kJ/kg`, g.turbine * m * 1000, `Expands the vapour from ${cyc.Pe.toFixed(0)} to ${cyc.Pc.toFixed(0)} kPa. The exit is ${phaseText(cyc.s4)}.`],
      ["Condenser", `${(S.Qc[k] / 1000).toFixed(2)} kW out`, `q_out = h4 - h1 = ${cyc.qout.toFixed(1)} kJ/kg`, g.condenser * m * 1000, `Rejects heat to the air at ${S.Ta[k].toFixed(1)} C and returns saturated liquid at ${cyc.Tc.toFixed(1)} C.`]];
    parts.push(h("h3", null, `Devices (mass flow ${(m * 1000).toFixed(2)} g/s)`), table(["Device", "Rate", "Per kg", "Entropy generated [W/K]", "What happens"], dev.map((d) => [d[0], d[1], d[2], d[3].toFixed(4), d[4]]), "small"));
    parts.push(h("p", { class: "explain" }, `First law check: q_in - q_out - w_net = ${(cyc.qin - cyc.qout - cyc.wnet).toExponential(1)} kJ/kg. Net power ${S.Wnet[k].toFixed(1)} W, thermal efficiency ${(cyc.eta_th * 100).toFixed(2)} %.`));
    body.replaceChildren(...parts);
  });
  box.append(tc, body);
  setTimeout(() => tc.start(), 0);
  return box;
}

// ---------------------------------------------------------------- energy balance by device
function energyTab(r) {
  const k = r.kpi, kwh = (v) => v / 1000, wrap = h("div");
  const rows = [["Collector", kwh(k.E_collector_Wh), 0, "heat from the sun (beam " + kwh(k.E_incident_Wh).toFixed(1) + " kWh on the aperture)"],
    ["Storage tank", 0, kwh(k.E_loss_Wh), "losses to the air; stores " + kwh(k.dU_tank_Wh).toFixed(2) + " kWh"],
    ["Evaporator", kwh(k.E_evaporator_Wh), 0, "heat into the refrigerant"], ["Pump", kwh(k.W_pump_Wh), 0, "work into the refrigerant"],
    ["Turbine", 0, kwh(k.W_turbine_Wh), "work out"], ["Condenser", 0, kwh(k.Q_condenser_Wh), "heat rejected to the air"]];
  const mx = Math.max(...rows.map((x) => Math.max(x[1], x[2])), 1e-6);
  const bars = h("div", { class: "dbars" }, h("div", { class: "dbh" }, h("span", null, "Device"), h("span", { class: "r" }, "Energy in [kWh]"), h("span", null, "Energy out [kWh]"), h("span", null, "")),
    rows.map(([d, ein, eout, note]) => h("div", { class: "dbr" }, h("span", { class: "dn" }, d),
      h("span", { class: "din" }, h("i", { style: `width:${(ein / mx * 100).toFixed(1)}%` }), h("b", null, ein ? ein.toFixed(2) : "")),
      h("span", { class: "dout" }, h("i", { style: `width:${(eout / mx * 100).toFixed(1)}%` }), h("b", null, eout ? eout.toFixed(2) : "")), h("span", { class: "dnote" }, note))));
  const wf = h("div", { class: "wf" });
  const items = [{ lab: "Beam on aperture", kind: "abs", v: kwh(k.E_incident_Wh) }, { lab: "Collector losses", kind: "rel", v: -kwh(k.E_incident_Wh - k.E_collector_Wh) },
    { lab: "Collector heat", kind: "tot" }, { lab: "Tank losses", kind: "rel", v: -kwh(k.E_loss_Wh) }, { lab: "Stored in tank", kind: "rel", v: -kwh(k.dU_tank_Wh) },
    { lab: "Heat to evaporator", kind: "tot" }, { lab: "Pump work", kind: "rel", v: kwh(k.W_pump_Wh) }, { lab: "Heat rejected", kind: "rel", v: -kwh(k.Q_condenser_Wh) },
    { lab: "Turbine work", kind: "tot" }, { lab: "Pump work", kind: "rel", v: -kwh(k.W_pump_Wh) }, { lab: "Net work", kind: "tot" }];
  wrap.append(h("h3", null, "Energy in and out of each device over the day"), bars,
    h("p", { class: "explain" }, `Of ${kwh(k.E_incident_Wh).toFixed(1)} kWh of sunlight on the aperture, the collector delivers ${kwh(k.E_collector_Wh).toFixed(1)} kWh (${(k.eta_collector * 100).toFixed(0)} %); its losses grow with the water temperature. `
      + `The tank loses ${kwh(k.E_loss_Wh).toFixed(2)} kWh through its insulation and ends the day ${k.dU_tank_Wh >= 0 ? "holding" : "short by"} ${Math.abs(kwh(k.dU_tank_Wh)).toFixed(2)} kWh compared with sunrise. `
      + `The cycle turns ${kwh(k.E_evaporator_Wh).toFixed(2)} kWh of heat plus ${kwh(k.W_pump_Wh).toFixed(3)} kWh of pump work into ${kwh(k.W_turbine_Wh).toFixed(3)} kWh of turbine work and rejects the rest, ${kwh(k.Q_condenser_Wh).toFixed(2)} kWh, in the condenser: a Rankine cycle at these temperatures must reject most of its heat (second law).`),
    h("h3", null, "Energy flow over the day"), wf, h("div", { class: "cap" }, "Blue bars are running totals, orange adds energy, grey removes it."),
    table(["Conservation check", "Value"], [["Tank: dU - (Q_col - Q_evap - Q_loss) [Wh]", r.balance.resid_tank_Wh.toExponential(1)], ["Cycle: Q_evap - Q_cond - W_net [Wh]", r.balance.resid_cycle_Wh.toExponential(1)]], "num small"));
  const draw = () => waterfall(wf, items, "Energy over the day [kWh]");
  setTimeout(draw, 0); const ro = new ResizeObserver(() => draw()); ro.observe(wf); app.disposers.push(() => ro.disconnect());
  return wrap;
}

// ---------------------------------------------------------------- storage: instantaneous vs stored
function storageTab(r) {
  const S = r.series, H = span(r), N = r.t.findIndex((v) => v > H + 1e-9), n = N < 0 ? r.t.length : N, t = Array.from(r.t).slice(0, n), ax = timeAxis(r, H);
  const A = (a, f = 1) => Array.from(a).slice(0, n).map((v) => v * f), grp = "st" + Math.random().toString(36).slice(2);
  const a = h("div"), b = h("div"), cbox = h("div"), wrap = h("div");
  const chg = A(S.Q_store), pos = chg.map((v) => Math.max(0, v)), neg = chg.map((v) => Math.min(0, v));
  wrap.append(h("p", { class: "explain" }, "The tank stores the plant's heat. The top chart is the instantaneous rate at which energy enters (charging, above zero) or leaves (discharging, below zero) the tank: collector heat minus heat drawn by the evaporator minus losses. The bottom chart is its running total, the energy stored since sunrise."), a, b, cbox);
  chart(a, Object.assign({ group: grp, height: 190, title: "Charge (+) / discharge (-) rate of the tank [W]", includeZero: true, tipfmt: (v) => v.toFixed(0),
    series: [{ name: "Charging", x: t, y: pos, color: ORANGE, fill: "rgba(244,114,48,0.25)" }, { name: "Discharging", x: t, y: neg, color: BLUE, fill: "rgba(37,125,224,0.25)" }] }, ax));
  chart(b, Object.assign({ group: grp, height: 190, title: "Energy stored in the tank since sunrise [kWh]", includeZero: true, tipfmt: (v) => v.toFixed(3),
    series: [{ name: "Stored energy", x: t, y: A(S.E_tank_kWh), color: AQUA }] }, ax));
  const L2 = r.layers.length;
  const lay = r.layers.map((arr, j) => ({ name: L2 > 1 ? (j === 0 ? "Top layer" : j === L2 - 1 ? "Bottom layer" : "") : "Tank", x: t, y: Array.from(arr).slice(0, n), color: tempColour(95 - j * (70 / Math.max(1, L2 - 1))), width: j === 0 || j === L2 - 1 ? 2.2 : 1 }));
  chart(cbox, Object.assign({ group: grp, height: 210, title: L2 > 1 ? "Tank layer temperatures [C] (10 layers, stratified)" : "Tank temperature [C] (uniform)", tipfmt: (v) => v.toFixed(1), xlabel: "Solar time",
    series: lay.concat([{ name: "Start temperature", x: t, y: t.map(() => r.config.T_start), color: GREY, dash: "5 4", width: 1.2 }]) }, ax));
  const k = r.kpi, peak = Math.max(...A(S.E_tank_kWh));
  wrap.append(h("div", { class: "kpis three" }, metric("Peak stored", peak.toFixed(2) + " kWh", "since sunrise"), metric("Losses over the day", (k.E_loss_Wh / 1000).toFixed(2) + " kWh", `UA ${r.balance.UA.toFixed(2)} W/K`),
    metric("Net change over the day", (k.dU_tank_Wh / 1000).toFixed(2) + " kWh", k.dU_tank_Wh >= 0 ? "tank ends warmer than it started" : "tank ends colder than it started")));
  return wrap;
}
