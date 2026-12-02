// Minimal SVG charts (no dependencies). Palette and mark specs follow the dataviz reference instance:
// 2px lines, <=24px bars with 4px rounded data-ends, 2px surface gaps, hairline grid, crosshair + tooltip,
// legend for >=2 series, text never in series colors. All labels are inserted with textContent.
const NS = "http://www.w3.org/2000/svg";
const SLOTS = 8;
export const fmt = {
  pct: (x, d = 1) => (x == null || !isFinite(x) ? "–" : (x * 100).toFixed(d) + "%"),
  num: (x, d = 2) => (x == null || !isFinite(x) ? "–" : Number(x).toFixed(d)),
  money: (x) => {
    if (x == null) return "–";
    const k = (v, u) => "$" + (Number.isInteger(+v.toFixed(1)) ? Math.round(v) : v.toFixed(1)) + u;
    return Math.abs(x) >= 1e6 ? k(x / 1e6, "M") : Math.abs(x) >= 1e3 ? k(x / 1e3, "K") : "$" + Math.round(x);
  },
};
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const color = (slot) => css(`--series-${(slot % SLOTS) + 1}`);

function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}
function text(parent, x, y, s, attrs = {}) {
  const t = el("text", { x, y, ...attrs }, parent);
  t.textContent = s;
  return t;
}
function niceTicks(min, max, n = 5) {
  if (min === max) { min -= 1; max += 1; }
  const span = max - min, step0 = span / n, mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= n) || 10 * mag;
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, out = [];
  for (let v = lo; v <= hi + step / 2; v += step) out.push(+v.toFixed(12));
  return out;
}
function dateTicks(t0, t1, width) {
  const years = (t1 - t0) / 3.156e10, n = Math.max(2, Math.floor(width / 90));
  const out = [];
  if (years > 2) {
    const step = Math.max(1, Math.ceil(years / n));
    for (let y = new Date(t0).getUTCFullYear() + 1; y <= new Date(t1).getUTCFullYear(); y += step) out.push([Date.UTC(y, 0, 1), String(y)]);
  } else {
    const months = Math.max(1, Math.ceil((years * 12) / n));
    const d = new Date(t0); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() + 1);
    while (+d <= t1) { out.push([+d, d.toLocaleString("en", { month: "short", year: "2-digit", timeZone: "UTC" })]); d.setUTCMonth(d.getUTCMonth() + months); }
  }
  return out;
}
function tooltip(host) {
  let tip = host.querySelector(".tip");
  if (!tip) { tip = document.createElement("div"); tip.className = "tip"; host.appendChild(tip); }
  return {
    show(x, y, title, rows) {
      tip.replaceChildren();
      const h = document.createElement("div"); h.className = "tip-title"; h.textContent = title; tip.appendChild(h);
      for (const r of rows) {
        const row = document.createElement("div"); row.className = "tip-row";
        const key = document.createElement("span"); key.className = "tip-key"; key.style.background = r.color || "transparent";
        const v = document.createElement("strong"); v.textContent = r.value;
        const l = document.createElement("span"); l.className = "tip-label"; l.textContent = r.label;
        row.append(key, v, l); tip.appendChild(row);
      }
      tip.style.display = "block";
      const w = host.clientWidth, tw = tip.offsetWidth;
      tip.style.left = Math.min(Math.max(0, x + 14), w - tw - 4) + "px";
      tip.style.top = Math.max(0, y - 10) + "px";
    },
    hide() { tip.style.display = "none"; },
  };
}
function legend(host, items, kind = "line") {
  if (items.length < 2) return;
  const lg = document.createElement("div"); lg.className = "legend";
  for (const it of items) {
    const s = document.createElement("span"); s.className = "legend-item";
    const k = document.createElement("i"); k.className = kind === "line" ? "key-line" : "key-rect"; k.style.background = it.color;
    const t = document.createElement("span"); t.textContent = it.name;
    s.append(k, t); lg.appendChild(s);
  }
  host.appendChild(lg);
}
function frame(host, height) {
  host.replaceChildren();
  host.classList.add("chart");
  const W = Math.max(280, host.clientWidth), H = height;
  const svg = el("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img" });
  host.appendChild(svg);
  return { svg, W, H };
}

// Line chart over dates. series: [{name, dates[], values[], slot}]
export function lineChart(host, series, { height = 260, yFormat = fmt.pct, zeroLine = false, area = false, label } = {}) {
  series = series.filter((s) => s && s.dates && s.dates.length);
  const { svg, W, H } = frame(host, height);
  if (label) svg.setAttribute("aria-label", label);
  if (!series.length) return;
  const m = { l: 56, r: 64, t: 12, b: 26 };
  const pts = series.map((s) => s.dates.map((d, i) => [Date.parse(d), s.values[i]]).filter((p) => p[1] != null));
  const xs = pts.flat().map((p) => p[0]), ys = pts.flat().map((p) => p[1]);
  const t0 = Math.min(...xs), t1 = Math.max(...xs);
  let y0 = Math.min(...ys), y1 = Math.max(...ys);
  if (zeroLine || area) { y0 = Math.min(0, y0); y1 = Math.max(0, y1); }
  const ticks = niceTicks(y0, y1, 5); y0 = ticks[0]; y1 = ticks[ticks.length - 1];
  const X = (t) => m.l + ((t - t0) / (t1 - t0 || 1)) * (W - m.l - m.r);
  const Y = (v) => m.t + (1 - (v - y0) / (y1 - y0 || 1)) * (H - m.t - m.b);
  const g = el("g", {}, svg);
  for (const v of ticks) {
    el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "axis" : "grid" }, g);
    text(g, m.l - 8, Y(v) + 4, yFormat(v, 0), { class: "tick", "text-anchor": "end" });
  }
  for (const [t, lab] of dateTicks(t0, t1, W - m.l - m.r)) text(g, X(t), H - 8, lab, { class: "tick", "text-anchor": "middle" });
  series.forEach((s, i) => {
    const c = color(s.slot ?? i), p = pts[i];
    const d = p.map((q, j) => (j ? "L" : "M") + X(q[0]).toFixed(1) + "," + Y(q[1]).toFixed(1)).join("");
    if (area) el("path", { d: d + `L${X(p[p.length - 1][0])},${Y(0)}L${X(p[0][0])},${Y(0)}Z`, fill: c, "fill-opacity": 0.1, stroke: "none" }, svg);
    el("path", { d, fill: "none", stroke: c, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
  });
  // end labels only when the series separate (<=4 series, >=14px apart)
  if (series.length <= 4) {
    const ends = series.map((s, i) => ({ i, y: Y(pts[i][pts[i].length - 1][1]), v: pts[i][pts[i].length - 1][1] })).sort((a, b) => a.y - b.y);
    const ok = ends.every((e, k) => k === 0 || e.y - ends[k - 1].y >= 14);
    if (ok) for (const e of ends) {
      const p = pts[e.i][pts[e.i].length - 1];
      el("circle", { cx: X(p[0]), cy: e.y, r: 4, fill: color(series[e.i].slot ?? e.i), class: "ring" }, svg);
      text(svg, X(p[0]) + 8, e.y + 4, yFormat(e.v), { class: "end-label" });
    }
  }
  const cross = el("line", { y1: m.t, y2: H - m.b, class: "crosshair", visibility: "hidden" }, svg);
  const dots = series.map((s, i) => el("circle", { r: 4, fill: color(s.slot ?? i), class: "ring", visibility: "hidden" }, svg));
  const tip = tooltip(host);
  const hit = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
  const near = (p, t) => { let lo = 0, hi = p.length - 1; while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (p[mid][0] < t) lo = mid; else hi = mid; } return Math.abs(p[lo][0] - t) < Math.abs(p[hi][0] - t) ? p[lo] : p[hi]; };
  hit.addEventListener("pointermove", (ev) => {
    const r = svg.getBoundingClientRect(), x = ev.clientX - r.left;
    const t = t0 + ((x - m.l) / (W - m.l - m.r)) * (t1 - t0);
    const rows = []; let tx = null;
    series.forEach((s, i) => {
      const q = near(pts[i], t); if (tx == null) tx = q[0];
      dots[i].setAttribute("cx", X(q[0])); dots[i].setAttribute("cy", Y(q[1])); dots[i].setAttribute("visibility", "visible");
      rows.push({ color: color(s.slot ?? i), value: yFormat(q[1], 2), label: s.name });
    });
    cross.setAttribute("x1", X(tx)); cross.setAttribute("x2", X(tx)); cross.setAttribute("visibility", "visible");
    tip.show(X(tx), ev.clientY - r.top, new Date(tx).toISOString().slice(0, 10), rows);
  });
  hit.addEventListener("pointerleave", () => { tip.hide(); cross.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); });
  legend(host, series.map((s, i) => ({ name: s.name, color: color(s.slot ?? i) })));
}

// Grouped bars. categories[], series: [{name, values[], slot}]. horizontal = bars grow right.
export function barChart(host, categories, series, { horizontal = true, format = fmt.pct, label } = {}) {
  const band = horizontal ? Math.max(26, 12 + 16 * series.length) : 0;
  const height = horizontal ? 24 + band * categories.length + 10 : 260;
  const { svg, W, H } = frame(host, height);
  if (label) svg.setAttribute("aria-label", label);
  const vals = series.flatMap((s) => s.values).filter((v) => v != null);
  let v0 = Math.min(0, ...vals), v1 = Math.max(0, ...vals);
  if (horizontal) { const pad = (v1 - v0 || 1) * 0.14; if (v0 < 0) v0 -= pad; if (v1 > 0) v1 += pad; }   // room for value labels
  const ticks = niceTicks(v0, v1, 4); v0 = ticks[0]; v1 = ticks[ticks.length - 1];
  const tip = tooltip(host);
  const thick = (slot) => Math.min(24, Math.max(6, (horizontal ? band - 10 : 0) / series.length - 2));
  if (horizontal) {
    const m = { l: 96, r: 56, t: 18, b: 6 };
    const V = (v) => m.l + ((v - v0) / (v1 - v0 || 1)) * (W - m.l - m.r);
    for (const v of ticks) { el("line", { x1: V(v), x2: V(v), y1: m.t - 4, y2: H - m.b, class: v === 0 ? "axis" : "grid" }, svg); text(svg, V(v), 11, format(v, 0), { class: "tick", "text-anchor": "middle" }); }
    categories.forEach((c, ci) => {
      const y = m.t + ci * band;
      text(svg, m.l - 8, y + band / 2 + 4, c, { class: "tick cat", "text-anchor": "end" });
      const th = Math.min(24, (band - 8) / series.length - 2);
      series.forEach((s, si) => {
        const v = s.values[ci]; if (v == null) return;
        const yy = y + 4 + si * (th + 2), x0 = V(0), x1 = V(v);
        const bar = el("path", { d: hbar(Math.min(x0, x1), yy, Math.abs(x1 - x0), th, v >= 0), fill: color(s.slot ?? si), class: "mark" }, svg);
        const hitb = el("rect", { x: m.l, y: yy - 1, width: W - m.l - m.r, height: th + 2, fill: "transparent" }, svg);
        hitb.addEventListener("pointermove", (ev) => { const r = svg.getBoundingClientRect(); bar.classList.add("hover"); tip.show(ev.clientX - r.left, ev.clientY - r.top, c, [{ color: color(s.slot ?? si), value: format(v, 2), label: s.name }]); });
        hitb.addEventListener("pointerleave", () => { bar.classList.remove("hover"); tip.hide(); });
        if (series.length === 1 || categories.length <= 8) text(svg, v >= 0 ? x1 + 4 : x1 - 4, yy + th / 2 + 4, format(v), { class: "bar-label", "text-anchor": v >= 0 ? "start" : "end" });
      });
    });
  } else {
    const m = { l: 52, r: 12, t: 12, b: 26 };
    const bw = (W - m.l - m.r) / categories.length;
    const Y = (v) => m.t + (1 - (v - v0) / (v1 - v0 || 1)) * (H - m.t - m.b);
    for (const v of ticks) { el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "axis" : "grid" }, svg); text(svg, m.l - 8, Y(v) + 4, format(v, 0), { class: "tick", "text-anchor": "end" }); }
    const th = Math.min(24, (bw - 8) / series.length - 2);
    categories.forEach((c, ci) => {
      const x = m.l + ci * bw + (bw - series.length * (th + 2)) / 2;
      if (categories.length <= 20 || ci % Math.ceil(categories.length / 20) === 0) text(svg, m.l + ci * bw + bw / 2, H - 8, c, { class: "tick", "text-anchor": "middle" });
      series.forEach((s, si) => {
        const v = s.values[ci]; if (v == null) return;
        const xx = x + si * (th + 2), ya = Y(0), yb = Y(v);
        const bar = el("path", { d: vbar(xx, Math.min(ya, yb), th, Math.abs(yb - ya), v >= 0), fill: color(s.slot ?? si), class: "mark" }, svg);
        const hitb = el("rect", { x: xx - 1, y: m.t, width: th + 2, height: H - m.t - m.b, fill: "transparent" }, svg);
        hitb.addEventListener("pointermove", (ev) => { const r = svg.getBoundingClientRect(); bar.classList.add("hover"); tip.show(ev.clientX - r.left, ev.clientY - r.top, c, series.map((q, k) => ({ color: color(q.slot ?? k), value: format(q.values[ci], 2), label: q.name }))); });
        hitb.addEventListener("pointerleave", () => { bar.classList.remove("hover"); tip.hide(); });
      });
    });
  }
  legend(host, series.map((s, i) => ({ name: s.name, color: color(s.slot ?? i) })), "rect");
}
function hbar(x, y, w, h, pos) { const r = Math.min(4, w / 2, h / 2); return pos ? `M${x},${y}h${w - r}q${r},0 ${r},${r}v${h - 2 * r}q0,${r} ${-r},${r}h${-(w - r)}Z` : `M${x + w},${y}h${-(w - r)}q${-r},0 ${-r},${r}v${h - 2 * r}q0,${r} ${r},${r}h${w - r}Z`; }
function vbar(x, y, w, h, pos) { const r = Math.min(4, w / 2, h / 2); return pos ? `M${x},${y + h}v${-(h - r)}q0,${-r} ${r},${-r}h${w - 2 * r}q${r},0 ${r},${r}v${h - r}Z` : `M${x},${y}v${h - r}q0,${r} ${r},${r}h${w - 2 * r}q${r},0 ${r},${-r}v${-(h - r)}Z`; }

// Correlation heatmap with a diverging blue <-> gray <-> red scale on [-1, 1].
export function heatmap(host, labels, matrix) {
  const n = labels.length, cell = Math.min(44, Math.max(22, (host.clientWidth - 90) / n));
  const { svg } = frame(host, 70 + cell * n);
  const tip = tooltip(host);
  const mix = (a, b, t) => { const pa = a.match(/\w\w/g).map((h) => parseInt(h, 16)), pb = b.match(/\w\w/g).map((h) => parseInt(h, 16)); return "rgb(" + pa.map((v, i) => Math.round(v + (pb[i] - v) * t)).join(",") + ")"; };
  const mid = css("--div-mid").replace("#", ""), pos = css("--div-pos").replace("#", ""), neg = css("--div-neg").replace("#", "");
  const fill = (v) => (v >= 0 ? mix(mid, pos, Math.min(1, v)) : mix(mid, neg, Math.min(1, -v)));
  const x0 = 80, y0 = 60;
  labels.forEach((l, i) => {
    text(svg, x0 - 6, y0 + i * cell + cell / 2 + 4, l, { class: "tick", "text-anchor": "end" });
    text(svg, x0 + i * cell + cell / 2, y0 - 8, l, { class: "tick", "text-anchor": "start", transform: `rotate(-40 ${x0 + i * cell + cell / 2} ${y0 - 8})` });
  });
  matrix.forEach((row, i) => row.forEach((v, j) => {
    const r = el("rect", { x: x0 + j * cell + 1, y: y0 + i * cell + 1, width: cell - 2, height: cell - 2, rx: 2, fill: fill(v), class: "mark" }, svg);
    if (cell >= 34) text(svg, x0 + j * cell + cell / 2, y0 + i * cell + cell / 2 + 4, v.toFixed(2), { class: "cell-label", "text-anchor": "middle", fill: Math.abs(v) > 0.55 ? "#ffffff" : css("--text-primary") });
    r.addEventListener("pointermove", (ev) => { const b = svg.getBoundingClientRect(); r.classList.add("hover"); tip.show(ev.clientX - b.left, ev.clientY - b.top, `${labels[i]} × ${labels[j]}`, [{ value: v.toFixed(3), label: "correlation" }]); });
    r.addEventListener("pointerleave", () => { r.classList.remove("hover"); tip.hide(); });
  }));
}

// Scatter: points [{x, y, name}] in one series + optional fitted line or frontier curve, + labelled markers.
export function scatter(host, { points = [], curve = null, markers = [], xFormat = fmt.pct, yFormat = fmt.pct, xLabel = "", yLabel = "", height = 300 }) {
  const { svg, W, H } = frame(host, height);
  const m = { l: 56, r: 20, t: 26, b: 40 };
  const all = [...points, ...(curve || []), ...markers];
  let xt = niceTicks(Math.min(...all.map((p) => p.x)), Math.max(...all.map((p) => p.x)), 5);
  let yt = niceTicks(Math.min(...all.map((p) => p.y)), Math.max(...all.map((p) => p.y)), 5);
  const X = (v) => m.l + ((v - xt[0]) / (xt[xt.length - 1] - xt[0] || 1)) * (W - m.l - m.r);
  const Y = (v) => m.t + (1 - (v - yt[0]) / (yt[yt.length - 1] - yt[0] || 1)) * (H - m.t - m.b);
  for (const v of yt) { el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "axis" : "grid" }, svg); text(svg, m.l - 8, Y(v) + 4, yFormat(v, 0), { class: "tick", "text-anchor": "end" }); }
  for (const v of xt) { el("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, class: v === 0 ? "axis" : "grid" }, svg); text(svg, X(v), H - m.b + 14, xFormat(v, 0), { class: "tick", "text-anchor": "middle" }); }
  text(svg, (m.l + W - m.r) / 2, H - 4, xLabel, { class: "tick", "text-anchor": "middle" });
  text(svg, m.l - 48, 12, yLabel, { class: "tick" });
  const tip = tooltip(host);
  const hover = (node, title, rows) => {
    node.addEventListener("pointermove", (ev) => { const b = svg.getBoundingClientRect(); tip.show(ev.clientX - b.left, ev.clientY - b.top, title, rows); });
    node.addEventListener("pointerleave", () => tip.hide());
  };
  for (const p of points) {
    el("circle", { cx: X(p.x), cy: Y(p.y), r: 4, fill: color(0), "fill-opacity": 0.55, class: "ring" }, svg);
    hover(el("circle", { cx: X(p.x), cy: Y(p.y), r: 12, fill: "transparent" }, svg), p.name || "", [{ value: `${xFormat(p.x, 2)}, ${yFormat(p.y, 2)}`, label: `${xLabel} / ${yLabel}` }]);
  }
  if (curve && curve.length) el("path", { d: curve.map((p, i) => (i ? "L" : "M") + X(p.x) + "," + Y(p.y)).join(""), fill: "none", stroke: color(curve.slot ?? 1), "stroke-width": 2 }, svg);
  const placed = [];   // nudge a marker label down when it would sit on top of an earlier one
  markers.forEach((p, i) => {
    el("circle", { cx: X(p.x), cy: Y(p.y), r: 5, fill: color(p.slot ?? i + 1), class: "ring" }, svg);
    let ly = Y(p.y) + 4;
    while (placed.some((q) => Math.abs(q.y - ly) < 13 && Math.abs(q.x - X(p.x)) < 90)) ly += 13;
    placed.push({ x: X(p.x), y: ly });
    text(svg, X(p.x) + 9, ly, p.name, { class: "end-label" });
    hover(el("circle", { cx: X(p.x), cy: Y(p.y), r: 12, fill: "transparent" }, svg), p.name, [{ color: color(p.slot ?? i + 1), value: `${yFormat(p.y, 2)} return`, label: `${xFormat(p.x, 2)} vol` }]);
  });
}
