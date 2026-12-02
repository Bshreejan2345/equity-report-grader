"""FastAPI layer: the only thing the UI (browser or desktop window) talks to.

Security: binds 127.0.0.1 only. When PORTFOLIO_LAB_TOKEN is set (the desktop launcher sets a random one per
launch), every /api call must send it in the X-PL-Token header, so other programs on the PC can't use the API.
"""
from __future__ import annotations

import csv
import io
import os
import secrets
import threading
import webbrowser

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__, config
from .. import service as S
from ..data.sources import SourceError

UI_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui")

app = FastAPI(title="Portfolio Lab API", version=__version__)


@app.middleware("http")
async def token_guard(request: Request, call_next):
    token = os.environ.get("PORTFOLIO_LAB_TOKEN")
    if token and request.url.path.startswith("/api/") and request.headers.get("x-pl-token") != token:
        return JSONResponse({"detail": "missing or wrong session token"}, status_code=401)
    return await call_next(request)


def _run(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (ValueError, KeyError, SourceError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/health")
def health():
    return {"version": __version__, "sources": [s.name for s in S.service().sources],
            "keys": config.secret_status(), "defaults": config.DEFAULTS}


@app.post("/api/security")
def security(body: dict = Body(...)):
    return _run(S.analyze_security, body["ticker"], body.get("benchmark") or None, body.get("start") or None,
                body.get("end") or None, body.get("freq", "M"), body.get("risk_free", "DTB3"), body.get("mar", "rf"),
                body.get("factors") or None, body.get("rolling_window"))


@app.post("/api/compare")
def compare(body: dict = Body(...)):
    tickers = body["tickers"] if isinstance(body["tickers"], list) else str(body["tickers"]).replace(",", " ").split()
    return _run(S.compare, tickers, body.get("benchmark") or None, body.get("start") or None, body.get("end") or None,
                body.get("freq", "M"), body.get("risk_free", "DTB3"), body.get("mar", "rf"))


@app.post("/api/portfolio")
def portfolio(spec: dict = Body(...)):
    return _run(S.analyze_portfolio, spec)


@app.post("/api/optimize")
def optimize(spec: dict = Body(...)):
    return _run(S.optimize_portfolio, spec)


@app.post("/api/transactions/parse")
def parse_transactions(body: dict = Body(...)):
    """CSV text with columns date,ticker,action,shares,price,fees,amount (header names are case-insensitive)."""
    rows = list(csv.DictReader(io.StringIO(body.get("csv", ""))))
    out, errors = [], []
    for i, r in enumerate(rows, 2):
        r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
        if not r.get("date") or not r.get("action"):
            errors.append(f"line {i}: needs date and action")
            continue
        out.append({"date": r["date"], "ticker": r.get("ticker", "").upper() or "CASH", "action": r["action"].upper(),
                    "shares": r.get("shares") or None, "price": r.get("price") or None,
                    "fees": r.get("fees") or None, "amount": r.get("amount") or None})
    return {"transactions": out, "errors": errors}


@app.get("/api/settings")
def settings():
    return {"keys": config.secret_status(), "cache_dir": config.cache_dir(), "defaults": config.DEFAULTS}


@app.post("/api/settings/key")
def set_key(body: dict = Body(...)):
    ok = config.set_secret(body["name"], body.get("value") or None)
    if not ok:
        raise HTTPException(400, "the 'keyring' package is not installed; set the key as an environment variable instead")
    S.reset_service()
    return {"keys": config.secret_status()}


@app.get("/")
def index():
    return FileResponse(os.path.join(UI_DIR, "index.html"))


app.mount("/ui", StaticFiles(directory=UI_DIR), name="ui")


def run(port: int = 8765, open_browser: bool = False, token: str | None = None) -> None:
    import uvicorn
    if token:
        os.environ["PORTFOLIO_LAB_TOKEN"] = token
    url = f"http://127.0.0.1:{port}/" + (f"#token={token}" if token else "")
    if open_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"Portfolio Lab running at {url}  (Ctrl+C to stop)")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def new_token() -> str:
    return secrets.token_urlsafe(24)
