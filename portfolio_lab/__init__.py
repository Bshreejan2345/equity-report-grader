"""Portfolio Lab: risk and performance analytics for stocks, ETFs and whole portfolios.

Layers (same shape as equity_grader):
  data/     source adapters (Yahoo, Tiingo, CSV, FRED, Ken French), cache, return reconciliation
  engine/   pure functions: returns, metrics, regression, portfolio, optimisation, Black-Litterman
  service.py  orchestration: fetch -> reconcile -> compute -> JSON with provenance and checks
  cli.py    command line;  api/  FastAPI layer;  ui/  desktop/web front-end;  desktop.py  Windows window
"""
__version__ = "0.1.0"
