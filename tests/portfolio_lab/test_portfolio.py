import math

import numpy as np
import pandas as pd
import pytest

from portfolio_lab.engine import optimize as O
from portfolio_lab.engine import portfolio as P


def daily_returns(n=300, k=3, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2021-01-01", periods=n)
    return pd.DataFrame(rng.normal(0.0005, 0.012, (n, k)), idx, columns=list("ABC")[:k])


def test_daily_rebalance_keeps_target_weights():
    X = daily_returns()
    sim = P.simulate_weights(X, {"A": 0.5, "B": 0.3, "C": 0.2}, "D")
    assert np.allclose(sim["weights"].to_numpy(), [0.5, 0.3, 0.2])
    assert np.allclose(sim["returns"], X @ np.array([0.5, 0.3, 0.2]))


def test_buy_and_hold_equals_weighted_growth():
    X = daily_returns()
    w = {"A": 0.5, "B": 0.3, "C": 0.2}
    sim = P.simulate_weights(X, w, "none")
    expected = sum(w[c] * (1 + X[c]).prod() for c in w) - 1
    assert (1 + sim["returns"]).prod() - 1 == pytest.approx(expected)
    assert sim["rebalances"] == 0


def test_contributions_sum_with_costs():
    X = daily_returns()
    sim = P.simulate_weights(X, {"A": 0.6, "B": 0.4}, "M", cost_bps=25)
    c = P.contributions(sim["weights"], X, sim["returns"], sim["costs"])
    assert c["check"]["passed"]
    assert c["by_holding"]["TRADING_COSTS"] < 0


def test_risk_decomposition_diagonal_cov():
    cov = pd.DataFrame(np.diag([0.04, 0.01, 0.09]), index=list("ABC"), columns=list("ABC"))
    w = pd.Series([0.3, 0.5, 0.2], index=list("ABC"))
    d = P.risk_decomposition(w, cov)
    var = 0.3 ** 2 * 0.04 + 0.5 ** 2 * 0.01 + 0.2 ** 2 * 0.09
    assert d["portfolio_volatility"] == pytest.approx(math.sqrt(var))
    assert d["holdings"][0]["pct_of_risk"] == pytest.approx(0.3 ** 2 * 0.04 / var)
    assert d["checks"][0]["passed"]


def test_diversification_uncorrelated_equal_vol():
    n = 4
    cov = pd.DataFrame(np.eye(n) * 0.04, index=list("ABCD"), columns=list("ABCD"))
    w = pd.Series(0.25, index=list("ABCD"))
    d = P.diversification(w, cov)
    assert d["diversification_ratio"] == pytest.approx(2.0)          # sqrt(N)
    assert d["effective_number_of_bets"] == pytest.approx(4.0)
    assert d["effective_n_holdings"] == pytest.approx(4.0)


def test_brinson_textbook():
    segs = ["Eq", "Bd"]
    bf = P.brinson_fachler(pd.Series([0.5, 0.5], segs), pd.Series([0.10, 0.02], segs),
                           pd.Series([0.6, 0.4], segs), pd.Series([0.08, 0.03], segs))
    assert bf["allocation"].sum() == pytest.approx(-0.005)
    assert bf["selection"].sum() == pytest.approx(0.008)
    assert bf["interaction"].sum() == pytest.approx(-0.003)
    total = bf["allocation"].sum() + bf["selection"].sum() + bf["interaction"].sum()
    assert total == pytest.approx(bf["Rp"] - bf["Rb"])


def test_brinson_multi_period_links():
    X = daily_returns(400, 3)
    sim = P.simulate_weights(X, {"A": 0.5, "B": 0.3, "C": 0.2}, "M")
    seg_ret = pd.DataFrame({"S1": X["A"] * 0.8, "S2": X["B"] * 0.5})
    out = P.brinson_multi({"A": "S1", "B": "S2", "C": "S2"}, sim["weights"], X, sim["returns"],
                          {"S1": 0.6, "S2": 0.4}, seg_ret)
    assert out["check"]["passed"], out["check"]


def test_xirr_one_year():
    t0 = pd.Timestamp("2020-01-01")
    assert P.xirr([(t0, -1000.0), (t0 + pd.Timedelta(days=365), 1100.0)]) == pytest.approx(0.10, abs=1e-6)


def test_transactions_twr_and_implicit_deposit():
    idx = pd.bdate_range("2023-01-02", periods=5)
    prices = pd.DataFrame({"X": [100, 102, 104, 108, 110]}, index=idx, dtype=float)
    divs = pd.DataFrame({"X": 0.0}, index=idx)
    tx = pd.DataFrame([{"date": idx[0], "ticker": "X", "action": "BUY", "shares": 10, "price": 100, "fees": 0, "amount": None}])
    sim = P.simulate_transactions(tx, prices, divs)
    assert sim["twr_total"] == pytest.approx(0.10)
    assert sim["implicit_deposits"] == 1
    assert sim["end_value"] == pytest.approx(1100)


def test_transactions_twr_ignores_cash_flow_timing():
    idx = pd.bdate_range("2023-01-02", periods=3)
    prices = pd.DataFrame({"X": [100, 110, 121]}, index=idx, dtype=float)
    divs = pd.DataFrame({"X": 0.0}, index=idx)
    tx = pd.DataFrame([
        {"date": idx[0], "ticker": "X", "action": "BUY", "shares": 1, "price": 100, "fees": 0, "amount": None},
        {"date": idx[1], "ticker": "X", "action": "BUY", "shares": 10, "price": 110, "fees": 0, "amount": None},
    ])
    sim = P.simulate_transactions(tx, prices, divs)
    assert sim["twr_total"] == pytest.approx(0.21)       # 10% then 10%, regardless of the big second buy


def test_ledoit_wolf_properties():
    X = daily_returns(60, 3).to_numpy()
    C, delta = P.ledoit_wolf(X)
    assert 0 <= delta <= 1
    assert np.all(np.linalg.eigvalsh(C) > 0)


def test_min_variance_and_max_sharpe_closed_form():
    cov = pd.DataFrame(np.diag([0.04, 0.01]), index=["A", "B"], columns=["A", "B"])
    mu = pd.Series([0.10, 0.05], index=["A", "B"])
    mv = O.min_variance(mu, cov)
    assert mv["weights"]["A"] == pytest.approx(0.2, abs=1e-4)       # proportional to 1/var
    ms = O.max_sharpe(mu, cov, rf=0.0)
    raw = np.array([0.10 / 0.04, 0.05 / 0.01])
    assert ms["weights"]["A"] == pytest.approx(raw[0] / raw.sum(), abs=1e-3)


def test_black_litterman_no_views_returns_prior():
    cov = pd.DataFrame([[0.04, 0.01], [0.01, 0.02]], index=["A", "B"], columns=["A", "B"])
    w = pd.Series([0.6, 0.4], index=["A", "B"])
    bl = O.black_litterman(cov, w, [], delta=2.5, rf=0.02)
    assert bl["posterior_returns"] == pytest.approx(bl["prior_returns"])
    # with no views the unconstrained optimum ~ prior weights scaled by 1/(1+tau)
    uw = pd.Series(bl["unconstrained_weights"])
    assert (uw / uw.sum()).to_numpy() == pytest.approx(w.to_numpy(), abs=1e-6)


def test_black_litterman_full_confidence_view():
    cov = pd.DataFrame([[0.04, 0.01], [0.01, 0.02]], index=["A", "B"], columns=["A", "B"])
    w = pd.Series([0.6, 0.4], index=["A", "B"])
    bl = O.black_litterman(cov, w, [{"type": "absolute", "asset": "A", "return": 0.15, "confidence": 0.9999}], 2.5, rf=0.02)
    assert bl["posterior_returns"]["A"] == pytest.approx(0.15, abs=1e-3)
    rel = O.black_litterman(cov, w, [{"type": "relative", "long": "B", "short": "A", "return": 0.02, "confidence": 0.9999}], 2.5)
    assert rel["posterior_returns"]["B"] - rel["posterior_returns"]["A"] == pytest.approx(0.02, abs=1e-3)


def test_trade_list_turnover():
    t = O.trade_list({"A": 0.5, "B": 0.5}, {"A": 0.7, "B": 0.3}, cost_bps=10)
    assert t["turnover"] == pytest.approx(0.2)
    assert t["estimated_cost"] == pytest.approx(0.4 * 10 / 1e4)
