"""Return arithmetic: windowing, compounding to a frequency, annualisation helpers, drawdowns."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import FREQUENCIES


def window(df, start=None, end=None):
    idx = df.index
    m = np.ones(len(idx), dtype=bool)
    if start is not None:
        m &= idx >= pd.Timestamp(start)
    if end is not None:
        m &= idx <= pd.Timestamp(end)
    return df.loc[m]


def compound(returns: pd.DataFrame | pd.Series, freq: str) -> pd.DataFrame | pd.Series:
    """Compound daily simple returns into W or M periods. Labels are period ends; empty periods dropped."""
    rule = FREQUENCIES[freq][0]
    if rule is None:
        return returns
    grouped = (1 + returns).resample(rule)
    out = grouped.prod(min_count=1) - 1
    counts = returns.resample(rule).count()
    if isinstance(out, pd.DataFrame):
        out = out[counts.max(axis=1) > 0]
    else:
        out = out[counts > 0]
    if len(out) and out.index[-1] > returns.index[-1]:
        # a partial last period is labelled with its real last date, never a future period end
        out.index = out.index[:-1].append(pd.DatetimeIndex([returns.index[-1]]))
    return out


def partial_periods(daily_index: pd.DatetimeIndex, freq: str, start, end) -> list[str]:
    """Warn when the first/last period is cut by the chosen dates (common with monthly data)."""
    if freq == "D" or len(daily_index) == 0:
        return []
    notes = []
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    if freq == "M":
        if s.day > 7:
            notes.append(f"first month is partial (starts {s.date()})")
        if (e + pd.offsets.MonthEnd(0) - e).days > 7:
            notes.append(f"last month is partial (ends {e.date()})")
    elif freq == "W":
        if s.weekday() not in (0,):
            notes.append("first week is partial")
    return notes


def periods_per_year(freq: str) -> int:
    return FREQUENCIES[freq][1]


def min_obs(freq: str) -> int:
    return FREQUENCIES[freq][2]


def wealth(r: pd.Series, start_value: float = 1.0) -> pd.Series:
    return start_value * (1 + r).cumprod()


def drawdown_series(r: pd.Series) -> pd.Series:
    w = wealth(r)
    peak = np.maximum.accumulate(np.r_[1.0, w.values])[1:]
    return pd.Series(w.values / peak - 1, index=r.index)


def max_drawdown(r: pd.Series) -> dict:
    """Max drawdown with peak, trough, recovery dates and durations (in periods and calendar days)."""
    if len(r) == 0:
        return {"max_drawdown": None}
    w = wealth(r).values
    w0 = np.r_[1.0, w]
    peak_val = np.maximum.accumulate(w0)
    dd = w0 / peak_val - 1
    t = int(np.argmin(dd))
    if dd[t] >= 0:
        return {"max_drawdown": 0.0, "peak": None, "trough": None, "recovery": None,
                "length_periods": 0, "recovery_periods": 0}
    p = int(np.argmax(w0[: t + 1] == peak_val[t]))   # first index reaching that peak
    rec = next((i for i in range(t + 1, len(w0)) if w0[i] >= peak_val[t]), None)
    dates = [r.index[0] - (r.index[1] - r.index[0]) if len(r) > 1 else r.index[0]] + list(r.index)
    return {
        "max_drawdown": float(dd[t]),
        "peak": str(dates[p].date()), "trough": str(dates[t].date()),
        "recovery": str(dates[rec].date()) if rec is not None else None,
        "length_periods": t - p,
        "recovery_periods": (rec - t) if rec is not None else None,
        "underwater_days": ((dates[rec] if rec is not None else dates[-1]) - dates[p]).days,
    }


def annual_to_period(rate: float, ppy: int) -> float:
    return (1 + rate) ** (1 / ppy) - 1


def calendar_years(r: pd.Series) -> pd.Series:
    out = (1 + r).groupby(r.index.year).prod() - 1
    out.index = out.index.astype(str)
    return out
