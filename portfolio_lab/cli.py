"""Command line.

  python -m portfolio_lab analyze AAPL --benchmark ^SP500TR --start 2019-01-01 --end 2024-12-31 --freq M
  python -m portfolio_lab compare AAPL MSFT SPY --start 2015-01-01
  python -m portfolio_lab portfolio --weights "AAPL=25,MSFT=25,AGG=40,CASH=10" --rebalance Q
  python -m portfolio_lab portfolio --spec my_portfolio.json          (weights or transactions mode)
  python -m portfolio_lab optimize --weights "AAPL=25,MSFT=25,AGG=50" --view "MSFT>AAPL:0.03@0.6" --view "AGG=0.045@0.5"
  python -m portfolio_lab serve      (API + browser UI)        python -m portfolio_lab desktop   (Windows app window)
  python -m portfolio_lab keys --set TIINGO_API_KEY             (stored in Windows Credential Manager)
"""
from __future__ import annotations

import argparse
import getpass
import json
import sys

from . import config


def _pct(x, d=2):
    return "-" if x is None else f"{x * 100:.{d}f}%"


def _num(x, d=2):
    return "-" if x is None else f"{x:.{d}f}"


def _print_security(r: dict, footer: bool = True) -> None:
    rt, rk, c, ra = r["returns"], r["risk"], r["capm"], r["ratios"]
    print(f"\n{r['ticker']}  {r.get('name') or ''}  vs {r['benchmark']}   {r['start']} -> {r['end']}  "
          f"({r['n_periods']} {dict(D='daily', W='weekly', M='monthly')[r['frequency']]} periods)")
    rows = [
        ("Total return", _pct(rt["total_return"]), "Benchmark", _pct(rt["benchmark_total_return"])),
        ("CAGR", _pct(rt["cagr"]), "Benchmark CAGR", _pct(rt["benchmark_cagr"])),
        ("Volatility", _pct(rk["volatility"]), "Downside dev.", _pct(rk["downside_deviation"])),
        ("Max drawdown", _pct(rk["max_drawdown"]["max_drawdown"]), "Tracking error", _pct(rk["tracking_error"])),
        ("Beta", f"{_num(c['beta'])} [{_num(c['beta_ci95'][0])}, {_num(c['beta_ci95'][1])}]", "R-squared", _num(c["r_squared"])),
        ("Alpha (Jensen, ann.)", f"{_pct(c['alpha_annualised'])} (t={_num(c['alpha_t'])})", "Idio. vol", _pct(c["idiosyncratic_volatility"])),
        ("Sharpe", f"{_num(ra['sharpe'])} [{_num(ra['sharpe_ci95'][0])}, {_num(ra['sharpe_ci95'][1])}]", "Sortino", _num(ra["sortino"])),
        ("Treynor", _pct(ra["treynor"]), "Information ratio", _num(ra["information_ratio"])),
        ("M2", _pct(ra["m2"]), "M2 alpha", _pct(ra["m2_alpha"])),
        ("Calmar", _num(ra["calmar"]), "Omega", _num(ra["omega"])),
        ("VaR 95% (hist, per period)", _pct(rk["var"]["var_historical"]), "CVaR 95%", _pct(rk["var"]["cvar_historical"])),
        ("Up capture", _num(c.get("up_capture")), "Down capture", _num(c.get("down_capture"))),
    ]
    for a, b, cc, d in rows:
        print(f"  {a:<28}{b:<24}{cc:<20}{d}")
    f = r.get("factors")
    if f and not f.get("error"):
        load = ", ".join(f"{k} {v['beta']:+.2f} (t={v['t']:.1f})" for k, v in f["loadings"].items())
        print(f"  {f['model'].upper()} factors: alpha {_pct(f['alpha_annualised'])} (t={_num(f['alpha_t'])}), R2 {_num(f['r_squared'])}; {load}")
    if footer:
        _print_footer(r)


def _print_footer(r: dict) -> None:
    prov = r.get("provenance", {}).get("prices", {})
    if prov:
        print("  Data: " + "; ".join(f"{t} {p['golden_source']} {p['status']} (conf {p['confidence']})" for t, p in prov.items()))
    bad = [c for c in r.get("checks", []) if not c["passed"]]
    print(f"  Checks: {len(r.get('checks', [])) - len(bad)}/{len(r.get('checks', []))} passed"
          + ("" if not bad else "  FAILED: " + "; ".join(c["name"] for c in bad)))
    for w in r.get("warnings", []):
        print(f"  ! {w}")


def _print_portfolio(r: dict) -> None:
    print(f"\nPORTFOLIO vs {r['benchmark']}")
    o = dict(r["overall"])
    o["ticker"], o["name"] = "Portfolio", f"({r['mode']} mode)"
    o["benchmark"] = r["benchmark"]
    o["factors"] = r.get("factors")
    _print_security(o, footer=False)
    print("\n  Holdings                weight now  CAGR     vol      beta   Sharpe   % of risk  contrib. to return")
    risk = {h["ticker"]: h for h in r["risk"]["holdings"]}
    contrib = r["contributions"]["by_holding"]
    for h in r["holdings"]:
        if "error" in h:
            print(f"  {h['ticker']:<24}{h['error']}")
            continue
        rk = risk.get(h["ticker"], {})
        print(f"  {h['ticker']:<24}{_pct(h['current_weight'], 1):<12}{_pct(h['cagr'], 1):<9}{_pct(h['volatility'], 1):<9}"
              f"{_num(h['beta']):<7}{_num(h['sharpe']):<9}{_pct(rk.get('pct_of_risk'), 1):<11}{_pct(contrib.get(h['ticker']), 1)}")
    for k in ("CASH", "TRADING_COSTS", "FEES_AND_EXECUTION"):
        if k in contrib:
            print(f"  {k:<24}{_pct(r['current_weights'].get(k), 1) if k == 'CASH' else '':<12}{'':<44}{_pct(contrib[k], 1)}")
    d = r["diversification"]
    print(f"\n  Diversification ratio {_num(d.get('diversification_ratio'))}, effective holdings {_num(d.get('effective_n_holdings'), 1)}, "
          f"effective bets {_num(d.get('effective_number_of_bets'), 1)}, avg correlation {_num(d.get('average_pairwise_correlation'))}")
    c = r["construction"]
    if "annual_turnover" in c:
        print(f"  Rebalancing {c['rebalance']}: {c['rebalances']} rebalances, turnover {_pct(c['annual_turnover'], 1)} a year")
    else:
        print(f"  Time-weighted return {_pct(c['twr_total'])}, money-weighted (IRR) {_pct(c['mwr_annualised'])} a year, "
              f"end value {c['end_value']:,.0f}, net contributions {c['net_contributions']:,.0f}")
    print("\n  Stress tests (today's weights)")
    for s in r["stress"]["historical"]:
        print(f"    {s['scenario']:<26}{_pct(s['portfolio_return'], 1):>8}  vs benchmark {_pct(s['benchmark_return'], 1):>8}"
              + (f"   proxied: {', '.join(s['proxied'])}" if s["proxied"] else ""))
    for s in r["stress"]["hypothetical"]:
        print(f"    {s['scenario']:<26}{_pct(s['portfolio_return'], 1):>8}")
    a = r.get("attribution")
    if a and not a.get("error"):
        print(f"\n  Brinson-Fachler: active {_pct(a['active_return'])} = allocation {_pct(a['allocation'])} + "
              f"selection {_pct(a['selection'])} + interaction {_pct(a['interaction'])}")
    _print_footer(r)


def _print_opt(r: dict) -> None:
    print(f"\nOPTIMISER  expected returns: {r['expected_returns_source']}, covariance: {r['covariance']['method']}, "
          f"risk aversion {r['delta']:.2f}, window {r['window']['start']} -> {r['window']['end']}")
    print("  Asset     beta  hist.ret  CAPM    implied  BL prior  BL post.  current  recommended")
    for a in r["assets"]:
        print(f"  {a['ticker']:<9}{_num(a['beta']):<6}{_pct(a['historical_return'], 1):<10}{_pct(a['capm_return'], 1):<8}"
              f"{_pct(a['implied_by_current_weights'], 1):<9}{_pct(a['bl_prior'], 1):<10}{_pct(a['bl_posterior'], 1):<10}"
              f"{_pct(a['current_weight'], 1):<9}{_pct(a['recommended_weight'], 1)}")
    for v in r["black_litterman"]["views"]:
        print(f"  View: {v['view']} (confidence {v['confidence']:.0%}) -> prior implied {_pct(v['prior_implied'])}, posterior {_pct(v['posterior'])}")
    for k in ("current", "min_variance", "max_sharpe"):
        p = r[k]
        print(f"  {k:<13} return {_pct(p['expected_return'])}, vol {_pct(p['volatility'])}, Sharpe {_num(p['sharpe'])}")
    t = r["trades"]
    print(f"  Trades to {r['recommended']} (turnover {_pct(t['turnover'], 1)}, est. cost {_pct(t['estimated_cost'], 3)}):")
    for x in t["trades"]:
        print(f"    {x['action']:<5}{x['ticker']:<8}{_pct(x['current'], 1)} -> {_pct(x['target'], 1)}")
    for w in r["warnings"]:
        print(f"  ! {w}")


def _parse_view(v: str) -> dict:
    """'MSFT>AAPL:0.03@0.6' (relative) or 'AGG=0.045@0.5' (absolute total return)."""
    body, _, conf = v.partition("@")
    c = float(conf) if conf else 0.5
    if ">" in body:
        pair, _, q = body.partition(":")
        lng, sht = pair.split(">")
        return {"type": "relative", "long": lng.strip().upper(), "short": sht.strip().upper(), "return": float(q), "confidence": c}
    a, _, q = body.partition("=")
    return {"type": "absolute", "asset": a.strip().upper(), "return": float(q), "confidence": c}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="portfolio_lab", description="Stock, ETF and portfolio risk/performance analytics")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--benchmark", help=f"default {config.DEFAULTS['benchmark']} (ETFs use their own index when known)")
        p.add_argument("--start", help="YYYY-MM-DD (default: 5 years before end)")
        p.add_argument("--end", help="YYYY-MM-DD (default: today)")
        p.add_argument("--freq", choices=["D", "W", "M"], default="M")
        p.add_argument("--rf", default="DTB3", help="FRED id (DTB3, DGS1MO), 'french', 'zero' or 'const:0.04'")
        p.add_argument("--mar", default="rf", help="Sortino/Omega threshold: 'rf' or an annual decimal")
        p.add_argument("--json", help="also write the full result to this file")

    a = sub.add_parser("analyze", help="one stock/ETF")
    a.add_argument("ticker")
    a.add_argument("--factors", default="ff3", choices=["ff3", "ff5", "ff3mom", "ff5mom", "none"])
    common(a)
    c = sub.add_parser("compare", help="several tickers side by side")
    c.add_argument("tickers", nargs="+")
    common(c)
    for name in ("portfolio", "optimize"):
        p = sub.add_parser(name, help="whole-portfolio analysis" if name == "portfolio" else "frontier + Black-Litterman")
        p.add_argument("--weights", help="'AAPL=25,MSFT=25,AGG=40,CASH=10' (percent or decimal)")
        p.add_argument("--spec", help="JSON spec file (see PORTFOLIO_LAB.md)")
        p.add_argument("--rebalance", default="M", choices=["none", "D", "W", "M", "Q", "A", "threshold"])
        p.add_argument("--cost-bps", type=float, default=0.0)
        common(p)
        if name == "optimize":
            p.add_argument("--view", action="append", default=[], help="'MSFT>AAPL:0.03@0.6' or 'AGG=0.045@0.5'")
            p.add_argument("--expected-returns", default="black_litterman", choices=["black_litterman", "capm", "historical"])
            p.add_argument("--max-weight", type=float, default=1.0)
            p.add_argument("--prior", default="current", choices=["current", "equal", "market_caps"])
    s = sub.add_parser("serve", help="run the API + UI in your browser")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--no-browser", action="store_true")
    sub.add_parser("desktop", help="open the Windows app window")
    k = sub.add_parser("keys", help="manage vendor API keys in the OS credential store")
    k.add_argument("--set", metavar="NAME")
    k.add_argument("--clear", metavar="NAME")
    args = ap.parse_args(argv)

    if args.cmd == "serve":
        from .api.server import run
        run(port=args.port, open_browser=not args.no_browser)
        return 0
    if args.cmd == "desktop":
        from .desktop import main as desk
        return desk()
    if args.cmd == "keys":
        if args.set:
            ok = config.set_secret(args.set, getpass.getpass(f"{args.set}: "))
            print("saved" if ok else "install 'keyring' first: python -m pip install keyring")
        elif args.clear:
            config.set_secret(args.clear, None)
            print("cleared")
        print(json.dumps(config.secret_status()))
        return 0

    from . import service as S
    try:
        if args.cmd == "analyze":
            r = S.analyze_security(args.ticker, args.benchmark, args.start, args.end, args.freq, args.rf, args.mar,
                                   None if args.factors == "none" else args.factors, charts=False)
            _print_security(r)
        elif args.cmd == "compare":
            r = S.compare(args.tickers, args.benchmark, args.start, args.end, args.freq, args.rf, args.mar)
            print(f"\n{'Ticker':<8}{'CAGR':>8}{'Vol':>8}{'MaxDD':>9}{'Sharpe':>8}{'Sortino':>9}{'Beta':>7}{'Alpha':>8}{'IR':>7}{'M2 a':>8}")
            for x in r["rows"]:
                print(f"{x['ticker']:<8}{_pct(x['cagr'], 1):>8}{_pct(x['volatility'], 1):>8}{_pct(x['max_drawdown'], 1):>9}"
                      f"{_num(x['sharpe']):>8}{_num(x['sortino']):>9}{_num(x['beta']):>7}{_pct(x['alpha'], 1):>8}"
                      f"{_num(x['information_ratio']):>7}{_pct(x['m2_alpha'], 1):>8}")
            for e in r["errors"]:
                print(f"  ! {e['ticker']}: {e['error']}")
        else:
            spec = {}
            if args.spec:
                with open(args.spec, encoding="utf-8") as f:
                    spec = json.load(f)
            if args.weights:
                spec["holdings"] = S.parse_weights(args.weights)
            for key, val in (("benchmark", args.benchmark), ("start", args.start), ("end", args.end)):
                if val:
                    spec[key] = val
            spec.setdefault("freq", args.freq)
            spec.setdefault("risk_free", args.rf)
            spec.setdefault("mar", args.mar)
            spec.setdefault("rebalance", args.rebalance)
            spec.setdefault("cost_bps", args.cost_bps)
            if args.cmd == "portfolio":
                r = S.analyze_portfolio(spec)
                _print_portfolio(r)
            else:
                spec.setdefault("views", [_parse_view(v) for v in args.view])
                spec.setdefault("expected_returns", args.expected_returns)
                spec.setdefault("max_weight", args.max_weight)
                spec.setdefault("prior", args.prior)
                r = S.optimize_portfolio(spec)
                _print_opt(r)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(r, f, indent=1)
        print(f"\nfull result written to {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
