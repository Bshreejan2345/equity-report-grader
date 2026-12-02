"""OLS with Newey-West (HAC) standard errors, in numpy (no statsmodels dependency)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats


def newey_west_lags(n: int) -> int:
    return int(math.floor(4 * (n / 100.0) ** (2.0 / 9.0)))


def ols(y: pd.Series, X: pd.DataFrame, add_const: bool = True, hac: bool = True, lags: int | None = None) -> dict:
    """Regress y on X. Returns coefficients with HAC (Bartlett kernel) or classical SEs, t, p, R2."""
    data = pd.concat([y.rename("__y"), X], axis=1, join="inner").dropna()
    yv = data["__y"].to_numpy(float)
    names = list(X.columns)
    Xv = data[names].to_numpy(float)
    if add_const:
        Xv = np.column_stack([np.ones(len(Xv)), Xv])
        names = ["const"] + names
    n, k = Xv.shape
    if n <= k + 1:
        raise ValueError(f"not enough observations ({n}) for {k} regressors")
    XtX_inv = np.linalg.pinv(Xv.T @ Xv)
    beta = XtX_inv @ Xv.T @ yv
    resid = yv - Xv @ beta
    if hac:
        L = newey_west_lags(n) if lags is None else lags
        u = Xv * resid[:, None]
        S = u.T @ u
        for l in range(1, L + 1):
            w = 1 - l / (L + 1)
            G = u[l:].T @ u[:-l]
            S += w * (G + G.T)
        cov = XtX_inv @ S @ XtX_inv * n / (n - k)
    else:
        L = 0
        s2 = resid @ resid / (n - k)
        cov = XtX_inv * s2
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, beta / se, np.nan)
    p = 2 * stats.t.sf(np.abs(t), df=n - k)
    ss_tot = ((yv - yv.mean()) ** 2).sum()
    r2 = 1 - (resid @ resid) / ss_tot if ss_tot > 0 else float("nan")
    return {
        "n": int(n), "k": int(k), "lags": L, "se_type": "Newey-West HAC" if hac else "classical",
        "coef": dict(zip(names, beta.tolist())), "se": dict(zip(names, se.tolist())),
        "t": dict(zip(names, t.tolist())), "p": dict(zip(names, p.tolist())),
        "r2": float(r2), "adj_r2": float(1 - (1 - r2) * (n - 1) / (n - k)) if n > k else float("nan"),
        "resid_std": float(np.std(resid, ddof=k)), "resid": pd.Series(resid, index=data.index),
        "index": data.index,
    }
