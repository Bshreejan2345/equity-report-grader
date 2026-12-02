"""Build the Windows desktop app: dist/EquityGrader/EquityGrader.exe (+ a zip to share, + optional desktop shortcut).

Run:  python build_app.py            (needs: python -m pip install pyinstaller pillow)
      python build_app.py --shortcut (also put a shortcut on your desktop)

The app is a one-folder build: EquityGrader.exe plus its _internal folder. Keep them together.
Results are saved under Documents/EquityGrader; downloaded SEC data is cached in %LOCALAPPDATA%/EquityGrader/cache.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(ROOT, "assets", "equity_grader.ico")


def make_icon() -> None:
    """A simple bar-chart-and-tick icon, drawn so no image file has to be shipped in the repo."""
    from PIL import Image, ImageDraw
    os.makedirs(os.path.dirname(ICON), exist_ok=True)
    s = 256
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((8, 8, s - 8, s - 8), radius=48, fill=(11, 92, 173, 255))
    for i, h in enumerate((70, 110, 150)):
        x = 48 + i * 52
        d.rounded_rectangle((x, s - 56 - h, x + 36, s - 56), radius=6, fill=(255, 255, 255, 235))
    d.line((40, 112, 92, 150, 210, 52), fill=(255, 214, 10, 255), width=18, joint="curve")
    im.save(ICON, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def build() -> str:
    sep = ";" if os.name == "nt" else ":"
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "EquityGrader",
            "--icon", ICON, "--add-data", f"{os.path.join(ROOT, 'reports')}{sep}reports",
            "--add-data", f"{os.path.join(ROOT, 'AGENTS.md')}{sep}.",
            "--collect-submodules", "equity_grader",
            # not used by the app; excluding them keeps the download small
            *[x for m in ("matplotlib", "scipy", "pandas", "numpy", "IPython", "jupyter", "notebook", "pytest", "sympy")
              for x in ("--exclude-module", m)],
            "--distpath", os.path.join(ROOT, "dist"), "--workpath", os.path.join(ROOT, "build"),
            "--specpath", os.path.join(ROOT, "build"), os.path.join(ROOT, "EquityGrader.pyw")]
    subprocess.run(args, check=True, cwd=ROOT)
    app_dir = os.path.join(ROOT, "dist", "EquityGrader")
    zip_base = os.path.join(ROOT, "dist", "EquityGrader-windows")
    shutil.make_archive(zip_base, "zip", os.path.join(ROOT, "dist"), "EquityGrader")
    print(f"built {app_dir}\\EquityGrader.exe and {zip_base}.zip")
    return os.path.join(app_dir, "EquityGrader.exe")


def desktop_shortcut(exe: str) -> None:
    """Create 'Equity Report Grader.lnk' on the desktop (Windows only)."""
    ps = ("$d=[Environment]::GetFolderPath('Desktop');$s=(New-Object -ComObject WScript.Shell).CreateShortcut("
          "\"$d\\Equity Report Grader.lnk\");"
          f"$s.TargetPath='{exe}';$s.WorkingDirectory='{os.path.dirname(exe)}';$s.IconLocation='{exe},0';$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    print("desktop shortcut created: Equity Report Grader")


if __name__ == "__main__":
    make_icon()
    exe = build()
    if "--shortcut" in sys.argv and os.name == "nt":
        desktop_shortcut(exe)
