"""Source adapters. Each returns a PriceHistory in one data contract.

Contract (per ticker, daily, exchange-local dates):
  close      split-adjusted close (price-return basis)
  adj_close  split- and dividend-adjusted close (total-return index)
  dividends  cash dividend per (split-adjusted) share on its ex-date, 0 elsewhere
  splits     split ratio on its effective date (2.0 = 2-for-1), 1 elsewhere
  volume     shares traded

Adapters:
  YahooSource   free, no key. Unofficial endpoint: fine for personal research, do not redistribute data.
  TiingoSource  free tier with a key (TIINGO_API_KEY). Second independent source for reconciliation.
  CsvSource     user files (e.g. a CRSP or FactSet export) for offline or licensed data.
  FredSource    risk-free rates (DTB3, DGS1MO, ...).
  FrenchSource  Fama-French factor returns (Ken French Data Library).
"""
from __future__ import annotations

import io
import json
import os
import time
import urllib.parse
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

from .. import config

UA = {"User-Agent": "Mozilla/5.0 (PortfolioLab research client)"}
CACHE_MAX_AGE_S = 12 * 3600


class SourceError(Exception):
    pass


@dataclass
class PriceHistory:
    ticker: str
    source: str
    frame: pd.DataFrame                     # index: DatetimeIndex; columns: close, adj_close, dividends, splits, volume
    meta: dict = field(default_factory=dict)

    @property
    def total_return(self) -> pd.Series:
        """Daily total returns from the adjusted close."""
        return self.frame["adj_close"].pct_change().dropna()

    def rebuilt_total_return(self) -> pd.Series:
        """Daily total returns rebuilt independently from close + dividends: (P_t + D_t) / P_{t-1} - 1."""
        c = self.frame["close"]
        return ((c + self.frame["dividends"]) / c.shift(1) - 1).dropna()


def _fresh(path: str, max_age: float = CACHE_MAX_AGE_S) -> bool:
    return os.path.exists(path) and (time.time() - os.path.getmtime(path)) < max_age


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name)


def _get(url: str, **kw) -> requests.Response:
    r = requests.get(url, headers=UA, timeout=60, **kw)
    if r.status_code != 200:
        raise SourceError(f"{url.split('?')[0]} returned HTTP {r.status_code}")
    return r


# ----------------------------------------------------------------------------------------------
# Prices
# ----------------------------------------------------------------------------------------------
class PriceSource:
    name = "base"

    def __init__(self, cache: str | None = None) -> None:
        self.cache = os.path.join(cache or config.cache_dir(), "prices")
        os.makedirs(self.cache, exist_ok=True)

    def available(self) -> bool:
        return True

    def fetch(self, ticker: str) -> PriceHistory:
        """Full daily history (cached). Falls back to a stale cache when the network fails."""
        base = os.path.join(self.cache, f"{self.name}_{_safe(ticker.upper())}")
        csv_p, meta_p = base + ".csv", base + ".json"
        if _fresh(csv_p):
            return self._load(ticker, csv_p, meta_p)
        try:
            ph = self._download(ticker)
        except Exception as e:
            if os.path.exists(csv_p):
                ph = self._load(ticker, csv_p, meta_p)
                ph.meta["stale_cache"] = f"network failed ({e}); using cache from " + \
                    datetime.fromtimestamp(os.path.getmtime(csv_p)).strftime("%Y-%m-%d %H:%M")
                return ph
            raise
        ph.frame.to_csv(csv_p, index_label="date")
        with open(meta_p, "w", encoding="utf-8") as f:
            json.dump(ph.meta, f, default=str)
        return ph

    def _load(self, ticker: str, csv_p: str, meta_p: str) -> PriceHistory:
        df = pd.read_csv(csv_p, index_col="date", parse_dates=["date"])
        meta = {}
        if os.path.exists(meta_p):
            with open(meta_p, encoding="utf-8") as f:
                meta = json.load(f)
        return PriceHistory(ticker.upper(), self.name, df, meta)

    def _download(self, ticker: str) -> PriceHistory:  # pragma: no cover - abstract
        raise NotImplementedError


class YahooSource(PriceSource):
    name = "yahoo"
    URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"

    def _download(self, ticker: str) -> PriceHistory:
        sym = urllib.parse.quote(ticker.upper())
        params = {"period1": 0, "period2": int(time.time()) + 86400, "interval": "1d",
                  "events": "div|split", "includeAdjustedClose": "true"}
        js = _get(self.URL.format(sym=sym), params=params).json()
        res = (js.get("chart") or {}).get("result")
        if not res:
            err = (js.get("chart") or {}).get("error") or {}
            raise SourceError(f"Yahoo has no data for {ticker}: {err.get('description', 'unknown symbol')}")
        d = res[0]
        meta = d.get("meta", {})
        ts = d.get("timestamp") or []
        if not ts:
            raise SourceError(f"Yahoo returned no prices for {ticker}")
        off = int(meta.get("gmtoffset", 0))
        idx = pd.DatetimeIndex([datetime.fromtimestamp(t + off, tz=timezone.utc).date() for t in ts])
        q = d["indicators"]["quote"][0]
        adj = (d["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
        df = pd.DataFrame({"close": q["close"], "adj_close": adj, "volume": q.get("volume")}, index=idx)
        df["dividends"] = 0.0
        df["splits"] = 1.0
        ev = d.get("events") or {}
        for e in (ev.get("dividends") or {}).values():
            day = pd.Timestamp(datetime.fromtimestamp(e["date"] + off, tz=timezone.utc).date())
            if day in df.index:
                df.loc[day, "dividends"] += float(e["amount"])
        for e in (ev.get("splits") or {}).values():
            day = pd.Timestamp(datetime.fromtimestamp(e["date"] + off, tz=timezone.utc).date())
            if day in df.index and e.get("denominator"):
                df.loc[day, "splits"] = float(e["numerator"]) / float(e["denominator"])
        df = df[~df.index.duplicated(keep="last")].dropna(subset=["close", "adj_close"]).sort_index()
        info = {k: meta.get(k) for k in ("currency", "instrumentType", "longName", "shortName",
                                          "exchangeName", "exchangeTimezoneName", "firstTradeDate")}
        info["fetched"] = datetime.now().isoformat(timespec="seconds")
        info["provider_note"] = "Yahoo Finance chart endpoint (unofficial; personal research use)"
        return PriceHistory(ticker.upper(), self.name, df, info)


class TiingoSource(PriceSource):
    name = "tiingo"
    URL = "https://api.tiingo.com/tiingo/daily/{sym}/prices"

    def available(self) -> bool:
        return bool(config.get_secret("TIINGO_API_KEY"))

    def _download(self, ticker: str) -> PriceHistory:
        key = config.get_secret("TIINGO_API_KEY")
        if not key:
            raise SourceError("TIINGO_API_KEY is not set")
        if ticker.startswith("^"):
            raise SourceError("Tiingo has no index series")
        r = requests.get(self.URL.format(sym=urllib.parse.quote(ticker.lower())),
                         params={"startDate": "1970-01-01", "format": "json"},
                         headers={"Authorization": f"Token {key}", **UA}, timeout=60)
        if r.status_code != 200:
            raise SourceError(f"Tiingo returned HTTP {r.status_code} for {ticker}")
        rows = r.json()
        if not rows:
            raise SourceError(f"Tiingo returned no prices for {ticker}")
        raw = pd.DataFrame(rows)
        raw.index = pd.DatetimeIndex(pd.to_datetime(raw["date"]).dt.tz_localize(None).dt.normalize())
        # Tiingo 'close' is unadjusted; rebuild a split-adjusted close so the contract matches.
        split = raw["splitFactor"].astype(float).replace(0, 1.0)
        later = split[::-1].cumprod()[::-1].shift(-1).fillna(1.0)   # product of splits after each day
        df = pd.DataFrame({
            "close": raw["close"].astype(float) / later,
            "adj_close": raw["adjClose"].astype(float),
            "dividends": raw["divCash"].astype(float) / later,
            "splits": split,
            "volume": raw["volume"].astype(float) * later,
        }, index=raw.index)
        info = {"fetched": datetime.now().isoformat(timespec="seconds"), "provider_note": "Tiingo EOD API"}
        return PriceHistory(ticker.upper(), self.name, df.sort_index(), info)


class CsvSource(PriceSource):
    """Read prices from a user file. Needs a date column and either adj_close or close (+ optional dividends)."""
    name = "csv"

    def __init__(self, paths: dict[str, str] | None = None, cache: str | None = None) -> None:
        super().__init__(cache)
        self.paths = {k.upper(): v for k, v in (paths or {}).items()}

    def available(self) -> bool:
        return bool(self.paths)

    def fetch(self, ticker: str) -> PriceHistory:
        path = self.paths.get(ticker.upper())
        if not path:
            raise SourceError(f"no CSV registered for {ticker}")
        raw = pd.read_csv(path)
        cols = {c.lower().replace(" ", "_"): c for c in raw.columns}
        dcol = cols.get("date") or raw.columns[0]
        idx = pd.DatetimeIndex(pd.to_datetime(raw[dcol]))
        close = raw[cols["close"]] if "close" in cols else None
        adj = raw[cols["adj_close"]] if "adj_close" in cols else None
        if close is None and adj is None:
            raise SourceError(f"{path}: needs a 'close' or 'adj_close' column")
        df = pd.DataFrame(index=idx)
        df["close"] = (close if close is not None else adj).astype(float).values
        df["dividends"] = raw[cols["dividends"]].astype(float).values if "dividends" in cols else 0.0
        if adj is not None:
            df["adj_close"] = adj.astype(float).values
        else:   # rebuild a total-return index from close + dividends
            tr = ((df["close"] + df["dividends"]) / df["close"].shift(1)).fillna(1.0)
            df["adj_close"] = df["close"].iloc[0] * tr.cumprod()
        df["splits"] = 1.0
        df["volume"] = raw[cols["volume"]].astype(float).values if "volume" in cols else float("nan")
        return PriceHistory(ticker.upper(), self.name, df.sort_index(), {"provider_note": f"user file {os.path.basename(path)}"})


# ----------------------------------------------------------------------------------------------
# Risk-free and factors
# ----------------------------------------------------------------------------------------------
class FredSource:
    URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"

    def __init__(self, cache: str | None = None) -> None:
        self.cache = os.path.join(cache or config.cache_dir(), "fred")
        os.makedirs(self.cache, exist_ok=True)

    def series(self, sid: str) -> pd.Series:
        """Annual rate in percent, daily, as published (no forward fill)."""
        p = os.path.join(self.cache, f"{_safe(sid)}.csv")
        if not _fresh(p):
            try:
                txt = _get(self.URL.format(sid=urllib.parse.quote(sid))).text
                with open(p, "w", encoding="utf-8") as f:
                    f.write(txt)
            except Exception:
                if not os.path.exists(p):
                    raise
        df = pd.read_csv(p)
        s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
        s.index = pd.DatetimeIndex(pd.to_datetime(df.iloc[:, 0]))
        s.name = sid
        return s.dropna()


FRENCH_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FRENCH_SETS = {
    "ff3": "F-F_Research_Data_Factors_daily_CSV.zip",
    "ff5": "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
    "mom": "F-F_Momentum_Factor_daily_CSV.zip",
}


class FrenchSource:
    def __init__(self, cache: str | None = None) -> None:
        self.cache = os.path.join(cache or config.cache_dir(), "french")
        os.makedirs(self.cache, exist_ok=True)

    def daily(self, dataset: str) -> pd.DataFrame:
        """Daily factor returns as decimals (the library publishes percent)."""
        fn = FRENCH_SETS[dataset]
        p = os.path.join(self.cache, fn)
        if not _fresh(p, 7 * 86400):
            try:
                content = _get(FRENCH_BASE + fn).content
                with open(p, "wb") as f:
                    f.write(content)
            except Exception:
                if not os.path.exists(p):
                    raise
        with zipfile.ZipFile(p) as z:
            text = z.read(z.namelist()[0]).decode("latin1")
        rows, header = [], None
        for line in text.splitlines():
            parts = [x.strip() for x in line.split(",")]
            if header is None:
                if len(parts) > 1 and parts[0] == "" and parts[1]:
                    header = parts[1:]
                continue
            if len(parts[0]) == 8 and parts[0].isdigit():
                rows.append([parts[0]] + parts[1:1 + len(header)])
            elif rows:
                break   # end of the daily block
        df = pd.DataFrame(rows, columns=["date"] + header)
        df.index = pd.DatetimeIndex(pd.to_datetime(df.pop("date"), format="%Y%m%d"))
        df = df.apply(pd.to_numeric, errors="coerce") / 100.0
        df.columns = [c.strip() for c in df.columns]
        return df


def risk_free_daily(spec: str, dates: pd.DatetimeIndex, fred: FredSource | None = None,
                    french: FrenchSource | None = None) -> tuple[pd.Series, dict]:
    """Risk-free return earned over each interval (date_{t-1}, date_t], for the given trading dates.

    spec: 'DTB3' / any FRED id (annual % yield, accrued by calendar days / 365 at the prior day's rate),
          'french' (Ken French daily RF), 'zero', or 'const:0.04' (annual decimal).
    """
    info: dict = {"spec": spec}
    if len(dates) == 0:
        return pd.Series(dtype=float), info
    gaps = pd.Series(dates, index=dates).diff().dt.days.fillna(1).astype(float)
    if spec == "zero":
        rf = pd.Series(0.0, index=dates)
        info["source"] = "zero"
    elif spec.startswith("const:"):
        y = float(spec.split(":", 1)[1])
        rf = (1 + y) ** (gaps / 365.0) - 1
        info["source"] = f"constant {y:.4%} p.a."
    elif spec == "french":
        f = (french or FrenchSource()).daily("ff3")["RF"]
        rf = f.reindex(dates)
        info["source"] = "Ken French daily RF (1-month T-bill)"
        missing = rf.isna().sum()
        if missing:
            info["warning"] = f"{missing} dates beyond the French file's end ({f.index[-1].date()}); last rate carried forward"
            rf = rf.ffill().fillna(0.0)
    else:
        y = (fred or FredSource()).series(spec) / 100.0
        full = y.reindex(y.index.union(dates)).ffill()
        prior = full.reindex(dates).shift(1)
        prior.iloc[0] = full.reindex(dates).iloc[0]
        rf = (1 + prior) ** (gaps / 365.0) - 1
        info["source"] = f"FRED {spec}"
        last = y.index[-1]
        if dates[-1] > last + timedelta(days=10):
            info["warning"] = f"FRED {spec} ends {last.date()}; last rate carried forward"
        if rf.isna().any():
            rf = rf.fillna(0.0)
            info["warning"] = (info.get("warning", "") + " some dates precede the series; 0 used").strip()
    rf.name = "rf"
    return rf.astype(float), info


def default_price_sources(csv_paths: dict[str, str] | None = None) -> list[PriceSource]:
    """Primary first. Yahoo is the default primary; Tiingo joins when a key exists; CSV overrides per ticker."""
    srcs: list[PriceSource] = []
    if csv_paths:
        srcs.append(CsvSource(csv_paths))
    srcs.append(YahooSource())
    t = TiingoSource()
    if t.available():
        srcs.append(t)
    return srcs
