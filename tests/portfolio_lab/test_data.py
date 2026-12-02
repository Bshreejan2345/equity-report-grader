import io
import os
import zipfile

import numpy as np
import pandas as pd
import pytest

from portfolio_lab.data import reconcile as REC
from portfolio_lab.data.sources import CsvSource, FrenchSource, PriceHistory, risk_free_daily

NETWORK = os.environ.get("PL_NETWORK") == "1"


def history(source="a", n=60, seed=0, split_day=None):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2022-01-03", periods=n)
    close = 100 * np.cumprod(1 + rng.normal(0, 0.01, n))
    df = pd.DataFrame({"close": close, "dividends": 0.0, "splits": 1.0, "volume": 1e6}, index=idx)
    df.iloc[20, df.columns.get_loc("dividends")] = 0.5
    tr = ((df["close"] + df["dividends"]) / df["close"].shift(1)).fillna(1.0)
    df["adj_close"] = df["close"].iloc[0] * tr.cumprod()
    if split_day is not None:   # a vendor that forgot to adjust a 2:1 split
        df.loc[df.index[split_day]:, "adj_close"] /= 2
    return PriceHistory("TEST", source, df)


def test_rebuild_matches_when_adjustment_is_consistent():
    rec = REC.rebuild_check(history(), "2022-01-01", "2022-12-31")
    assert rec["passed"] and rec["breaks"] == 0


def test_cross_source_match_and_split_fingerprint():
    a, b = history("a"), history("b")
    assert REC.cross_source(a, b, "2022-01-01", "2022-12-31")["status"] == "MATCH"
    bad = history("b", split_day=30)
    res = REC.cross_source(a, bad, "2022-01-01", "2022-12-31")
    assert res["top_breaks"][0]["fingerprint"] == "SPLIT"
    assert res["status"] == "UNRESOLVED"     # cumulative gap is 50%


def test_reconcile_single_source_confidence_cap():
    rec = REC.reconcile([history()], "2022-01-01", "2022-12-31")
    assert rec["status"] == "SINGLE_SOURCE" and rec["confidence"] == 0.85


def test_constant_risk_free_accrues_by_calendar_days():
    idx = pd.DatetimeIndex(["2024-01-05", "2024-01-08", "2024-01-09"])   # Fri, Mon, Tue
    rf, _ = risk_free_daily("const:0.05", idx)
    assert rf.iloc[1] == pytest.approx(1.05 ** (3 / 365) - 1)
    assert rf.iloc[2] == pytest.approx(1.05 ** (1 / 365) - 1)


def test_csv_source_builds_total_return(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("Date,Close,Dividends\n2024-01-02,100,0\n2024-01-03,99,1\n2024-01-04,101,0\n")
    ph = CsvSource({"X": str(p)}).fetch("X")
    assert ph.total_return.iloc[0] == pytest.approx(0.0)         # (99 + 1) / 100 - 1
    assert ph.total_return.iloc[1] == pytest.approx(101 / 99 - 1)


def test_french_parser(tmp_path):
    body = ("Header text\n\n,Mkt-RF,SMB,HML,RF\n20240102,  1.00, -0.50,  0.20,  0.02\n"
            "20240103, -2.00,  0.10,  0.00,  0.02\n\nCopyright\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("F-F_Research_Data_Factors_daily.csv", body)
    src = FrenchSource(cache=str(tmp_path))
    with open(os.path.join(src.cache, "F-F_Research_Data_Factors_daily_CSV.zip"), "wb") as f:
        f.write(buf.getvalue())
    df = src.daily("ff3")
    assert list(df.columns) == ["Mkt-RF", "SMB", "HML", "RF"]
    assert df.iloc[1]["Mkt-RF"] == pytest.approx(-0.02)


@pytest.mark.skipif(not NETWORK, reason="set PL_NETWORK=1 to run live-data tests")
def test_live_spy_tracks_its_index():
    from portfolio_lab import service as S
    r = S.analyze_security("SPY", "^SP500TR", "2019-01-01", "2024-12-31", "M", factors=None, charts=False)
    assert r["capm"]["beta"] == pytest.approx(1.0, abs=0.02)
    assert -0.003 < r["capm"]["alpha_annualised"] < 0.0005       # about minus the expense ratio
    assert all(c["passed"] for c in r["checks"])
