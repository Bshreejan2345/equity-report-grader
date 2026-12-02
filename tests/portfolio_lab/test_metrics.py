import math

import numpy as np
import pandas as pd
import pytest

from portfolio_lab.engine import metrics as M
from portfolio_lab.engine import returns as R


def months(n, start="2010-01-31"):
    return pd.date_range(start, periods=n, freq="ME")


def synthetic(n=240, beta=1.3, alpha=0.002, rf=0.001, seed=7):
    rng = np.random.default_rng(seed)
    idx = months(n)
    b = pd.Series(rng.normal(0.008, 0.04, n), idx)
    r = pd.Series(alpha + rf + beta * (b - rf) + rng.normal(0, 0.02, n), idx)
    return r, b, pd.Series(rf, idx)


def test_sortino_hand_computed():
    idx = months(4)
    r = pd.Series([0.02, -0.01, 0.03, -0.02], idx)
    b = pd.Series([0.01, -0.02, 0.02, 0.0], idx)
    rf = pd.Series(0.0, idx)
    out = M.security_metrics(r, b, rf, "M", mar=0.0)
    dd = math.sqrt((0.01 ** 2 + 0.02 ** 2) / 4) * math.sqrt(12)       # all periods in the denominator
    assert out["risk"]["downside_deviation"] == pytest.approx(dd)
    assert out["ratios"]["sortino"] == pytest.approx(0.005 * 12 / dd)
    # Omega at 0: gains 0.05 / losses 0.03
    assert out["ratios"]["omega"] == pytest.approx(0.05 / 0.03)


def test_sharpe_beta_alpha_recovered():
    r, b, rf = synthetic()
    out = M.security_metrics(r, b, rf, "M")
    re = r - rf
    assert out["ratios"]["sharpe"] == pytest.approx(re.mean() / re.std(ddof=1) * math.sqrt(12))
    lo, hi = out["capm"]["beta_ci95"]
    assert lo < 1.3 < hi
    lo, hi = out["capm"]["alpha_ci95"]
    assert lo < 0.002 * 12 < hi
    assert all(c["passed"] for c in out["checks"])


def test_leveraged_benchmark_has_zero_m2_alpha():
    # A 2x levered benchmark (rf = 0) has the benchmark's Sharpe, so M2 equals the benchmark's return.
    _, b, _ = synthetic()
    rf = pd.Series(0.0, b.index)
    out = M.security_metrics(2 * b, b, rf, "M")
    assert out["ratios"]["m2_alpha"] == pytest.approx(0.0, abs=1e-12)
    assert out["capm"]["beta"] == pytest.approx(2.0)
    assert out["ratios"]["treynor"] == pytest.approx(b.mean() * 12)


def test_m2_definition():
    r, b, rf = synthetic()
    out = M.security_metrics(r, b, rf, "M")
    expected = rf.mean() * 12 + out["ratios"]["sharpe"] * b.std(ddof=1) * math.sqrt(12)
    assert out["ratios"]["m2"] == pytest.approx(expected)


def test_information_ratio_and_tracking_error():
    r, b, rf = synthetic()
    out = M.security_metrics(r, b, rf, "M")
    a = r - b
    te = a.std(ddof=1) * math.sqrt(12)
    assert out["risk"]["tracking_error"] == pytest.approx(te)
    assert out["ratios"]["information_ratio"] == pytest.approx(a.mean() * 12 / te)


def test_max_drawdown_dates():
    idx = months(4)
    r = pd.Series([0.1, -0.5, 0.2, 1.0], idx)
    mdd = R.max_drawdown(r)
    assert mdd["max_drawdown"] == pytest.approx(-0.5)
    assert mdd["peak"] == str(idx[0].date())
    assert mdd["trough"] == str(idx[1].date())
    assert mdd["recovery"] == str(idx[3].date())


def test_historical_var_is_quantile():
    r, b, rf = synthetic()
    out = M.security_metrics(r, b, rf, "M")
    assert out["risk"]["var"]["var_historical"] == pytest.approx(np.quantile(r, 0.05))
    assert out["risk"]["var"]["cvar_historical"] <= out["risk"]["var"]["var_historical"]


def test_compounding_preserves_total_return():
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2020-01-01", periods=500)
    d = pd.Series(rng.normal(0.0004, 0.01, len(idx)), idx)
    for f in ("W", "M"):
        p = R.compound(d, f)
        assert (1 + p).prod() == pytest.approx((1 + d).prod())


def test_small_sample_warning():
    r, b, rf = synthetic(n=20)
    out = M.security_metrics(r, b, rf, "M")
    assert any("observations" in w for w in out["warnings"])
