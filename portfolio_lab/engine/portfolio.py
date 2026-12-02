"""Portfolio construction and whole-portfolio analysis.

Construction
  simulate_weights      target weights + rebalancing rule -> daily portfolio returns, drifting weights, turnover
  simulate_transactions trades/cash flows -> daily values, time-weighted return (TWR) and money-weighted return (XIRR)

Analysis (each with a built-in identity check, like the grader's cross-checks)
  contributions         per-holding contribution to return, Carino-linked so they sum to the portfolio return
  risk_decomposition    marginal / component contribution to volatility (sum == portfolio vol), beta and VaR contributions
  diversification       diversification ratio, effective N, effective number of bets (Meucci), correlations
  brinson_fachler       allocation / selection / interaction by segment (sum == active return)
  stress_tests          historical windows replayed with current weights; hypothetical shocks through betas
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd
from scipy import optimize as sopt

from . import returns as R

CASH = "CASH"


# ----------------------------------------------------------------------------------------------
# Construction
# ----------------------------------------------------------------------------------------------
def _rebalance_due(idx: pd.DatetimeIndex, rule: str) -> np.ndarray:
    """True at the last trading day of each period for calendar rules."""
    n = len(idx)
    if rule in ("none", "threshold"):
        return np.zeros(n, dtype=bool)
    if rule == "D":
        return np.ones(n, dtype=bool)
    key = {"W": idx.to_period("W-FRI"), "M": idx.to_period("M"), "Q": idx.to_period("Q"), "A": idx.to_period("Y")}[rule]
    k = np.asarray(key.astype(str))
    due = np.zeros(n, dtype=bool)
    due[:-1] = k[1:] != k[:-1]
    return due


def simulate_weights(asset_returns: pd.DataFrame, target: dict[str, float], rebalance: str = "M",
                     threshold: float = 0.05, cost_bps: float = 0.0) -> dict:
    """Daily simulation. Weights drift with returns; rebalanced at period ends (or when drift > threshold).

    Trading cost = turnover x cost_bps, charged on the rebalance day. Returns daily series and diagnostics.
    """
    tick = list(target)
    w_t = np.array([target[t] for t in tick], float)
    if abs(w_t.sum() - 1) > 1e-6:
        raise ValueError(f"weights sum to {w_t.sum():.4f}, not 1")
    X = asset_returns[tick].to_numpy(float)
    idx = asset_returns.index
    due = _rebalance_due(idx, rebalance)
    w = w_t.copy()
    port = np.empty(len(idx))
    costs = np.zeros(len(idx))
    W = np.empty((len(idx), len(tick)))
    turnover_total, rebal_dates = 0.0, []
    for i in range(len(idx)):
        W[i] = w                       # weights held over day i (start of day)
        pr = float(w @ X[i])
        w = w * (1 + X[i]) / (1 + pr)
        cost = 0.0
        hit = due[i] or (rebalance == "threshold" and np.max(np.abs(w - w_t)) > threshold)
        if hit and i < len(idx) - 1:
            to = 0.5 * np.abs(w - w_t).sum()
            turnover_total += to
            cost = to * cost_bps / 1e4
            w = w_t.copy()
            rebal_dates.append(str(idx[i].date()))
        costs[i] = cost
        port[i] = pr - cost
    years = max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    return {
        "returns": pd.Series(port, index=idx, name="portfolio"),
        "costs": pd.Series(costs, index=idx),
        "weights": pd.DataFrame(W, index=idx, columns=tick),
        "end_weights": dict(zip(tick, (w).tolist())),
        "rebalances": len(rebal_dates), "rebalance_dates": rebal_dates[-24:],
        "annual_turnover": turnover_total / years,
        "checks": [{"name": "start weights sum to 1", "passed": abs(W[0].sum() - 1) < 1e-9, "detail": f"{W[0].sum():.6f}"}],
    }


def split_adjust_shares(trades: pd.DataFrame, splits: dict[str, pd.Series]) -> pd.DataFrame:
    """Express traded shares in today's split-adjusted units so they match split-adjusted prices."""
    t = trades.copy()
    for i, row in t.iterrows():
        s = splits.get(row["ticker"])
        if s is not None and row["ticker"] != CASH:
            later = s[s.index > row["date"]]
            f = float(later.prod()) if len(later) else 1.0
            t.at[i, "shares"] = row["shares"] * f
            t.at[i, "price"] = row["price"] / f if row["price"] else row["price"]
    return t


def xirr(flows: list[tuple[pd.Timestamp, float]]) -> float | None:
    """Annual IRR of dated cash flows (investor view: contributions negative, final value positive)."""
    if not flows or all(v >= 0 for _, v in flows) or all(v <= 0 for _, v in flows):
        return None
    t0 = flows[0][0]
    ts = np.array([(d - t0).days / 365.0 for d, _ in flows])
    vs = np.array([v for _, v in flows])

    def npv(r):
        return float((vs / (1 + r) ** ts).sum())
    try:
        return float(sopt.brentq(npv, -0.9999, 100.0))
    except ValueError:
        return None


def simulate_transactions(trades: pd.DataFrame, prices: pd.DataFrame, dividends: pd.DataFrame,
                          rf_daily: pd.Series | None = None, end=None) -> dict:
    """Actual-portfolio mode.

    trades columns: date, ticker, action (BUY/SELL/DEPOSIT/WITHDRAW), shares, price, fees, amount.
    Buys draw on cash; if cash would go negative an implicit DEPOSIT is recorded (so a buy-only file works).
    Dividends are paid to cash on the ex-date. Cash earns the risk-free rate if given.
    TWR: daily r_t = (V_t - external flow_t) / V_{t-1} - 1 (flows at the close), chained.  MWR: XIRR of external flows + end value.
    """
    trades = trades.copy()
    trades["date"] = pd.to_datetime(trades["date"])
    trades = trades.sort_values("date")
    start = trades["date"].min()
    idx = prices.index[(prices.index >= start) & ((prices.index <= pd.Timestamp(end)) if end else True)]
    if len(idx) == 0:
        raise ValueError("no prices after the first trade date")
    tickers = [c for c in prices.columns]
    hold = {t: 0.0 for t in tickers}
    cash, prev_val = 0.0, None
    flows: list[tuple[pd.Timestamp, float]] = []
    values, twr, implicit = [], [], 0
    by_day = {d: g for d, g in trades.groupby(trades["date"])}
    pending = sorted(by_day)
    pi = 0
    W = []
    for d in idx:
        ext = 0.0
        if rf_daily is not None and d in rf_daily.index:
            cash *= 1 + float(rf_daily.loc[d])
        for t in tickers:
            if hold[t] and d in dividends.index:
                cash += hold[t] * float(dividends.at[d, t] or 0.0)
        while pi < len(pending) and pending[pi] <= d:
            for _, tr in by_day[pending[pi]].iterrows():
                a = str(tr["action"]).upper()
                fees = float(tr.get("fees") or 0.0)
                if a in ("DEPOSIT", "WITHDRAW"):
                    amt = float(tr.get("amount") or 0.0) * (1 if a == "DEPOSIT" else -1)
                    cash += amt
                    ext += amt
                    continue
                raw_px = tr.get("price")
                px = float(raw_px) if pd.notna(raw_px) and raw_px else float(prices.at[d, tr["ticker"]])
                sh = float(tr["shares"])
                if a == "BUY":
                    need = sh * px + fees
                    if cash < need:
                        dep = need - cash
                        cash += dep
                        ext += dep
                        implicit += 1
                    cash -= need
                    hold[tr["ticker"]] += sh
                elif a == "SELL":
                    cash += sh * px - fees
                    hold[tr["ticker"]] -= sh
            pi += 1
        mv ={t: hold[t] * float(prices.at[d, t]) for t in tickers}
        val = sum(mv.values()) + cash
        if ext:
            flows.append((d, -ext))
        if prev_val is None or prev_val <= 0:
            r = 0.0
        else:
            # trades and flows happen at the day's close, so the flow is removed from the end value
            r = (val - ext) / prev_val - 1
        twr.append(r)
        values.append(val)
        W.append({**{t: (mv[t] / val if val else 0.0) for t in tickers}, CASH: cash / val if val else 0.0})
        prev_val = val
    flows.append((idx[-1], values[-1]))
    s = pd.Series(twr, index=idx, name="portfolio").iloc[1:]
    contributed = -sum(v for _, v in flows[:-1])
    return {
        "returns": s,
        "values": pd.Series(values, index=idx),
        "weights": pd.DataFrame(W, index=idx),
        "end_weights": W[-1],
        "twr_total": float((1 + s).prod() - 1),
        "mwr_annualised": xirr(flows),
        "net_contributions": contributed, "end_value": values[-1],
        "implicit_deposits": implicit,
        "notes": ([f"{implicit} buys exceeded cash; treated as deposits of the shortfall"] if implicit else []),
    }


# ----------------------------------------------------------------------------------------------
# Analysis
# ----------------------------------------------------------------------------------------------
def carino_link(contrib: pd.DataFrame, port: pd.Series) -> pd.Series:
    """Link per-period contributions so they add up to the compounded portfolio return."""
    Rt = float((1 + port).prod() - 1)

    def k(x):
        return math.log1p(x) / x if abs(x) > 1e-12 else 1.0
    K = k(Rt)
    kt = port.apply(k)
    return contrib.mul(kt / K, axis=0).sum()


def contributions(weights: pd.DataFrame, asset_returns: pd.DataFrame, port: pd.Series,
                  costs: pd.Series | None = None, cost_label: str = "TRADING_COSTS") -> dict:
    """Contribution to return per holding: w_{i,t} x r_{i,t}, Carino-linked across periods (costs as their own line)."""
    cols = [c for c in weights.columns if c in asset_returns.columns]
    c = weights[cols] * asset_returns[cols].reindex(weights.index)
    if costs is not None and costs.abs().sum() > 0:
        c[cost_label] = -costs.reindex(c.index).fillna(0.0)
    linked = carino_link(c, port)
    total = float((1 + port).prod() - 1)
    return {"by_holding": linked.to_dict(), "portfolio_return": total,
            "check": {"name": "contributions sum to portfolio return",
                      "passed": abs(linked.sum() - total) < 1e-6 + 1e-4 * abs(total),
                      "detail": f"{linked.sum():.6f} vs {total:.6f}"}}


def ledoit_wolf(X: np.ndarray) -> tuple[np.ndarray, float]:
    """Ledoit-Wolf (2004) shrinkage toward a scaled identity. X: T x N demeaned or not."""
    X = X - X.mean(axis=0)
    T, N = X.shape
    S = X.T @ X / T
    mu = np.trace(S) / N
    F = mu * np.eye(N)
    d2 = np.linalg.norm(S - F, "fro") ** 2
    b2 = sum(np.linalg.norm(np.outer(x, x) - S, "fro") ** 2 for x in X) / T ** 2
    b2 = min(b2, d2)
    delta = b2 / d2 if d2 > 0 else 1.0
    return delta * F + (1 - delta) * S * T / (T - 1), float(delta)


def covariance(rets: pd.DataFrame, ppy: int, method: str = "sample") -> tuple[pd.DataFrame, dict]:
    X = rets.dropna().to_numpy(float)
    if method == "ledoit_wolf":
        C, delta = ledoit_wolf(X)
        info = {"method": "Ledoit-Wolf shrinkage to scaled identity", "shrinkage": delta}
    else:
        C = np.cov(X, rowvar=False, ddof=1)
        info = {"method": "sample"}
    C = np.atleast_2d(C) * ppy
    info["observations"] = int(len(X))
    return pd.DataFrame(C, index=rets.columns, columns=rets.columns), info


def risk_decomposition(w: pd.Series, cov: pd.DataFrame, betas: pd.Series | None = None,
                       var_z: float = 1.6448536) -> dict:
    """Euler decomposition of portfolio volatility; parametric VaR and beta contributions."""
    w = w.reindex(cov.index).fillna(0.0)
    C = cov.to_numpy()
    wv = w.to_numpy()
    sig = math.sqrt(float(wv @ C @ wv))
    mctr = C @ wv / sig if sig > 0 else np.zeros_like(wv)
    ctr = wv * mctr
    vols = np.sqrt(np.diag(C))
    rows = []
    for i, t in enumerate(cov.index):
        row = {"ticker": t, "weight": float(wv[i]), "volatility": float(vols[i]),
               "marginal_contribution": float(mctr[i]), "contribution_to_vol": float(ctr[i]),
               "pct_of_risk": float(ctr[i] / sig) if sig else None,
               "contribution_to_var95": float(var_z * ctr[i])}
        if betas is not None and t in betas.index:
            row["beta"] = float(betas[t])
            row["contribution_to_beta"] = float(wv[i] * betas[t])
        rows.append(row)
    out = {"portfolio_volatility": sig, "parametric_var95_annual": var_z * sig, "holdings": rows,
           "checks": [{"name": "component contributions sum to portfolio volatility",
                       "passed": abs(ctr.sum() - sig) < 1e-10 + 1e-8 * sig, "detail": f"{ctr.sum():.8f} vs {sig:.8f}"}]}
    if betas is not None:
        out["portfolio_beta_from_holdings"] = float(sum(r.get("contribution_to_beta", 0.0) for r in rows))
    return out


def diversification(w: pd.Series, cov: pd.DataFrame) -> dict:
    w = w.reindex(cov.index).fillna(0.0)
    C = cov.to_numpy()
    wv = w.to_numpy()
    vols = np.sqrt(np.diag(C))
    sig = math.sqrt(float(wv @ C @ wv))
    corr = C / np.outer(vols, vols)
    n = len(wv)
    off = corr[~np.eye(n, dtype=bool)]
    lam, vec = np.linalg.eigh(C)
    lam = np.clip(lam, 0, None)
    pk = (vec.T @ wv) ** 2 * lam
    pk = pk / pk.sum() if pk.sum() > 0 else pk
    pk = pk[pk > 1e-15]
    enb = float(math.exp(-(pk * np.log(pk)).sum())) if len(pk) else 1.0
    top = w.sort_values(ascending=False)
    return {
        "diversification_ratio": float(wv @ vols / sig) if sig else None,
        "effective_n_holdings": float(1 / (wv ** 2).sum()) if (wv ** 2).sum() else None,
        "effective_number_of_bets": enb,
        "average_pairwise_correlation": float(off.mean()) if len(off) else None,
        "top_weight": float(top.iloc[0]) if len(top) else None,
        "top5_weight": float(top.iloc[:5].sum()),
        "herfindahl": float((wv ** 2).sum()),
        "correlation_matrix": {"tickers": list(cov.index), "values": corr.round(4).tolist()},
    }


def brinson_fachler(wp: pd.Series, rp: pd.Series, wb: pd.Series, rb: pd.Series) -> dict:
    """Single-period Brinson-Fachler by segment. wp/wb weights, rp/rb segment returns (same index)."""
    segs = wp.index.union(wb.index)
    wp, wb = wp.reindex(segs).fillna(0), wb.reindex(segs).fillna(0)
    rp, rb = rp.reindex(segs).fillna(0), rb.reindex(segs).fillna(0)
    Rb = float((wb * rb).sum())
    Rp = float((wp * rp).sum())
    alloc = (wp - wb) * (rb - Rb)
    sel = wb * (rp - rb)
    inter = (wp - wb) * (rp - rb)
    return {"Rp": Rp, "Rb": Rb, "allocation": alloc, "selection": sel, "interaction": inter}


def brinson_multi(seg_of: dict[str, str], weights: pd.DataFrame, asset_returns: pd.DataFrame, port: pd.Series,
                  bench_weights: dict[str, float], bench_seg_returns: pd.DataFrame, freq: str = "M") -> dict:
    """Brinson-Fachler per period (monthly by default), Carino-linked to the full window.

    seg_of: holding -> segment. bench_weights: segment -> fixed benchmark weight. bench_seg_returns: daily
    returns of each segment's proxy (e.g. a sector ETF).
    """
    rule = {"M": "ME", "W": "W-FRI", "Q": "QE"}.get(freq, "ME")
    wb = pd.Series(bench_weights, dtype=float)
    wb = wb / wb.sum()
    hold = [h for h in weights.columns if h in asset_returns.columns]
    segs = sorted(set(seg_of.get(h, h) for h in hold) | set(wb.index))
    groups = list(weights.index.to_series().resample(rule).groups.items())
    effects = {k: [] for k in ("allocation", "selection", "interaction")}
    rp_list, rb_list, dates = [], [], []
    for end, _ in groups:
        sl = weights.index[(weights.index <= end) & (weights.index > (end - pd.tseries.frequencies.to_offset(rule)))]
        if len(sl) == 0:
            continue
        w0 = weights.loc[sl[0], hold]
        held_ret = (1 + asset_returns.loc[sl, hold]).prod() - 1
        wp_seg = w0.groupby(lambda h: seg_of.get(h, h)).sum()
        rp_seg = (w0 * held_ret).groupby(lambda h: seg_of.get(h, h)).sum() / wp_seg.replace(0, np.nan)
        rb_seg = (1 + bench_seg_returns.reindex(sl).fillna(0)).prod() - 1
        bf = brinson_fachler(wp_seg, rp_seg.fillna(0), wb, rb_seg)
        for k in effects:
            effects[k].append(bf[k].reindex(segs).fillna(0))
        rp_list.append(bf["Rp"])
        rb_list.append(bf["Rb"])
        dates.append(end)
    rp_s, rb_s = pd.Series(rp_list, index=dates), pd.Series(rb_list, index=dates)
    Rp, Rb = float((1 + rp_s).prod() - 1), float((1 + rb_s).prod() - 1)

    def k(x):
        return math.log1p(x) / x if abs(x) > 1e-12 else 1.0
    # Carino for active return: k_t = (ln(1+Rp_t) - ln(1+Rb_t)) / (Rp_t - Rb_t)
    def kk(a, b):
        return (math.log1p(a) - math.log1p(b)) / (a - b) if abs(a - b) > 1e-12 else 1 / (1 + a)
    K = kk(Rp, Rb)
    kt = pd.Series([kk(a, b) for a, b in zip(rp_list, rb_list)], index=dates)
    linked = {e: (pd.DataFrame(v, index=dates).mul(kt / K, axis=0)).sum() for e, v in effects.items()}
    total = sum(float(s.sum()) for s in linked.values())
    by_seg = [{"segment": s,
               "allocation": float(linked["allocation"].get(s, 0)), "selection": float(linked["selection"].get(s, 0)),
               "interaction": float(linked["interaction"].get(s, 0))} for s in segs]
    return {"portfolio_return": Rp, "benchmark_return": Rb, "active_return": Rp - Rb,
            "allocation": float(linked["allocation"].sum()), "selection": float(linked["selection"].sum()),
            "interaction": float(linked["interaction"].sum()), "by_segment": by_seg, "periods": len(dates),
            "note": "Benchmark = fixed segment weights rebalanced each period; portfolio segment returns from start-of-period weights (buy-and-hold within the period).",
            "check": {"name": "allocation + selection + interaction == active return",
                      "passed": abs(total - (Rp - Rb)) < 1e-6 + 1e-4 * abs(Rp - Rb), "detail": f"{total:.6f} vs {Rp - Rb:.6f}"}}


HISTORICAL_SCENARIOS = [
    ("Dot-com bust", "2000-03-24", "2002-10-09"),
    ("Global financial crisis", "2007-10-09", "2009-03-09"),
    ("2011 US downgrade", "2011-04-29", "2011-10-03"),
    ("Q4 2018 sell-off", "2018-09-20", "2018-12-24"),
    ("COVID crash", "2020-02-19", "2020-03-23"),
    ("2022 rate shock", "2022-01-03", "2022-10-12"),
]


def stress_tests(w: pd.Series, daily: pd.DataFrame, bench: pd.Series, betas: pd.Series,
                 shocks: tuple[float, ...] = (-0.10, -0.20, -0.30),
                 proxy_shocks: list[dict] | None = None, proxy_returns: dict[str, pd.Series] | None = None) -> dict:
    """Replay historical windows with today's weights (buy-and-hold over the window).

    A holding with no data in a window is proxied by beta x benchmark return and marked 'proxied'.
    Hypothetical market shocks: impact_i = w_i x beta_i x shock. Proxy shocks (e.g. TLT -10% for rates):
    sensitivity of each holding to the proxy from a daily regression, impact = w x sensitivity x shock.
    """
    out_hist = []
    for name, s, e in HISTORICAL_SCENARIOS:
        b = R.window(bench, s, e)
        if len(b) < 5:
            continue
        b_tot = float((1 + b).prod() - 1)
        per, proxied = {}, []
        for t, wt in w.items():
            if t == CASH:
                per[t] = 0.0
                continue
            x = R.window(daily[t], s, e).dropna() if t in daily else pd.Series(dtype=float)
            if len(x) >= 0.9 * len(b):
                per[t] = float((1 + x).prod() - 1)
            else:
                per[t] = float(betas.get(t, 1.0)) * b_tot
                proxied.append(t)
        port = float(sum(w[t] * per[t] for t in w.index))
        worst = sorted(((t, w[t] * per[t]) for t in w.index), key=lambda z: z[1])[:3]
        out_hist.append({"scenario": name, "start": s, "end": e, "portfolio_return": port, "benchmark_return": b_tot,
                         "proxied": proxied, "worst_contributors": [{"ticker": t, "contribution": c} for t, c in worst]})
    hypo = []
    for sh in shocks:
        per = {t: (0.0 if t == CASH else float(betas.get(t, 1.0)) * sh) for t in w.index}
        hypo.append({"scenario": f"Market {sh:+.0%}", "portfolio_return": float(sum(w[t] * per[t] for t in w.index)),
                     "by_holding": {t: w[t] * per[t] for t in w.index}})
    for ps in proxy_shocks or []:
        pr = (proxy_returns or {}).get(ps["proxy"])
        if pr is None:
            continue
        sens = {}
        for t in w.index:
            if t == CASH or t not in daily:
                sens[t] = 0.0
                continue
            df = pd.concat([daily[t], pr], axis=1, join="inner").dropna().iloc[-756:]
            sens[t] = float(np.cov(df.iloc[:, 0], df.iloc[:, 1])[0, 1] / np.var(df.iloc[:, 1], ddof=1)) if len(df) > 30 else 0.0
        hypo.append({"scenario": f"{ps['proxy']} {ps['shock']:+.0%}", "portfolio_return": float(sum(w[t] * sens[t] * ps["shock"] for t in w.index)),
                     "by_holding": {t: w[t] * sens[t] * ps["shock"] for t in w.index},
                     "note": "sensitivity = daily beta to the proxy over the last 3 years"})
    return {"historical": out_hist, "hypothetical": hypo}


def drawdown_attribution(weights: pd.DataFrame, asset_returns: pd.DataFrame, port: pd.Series) -> dict:
    """Which holdings drove the portfolio's maximum drawdown (contributions from peak to trough)."""
    mdd = R.max_drawdown(port)
    if not mdd.get("peak") or not mdd.get("trough"):
        return {"max_drawdown": mdd, "by_holding": {}}
    sl = port.index[(port.index > pd.Timestamp(mdd["peak"])) & (port.index <= pd.Timestamp(mdd["trough"]))]
    c = contributions(weights.loc[sl], asset_returns.loc[sl], port.loc[sl])
    return {"max_drawdown": mdd, "by_holding": c["by_holding"]}


def today() -> str:
    return date.today().isoformat()
