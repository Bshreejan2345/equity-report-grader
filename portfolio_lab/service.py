"""Orchestration: fetch -> reconcile -> align -> compute -> JSON with provenance, checks and warnings.

Every public function returns a JSON-safe dict, so the CLI, the API and the desktop UI all see the same thing.
"""
from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from . import config
from .data import reconcile as REC
from .data.sources import (FredSource, FrenchSource, PriceHistory, SourceError, default_price_sources,
                           risk_free_daily)
from .engine import metrics as M
from .engine import optimize as O
from .engine import portfolio as P
from .engine import returns as R
from .engine.metrics import clean, series_json

CASH = P.CASH


class DataService:
    def __init__(self, csv_paths: dict[str, str] | None = None) -> None:
        self.sources = default_price_sources(csv_paths)
        self.fred = FredSource()
        self.french = FrenchSource()
        self._mem: dict[str, list[PriceHistory]] = {}

    def histories(self, ticker: str) -> list[PriceHistory]:
        t = ticker.upper().strip()
        if t in self._mem:
            return self._mem[t]
        out, errors = [], []
        for src in self.sources:
            try:
                out.append(src.fetch(t))
            except Exception as e:  # a secondary source failing must not stop the run
                errors.append(f"{src.name}: {e}")
        if not out:
            raise SourceError(f"no source could supply {t}: " + "; ".join(errors))
        if errors:
            out[0].meta.setdefault("secondary_errors", errors)
        self._mem[t] = out
        return out

    def daily(self, tickers: list[str], start=None, end=None) -> tuple[pd.DataFrame, dict, dict[str, PriceHistory]]:
        """Golden daily total returns (inner-joined dates), reconciliation per ticker, and primary histories."""
        rets, prov, prim = {}, {}, {}
        for t in dict.fromkeys(x.upper() for x in tickers):
            hs = self.histories(t)
            prim[t] = hs[0]
            rets[t] = hs[0].total_return
        df = pd.concat(rets, axis=1, join="inner").dropna()
        df = R.window(df, start, end)
        if df.empty:
            raise ValueError("no overlapping data for " + ", ".join(rets) + " in the chosen window")
        s, e = df.index[0], df.index[-1]
        for t in rets:
            prov[t] = REC.reconcile(self.histories(t), s, e)
        return df, prov, prim

    def risk_free(self, spec: str, dates: pd.DatetimeIndex) -> tuple[pd.Series, dict]:
        return risk_free_daily(spec, dates, self.fred, self.french)

    def factors(self, model: str) -> pd.DataFrame:
        if model == "ff3":
            return self.french.daily("ff3")
        f5 = self.french.daily("ff5")
        if model == "ff5":
            return f5
        mom = self.french.daily("mom")
        mom.columns = ["Mom"]
        if model == "ff3mom":
            return self.french.daily("ff3").join(mom, how="inner")
        return f5.join(mom, how="inner")   # ff5mom


_SERVICE: DataService | None = None


def service() -> DataService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = DataService()
    return _SERVICE


def reset_service(csv_paths: dict[str, str] | None = None) -> None:
    global _SERVICE
    _SERVICE = DataService(csv_paths)


# ----------------------------------------------------------------------------------------------
def _dates(start, end, years_default: int = 5):
    e = pd.Timestamp(end) if end else pd.Timestamp(date.today())
    s = pd.Timestamp(start) if start else e - pd.DateOffset(years=years_default)
    if s >= e:
        raise ValueError("start date must be before end date")
    return s, e


def _benchmark_for(ticker: str, benchmark: str | None) -> str:
    return (benchmark or config.ETF_BENCHMARKS.get(ticker.upper()) or config.DEFAULTS["benchmark"]).upper()


def _period(daily: pd.DataFrame | pd.Series, freq: str):
    return R.compound(daily, freq)


def _factor_block(ds: DataService, r_daily: pd.Series, model: str | None, freq: str) -> dict | None:
    if not model:
        return None
    try:
        f = ds.factors(model)
    except Exception as e:
        return {"error": f"factor data unavailable: {e}"}
    df = pd.concat([r_daily.rename("asset"), f], axis=1, join="inner").dropna()
    if len(df) < 30:
        return {"error": "too little overlap with the factor file (it is published with a ~2 month lag)"}
    per = _period(df, freq)
    re = per["asset"] - per["RF"]
    cols = [c for c in f.columns if c != "RF"]
    out = M.factor_regression(re, per[cols], R.periods_per_year(freq))
    out["model"] = model
    out["source"] = "Kenneth R. French Data Library (daily, compounded to the analysis frequency)"
    if df.index[-1] < r_daily.index[-1] - pd.Timedelta(days=20):
        out["warning"] = f"factor file ends {df.index[-1].date()}; regression excludes later data"
    return out


def analyze_security(ticker: str, benchmark: str | None = None, start=None, end=None, freq: str = "M",
                     risk_free: str = "DTB3", mar="rf", factors: str | None = "ff3",
                     rolling_window: int | None = None, charts: bool = True) -> dict:
    ds = service()
    t = ticker.upper().strip()
    bm = _benchmark_for(t, benchmark)
    s, e = _dates(start, end)
    daily, prov, prim = ds.daily([t, bm] if bm != t else [t], s, e)
    if bm == t:
        raise ValueError("asset and benchmark are the same series")
    rf_d, rf_info = ds.risk_free(risk_free, daily.index)
    per = _period(pd.concat([daily[t].rename("r"), daily[bm].rename("b"), rf_d], axis=1), freq)
    res = M.security_metrics(per["r"], per["b"], per["rf"], freq, mar)
    res["ticker"], res["benchmark"] = t, bm
    res["name"] = prim[t].meta.get("longName") or prim[t].meta.get("shortName")
    res["instrument_type"] = prim[t].meta.get("instrumentType")
    res["currency"] = prim[t].meta.get("currency")
    if prim[bm].meta.get("currency") and prim[bm].meta.get("currency") != res["currency"]:
        res["warnings"].append(f"currency mismatch: {t} in {res['currency']}, benchmark in {prim[bm].meta.get('currency')}")
    if res["instrument_type"] == "INDEX" and not t.endswith("TR"):
        res["warnings"].append(f"{t} is a price index (no dividends); returns understate total return")
    if prim[bm].meta.get("instrumentType") == "INDEX" and not bm.endswith("TR"):
        res["warnings"].append(f"benchmark {bm} looks like a price index (no dividends); alpha is overstated")
    res["warnings"] += R.partial_periods(daily.index, freq, s, e)
    if daily.index[0] > s + pd.Timedelta(days=7):
        res["warnings"].append(f"data starts {daily.index[0].date()} (later than requested {s.date()})")
    tr_daily = float((1 + daily[t]).prod() - 1)
    res["checks"].append({"name": "compounding preserves total return (daily vs period)",
                          "passed": abs(tr_daily - res["returns"]["total_return"]) < 1e-9 + 1e-9 * abs(tr_daily),
                          "detail": f"{tr_daily:.8f} vs {res['returns']['total_return']:.8f}"})
    for tk, rec in prov.items():
        if rec["status"] == "UNRESOLVED" or not rec["rebuild"]["passed"]:
            res["warnings"].append(f"{tk}: data reconciliation {rec['status']}, rebuild check "
                                   f"{'passed' if rec['rebuild']['passed'] else 'FAILED'}; treat results as provisional")
        if rec["meta"].get("stale_cache"):
            res["warnings"].append(f"{tk}: {rec['meta']['stale_cache']}")
    if rf_info.get("warning"):
        res["warnings"].append("risk-free: " + rf_info["warning"])
    res["provenance"] = {"prices": prov, "risk_free": rf_info}
    res["factors"] = _factor_block(ds, daily[t], factors, freq)
    res["calendar_years"] = {"asset": R.calendar_years(daily[t]).to_dict(), "benchmark": R.calendar_years(daily[bm]).to_dict()}
    if charts:
        w = rolling_window or {"D": 126, "W": 52, "M": 36}[freq]
        if len(per) > w + 3:
            res["rolling"] = M.rolling(per["r"], per["b"], per["rf"], freq, w)
        res["charts"] = {
            "growth": {"asset": series_json(R.wealth(daily[t], 10000)), "benchmark": series_json(R.wealth(daily[bm], 10000))},
            "drawdown": {"asset": series_json(R.drawdown_series(daily[t])), "benchmark": series_json(R.drawdown_series(daily[bm]))},
            "period_returns": {"asset": series_json(per["r"], 5000), "benchmark": series_json(per["b"], 5000)},
            "scatter": {"x": (per["b"] - per["rf"]).tolist(), "y": (per["r"] - per["rf"]).tolist()},
        }
    res["inputs"] = {"ticker": t, "benchmark": bm, "start": str(s.date()), "end": str(e.date()), "frequency": freq,
                     "risk_free": risk_free, "mar": mar, "factors": factors}
    return clean(res)


def compare(tickers: list[str], benchmark: str | None = None, start=None, end=None, freq: str = "M",
            risk_free: str = "DTB3", mar="rf") -> dict:
    rows, growth, errors = [], {}, []
    s, e = _dates(start, end)
    bm = (benchmark or config.DEFAULTS["benchmark"]).upper()
    ds = service()
    for t in tickers:
        try:
            r = analyze_security(t, bm, s, e, freq, risk_free, mar, factors=None, charts=False)
            rows.append({"ticker": r["ticker"], "name": r.get("name"), "start": r["start"], "end": r["end"],
                         "n": r["n_periods"], **{k: r["returns"][k] for k in ("total_return", "cagr")},
                         "volatility": r["risk"]["volatility"], "max_drawdown": r["risk"]["max_drawdown"]["max_drawdown"],
                         **{k: r["ratios"][k] for k in ("sharpe", "sortino", "treynor", "information_ratio", "m2", "m2_alpha", "calmar")},
                         "beta": r["capm"]["beta"], "alpha": r["capm"]["alpha_annualised"], "alpha_t": r["capm"]["alpha_t"],
                         "r_squared": r["capm"]["r_squared"], "warnings": r["warnings"]})
            d, _, _ = ds.daily([t], s, e)
            growth[t.upper()] = series_json(R.wealth(d[t.upper()], 10000))
        except Exception as ex:
            errors.append({"ticker": t, "error": str(ex)})
    return clean({"benchmark": bm, "frequency": freq, "rows": rows, "growth": growth, "errors": errors,
                  "note": "each ticker uses its own overlap with the benchmark; windows can differ when histories are short"})


# ----------------------------------------------------------------------------------------------
# Portfolio
# ----------------------------------------------------------------------------------------------
def _holdings(spec: dict) -> tuple[dict[str, float], dict[str, str]]:
    w, seg = {}, {}
    for h in spec.get("holdings", []):
        t = str(h["ticker"]).upper().strip()
        if not t:
            continue
        w[t] = w.get(t, 0.0) + float(h.get("weight", 0) or 0)
        if h.get("segment"):
            seg[t] = str(h["segment"])
    tot = sum(w.values())
    if spec.get("normalize", True) and tot > 0 and abs(tot - 1) > 1e-9:
        w = {k: v / tot for k, v in w.items()}
    return w, seg


def analyze_portfolio(spec: dict) -> dict:
    ds = service()
    mode = spec.get("mode", "weights")
    freq = spec.get("freq", "M")
    rf_spec = spec.get("risk_free", "DTB3")
    bm = (spec.get("benchmark") or config.DEFAULTS["benchmark"]).upper()
    ppy = R.periods_per_year(freq)
    warnings: list[str] = []
    s, e = _dates(spec.get("start"), spec.get("end"))
    seg: dict[str, str] = {}

    if mode == "transactions":
        tx = pd.DataFrame(spec["transactions"])
        tx["ticker"] = tx.get("ticker", pd.Series([CASH] * len(tx))).fillna(CASH).astype(str).str.upper()
        for c in ("shares", "price", "fees", "amount"):
            tx[c] = pd.to_numeric(tx[c], errors="coerce") if c in tx else np.nan
        tickers = sorted(set(tx.loc[~tx["action"].str.upper().isin(["DEPOSIT", "WITHDRAW"]), "ticker"]) - {CASH})
        s = pd.Timestamp(tx["date"].min())
        daily, prov, prim = ds.daily(tickers + [bm], s - pd.Timedelta(days=7), e)
        closes = pd.DataFrame({t: prim[t].frame["close"] for t in tickers}).reindex(daily.index).ffill()
        divs = pd.DataFrame({t: prim[t].frame["dividends"] for t in tickers}).reindex(daily.index).fillna(0.0)
        splits = {t: prim[t].frame["splits"] for t in tickers}
        tx = P.split_adjust_shares(tx, splits)
        rf_d, rf_info = ds.risk_free(rf_spec, daily.index)
        sim = P.simulate_transactions(tx, closes, divs, rf_d, e)
        port_d = sim["returns"]
        asset_d = daily[tickers].reindex(port_d.index)
        asset_d[CASH] = rf_d.reindex(port_d.index)
        weights_d = sim["weights"].shift(1).reindex(port_d.index).fillna(0.0)
        end_w = pd.Series(sim["end_weights"])
        construction = {k: sim[k] for k in ("twr_total", "mwr_annualised", "net_contributions", "end_value", "implicit_deposits")}
        construction["values"] = series_json(sim["values"])
        warnings += sim["notes"]
        target = end_w.to_dict()
    else:
        target, seg = _holdings(spec)
        if not target:
            raise ValueError("add at least one holding")
        tickers = [t for t in target if t != CASH]
        daily, prov, prim = ds.daily(tickers + [bm], s, e)
        rf_d, rf_info = ds.risk_free(rf_spec, daily.index)
        asset_d = daily[tickers].copy()
        if CASH in target:
            asset_d[CASH] = rf_d
        sim = P.simulate_weights(asset_d, target, spec.get("rebalance", "M"),
                                 float(spec.get("threshold", 0.05)), float(spec.get("cost_bps", 0.0)))
        port_d = sim["returns"]
        weights_d = sim["weights"]
        end_w = pd.Series(sim["end_weights"])
        construction = {k: sim[k] for k in ("rebalances", "rebalance_dates", "annual_turnover")}
        construction["rebalance"] = spec.get("rebalance", "M")
        construction["checks"] = sim["checks"]
        first = {t: prim[t].frame.index[0] for t in tickers}
        late = [t for t, d0 in first.items() if d0 > s]
        if late:
            warnings.append("window starts at the latest first-trade date among holdings ("
                            + ", ".join(f"{t} {first[t].date()}" for t in late) + ")")

    bench_d = daily[bm].reindex(port_d.index)
    rf_p = rf_d.reindex(port_d.index)
    per = _period(pd.concat([port_d.rename("r"), bench_d.rename("b"), rf_p.rename("rf")], axis=1).dropna(), freq)
    overall = M.security_metrics(per["r"], per["b"], per["rf"], freq, spec.get("mar", "rf"))
    overall["warnings"] += warnings + R.partial_periods(port_d.index, freq, s, e)

    # Per-holding metrics over the same window
    holdings_rows, betas = [], {}
    asset_p = _period(asset_d.reindex(port_d.index), freq)
    for t in tickers:
        try:
            m = M.security_metrics(asset_p[t], per["b"], per["rf"], freq, spec.get("mar", "rf"))
            betas[t] = m["capm"]["beta"]
            holdings_rows.append({"ticker": t, "name": prim[t].meta.get("shortName"), "segment": seg.get(t),
                                  "target_weight": target.get(t), "current_weight": float(end_w.get(t, 0.0)),
                                  "cagr": m["returns"]["cagr"], "volatility": m["risk"]["volatility"],
                                  "sharpe": m["ratios"]["sharpe"], "sortino": m["ratios"]["sortino"],
                                  "beta": m["capm"]["beta"], "alpha": m["capm"]["alpha_annualised"],
                                  "max_drawdown": m["risk"]["max_drawdown"]["max_drawdown"],
                                  "data_status": prov[t]["status"], "confidence": prov[t]["confidence"]})
        except Exception as ex:
            holdings_rows.append({"ticker": t, "error": str(ex)})
    betas_s = pd.Series(betas)

    # Risk decomposition and diversification on risky holdings (cash has ~zero variance)
    risky = [t for t in tickers if t in asset_p.columns]
    cov, cov_info = P.covariance(asset_p[risky], ppy, spec.get("covariance", "sample"))
    w_now = end_w.reindex(risky).fillna(0.0)
    decomposition = P.risk_decomposition(w_now, cov, betas_s)
    decomposition["covariance"] = cov_info
    decomposition["weights_basis"] = "current (end-of-window) weights"
    decomposition["cash_weight"] = float(end_w.get(CASH, 0.0))
    divers = P.diversification(w_now, cov) if len(risky) > 1 else {"note": "need 2+ risky holdings"}
    divers["effective_n_holdings"] = float(1 / (end_w ** 2).sum()) if (end_w ** 2).sum() else None

    if mode == "transactions":
        # fees and fills away from the close move the portfolio but belong to no holding: own line
        held = (weights_d * asset_d.reindex(port_d.index)[weights_d.columns]).sum(axis=1)
        contrib = P.contributions(weights_d, asset_d.reindex(port_d.index), port_d, held - port_d, "FEES_AND_EXECUTION")
    else:
        contrib = P.contributions(weights_d, asset_d.reindex(port_d.index), port_d, sim.get("costs"))
    dd_attr = P.drawdown_attribution(weights_d, asset_d.reindex(port_d.index), port_d)

    # Stress tests use each holding's full history (scenarios can predate the analysis window)
    full = {t: prim[t].total_return for t in risky}
    proxy_ret = {}
    for ps in spec.get("stress", {}).get("proxy_shocks", []) or []:
        try:
            proxy_ret[ps["proxy"]] = ds.histories(ps["proxy"])[0].total_return
        except Exception as ex:
            overall["warnings"].append(f"stress proxy {ps['proxy']}: {ex}")
    stress = P.stress_tests(end_w, pd.DataFrame(full), prim[bm].total_return, betas_s,
                            proxy_shocks=spec.get("stress", {}).get("proxy_shocks"), proxy_returns=proxy_ret)

    attribution = None
    att = spec.get("attribution") or {}
    if att.get("segments"):
        try:
            segs = att["segments"]
            proxies = {k: v["proxy"].upper() for k, v in segs.items()}
            pd_proxy, pprov, _ = ds.daily(list(proxies.values()), port_d.index[0], port_d.index[-1])
            seg_ret = pd.DataFrame({k: pd_proxy[p] for k, p in proxies.items()})
            attribution = P.brinson_multi(seg, weights_d, asset_d.reindex(port_d.index), port_d,
                                          {k: float(v["weight"]) for k, v in segs.items()}, seg_ret, freq)
            prov.update(pprov)
        except Exception as ex:
            attribution = {"error": str(ex)}

    checks = list(overall["checks"]) + decomposition["checks"] + [contrib["check"]] + construction.pop("checks", [])
    if attribution and "check" in attribution:
        checks.append(attribution["check"])
    if betas:
        pb = decomposition.get("portfolio_beta_from_holdings")
        checks.append({"name": "sum(w x beta_i) ~= regression beta of the portfolio",
                       "passed": pb is not None and abs(pb - overall["capm"]["beta"]) < 0.1,
                       "detail": f"{pb:.3f} vs {overall['capm']['beta']:.3f} (differ when weights drift)" if pb is not None else ""})
    for t, rec in prov.items():
        if rec["status"] == "UNRESOLVED" or not rec["rebuild"]["passed"]:
            overall["warnings"].append(f"{t}: data reconciliation {rec['status']}; results provisional")
    if rf_info.get("warning"):
        overall["warnings"].append("risk-free: " + rf_info["warning"])

    out = {
        "mode": mode, "benchmark": bm, "frequency": freq,
        "overall": overall, "construction": construction, "holdings": holdings_rows,
        "current_weights": end_w.to_dict(), "target_weights": target,
        "risk": decomposition, "diversification": divers,
        "contributions": contrib, "drawdown_attribution": dd_attr, "stress": stress,
        "attribution": attribution,
        "factors": _factor_block(ds, port_d, spec.get("factors", "ff3"), freq),
        "checks": checks, "warnings": overall["warnings"],
        "provenance": {"prices": prov, "risk_free": rf_info},
        "charts": {
            "growth": {"portfolio": series_json(R.wealth(port_d, 10000)), "benchmark": series_json(R.wealth(bench_d.fillna(0), 10000))},
            "drawdown": {"portfolio": series_json(R.drawdown_series(port_d)), "benchmark": series_json(R.drawdown_series(bench_d.fillna(0)))},
            "weights": {t: series_json(weights_d[t], 400) for t in weights_d.columns},
        },
        "calendar_years": {"portfolio": R.calendar_years(port_d).to_dict(), "benchmark": R.calendar_years(bench_d.fillna(0)).to_dict()},
    }
    return clean(out)


def optimize_portfolio(spec: dict) -> dict:
    """Efficient frontier, min-variance, max-Sharpe and Black-Litterman for the portfolio's holdings."""
    ds = service()
    freq = spec.get("freq", "M")
    ppy = R.periods_per_year(freq)
    bm = (spec.get("benchmark") or config.DEFAULTS["benchmark"]).upper()
    target, _ = _holdings(spec)
    current = {k: v for k, v in (spec.get("current_weights") or target).items() if k != CASH}
    tickers = [t for t in target if t != CASH]
    if len(tickers) < 2:
        raise ValueError("optimisation needs at least two risky holdings")
    s, e = _dates(spec.get("start"), spec.get("end"))
    daily, prov, prim = ds.daily(tickers + [bm], s, e)
    rf_d, _ = ds.risk_free(spec.get("risk_free", "DTB3"), daily.index)
    per = _period(pd.concat([daily, rf_d], axis=1), freq)
    rf_ann = float(per["rf"].mean() * ppy)
    cov, cov_info = P.covariance(per[tickers], ppy, spec.get("covariance", "ledoit_wolf"))
    var_b = float(per[bm].var(ddof=1) * ppy)
    mrp = float(spec.get("market_risk_premium", config.DEFAULTS["market_risk_premium"]))
    delta = float(spec.get("risk_aversion") or (mrp / var_b))
    max_w = float(spec.get("max_weight", 1.0))
    bounds = (0.0, max_w)
    if max_w * len(tickers) < 1:
        raise ValueError(f"max weight {max_w:.0%} x {len(tickers)} holdings < 100%; raise the cap")

    hist_mu = per[tickers].mean() * ppy
    betas = pd.Series({t: float(np.cov(per[t] - per["rf"], per[bm] - per["rf"])[0, 1] / (per[bm] - per["rf"]).var(ddof=1)) for t in tickers})
    capm_mu = rf_ann + betas * mrp

    prior_kind = spec.get("prior", "current")
    if prior_kind == "equal":
        w_prior = pd.Series(1.0 / len(tickers), index=tickers)
    elif prior_kind == "market_caps" and spec.get("market_caps"):
        caps = pd.Series({k.upper(): float(v) for k, v in spec["market_caps"].items()})
        w_prior = caps.reindex(tickers).fillna(0) / caps.reindex(tickers).fillna(0).sum()
    else:
        w_prior = pd.Series(current).reindex(tickers).fillna(0.0)
        w_prior = w_prior / w_prior.sum()
    bl = O.black_litterman(cov, w_prior, spec.get("views", []), delta, float(spec.get("tau", config.DEFAULTS["tau"])), rf_ann)
    bl_mu = pd.Series(bl["posterior_returns"])

    mu_source = spec.get("expected_returns", "black_litterman")
    mu = {"historical": hist_mu, "capm": capm_mu, "black_litterman": bl_mu}[mu_source]
    cov_used = bl["posterior_cov"] if mu_source == "black_litterman" else cov
    cur = pd.Series(current).reindex(tickers).fillna(0.0)
    cur = cur / cur.sum()
    C, m = cov_used.to_numpy(), mu.reindex(tickers).to_numpy()
    current_pt = O.stats_of(cur.to_numpy(), m, C, rf_ann)
    mv = O.min_variance(mu, cov_used, bounds, rf_ann)
    ms = O.max_sharpe(mu, cov_used, rf_ann, bounds)
    mu_opt = O.max_utility(mu, cov_used, delta, bounds, rf_ann)
    frontier = O.efficient_frontier(mu, cov_used, rf_ann, bounds, int(spec.get("frontier_points", 25)))
    recommended = ms if spec.get("objective", "max_sharpe") == "max_sharpe" else mu_opt
    trades = O.trade_list(cur.to_dict(), recommended["weights"], float(spec.get("cost_bps", 10.0)))
    implied = O.implied_returns(cur, cov, delta, rf_ann)
    assets = [{"ticker": t, "volatility": math.sqrt(cov.at[t, t]), "historical_return": float(hist_mu[t]),
               "capm_return": float(capm_mu[t]), "implied_by_current_weights": float(implied[t]),
               "bl_prior": bl["prior_returns"][t], "bl_posterior": bl["posterior_returns"][t], "beta": float(betas[t]),
               "current_weight": float(cur[t]), "recommended_weight": recommended["weights"][t]} for t in tickers]
    warnings = []
    if mu_source == "historical":
        warnings.append("historical mean returns are very noisy; optimised weights will be extreme and unstable")
    if per.shape[0] < 3 * len(tickers):
        warnings.append("few observations relative to the number of holdings; covariance is unreliable")
    return clean({
        "expected_returns_source": mu_source, "risk_free": rf_ann, "delta": delta, "market_risk_premium": mrp,
        "covariance": cov_info, "prior": prior_kind, "assets": assets,
        "current": current_pt, "min_variance": mv, "max_sharpe": ms, "max_utility": mu_opt,
        "frontier": [{k: p[k] for k in ("expected_return", "volatility", "sharpe")} for p in frontier],
        "black_litterman": {k: v for k, v in bl.items() if k != "posterior_cov"},
        "recommended": spec.get("objective", "max_sharpe"), "trades": trades, "warnings": warnings,
        "window": {"start": str(per.index[0].date()), "end": str(per.index[-1].date()), "periods": int(len(per))},
    })


def parse_weights(text: str) -> list[dict]:
    """'AAPL=0.3, MSFT=30%, AGG=40' -> holdings list (percent or decimal)."""
    out = []
    for part in text.replace(";", ",").split(","):
        if not part.strip():
            continue
        t, v = part.split("=")
        v = v.strip()
        val = float(v.rstrip("%"))
        if v.endswith("%") or val > 1.0:
            val /= 100.0
        out.append({"ticker": t.strip().upper(), "weight": val})
    return out
