"""Return-series reconciliation (the L2 layer, mirroring equity_grader/agents/reconcile.py).

Two checks per ticker over the analysis window:
1. Internal rebuild: the source's adjusted-close returns vs returns rebuilt from its own close + dividends.
   Catches broken dividend or split adjustments inside one vendor.
2. Cross-source: primary vs every other registered source, day by day. Each break gets a fingerprint:
   SPLIT (return ratio is an integer split ratio), DIVIDEND (gap equals one source's dividend yield),
   PERIOD_SHIFT (one series lags the other by a day), DATE_COVERAGE, or UNEXPLAINED.

Status per ticker: MATCH / MATCH_AFTER_NORMALIZATION / EXPLAINED_VARIANCE / UNRESOLVED / SINGLE_SOURCE.
The primary source's series is always the golden series; the status says how far it can be trusted.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .sources import PriceHistory

DAY_TOL = 0.0005        # 5 bp daily
CUM_TOL = 0.001         # 0.1% cumulative
CUM_EXPLAINED = 0.005   # 0.5% cumulative


def _window(s: pd.Series, start, end) -> pd.Series:
    return s.loc[(s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))]


def _cum(r: pd.Series) -> float:
    return float((1 + r).prod() - 1)


def rebuild_check(ph: PriceHistory, start, end) -> dict:
    a = _window(ph.total_return, start, end)
    b = _window(ph.rebuilt_total_return(), start, end).reindex(a.index)
    d = (a - b).dropna()
    big = d[d.abs() > DAY_TOL]
    div_days = set(ph.frame.index[ph.frame["dividends"] > 0])
    split_days = set(ph.frame.index[ph.frame["splits"] != 1])
    breaks = []
    for day, gap in big.abs().sort_values(ascending=False).items():
        kind = "DIVIDEND_CONVENTION" if day in div_days else "SPLIT" if day in split_days else "UNEXPLAINED"
        breaks.append({"date": str(day.date()), "gap_bp": round(float(gap) * 1e4, 2), "fingerprint": kind})
    cum_gap = _cum(a) - _cum(b.fillna(0))
    unexplained = [x for x in breaks if x["fingerprint"] == "UNEXPLAINED"]
    return {
        "check": "adj_close returns vs close+dividend rebuild",
        "days": int(len(d)),
        "breaks": len(breaks),
        "unexplained": len(unexplained),
        "cumulative_gap": round(float(cum_gap), 6),
        "passed": not unexplained and abs(cum_gap) < CUM_EXPLAINED,
        "top_breaks": breaks[:5],
    }


def _fingerprint(day, ra: float, rb: float, pa: PriceHistory, pb: PriceHistory, a: pd.Series, b: pd.Series) -> str:
    ratio = (1 + ra) / (1 + rb) if (1 + rb) else np.nan
    for k in (2, 3, 4, 5, 8, 10, 20):
        if np.isfinite(ratio) and (abs(ratio - k) / k < 0.02 or abs(ratio - 1 / k) * k < 0.02):
            return "SPLIT"
    for ph in (pa, pb):
        fr = ph.frame
        if day in fr.index and fr.loc[day, "dividends"] > 0:
            prev = fr["close"].shift(1).get(day)
            if prev and abs(abs(ra - rb) - fr.loc[day, "dividends"] / prev) < DAY_TOL:
                return "DIVIDEND"
    i = a.index.get_loc(day)
    for lag in (-1, 1):
        j = i + lag
        if 0 <= j < len(b) and abs(a.iloc[i] - b.iloc[j]) < DAY_TOL:
            return "PERIOD_SHIFT"
    return "UNEXPLAINED"


def cross_source(pa: PriceHistory, pb: PriceHistory, start, end) -> dict:
    a_full = _window(pa.total_return, start, end)
    b_full = _window(pb.total_return, start, end)
    common = a_full.index.intersection(b_full.index)
    a, b = a_full.reindex(common), b_full.reindex(common)
    only_a = len(a_full.index.difference(common))
    only_b = len(b_full.index.difference(common))
    d = a - b
    breaks = []
    for day in d.index[d.abs() > DAY_TOL]:
        breaks.append({"date": str(day.date()), "gap_bp": round(float(abs(d[day])) * 1e4, 2),
                       "fingerprint": _fingerprint(day, float(a[day]), float(b[day]), pa, pb, a, b)})
    if only_a or only_b:
        breaks.append({"date": "-", "gap_bp": None, "fingerprint": "DATE_COVERAGE",
                       "detail": f"{only_a} dates only in {pa.source}, {only_b} only in {pb.source}"})
    cum_gap = _cum(a) - _cum(b)
    unexplained = [x for x in breaks if x["fingerprint"] == "UNEXPLAINED"]
    corr = float(a.corr(b)) if len(a) > 2 else float("nan")
    if not breaks and abs(cum_gap) < CUM_TOL:
        status = "MATCH"
    elif not unexplained and abs(cum_gap) < CUM_EXPLAINED:
        status = "MATCH_AFTER_NORMALIZATION"
    elif abs(cum_gap) < CUM_EXPLAINED:
        status = "EXPLAINED_VARIANCE"
    else:
        status = "UNRESOLVED"
    breaks.sort(key=lambda x: -(x["gap_bp"] or 0))
    return {"other": pb.source, "days": int(len(common)), "status": status, "correlation": round(corr, 6),
            "cumulative_gap": round(float(cum_gap), 6), "breaks": len(breaks),
            "unexplained": len(unexplained), "top_breaks": breaks[:5]}


def reconcile(histories: list[PriceHistory], start, end) -> dict:
    """histories[0] is primary. Returns the provenance record for one ticker."""
    primary = histories[0]
    rec = {"ticker": primary.ticker, "golden_source": primary.source,
           "sources": [h.source for h in histories], "meta": primary.meta,
           "rebuild": rebuild_check(primary, start, end), "cross": []}
    for other in histories[1:]:
        rec["cross"].append(cross_source(primary, other, start, end))
    if not rec["cross"]:
        rec["status"] = "SINGLE_SOURCE"
    else:
        order = ["MATCH", "MATCH_AFTER_NORMALIZATION", "EXPLAINED_VARIANCE", "UNRESOLVED"]
        rec["status"] = max((c["status"] for c in rec["cross"]), key=order.index)
    rec["confidence"] = confidence(rec)
    return rec


def confidence(rec: dict) -> float:
    """Same shape as the grader's golden-record confidence: single source capped at 0.85."""
    base = {"MATCH": 1.0, "MATCH_AFTER_NORMALIZATION": 0.95, "EXPLAINED_VARIANCE": 0.85,
            "UNRESOLVED": 0.5, "SINGLE_SOURCE": 0.85}[rec["status"]]
    if not rec["rebuild"]["passed"]:
        base *= 0.8
    return round(base, 3)
