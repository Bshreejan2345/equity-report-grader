"""Windows app window.

Starts the API on a free 127.0.0.1 port with a fresh per-launch token, then opens the UI in a native
window (pywebview, which uses the WebView2 runtime built into Windows 11). If pywebview is missing it
falls back to Microsoft Edge in app mode (no address bar), then to the default browser.

Run:  python -m portfolio_lab desktop      (or build an .exe: see PORTFOLIO_LAB.md)
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(url: str, token: str, timeout: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            req = urllib.request.Request(url + "api/health", headers={"X-PL-Token": token})
            with urllib.request.urlopen(req, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.2)
    return False


def main() -> int:
    import uvicorn

    from .api.server import app, new_token

    if not os.environ.get("PORTFOLIO_LAB_CACHE") and os.environ.get("LOCALAPPDATA"):
        os.environ["PORTFOLIO_LAB_CACHE"] = os.path.join(os.environ["LOCALAPPDATA"], "PortfolioLab", "cache")
    token = new_token()
    os.environ["PORTFOLIO_LAB_TOKEN"] = token
    port = _free_port()
    base = f"http://127.0.0.1:{port}/"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    if not _wait(base, token):
        print("the local API did not start")
        return 1
    url = base + f"#token={token}"
    try:
        import webview  # type: ignore
        webview.create_window("Portfolio Lab", url, width=1400, height=900, min_size=(980, 640))
        webview.start()
    except ImportError:
        edge = shutil.which("msedge") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        if os.path.exists(edge):
            prof = os.path.join(os.environ.get("LOCALAPPDATA", "."), "PortfolioLab", "edge-profile")
            subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={prof}", "--window-size=1400,900"])
        else:
            webbrowser.open(url)
        print("Portfolio Lab is open. Close this window (Ctrl+C) to stop it.")
        try:
            while th.is_alive():
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    server.should_exit = True
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
