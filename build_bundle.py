"""Bundle the project: dist/equity_grader_bundle.zip + dist/ALL_SOURCE.md (every source line in one file).

Run:  python build_bundle.py
"""
from __future__ import annotations

import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
INCLUDE_DIRS = ["equity_grader", ".vscode", ".claude/skills", "reports", "examples", "tests"]
INCLUDE_FILES = ["README.md", "RUNNING.md", "AGENTS.md", "requirements.txt", "make_dummy_report.py", "build_bundle.py",
                 "EquityGrader.pyw", "build_app.py", "pytest.ini", ".gitignore"]
SKIP = {"__pycache__", "cache", "output", "dist", "portfolio_lab"}
TEXT_EXT = {".py", ".md", ".json", ".txt"}
LANG = {".py": "python", ".md": "markdown", ".json": "jsonc", ".txt": "text"}


def files() -> list[str]:
    out = [f for f in INCLUDE_FILES if os.path.exists(os.path.join(ROOT, f))]
    for d in INCLUDE_DIRS:
        for dp, dns, fns in os.walk(os.path.join(ROOT, d)):
            dns[:] = [x for x in dns if x not in SKIP]
            out += [os.path.relpath(os.path.join(dp, f), ROOT).replace("\\", "/") for f in sorted(fns) if not f.endswith(".pyc")]
    return out


def main() -> None:
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    fl = files()
    zpath = os.path.join(ROOT, "dist", "equity_grader_bundle.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in fl:
            z.write(os.path.join(ROOT, f), f"equity_grader_bundle/{f}")
    src_files = [f for f in fl if os.path.splitext(f)[1] in TEXT_EXT and not f.startswith(("reports/", "examples/"))]
    total = 0
    parts = []
    for f in src_files:
        with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
            body = fh.read()
        n = body.count("\n") + 1
        total += n
        fence = "````" if "```" in body else "```"
        parts.append(f"\n## `{f}` ({n} lines)\n\n{fence}{LANG[os.path.splitext(f)[1]]}\n{body.rstrip()}\n{fence}\n")
    toc = "\n".join(f"- `{f}`" for f in src_files)
    with open(os.path.join(ROOT, "dist", "ALL_SOURCE.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# Equity report grader: full source\n\n{len(src_files)} files, {total} lines.\n\n{toc}\n" + "".join(parts))
    print(f"wrote dist/equity_grader_bundle.zip ({len(fl)} files) and dist/ALL_SOURCE.md ({len(src_files)} files, {total} lines)")


if __name__ == "__main__":
    main()
