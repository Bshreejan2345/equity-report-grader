"""Mean-variance optimisation and Black-Litterman.

Black-Litterman (He-Litterman form, Idzorek-style confidence):
  prior (equilibrium) returns   Pi = delta x Sigma x w_mkt,   delta = market risk premium / benchmark variance
  views                         P (k x n), Q (k);  absolute: 'AAPL returns 10%';  relative: 'AAPL beats MSFT by 3%'
  view uncertainty              Omega_kk = tau x p_k Sigma p_k' x (1 - c_k) / c_k   (c = confidence in (0, 1])
  posterior mean                mu = [(tau Sigma)^-1 + P' Omega^-1 P]^-1 [(tau Sigma)^-1 Pi + P' Omega^-1 Q]
  posterior covariance          Sigma_post = Sigma + [(tau Sigma)^-1 + P' Omega^-1 P]^-1
  optimal weights               max  w'mu - delta/2 w' Sigma_post w   s.t. sum w = 1, bounds
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.optimize import minimize


def _solve(obj, n, bounds, extra_cons=(), x0=None):
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1.0}, *extra_cons]
    x0 = np.full(n, 1.0 / n) if x0 is None else x0
    res = minimize(obj, x0, method="SLSQP", bounds=[bounds] * n, constraints=cons,
                   options={"maxiter": 500, "ftol": 1e-12})
    w = np.clip(res.x, bounds[0], bounds[1])
    return w / w.sum(), bool(res.success)


def stats_of(w, mu, C, rf):
    ret = float(w @ mu)
    vol = math.sqrt(max(float(w @ C @ w), 0.0))
    return {"expected_return": ret, "volatility": vol, "sharpe": (ret - rf) / vol if vol > 0 else None}


def min_variance(mu: pd.Series, cov: pd.DataFrame, bounds=(0.0, 1.0), rf: float = 0.0) -> dict:
    C, m = cov.to_numpy(), mu.reindex(cov.index).to_numpy()
    w, ok = _solve(lambda w: w @ C @ w, len(m), bounds)
    return {"weights": dict(zip(cov.index, w.tolist())), **stats_of(w, m, C, rf), "converged": ok}


def max_sharpe(mu: pd.Series, cov: pd.DataFrame, rf: float, bounds=(0.0, 1.0)) -> dict:
    C, m = cov.to_numpy(), mu.reindex(cov.index).to_numpy()

    def neg(w):
        v = math.sqrt(max(w @ C @ w, 1e-16))
        return -(w @ m - rf) / v
    best = None
    for x0 in (np.full(len(m), 1 / len(m)), np.eye(len(m))[int(np.argmax(m))] * 0.5 + 0.5 / len(m)):
        w, ok = _solve(neg, len(m), bounds, x0=x0)
        if best is None or neg(w) < neg(best[0]):
            best = (w, ok)
    w, ok = best
    return {"weights": dict(zip(cov.index, w.tolist())), **stats_of(w, m, C, rf), "converged": ok}


def max_utility(mu: pd.Series, cov: pd.DataFrame, delta: float, bounds=(0.0, 1.0), rf: float = 0.0) -> dict:
    C, m = cov.to_numpy(), mu.reindex(cov.index).to_numpy()
    w, ok = _solve(lambda w: -(w @ m - 0.5 * delta * w @ C @ w), len(m), bounds)
    return {"weights": dict(zip(cov.index, w.tolist())), **stats_of(w, m, C, rf), "converged": ok}


def efficient_frontier(mu: pd.Series, cov: pd.DataFrame, rf: float, bounds=(0.0, 1.0), points: int = 30) -> list[dict]:
    C, m = cov.to_numpy(), mu.reindex(cov.index).to_numpy()
    lo = min_variance(mu, cov, bounds, rf)["expected_return"]
    hi_w, _ = _solve(lambda w: -(w @ m), len(m), bounds)
    hi = float(hi_w @ m)
    out = []
    for tgt in np.linspace(lo, hi, points):
        w, ok = _solve(lambda w: w @ C @ w, len(m), bounds,
                       extra_cons=({"type": "eq", "fun": lambda w, t=tgt: w @ m - t},))
        if ok:
            out.append({**stats_of(w, m, C, rf), "weights": dict(zip(cov.index, w.round(6).tolist()))})
    return out


def implied_returns(w: pd.Series, cov: pd.DataFrame, delta: float, rf: float = 0.0) -> pd.Series:
    """Reverse optimisation: excess returns that make w optimal for a mean-variance investor (plus rf)."""
    w = w.reindex(cov.index).fillna(0.0)
    return pd.Series(delta * cov.to_numpy() @ w.to_numpy() + rf, index=cov.index)


def black_litterman(cov: pd.DataFrame, w_prior: pd.Series, views: list[dict], delta: float, tau: float = 0.05,
                    rf: float = 0.0) -> dict:
    """Returns prior, posterior expected returns (total, i.e. including rf) and the view matrices.

    views: {"type": "absolute", "asset": "AAPL", "return": 0.10, "confidence": 0.6}
           {"type": "relative", "long": "AAPL", "short": "MSFT", "return": 0.03, "confidence": 0.5}
    Absolute view returns are total returns; they are converted to excess returns internally.
    """
    names = list(cov.index)
    S = cov.to_numpy()
    n = len(names)
    w = w_prior.reindex(names).fillna(0.0).to_numpy()
    if abs(w.sum()) > 0:
        w = w / w.sum()
    pi = delta * S @ w
    P, Q, conf, desc = [], [], [], []
    for v in views:
        p = np.zeros(n)
        if v.get("type", "absolute") == "absolute":
            if v["asset"] not in names:
                raise ValueError(f"view asset {v['asset']} is not in the portfolio")
            p[names.index(v["asset"])] = 1.0
            q = float(v["return"]) - rf
            desc.append(f"{v['asset']} returns {float(v['return']):.1%}")
        else:
            for k in ("long", "short"):
                if v[k] not in names:
                    raise ValueError(f"view asset {v[k]} is not in the portfolio")
            p[names.index(v["long"])] = 1.0
            p[names.index(v["short"])] = -1.0
            q = float(v["return"])
            desc.append(f"{v['long']} beats {v['short']} by {q:.1%}")
        c = min(max(float(v.get("confidence", 0.5)), 1e-4), 0.9999)
        P.append(p)
        Q.append(q)
        conf.append(c)
    tS = tau * S
    tS_inv = np.linalg.inv(tS)
    if P:
        P_, Q_ = np.array(P), np.array(Q)
        omega = np.diag([tau * (p @ S @ p) * (1 - c) / c for p, c in zip(P_, conf)])
        Om_inv = np.linalg.inv(omega)
        M = np.linalg.inv(tS_inv + P_.T @ Om_inv @ P_)
        mu = M @ (tS_inv @ pi + P_.T @ Om_inv @ Q_)
    else:
        M = np.linalg.inv(tS_inv)
        mu = pi.copy()
    S_post = S + M
    view_rows = []
    for i, d in enumerate(desc):
        p = np.array(P[i])
        view_rows.append({"view": d, "confidence": conf[i], "view_value": Q[i] + (rf if views[i].get("type", "absolute") == "absolute" else 0.0),
                          "prior_implied": float(p @ pi) + (rf if views[i].get("type", "absolute") == "absolute" else 0.0),
                          "posterior": float(p @ mu) + (rf if views[i].get("type", "absolute") == "absolute" else 0.0)})
    return {
        "delta": delta, "tau": tau, "risk_free": rf,
        "prior_returns": dict(zip(names, (pi + rf).tolist())),
        "posterior_returns": dict(zip(names, (mu + rf).tolist())),
        "posterior_cov": pd.DataFrame(S_post, index=names, columns=names),
        "views": view_rows,
        "unconstrained_weights": dict(zip(names, (np.linalg.solve(delta * S_post, mu)).tolist())),
    }


def trade_list(current: dict[str, float], target: dict[str, float], cost_bps: float = 0.0, min_trade: float = 0.0025) -> dict:
    names = sorted(set(current) | set(target))
    rows = []
    for t in names:
        d = target.get(t, 0.0) - current.get(t, 0.0)
        if abs(d) >= min_trade:
            rows.append({"ticker": t, "current": current.get(t, 0.0), "target": target.get(t, 0.0), "change": d,
                         "action": "BUY" if d > 0 else "SELL"})
    turnover = 0.5 * sum(abs(target.get(t, 0.0) - current.get(t, 0.0)) for t in names)
    return {"trades": sorted(rows, key=lambda r: -abs(r["change"])), "turnover": turnover,
            "estimated_cost": turnover * 2 * cost_bps / 1e4}
