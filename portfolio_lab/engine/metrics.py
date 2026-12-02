"""Single-series performance and risk metrics.

Conventions (all stated in the output so nothing is hidden):
  r, b, rf      period simple returns of the asset, benchmark and risk-free, aligned
  ppy           periods per year (252 / 52 / 12)
  annualised mean      = mean(period return) x ppy           (arithmetic)
  CAGR                 = (1 + total return) ^ (365.25 / calendar days) - 1   (geometric)
  annualised vol       = std(period return, ddof=1) x sqrt(ppy)
  Sharpe               = mean(r - rf) / std(r - rf) x sqrt(ppy)
  Sortino              = mean(r - MAR) x ppy / downside deviation,
                         downside deviation = sqrt(mean(min(r - MAR, 0)^2)) x sqrt(ppy) over ALL periods
  Beta, alpha (Jensen) = OLS of (r - rf) on (b - rf); alpha annualised = intercept x ppy; Newey-West SEs
  Treynor              = mean(r - rf) x ppy / beta
  Tracking error       = std(r - b) x sqrt(ppy);  Information ratio = mean(r - b) x ppy / TE
  M2 (Modigliani)      = Rf + Sharpe x sigma_benchmark (annualised arithmetic);  M2 alpha = M2 - R_benchmark
  Calmar               = CAGR / |max drawdown|
  Omega(MAR)           = sum(max(r - MAR, 0)) / sum(max(MAR - r, 0))
  VaR / CVaR (95%)     = period return quantile (historical, normal, Cornish-Fisher); CVaR = mean beyond VaR
  Up/down capture      = geometric mean asset return / geometric mean benchmark return, on up / down benchmark periods
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from . import returns as R
from .regression import ols


def _f(x) -> float | None:
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _gmean(x: pd.Series) -> float:
    return float((1 + x).prod() ** (1 / len(x)) - 1) if len(x) else float("nan")


def sharpe_se(sr_period: float, r: pd.Series) -> float:
    """Mertens (2002) standard error of the per-period Sharpe ratio (non-normal returns)."""
    n = len(r)
    g3 = float(stats.skew(r, bias=False)) if n > 3 else 0.0
    g4 = float(stats.kurtosis(r, fisher=False, bias=False)) if n > 4 else 3.0
    v = (1 + 0.5 * sr_period ** 2 - g3 * sr_period + (g4 - 3) / 4 * sr_period ** 2) / n
    return math.sqrt(max(v, 0.0))


def lo_annualisation(r: pd.Series, q: int) -> float:
    """Lo (2002) factor replacing sqrt(q) when returns are autocorrelated."""
    rho = [r.autocorr(k) for k in range(1, q)]
    rho = [x if np.isfinite(x) else 0.0 for x in rho]
    denom = q + 2 * sum((q - k) * rho[k - 1] for k in range(1, q))
    return q / math.sqrt(denom) if denom > 0 else float("nan")


def var_cvar(r: pd.Series, level: float = 0.95) -> dict:
    a = 1 - level
    mu, sd = float(r.mean()), float(r.std(ddof=1))
    hist = float(np.quantile(r, a))
    tail = r[r <= hist]
    z = stats.norm.ppf(a)
    s = float(stats.skew(r, bias=False)) if len(r) > 3 else 0.0
    k = float(stats.kurtosis(r, bias=False)) if len(r) > 4 else 0.0
    zcf = z + (z ** 2 - 1) * s / 6 + (z ** 3 - 3 * z) * k / 24 - (2 * z ** 3 - 5 * z) * s ** 2 / 36
    return {
        "level": level,
        "var_historical": hist, "cvar_historical": float(tail.mean()) if len(tail) else hist,
        "var_normal": mu + z * sd, "cvar_normal": mu - sd * stats.norm.pdf(z) / a,
        "var_cornish_fisher": mu + zcf * sd,
    }


def capture(r: pd.Series, b: pd.Series) -> dict:
    up, dn = b > 0, b < 0
    out = {}
    if up.any():
        out["up_capture"] = _gmean(r[up]) / _gmean(b[up]) if _gmean(b[up]) else float("nan")
    if dn.any():
        out["down_capture"] = _gmean(r[dn]) / _gmean(b[dn]) if _gmean(b[dn]) else float("nan")
    return out


def security_metrics(r: pd.Series, b: pd.Series, rf: pd.Series, freq: str,
                     mar: str | float = "rf", var_level: float = 0.95) -> dict:
    """All single-asset metrics on aligned period returns. Returns a JSON-ready dict."""
    df = pd.concat({"r": r, "b": b, "rf": rf}, axis=1, join="inner").dropna()
    r, b, rf = df["r"], df["b"], df["rf"]
    n, ppy = len(df), R.periods_per_year(freq)
    warnings: list[str] = []
    if n < 3:
        raise ValueError(f"only {n} periods in the window; widen the date range or use a higher frequency")
    if n < R.min_obs(freq):
        warnings.append(f"only {n} {dict(D='daily', W='weekly', M='monthly')[freq]} observations "
                        f"(< {R.min_obs(freq)}); ratios are imprecise, see confidence intervals")

    mar_p = rf if mar == "rf" else pd.Series(R.annual_to_period(float(mar), ppy), index=r.index)
    re, be, active = r - rf, b - rf, r - b
    days = (r.index[-1] - r.index[0]).days + (365.25 / ppy)
    tr, tr_b = float((1 + r).prod() - 1), float((1 + b).prod() - 1)
    years = days / 365.25
    cagr = (1 + tr) ** (1 / years) - 1 if years > 0 else float("nan")
    cagr_b = (1 + tr_b) ** (1 / years) - 1 if years > 0 else float("nan")
    vol, vol_b = r.std(ddof=1) * math.sqrt(ppy), b.std(ddof=1) * math.sqrt(ppy)
    rf_ann = rf.mean() * ppy

    sr_p = re.mean() / re.std(ddof=1) if re.std(ddof=1) > 0 else float("nan")
    sharpe = sr_p * math.sqrt(ppy)
    se_p = sharpe_se(sr_p, re)
    sharpe_ci = [(sr_p - 1.96 * se_p) * math.sqrt(ppy), (sr_p + 1.96 * se_p) * math.sqrt(ppy)]
    sharpe_b = be.mean() / be.std(ddof=1) * math.sqrt(ppy) if be.std(ddof=1) > 0 else float("nan")

    downside = np.minimum(r - mar_p, 0)
    dd_ann = math.sqrt((downside ** 2).mean()) * math.sqrt(ppy)
    sortino = (r - mar_p).mean() * ppy / dd_ann if dd_ann > 0 else float("nan")

    reg = ols(re, be.to_frame("mkt"))
    beta, alpha_p = reg["coef"]["mkt"], reg["coef"]["const"]
    beta_cov = float(np.cov(re, be, ddof=1)[0, 1] / np.var(be, ddof=1))
    alpha_ann = alpha_p * ppy
    alpha_ci = [(alpha_p - 1.96 * reg["se"]["const"]) * ppy, (alpha_p + 1.96 * reg["se"]["const"]) * ppy]
    beta_ci = [beta - 1.96 * reg["se"]["mkt"], beta + 1.96 * reg["se"]["mkt"]]
    resid_vol = reg["resid_std"] * math.sqrt(ppy)

    te = active.std(ddof=1) * math.sqrt(ppy)
    ir = active.mean() * ppy / te if te > 0 else float("nan")
    treynor = re.mean() * ppy / beta if beta else float("nan")
    m2 = rf_ann + sharpe * vol_b
    m2_alpha = m2 - b.mean() * ppy

    mdd = R.max_drawdown(r)
    calmar = cagr / abs(mdd["max_drawdown"]) if mdd.get("max_drawdown") else float("nan")
    gains, losses = np.maximum(r - mar_p, 0).sum(), np.maximum(mar_p - r, 0).sum()
    omega = gains / losses if losses > 0 else float("nan")
    dds = R.drawdown_series(r)
    ulcer = math.sqrt(((dds * 100) ** 2).mean())

    bull = be > 0
    bull_beta = ols(re[bull], be[bull].to_frame("mkt"), hac=False)["coef"]["mkt"] if bull.sum() > 5 else float("nan")
    bear_beta = ols(re[~bull], be[~bull].to_frame("mkt"), hac=False)["coef"]["mkt"] if (~bull).sum() > 5 else float("nan")

    lo = None
    if freq in ("W", "M") and n > 2 * ppy:
        lo = sr_p * lo_annualisation(re, ppy)

    checks = [
        {"name": "beta(OLS) == cov/var", "passed": abs(beta - beta_cov) < 1e-8,
         "detail": f"{beta:.6f} vs {beta_cov:.6f}"},
        {"name": "R2 x total var == systematic var",
         "passed": abs(reg["r2"] * re.var(ddof=1) - beta ** 2 * be.var(ddof=1)) < 1e-10 + 1e-6 * re.var(ddof=1),
         "detail": f"R2={reg['r2']:.4f}"},
    ]

    out = {
        "n_periods": n, "frequency": freq, "periods_per_year": ppy,
        "start": str(r.index[0].date()), "end": str(r.index[-1].date()), "years": years,
        "returns": {
            "total_return": tr, "cagr": cagr, "annualised_mean": r.mean() * ppy,
            "benchmark_total_return": tr_b, "benchmark_cagr": cagr_b, "risk_free_annualised": rf_ann,
            "best_period": float(r.max()), "worst_period": float(r.min()),
            "hit_rate": float((r > 0).mean()), "hit_rate_vs_benchmark": float((active > 0).mean()),
        },
        "risk": {
            "volatility": vol, "benchmark_volatility": vol_b, "downside_deviation": dd_ann,
            "max_drawdown": mdd, "ulcer_index": ulcer, "skew": float(stats.skew(r, bias=False)),
            "excess_kurtosis": float(stats.kurtosis(r, bias=False)), "tracking_error": te,
            "var": var_cvar(r, var_level),
        },
        "capm": {
            "beta": beta, "beta_ci95": beta_ci, "beta_t": reg["t"]["mkt"],
            "alpha_annualised": alpha_ann, "alpha_ci95": alpha_ci, "alpha_t": reg["t"]["const"],
            "alpha_p_value": reg["p"]["const"], "r_squared": reg["r2"], "correlation": float(r.corr(b)),
            "idiosyncratic_volatility": resid_vol,
            "systematic_share_of_variance": reg["r2"],
            "blume_adjusted_beta": 0.67 * beta + 0.33,
            "bull_beta": bull_beta, "bear_beta": bear_beta,
            "capm_expected_return": rf_ann + beta * (b.mean() * ppy - rf_ann),
            "se_type": reg["se_type"], "nw_lags": reg["lags"],
            **capture(r, b),
        },
        "ratios": {
            "sharpe": sharpe, "sharpe_ci95": sharpe_ci, "sharpe_benchmark": sharpe_b,
            "sharpe_lo_adjusted": lo, "sortino": sortino, "treynor": treynor,
            "information_ratio": ir, "m2": m2, "m2_alpha": m2_alpha, "calmar": calmar, "omega": omega,
        },
        "conventions": {
            "mar": "risk-free" if mar == "rf" else f"{float(mar):.2%} p.a.",
            "alpha_beta": "OLS on excess returns, Newey-West SEs",
            "annualisation": f"x{ppy} (mean), x sqrt({ppy}) (vol)",
        },
        "checks": checks,
        "warnings": warnings,
    }
    if sharpe_ci[0] < 0 < sharpe_ci[1]:
        warnings.append("Sharpe ratio is not statistically different from zero at 95%")
    if alpha_ci[0] < 0 < alpha_ci[1]:
        warnings.append("alpha is not statistically different from zero at 95%")
    return clean(out)


def factor_regression(re: pd.Series, factors: pd.DataFrame, ppy: int) -> dict:
    """Multi-factor model on excess returns. factors columns e.g. Mkt-RF, SMB, HML, RMW, CMA, Mom."""
    reg = ols(re, factors)
    k = [c for c in factors.columns]
    return clean({
        "n": reg["n"], "r_squared": reg["r2"], "adj_r_squared": reg["adj_r2"],
        "alpha_annualised": reg["coef"]["const"] * ppy, "alpha_t": reg["t"]["const"], "alpha_p_value": reg["p"]["const"],
        "loadings": {c: {"beta": reg["coef"][c], "t": reg["t"][c], "p": reg["p"][c]} for c in k},
        "residual_volatility": reg["resid_std"] * math.sqrt(ppy),
        "se_type": reg["se_type"], "start": str(reg["index"][0].date()), "end": str(reg["index"][-1].date()),
    })


def rolling(r: pd.Series, b: pd.Series, rf: pd.Series, freq: str, window: int) -> dict:
    ppy = R.periods_per_year(freq)
    df = pd.concat({"re": r - rf, "be": b - rf}, axis=1).dropna()
    cov = df["re"].rolling(window).cov(df["be"])
    var = df["be"].rolling(window).var()
    beta = (cov / var).dropna()
    sharpe = (df["re"].rolling(window).mean() / df["re"].rolling(window).std() * math.sqrt(ppy)).dropna()
    vol = ((r).rolling(window).std() * math.sqrt(ppy)).dropna()
    return {"window": window, "beta": series_json(beta), "sharpe": series_json(sharpe), "volatility": series_json(vol)}


def series_json(s: pd.Series, max_points: int = 1500) -> dict:
    s = s.dropna()
    if len(s) > max_points:
        step = math.ceil(len(s) / max_points)
        keep = s.iloc[::step]
        if keep.index[-1] != s.index[-1]:
            keep = pd.concat([keep, s.iloc[-1:]])
        s = keep
    return {"dates": [str(d.date()) for d in s.index], "values": [_f(v) for v in s.values]}


def clean(o):
    """Make a nested result JSON-safe: numpy -> python, NaN/inf -> None."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return _f(o)
    if isinstance(o, pd.Timestamp):
        return str(o.date())
    return o
