# Portfolio Lab

Risk and performance analytics for any stock, ETF or whole portfolio, over any period you choose. It covers CAPM (beta, Jensen's alpha), Sharpe, Sortino, Treynor, the Information ratio, M², multi-factor models, VaR/CVaR, drawdowns, risk decomposition, Brinson attribution, stress tests, the efficient frontier and Black-Litterman. There are three ways to use it: a Windows app, a browser page, or the command line.

## Install and run

```powershell
python -m pip install -r requirements-portfolio.txt
python -m portfolio_lab desktop          # Windows app window
python -m portfolio_lab serve            # same UI in your browser (http://127.0.0.1:8765)
python -m pytest tests/portfolio_lab     # 30 offline tests; set PL_NETWORK=1 for the live-data test
```

### Command line

```powershell
python -m portfolio_lab analyze AAPL --start 2019-01-01 --end 2024-12-31 --freq M --factors ff5mom
python -m portfolio_lab compare AAPL MSFT SPY QQQ AGG --start 2015-01-01
python -m portfolio_lab portfolio --weights "AAPL=25,MSFT=25,AGG=30,GLD=10,CASH=10" --rebalance Q --cost-bps 5
python -m portfolio_lab optimize --weights "AAPL=25,MSFT=25,AGG=30,GLD=20" --view "MSFT>AAPL:0.03@0.6" --view "GLD=0.06@0.4" --max-weight 0.6
python -m portfolio_lab keys --set TIINGO_API_KEY    # adds a second price source for reconciliation
```

Every command accepts `--benchmark`, `--start`, `--end`, `--freq D|W|M`, `--rf` (`DTB3`, `DGS1MO`, `french`, `zero`, `const:0.04`), `--mar` (`rf` or an annual decimal) and `--json out.json` (writes the full result to a file).

## How it is built

Same layering as the equity grader: sources → reconciliation → pure calculations → checks.

| Layer | File | What it does |
|---|---|---|
| Sources | `data/sources.py` | **Yahoo** (prices, dividends, splits; free, no key, personal research only), **Tiingo** (second source, with a key), **CSV** (your CRSP or FactSet exports), **FRED** (risk-free rate), **Ken French** (factors). Cached in `cache/portfolio_lab/` for 12 hours; falls back to the cache when offline. |
| Reconciliation | `data/reconcile.py` | Each total-return series is rebuilt from close + dividends and compared with the adjusted close. With two sources, every daily break is fingerprinted (SPLIT, DIVIDEND, PERIOD_SHIFT, DATE_COVERAGE, UNEXPLAINED). Status and confidence are reported per ticker; a single source is capped at 0.85. |
| Returns | `engine/returns.py` | Windowing, compounding daily returns to weekly or monthly, drawdowns, calendar years |
| Metrics | `engine/metrics.py` | Every formula is in the module docstring. Alpha and beta use OLS on excess returns with Newey-West SEs. The Sharpe CI uses the Mertens SE; a Lo-adjusted Sharpe is also given for autocorrelated returns. |
| Regression | `engine/regression.py` | OLS with HAC standard errors, in numpy |
| Portfolio | `engine/portfolio.py` | Weights mode (drift, rebalance rules, costs) and transactions mode (TWR and XIRR, splits, dividends, implicit deposits). Also: Carino-linked contributions, Euler risk decomposition, diversification ratio and effective bets, Brinson-Fachler, historical and hypothetical stress tests, drawdown attribution. |
| Optimisation | `engine/optimize.py` | Min-variance, max-Sharpe, max-utility, efficient frontier, reverse optimisation, Black-Litterman (Idzorek-style confidence), trade list |
| Orchestration | `service.py` | Fetch → reconcile → compute; every result carries `checks`, `warnings` and `provenance` |
| Interfaces | `cli.py`, `api/server.py`, `ui/`, `desktop.py` | CLI; FastAPI on 127.0.0.1 with a per-launch token; plain HTML/JS UI (no build step); native window via pywebview + WebView2 |

### Built-in checks (run on every result)

- beta from OLS equals cov/var, and R² × total variance equals systematic variance
- compounding to weekly or monthly preserves the daily total return
- holdings' risk contributions add up to portfolio volatility
- holdings' return contributions add up to the portfolio return. Trading costs, or fees and execution in transactions mode, are their own line.
- allocation + selection + interaction equals active return
- Σ w × β is close to the portfolio's regression beta

### Warnings it raises

- too few observations, or a Sharpe or alpha not significant at 95%
- a price index used where a total-return index is needed
- currency mismatch with the benchmark
- partial first or last periods
- data starts later than requested
- stale cache, factor or risk-free data ending early, or unresolved reconciliation

## Portfolio specs (JSON, for `--spec` or the API)

```json
{"mode": "weights", "holdings": [{"ticker": "AAPL", "weight": 0.25, "segment": "Equity"}, {"ticker": "CASH", "weight": 0.10}],
 "benchmark": "^SP500TR", "start": "2018-01-01", "end": "2024-12-31", "freq": "M", "rebalance": "Q", "cost_bps": 5,
 "attribution": {"segments": {"Equity": {"weight": 0.6, "proxy": "SPY"}, "Bonds": {"weight": 0.4, "proxy": "AGG"}}},
 "stress": {"proxy_shocks": [{"proxy": "TLT", "shock": -0.10}]}}
```

Transactions mode: `{"mode": "transactions", "transactions": [{"date": "2020-01-02", "ticker": "AAPL", "action": "BUY", "shares": 20, "price": 300.35, "fees": 1}, {"date": "2020-01-02", "action": "DEPOSIT", "amount": 20000}]}`. Shares are entered as traded; splits are adjusted for you.

## Limits

- **Single source by default.** Add a Tiingo key to get cross-source reconciliation. Yahoo data is for personal research; don't redistribute it.
- **Factor data lag.** The Ken French files are published with a lag of about two months, so factor regressions stop at the file's end date (the run says so).
- **Brinson benchmark.** It uses fixed segment weights invested in proxy ETFs. Real index constituents and weights (needed for exact sector attribution) and GICS sectors are not wired in yet.
- **Black-Litterman prior.** It uses current or equal weights. Market caps can be passed through `market_caps`, but they aren't fetched automatically yet; EDGAR shares outstanding × price would plug in here.
- **Not yet built:** ETF look-through (N-PORT holdings), liquidity (days to liquidate), multi-currency portfolios.
- **Packaging as a single .exe is not built or tested yet.** The intended route is `pyinstaller --name PortfolioLab --windowed --add-data "portfolio_lab/ui;portfolio_lab/ui" -m portfolio_lab desktop` (via a small entry script), then code signing. Moving the UI into a Tauri shell later needs no UI rewrite, because the UI only talks to the API.
