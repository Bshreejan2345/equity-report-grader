"""Paths, defaults and secrets.

Secrets (vendor API keys) are read from the environment first, then from the Windows
Credential Manager through `keyring` when it is installed. They are never written to disk.
"""
from __future__ import annotations

import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

KEYRING_SERVICE = "PortfolioLab"
SECRET_NAMES = ("TIINGO_API_KEY",)

# Frequencies: code -> (pandas resample rule, periods per year, minimum observations before warning)
FREQUENCIES = {
    "D": (None, 252, 252),
    "W": ("W-FRI", 52, 104),
    "M": ("ME", 12, 36),
}

DEFAULTS = {
    "benchmark": "^SP500TR",      # S&P 500 total return index
    "risk_free": "DTB3",          # FRED 3-month T-bill (secondary market, discount basis, % p.a.)
    "frequency": "M",
    "mar": "rf",                  # Sortino minimum acceptable return: 'rf' or an annual decimal
    "market_risk_premium": 0.05,  # Black-Litterman / CAPM expected returns
    "tau": 0.05,
}

# Default benchmarks for common ETFs (their own index where a total-return series is public).
ETF_BENCHMARKS = {
    "SPY": "^SP500TR", "IVV": "^SP500TR", "VOO": "^SP500TR",
    "QQQ": "^XNDX", "QQQM": "^XNDX",
}


def cache_dir() -> str:
    path = os.environ.get("PORTFOLIO_LAB_CACHE") or os.path.join(REPO_ROOT, "cache", "portfolio_lab")
    os.makedirs(path, exist_ok=True)
    return path


def get_secret(name: str) -> str | None:
    val = os.environ.get(name)
    if val:
        return val
    try:
        import keyring  # type: ignore
        return keyring.get_password(KEYRING_SERVICE, name)
    except Exception:
        return None


def set_secret(name: str, value: str | None) -> bool:
    """Store (or clear, when value is empty) a secret in the OS credential store. Returns False if keyring is missing."""
    if name not in SECRET_NAMES:
        raise ValueError(f"unknown secret {name}")
    try:
        import keyring  # type: ignore
    except Exception:
        return False
    if value:
        keyring.set_password(KEYRING_SERVICE, name, value)
    else:
        try:
            keyring.delete_password(KEYRING_SERVICE, name)
        except Exception:
            pass
    return True


def secret_status() -> dict:
    return {n: bool(get_secret(n)) for n in SECRET_NAMES}
