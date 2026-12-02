import { barChart, fmt, heatmap, lineChart, scatter } from "./charts.js";

// ---------- plumbing ----------
const token = new URLSearchParams(location.hash.slice(1)).get("token") || sessionStorage.getItem("pl-token") || "";
if (token) sessionStorage.setItem("pl-token", token);
async function api(path, body) {
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-PL-Token": token },
    body: body ? JSON.stringify(body) : undefined,
  });
  const js = await r.json().catch(() => ({ detail: r.statusText }));
  if (!r.ok) throw new Error(js.detail || r.statusText);
  return js;
}
// h("div", {class: "x"}, "text", child) - strings become text nodes (API data is never parsed as HTML)
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) e.append(k instanceof Node ? k : String(k));
  return e;
}
const $ = (s, root = document) => root.querySelector(s);
const put = (node, ...kids) => node.replaceChildren(...kids.flat(3).filter((k) => k != null && k !== false));
const pct = fmt.pct, num = fmt.num;
const store = { get: (k, d) => { try { return JSON.parse(localStorage.getItem("pl-" + k)) ?? d; } catch { return d; } }, set: (k, v) => localStorage.setItem("pl-" + k, JSON.stringify(v)) };

// ---------- navigation ----------
document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.view)));
function show(view) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  document.querySelectorAll("main > section").forEach((s) => s.classList.toggle("hidden", s.id !== view));
  if (view === "settings") renderSettings();
  store.set("view", view);
}

// ---------- filters: presets + persistence ----------
const PRESETS = [["1Y", 1], ["3Y", 3], ["5Y", 5], ["10Y", 10], ["20Y", 20], ["Max", 60]];
const iso = (d) => d.toISOString().slice(0, 10);
document.querySelectorAll("[data-filters]").forEach((f) => {
  const key = "filters-" + f.dataset.filters, saved = store.get(key, {});
  const pr = $(".presets", f);
  for (const [lab, yrs] of PRESETS) pr.append(h("button", { type: "button", onclick: () => setPreset(f, yrs, lab) }, lab));
  f.querySelectorAll("input,select").forEach((i) => { if (saved[i.name] != null) i.value = saved[i.name]; i.addEventListener("change", () => { if (i.name === "start" || i.name === "end") markPreset(f, null); saveFilters(f); }); });
  if (!saved.start) setPreset(f, f.dataset.filters === "optimizer" ? 5 : 5, "5Y"); else markPreset(f, saved._preset);
});
function setPreset(f, yrs, lab) {
  const end = new Date(), start = new Date(); start.setFullYear(end.getFullYear() - yrs);
  $("[name=start]", f).value = yrs >= 60 ? "1970-01-01" : iso(start);
  $("[name=end]", f).value = iso(end);
  markPreset(f, lab); saveFilters(f, lab);
}
function markPreset(f, lab) { f.querySelectorAll(".presets button").forEach((b) => b.classList.toggle("on", b.textContent === lab)); }
function saveFilters(f, lab) {
  const v = values(f); v._preset = lab ?? [...f.querySelectorAll(".presets button.on")].map((b) => b.textContent)[0] ?? null;
  store.set("filters-" + f.dataset.filters, v);
}
function values(f) { const o = {}; f.querySelectorAll("input,select").forEach((i) => (o[i.name] = i.value.trim())); return o; }

async function run(name, fn) {
  const f = $(`[data-filters=${name}]`), out = $(`#${name}-out`), btn = $(`[data-run=${name}]`);
  btn.disabled = true; out.classList.add("loading");
  try { await fn(values(f), out); }
  catch (e) { put(out, h("div", { class: "alert err" }, e.message)); }
  finally { btn.disabled = false; out.classList.remove("loading"); }
}
document.querySelectorAll("[data-run]").forEach((b) => b.addEventListener("click", () => run(b.dataset.run, RUNNERS[b.dataset.run])));
document.querySelectorAll("[data-filters] input").forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") $(`[data-run=${i.closest("[data-filters]").dataset.filters}]`).click(); }));

// ---------- shared renderers ----------
const FORMULAS = {
  sharpe: "mean(r − rf) / std(r − rf) × √periods-per-year. Bracket: 95% CI (Mertens standard error).",
  sortino: "mean(r − MAR) × ppy / downside deviation; downside deviation uses min(r − MAR, 0)² over all periods.",
  alpha: "Jensen's alpha: intercept of OLS (r − rf) on (benchmark − rf), × ppy. Newey-West t-stat.",
  beta: "Slope of OLS (r − rf) on (benchmark − rf). Bracket: 95% CI (Newey-West).",
  m2: "Modigliani M²: rf + Sharpe × benchmark volatility. M² alpha = M² − benchmark return.",
  treynor: "mean(r − rf) × ppy / beta.",
  ir: "mean(r − benchmark) × ppy / tracking error.",
  mdd: "Largest peak-to-trough fall of the growth index.",
  cagr: "(1 + total return)^(365.25 / days) − 1.",
  vol: "std(period returns) × √ppy.",
  calmar: "CAGR / |max drawdown|.",
};
function tile(label, value, ci, formula) { return h("div", { class: "tile", title: formula || "" }, h("div", { class: "label" }, label), h("div", { class: "value" }, value), ci ? h("div", { class: "ci" }, ci) : null); }
function card(title, note, ...body) { return h("div", { class: "card" }, h("h4", {}, title), note ? h("p", { class: "note" }, note) : null, ...body); }
// Draw when the box first gets a width (e.g. its tab is shown) and again whenever the width changes.
function chartBox(draw) {
  const d = h("div"); let w = 0;
  new ResizeObserver(() => { const nw = d.clientWidth; if (nw > 0 && Math.abs(nw - w) > 2) { w = nw; draw(d); } }).observe(d);
  return d;
}
function table(head, rows) {
  return h("div", { class: "tablewrap" }, h("table", {}, h("thead", {}, h("tr", {}, head.map((c, i) => h("th", { class: i === 0 ? "l" : null }, c)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c, i) => (c instanceof Node ? h("td", {}, c) : h("td", { class: i === 0 ? "l" : null }, c ?? "–"))))))));
}
function warnings(list) { return list && list.length ? h("div", { class: "alert warn" }, h("strong", {}, "Read before relying on these numbers"), h("ul", {}, list.map((w) => h("li", {}, w)))) : null; }
function checks(list) {
  const bad = list.filter((c) => !c.passed);
  return card(`Built-in checks: ${list.length - bad.length}/${list.length} passed`, "Accounting-style identities re-computed on every run.",
    table(["Check", "Result", "Detail"], list.map((c) => [c.name, h("span", { class: c.passed ? "ok" : "bad" }, c.passed ? "✓ pass" : "✕ FAIL"), c.detail || ""])));
}
function provenance(p) {
  const rows = Object.values(p.prices).map((x) => [x.ticker, x.meta?.longName || x.meta?.shortName || "", x.golden_source, x.status, num(x.confidence),
    x.rebuild.passed ? "pass" : `FAIL (${x.rebuild.unexplained} unexplained)`, pct(x.rebuild.cumulative_gap, 2), x.meta?.provider_note || ""]);
  return card("Data provenance", `Risk-free: ${p.risk_free.source || p.risk_free.spec}. Status SINGLE_SOURCE caps confidence at 0.85; add a Tiingo key in Data & settings for cross-source reconciliation.`,
    table(["Ticker", "Name", "Source", "Status", "Confidence", "Dividend rebuild", "Rebuild gap", "Provider"], rows));
}
function metricTable(r) {
  const R = r.returns, K = r.risk, C = r.capm, Q = r.ratios, v = K.var;
  const rows = [
    ["Total return", pct(R.total_return), pct(R.benchmark_total_return)], ["CAGR", pct(R.cagr), pct(R.benchmark_cagr)],
    ["Annualised mean (arithmetic)", pct(R.annualised_mean), ""], ["Volatility", pct(K.volatility), pct(K.benchmark_volatility)],
    ["Downside deviation", pct(K.downside_deviation), ""], ["Sharpe", num(Q.sharpe), num(Q.sharpe_benchmark)],
    ["Sharpe (Lo autocorrelation-adjusted)", num(Q.sharpe_lo_adjusted), ""], ["Sortino", num(Q.sortino), ""],
    ["Treynor", pct(Q.treynor), ""], ["Information ratio", num(Q.information_ratio), ""], ["Tracking error", pct(K.tracking_error), ""],
    ["M²", pct(Q.m2), ""], ["M² alpha", pct(Q.m2_alpha), ""],
    ["Beta (Blume-adjusted)", `${num(C.beta)} (${num(C.blume_adjusted_beta)})`, "1.00"], ["Bull / bear beta", `${num(C.bull_beta)} / ${num(C.bear_beta)}`, ""],
    ["Jensen's alpha (t, p)", `${pct(C.alpha_annualised, 2)} (t ${num(C.alpha_t)}, p ${num(C.alpha_p_value, 3)})`, ""],
    ["R² / correlation", `${num(C.r_squared)} / ${num(C.correlation)}`, ""], ["Idiosyncratic volatility", pct(C.idiosyncratic_volatility), ""],
    ["CAPM expected return", pct(C.capm_expected_return), ""], ["Up / down capture", `${num(C.up_capture)} / ${num(C.down_capture)}`, ""],
    ["Max drawdown", pct(K.max_drawdown.max_drawdown), ""], ["Drawdown peak → trough → recovery", `${K.max_drawdown.peak || "–"} → ${K.max_drawdown.trough || "–"} → ${K.max_drawdown.recovery || "not yet"}`, ""],
    ["Calmar / Omega / Ulcer", `${num(Q.calmar)} / ${num(Q.omega)} / ${num(K.ulcer_index)}`, ""],
    [`VaR ${v.level * 100}% per period: historical / normal / Cornish-Fisher`, `${pct(v.var_historical, 2)} / ${pct(v.var_normal, 2)} / ${pct(v.var_cornish_fisher, 2)}`, ""],
    ["CVaR (expected shortfall), historical", pct(v.cvar_historical, 2), ""], ["Skew / excess kurtosis", `${num(K.skew)} / ${num(K.excess_kurtosis)}`, ""],
    ["Hit rate (positive periods / beats benchmark)", `${pct(R.hit_rate, 0)} / ${pct(R.hit_rate_vs_benchmark, 0)}`, ""], ["Risk-free (annualised)", pct(R.risk_free_annualised, 2), ""],
  ];
  return card("All metrics", `${r.conventions.alpha_beta}; MAR = ${r.conventions.mar}; annualisation ${r.conventions.annualisation}.`, table(["Metric", "Value", "Benchmark"], rows));
}
function headline(r, name) {
  const C = r.capm, Q = r.ratios;
  return h("div", { class: "tiles" },
    tile("CAGR", pct(r.returns.cagr), `benchmark ${pct(r.returns.benchmark_cagr)}`, FORMULAS.cagr),
    tile("Volatility", pct(r.risk.volatility), `benchmark ${pct(r.risk.benchmark_volatility)}`, FORMULAS.vol),
    tile("Sharpe ratio", num(Q.sharpe), `95% CI ${num(Q.sharpe_ci95[0])} to ${num(Q.sharpe_ci95[1])}`, FORMULAS.sharpe),
    tile("Sortino ratio", num(Q.sortino), null, FORMULAS.sortino),
    tile("Beta", num(C.beta), `95% CI ${num(C.beta_ci95[0])} to ${num(C.beta_ci95[1])}`, FORMULAS.beta),
    tile("Alpha (Jensen, a year)", pct(C.alpha_annualised), `t = ${num(C.alpha_t)}`, FORMULAS.alpha),
    tile("M² alpha", pct(Q.m2_alpha), `M² ${pct(Q.m2)}`, FORMULAS.m2),
    tile("Treynor", pct(Q.treynor), null, FORMULAS.treynor),
    tile("Information ratio", num(Q.information_ratio), `TE ${pct(r.risk.tracking_error)}`, FORMULAS.ir),
    tile("Max drawdown", pct(r.risk.max_drawdown.max_drawdown), `Calmar ${num(Q.calmar)}`, FORMULAS.mdd));
}
function factorCard(f) {
  if (!f) return null;
  if (f.error) return card("Factor model", null, h("p", { class: "muted" }, f.error));
  return card(`Factor model (${f.model.toUpperCase()})`, `${f.source}. ${f.start} → ${f.end}, ${f.n} periods. ${f.warning || ""}`,
    table(["Loading", "Beta", "t-stat", "p-value"], [["Alpha (a year)", pct(f.alpha_annualised, 2), num(f.alpha_t), num(f.alpha_p_value, 3)],
      ...Object.entries(f.loadings).map(([k, v]) => [k, num(v.beta), num(v.t), num(v.p, 3)]), ["R² (adjusted)", `${num(f.r_squared)} (${num(f.adj_r_squared)})`, "", ""]]));
}
function calendarCard(cy, a, b) {
  const years = Object.keys(cy[a]);
  return card("Calendar-year returns", null, chartBox((d) => barChart(d, years, [{ name: a === "asset" ? "Asset" : "Portfolio", values: years.map((y) => cy[a][y]), slot: 0 }, { name: "Benchmark", values: years.map((y) => cy[b][y] ?? null), slot: 1 }], { horizontal: false })));
}

// ---------- Security analyzer ----------
const RUNNERS = {};
RUNNERS.analyzer = async (v, out) => {
  const r = await api("security", { ticker: v.ticker, benchmark: v.benchmark, start: v.start, end: v.end, freq: v.freq, risk_free: v.risk_free, factors: v.factors });
  const name = `${r.ticker}${r.name ? " · " + r.name : ""}`;
  const ch = r.charts;
  put(out, 
    h("h3", {}, `${name} vs ${r.benchmark}`), h("p", { class: "sub" }, `${r.start} → ${r.end} · ${r.n_periods} ${{ M: "monthly", W: "weekly", D: "daily" }[r.frequency]} periods · ${r.instrument_type || ""} ${r.currency || ""}. Hover a tile for its formula.`),
    warnings(r.warnings), headline(r),
    card("Growth of $10,000", "Total return, dividends reinvested.", chartBox((d) => lineChart(d, [{ name: r.ticker, ...ch.growth.asset, slot: 0 }, { name: r.benchmark, ...ch.growth.benchmark, slot: 1 }], { yFormat: fmt.money }))),
    h("div", { class: "grid2" },
      card("Drawdown", "Fall from the previous peak.", chartBox((d) => lineChart(d, [{ name: r.ticker, ...ch.drawdown.asset, slot: 0 }, { name: r.benchmark, ...ch.drawdown.benchmark, slot: 1 }], { area: false, zeroLine: true }))),
      card("CAPM regression", `Excess returns per period. Beta ${num(r.capm.beta)}, alpha ${pct(r.capm.alpha_annualised)} a year, R² ${num(r.capm.r_squared)}.`, chartBox((d) => {
        const xs = ch.scatter.x, ys = ch.scatter.y, a = r.capm.alpha_annualised / r.periods_per_year, b = r.capm.beta;
        const lo = Math.min(...xs), hi = Math.max(...xs);
        scatter(d, { points: xs.map((x, i) => ({ x, y: ys[i] })), curve: Object.assign([{ x: lo, y: a + b * lo }, { x: hi, y: a + b * hi }], { slot: 1 }), xLabel: `${r.benchmark} excess`, yLabel: `${r.ticker} excess`, height: 260 });
      }))),
    r.rolling ? h("div", { class: "grid2" },
      card(`Rolling beta (${r.rolling.window} periods)`, null, chartBox((d) => lineChart(d, [{ name: "Beta", ...r.rolling.beta, slot: 0 }], { yFormat: (x) => num(x) }))),
      card(`Rolling Sharpe (${r.rolling.window} periods)`, null, chartBox((d) => lineChart(d, [{ name: "Sharpe", ...r.rolling.sharpe, slot: 0 }], { yFormat: (x) => num(x), zeroLine: true })))) : null,
    calendarCard(r.calendar_years, "asset", "benchmark"),
    factorCard(r.factors), metricTable(r), checks(r.checks), provenance(r.provenance));
};

// ---------- Compare ----------
RUNNERS.compare = async (v, out) => {
  const r = await api("compare", { tickers: v.tickers.toUpperCase(), benchmark: v.benchmark, start: v.start, end: v.end, freq: v.freq });
  const series = Object.entries(r.growth).slice(0, 8).map(([t, s], i) => ({ name: t, ...s, slot: i }));
  put(out, 
    r.errors.length ? h("div", { class: "alert err" }, r.errors.map((e) => `${e.ticker}: ${e.error}`).join(" · ")) : null,
    card(`Compared against ${r.benchmark}`, r.note, table(["Ticker", "Window", "CAGR", "Volatility", "Max DD", "Sharpe", "Sortino", "Treynor", "Info ratio", "M² alpha", "Beta", "Alpha", "Alpha t", "R²"],
      r.rows.map((x) => [x.ticker, `${x.start} → ${x.end}`, pct(x.cagr), pct(x.volatility), pct(x.max_drawdown), num(x.sharpe), num(x.sortino), pct(x.treynor), num(x.information_ratio), pct(x.m2_alpha), num(x.beta), pct(x.alpha), num(x.alpha_t), num(x.r_squared)]))),
    card("Growth of $10,000", Object.keys(r.growth).length > 8 ? "Showing the first 8 tickers; the table has all of them." : null, chartBox((d) => lineChart(d, series, { yFormat: fmt.money }))),
    r.rows.length > 1 ? card("Sharpe ratio", null, chartBox((d) => barChart(d, r.rows.map((x) => x.ticker), [{ name: "Sharpe", values: r.rows.map((x) => x.sharpe), slot: 0 }], { format: (x) => num(x) }))) : null);
};

// ---------- Portfolio builder ----------
let mode = store.get("mode", "weights");
const DEFAULT_HOLDINGS = [["AAPL", 25, "Equity"], ["MSFT", 25, "Equity"], ["AGG", 30, "Bonds"], ["GLD", 10, "Gold"], ["CASH", 10, "Cash"]];
function holdingRow([t, w, s] = ["", "", ""]) {
  const tr = h("tr", {}, h("td", {}, h("input", { class: "ticker", value: t, "aria-label": "ticker" })), h("td", {}, h("input", { type: "number", value: w, step: "0.5", "aria-label": "weight %" })),
    h("td", {}, h("input", { value: s, "aria-label": "segment", placeholder: "e.g. Equity" })), h("td", {}, h("button", { class: "ghost", title: "remove", onclick: () => { tr.remove(); saveHoldings(); } }, "✕")));
  tr.querySelectorAll("input").forEach((i) => i.addEventListener("input", saveHoldings));
  return tr;
}
function readHoldings() { return [...$("#holdings").children].map((tr) => [...tr.querySelectorAll("input")].map((i) => i.value.trim())).filter((r) => r[0]); }
function saveHoldings() {
  const rows = readHoldings(); store.set("holdings", rows);
  const sum = rows.reduce((a, r) => a + (parseFloat(r[1]) || 0), 0);
  $("#weight-sum").textContent = `Weights sum to ${sum.toFixed(1)}%` + (Math.abs(sum - 100) > 0.01 ? " (they will be scaled to 100%)" : "");
}
$("#holdings").append(...store.get("holdings", DEFAULT_HOLDINGS).map(holdingRow)); saveHoldings();
$("#add-row").addEventListener("click", () => $("#holdings").append(holdingRow()));
$("#tx-csv").value = store.get("tx", $("#tx-csv").value);
$("#tx-csv").addEventListener("input", () => store.set("tx", $("#tx-csv").value));
$("#tx-file").addEventListener("change", async (e) => { const f = e.target.files[0]; if (f) { $("#tx-csv").value = await f.text(); store.set("tx", $("#tx-csv").value); } });
function setMode(m) { mode = m; store.set("mode", m); $("#mode").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.mode === m)); $("#weights-editor").classList.toggle("hidden", m !== "weights"); $("#tx-editor").classList.toggle("hidden", m !== "transactions"); $("[name=rebalance]").closest("label").classList.toggle("hidden", m !== "weights"); }
$("#mode").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode))); setMode(mode);

function holdingsSpec() {
  const rows = readHoldings();
  const segs = {}; rows.forEach((r) => { if (r[2]) segs[r[2]] = true; });
  return { holdings: rows.map((r) => ({ ticker: r[0].toUpperCase(), weight: (parseFloat(r[1]) || 0) / 100, segment: r[2] || null })), segments: Object.keys(segs) };
}
let lastPortfolio = null;
RUNNERS.portfolio = async (v, out) => {
  const spec = { benchmark: v.benchmark, start: v.start, end: v.end, freq: v.freq, rebalance: v.rebalance, cost_bps: parseFloat(v.cost_bps) || 0, factors: "ff3", mode };
  if (v.stress_proxy) spec.stress = { proxy_shocks: [{ proxy: v.stress_proxy.toUpperCase(), shock: (parseFloat(v.stress_shock) || -10) / 100 }] };
  if (mode === "transactions") {
    const p = await api("transactions/parse", { csv: $("#tx-csv").value });
    if (p.errors.length) throw new Error(p.errors.join("; "));
    spec.transactions = p.transactions;
  } else {
    const hs = holdingsSpec(); spec.holdings = hs.holdings;
    const segWeights = {}; hs.holdings.forEach((x) => { if (x.segment) segWeights[x.segment] = (segWeights[x.segment] || 0) + x.weight; });
    const proxies = store.get("seg-proxies", { Equity: "SPY", Bonds: "AGG", Gold: "GLD", Cash: "BIL" }), bw = store.get("seg-bench", {});
    if (hs.segments.length && hs.segments.every((s) => proxies[s])) spec.attribution = { segments: Object.fromEntries(hs.segments.map((s) => [s, { weight: bw[s] != null && bw[s] !== "" ? parseFloat(bw[s]) / 100 : segWeights[s], proxy: proxies[s] }])) };
  }
  const r = await api("portfolio", spec);
  lastPortfolio = r;
  renderPortfolio(r, out);
};
function renderPortfolio(r, out) {
  const o = r.overall, tabs = ["Overview", "Risk", "Diversification", "Attribution", "Stress", "Factors", "Data & checks"];
  const panes = {};
  const c = r.construction;
  panes.Overview = [headline(o),
    c.twr_total != null ? h("div", { class: "tiles", style: "margin-top:10px" }, tile("Time-weighted return", pct(c.twr_total), "judges the investments"), tile("Money-weighted (IRR, a year)", pct(c.mwr_annualised), "what the investor earned"), tile("End value", fmt.money(c.end_value), `net contributions ${fmt.money(c.net_contributions)}`))
      : h("p", { class: "muted" }, `Rebalanced ${c.rebalance}: ${c.rebalances} times, turnover ${pct(c.annual_turnover)} a year.`),
    card("Growth of $10,000", null, chartBox((d) => lineChart(d, [{ name: "Portfolio", ...r.charts.growth.portfolio, slot: 0 }, { name: r.benchmark, ...r.charts.growth.benchmark, slot: 1 }], { yFormat: fmt.money }))),
    card("Drawdown", null, chartBox((d) => lineChart(d, [{ name: "Portfolio", ...r.charts.drawdown.portfolio, slot: 0 }, { name: r.benchmark, ...r.charts.drawdown.benchmark, slot: 1 }], { zeroLine: true }))),
    card("Holdings", "Each holding over the same window. Contribution = its share of the portfolio's total return (Carino-linked).",
      table(["Ticker", "Weight now", "Target", "CAGR", "Volatility", "Sharpe", "Beta", "Alpha", "Max DD", "Contribution", "Data"],
        [...r.holdings.map((x) => x.error ? [x.ticker, x.error] : [x.ticker, pct(x.current_weight), pct(x.target_weight), pct(x.cagr), pct(x.volatility), num(x.sharpe), num(x.beta), pct(x.alpha), pct(x.max_drawdown), pct(r.contributions.by_holding[x.ticker]), `${x.data_status} (${num(x.confidence)})`]),
          ...["CASH", "TRADING_COSTS", "FEES_AND_EXECUTION"].filter((k) => k in r.contributions.by_holding).map((k) => [k, k === "CASH" ? pct(r.current_weights.CASH) : "", "", "", "", "", "", "", "", pct(r.contributions.by_holding[k]), ""])])),
    calendarCard(r.calendar_years, "portfolio", "benchmark"), metricTable(o)];
  const rk = r.risk, hs = rk.holdings;
  panes.Risk = [h("div", { class: "tiles" }, tile("Portfolio volatility", pct(rk.portfolio_volatility)), tile("Parametric VaR 95% (a year)", pct(-rk.parametric_var95_annual)), tile("Beta from holdings", num(rk.portfolio_beta_from_holdings)), tile("Cash weight", pct(rk.cash_weight))),
    card("Share of capital vs share of risk", `${rk.weights_basis}; covariance: ${rk.covariance.method}, ${rk.covariance.observations} periods. A holding whose risk share is far above its weight dominates the portfolio.`,
      chartBox((d) => barChart(d, hs.map((x) => x.ticker), [{ name: "% of capital", values: hs.map((x) => x.weight), slot: 0 }, { name: "% of risk", values: hs.map((x) => x.pct_of_risk), slot: 1 }]))),
    card("Risk decomposition", "Component contributions add up exactly to portfolio volatility (Euler).",
      table(["Ticker", "Weight", "Volatility", "Marginal contribution", "Contribution to vol", "% of risk", "Contribution to VaR", "Beta", "Contribution to beta"],
        hs.map((x) => [x.ticker, pct(x.weight), pct(x.volatility), pct(x.marginal_contribution), pct(x.contribution_to_vol, 2), pct(x.pct_of_risk), pct(x.contribution_to_var95, 2), num(x.beta), num(x.contribution_to_beta)]))),
    r.drawdown_attribution?.max_drawdown?.peak ? card(`What drove the worst drawdown (${pct(r.drawdown_attribution.max_drawdown.max_drawdown)}, ${r.drawdown_attribution.max_drawdown.peak} → ${r.drawdown_attribution.max_drawdown.trough})`, null,
      chartBox((d) => { const e = Object.entries(r.drawdown_attribution.by_holding).sort((a, b) => a[1] - b[1]); barChart(d, e.map((x) => x[0]), [{ name: "Contribution", values: e.map((x) => x[1]), slot: 0 }]); })) : null];
  const dv = r.diversification;
  panes.Diversification = [h("div", { class: "tiles" }, tile("Diversification ratio", num(dv.diversification_ratio), "Σ wσ / σ_portfolio; higher is better"), tile("Effective holdings", num(dv.effective_n_holdings, 1), "1 / Σ w²"),
    tile("Effective independent bets", num(dv.effective_number_of_bets, 1), "Meucci, from principal components"), tile("Average correlation", num(dv.average_pairwise_correlation)), tile("Top holding", pct(dv.top_weight))),
    dv.correlation_matrix ? card("Correlation matrix", "Red = positively correlated (diversifies little), grey = near zero, blue = negatively correlated (hedges).", chartBox((d) => heatmap(d, dv.correlation_matrix.tickers, dv.correlation_matrix.values))) : null];
  const a = r.attribution;
  panes.Attribution = [a && !a.error ? [h("div", { class: "tiles" }, tile("Active return", pct(a.active_return)), tile("Allocation", pct(a.allocation)), tile("Selection", pct(a.selection)), tile("Interaction", pct(a.interaction))),
    card("Brinson-Fachler by segment", a.note, chartBox((d) => barChart(d, a.by_segment.map((x) => x.segment), [{ name: "Allocation", values: a.by_segment.map((x) => x.allocation), slot: 0 }, { name: "Selection", values: a.by_segment.map((x) => x.selection), slot: 1 }, { name: "Interaction", values: a.by_segment.map((x) => x.interaction), slot: 2 }])))]
    : h("div", { class: "alert" }, a?.error || "Give every holding a segment (Portfolio → Segment column). The benchmark for each segment uses a proxy ETF, set in Data & settings."),
    segmentProxyEditor()];
  const st = r.stress;
  panes.Stress = [card("Historical scenarios", "Today's weights held through each window. Holdings without data then are proxied by beta × benchmark (marked).",
    chartBox((d) => barChart(d, st.historical.map((x) => x.scenario), [{ name: "Portfolio", values: st.historical.map((x) => x.portfolio_return), slot: 0 }, { name: r.benchmark, values: st.historical.map((x) => x.benchmark_return), slot: 1 }])),
    table(["Scenario", "Window", "Portfolio", "Benchmark", "Worst contributors", "Proxied"], st.historical.map((x) => [x.scenario, `${x.start} → ${x.end}`, pct(x.portfolio_return), pct(x.benchmark_return), x.worst_contributors.map((w) => `${w.ticker} ${pct(w.contribution)}`).join(", "), x.proxied.join(", ")]))),
    card("Hypothetical shocks", "Market shocks pass through each holding's beta; proxy shocks through its 3-year sensitivity to the proxy.", table(["Scenario", "Portfolio impact"], st.hypothetical.map((x) => [x.scenario, pct(x.portfolio_return)])))];
  panes.Factors = [factorCard(r.factors) || h("p", { class: "muted" }, "No factor model.")];
  panes["Data & checks"] = [warnings(r.warnings), checks(r.checks), provenance(r.provenance)];
  const bar = h("div", { class: "tabs" }), body = h("div");
  const pick = (t) => { bar.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.textContent === t)); body.replaceChildren(...[panes[t]].flat(2).filter(Boolean)); store.set("ptab", t); };
  tabs.forEach((t) => bar.append(h("button", { onclick: () => pick(t) }, t)));
  put(out, warnings(r.warnings.filter((w) => !/statistically/.test(w))), bar, body);
  pick(tabs.includes(store.get("ptab")) ? store.get("ptab") : "Overview");
}
function segmentProxyEditor() {
  const proxies = store.get("seg-proxies", { Equity: "SPY", Bonds: "AGG", Gold: "GLD", Cash: "BIL" });
  const segs = [...new Set(readHoldings().map((r) => r[2]).filter(Boolean))];
  const bw = store.get("seg-bench", {});
  const rows = segs.map((s) => [s, h("input", { class: "ticker", value: proxies[s] || "", onchange: (e) => { proxies[s] = e.target.value.toUpperCase(); store.set("seg-proxies", proxies); } }),
    h("input", { type: "number", value: bw[s] ?? "", placeholder: "target", step: "1", onchange: (e) => { bw[s] = e.target.value; store.set("seg-bench", bw); } })]);
  return card("Attribution benchmark", "Each segment is invested in its proxy at the benchmark weight (blank = the portfolio's target weight for that segment, so allocation only measures drift). Re-run after editing.", table(["Segment", "Proxy ticker", "Benchmark weight %"], rows));
}

// ---------- Optimizer ----------
function viewRow(v = { type: "relative", a: "MSFT", b: "AAPL", ret: 3, conf: 60 }) {
  const type = h("select", {}, h("option", { value: "absolute" }, "Absolute"), h("option", { value: "relative" }, "Relative")); type.value = v.type;
  const b = h("input", { class: "ticker", value: v.b || "" });
  const conf = h("input", { type: "range", min: 5, max: 95, value: v.conf }), confLab = h("span", { class: "muted" }, ` ${v.conf}%`);
  conf.addEventListener("input", () => { confLab.textContent = ` ${conf.value}%`; saveViews(); });
  const tr = h("tr", {}, h("td", {}, type), h("td", {}, h("input", { class: "ticker", value: v.a })), h("td", {}, b), h("td", {}, h("input", { type: "number", value: v.ret, step: "0.5" })), h("td", {}, conf, confLab), h("td", {}, h("button", { class: "ghost", onclick: () => { tr.remove(); saveViews(); } }, "✕")));
  const sync = () => { b.disabled = type.value === "absolute"; saveViews(); };
  type.addEventListener("change", sync); tr.querySelectorAll("input").forEach((i) => i.addEventListener("change", saveViews)); b.disabled = type.value === "absolute";
  return tr;
}
function readViews() { return [...$("#views").children].map((tr) => { const [t] = tr.querySelectorAll("select"); const i = tr.querySelectorAll("input"); return { type: t.value, a: i[0].value.toUpperCase(), b: i[1].value.toUpperCase(), ret: parseFloat(i[2].value), conf: parseInt(i[3].value) }; }).filter((v) => v.a); }
function saveViews() { store.set("views", readViews()); }
$("#views").append(...store.get("views", [{ type: "relative", a: "MSFT", b: "AAPL", ret: 3, conf: 60 }, { type: "absolute", a: "GLD", b: "", ret: 6, conf: 40 }]).map(viewRow));
$("#add-view").addEventListener("click", () => $("#views").append(viewRow({ type: "absolute", a: "", b: "", ret: 8, conf: 50 })));
RUNNERS.optimizer = async (v, out) => {
  const hs = holdingsSpec();
  const views = readViews().map((x) => x.type === "absolute" ? { type: "absolute", asset: x.a, return: x.ret / 100, confidence: x.conf / 100 } : { type: "relative", long: x.a, short: x.b, return: x.ret / 100, confidence: x.conf / 100 });
  const cur = lastPortfolio && lastPortfolio.mode === "weights" ? lastPortfolio.current_weights : null;
  const r = await api("optimize", { holdings: hs.holdings, current_weights: cur, start: v.start, end: v.end, views, expected_returns: v.expected_returns, prior: v.prior,
    market_risk_premium: (parseFloat(v.mrp) || 5) / 100, max_weight: (parseFloat(v.max_weight) || 100) / 100, objective: v.objective });
  const rec = r[r.recommended];
  put(out, warnings(r.warnings),
    h("div", { class: "tiles" }, tile("Current: expected return", pct(r.current.expected_return), `vol ${pct(r.current.volatility)} · Sharpe ${num(r.current.sharpe)}`),
      tile(`${r.recommended === "max_sharpe" ? "Max-Sharpe" : "Max-utility"}: expected return`, pct(rec.expected_return), `vol ${pct(rec.volatility)} · Sharpe ${num(rec.sharpe)}`),
      tile("Min-variance volatility", pct(r.min_variance.volatility)), tile("Risk aversion δ", num(r.delta), `premium ${pct(r.market_risk_premium)} / benchmark variance`), tile("Turnover to target", pct(r.trades.turnover), `est. cost ${pct(r.trades.estimated_cost, 2)}`)),
    card("Efficient frontier", `Expected returns: ${r.expected_returns_source.replace("_", "-")}; covariance: ${r.covariance.method}. Window ${r.window.start} → ${r.window.end}.`,
      chartBox((d) => scatter(d, { curve: Object.assign(r.frontier.map((p) => ({ x: p.volatility, y: p.expected_return })), { slot: 0 }),
        markers: [{ x: r.current.volatility, y: r.current.expected_return, name: "Current", slot: 1 }, { x: rec.volatility, y: rec.expected_return, name: "Recommended", slot: 2 }, { x: r.min_variance.volatility, y: r.min_variance.expected_return, name: "Min variance", slot: 0 }],
        xLabel: "Volatility", yLabel: "Expected return" }))),
    r.black_litterman.views.length ? card("Your views vs the market", "Prior = returns implied by the prior weights (reverse optimisation). The posterior blends the two by your confidence.",
      table(["View", "Confidence", "Market-implied", "Your view", "Posterior"], r.black_litterman.views.map((x) => [x.view, pct(x.confidence, 0), pct(x.prior_implied), pct(x.view_value), pct(x.posterior)]))) : null,
    card("Expected returns and weights by asset", null, table(["Ticker", "Beta", "Volatility", "Historical", "CAPM", "Implied by current", "BL prior", "BL posterior", "Current", "Recommended"],
      r.assets.map((x) => [x.ticker, num(x.beta), pct(x.volatility), pct(x.historical_return), pct(x.capm_return), pct(x.implied_by_current_weights), pct(x.bl_prior), pct(x.bl_posterior), pct(x.current_weight), pct(x.recommended_weight)])),
      chartBox((d) => barChart(d, r.assets.map((x) => x.ticker), [{ name: "Current", values: r.assets.map((x) => x.current_weight), slot: 0 }, { name: "Recommended", values: r.assets.map((x) => x.recommended_weight), slot: 1 }]))),
    card("Trade list", "To move from current to recommended weights (risky holdings only).", table(["Action", "Ticker", "Current", "Target", "Change"], r.trades.trades.map((x) => [x.action, x.ticker, pct(x.current), pct(x.target), pct(x.change)]))));
};

// ---------- Settings ----------
async function renderSettings() {
  const box = $("#settings-out");
  try {
    const s = await api("settings");
    const keyInput = h("input", { type: "password", placeholder: "paste Tiingo API key", style: "width:280px" });
    box.replaceChildren(
      h("h4", {}, "Sources"),
      table(["Source", "Used for", "Status"], [["Yahoo Finance (chart endpoint)", "Prices, dividends, splits (primary). Unofficial: personal research only", "active"],
        ["Tiingo", "Second price source for reconciliation", s.keys.TIINGO_API_KEY ? "key saved" : "no key"],
        ["FRED", "Risk-free rate (DTB3, DGS1MO)", "active"], ["Ken French Data Library", "Fama-French factors and RF", "active"], ["Your CSV files", "CLI: CsvSource for licensed data (CRSP, FactSet exports)", "available"]]),
      h("h4", { style: "margin-top:16px" }, "Tiingo key"),
      h("div", { class: "row-actions" }, keyInput, h("button", { class: "primary", onclick: async () => { await api("settings/key", { name: "TIINGO_API_KEY", value: keyInput.value }); keyInput.value = ""; renderSettings(); } }, "Save"),
        h("button", { class: "ghost", onclick: async () => { await api("settings/key", { name: "TIINGO_API_KEY", value: "" }); renderSettings(); } }, "Remove")),
      h("p", { class: "muted" }, `Cache folder: ${s.cache_dir}. Prices refresh after 12 hours; the app works offline from the cache.`),
      h("p", { class: "muted" }, "Data licences: don't redistribute Yahoo, CRSP or FactSet data. Each user brings their own keys."));
  } catch (e) { box.replaceChildren(h("div", { class: "alert err" }, e.message)); }
}

api("health").then((x) => ($("#foot").textContent = `v${x.version} · sources: ${x.sources.join(", ")}`)).catch(() => {});
show(store.get("view", "analyzer"));
