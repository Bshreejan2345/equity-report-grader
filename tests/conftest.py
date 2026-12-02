"""Shared fixtures. Pipeline runs are session-scoped: each report is graded once and reused by every test."""
from __future__ import annotations

import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from equity_grader import pipeline  # noqa: E402
from equity_grader.core import LLM, AuditLog, Blackboard, Broker, RunContext  # noqa: E402

FLAWED = os.path.join(ROOT, "reports", "dummy_AAPL_initiation.pdf")
CORRECTED = os.path.join(ROOT, "reports", "dummy_AAPL_initiation_corrected.pdf")
KD = "2024-11-18"
CACHE = os.path.join(ROOT, "cache")


def make_ctx(tmp_path, mode: str = "full", bb: dict | None = None, ticker: str = "TEST", kd: str = KD) -> RunContext:
    """A bare run context for unit-testing one agent in isolation."""
    audit = AuditLog()
    ctx = RunContext(ticker, kd, "", str(tmp_path), audit, Broker(audit), Blackboard(), LLM(False), config={"mode": mode})
    ctx.bb.update(bb or {})
    return ctx


def load_run(out_dir: str) -> dict:
    with open(os.path.join(out_dir, "scorecard.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _grade(report: str, out_dir: str, mode: str, **kw) -> dict:
    pipeline.run(report, "AAPL", KD, out_dir, use_llm=False, mode=mode, cache_dir=CACHE, **kw)
    return load_run(out_dir)


@pytest.fixture(scope="session")
def semantic_runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("semantic")
    return {name: (_grade(path, str(base / name), "semantic"), str(base / name))
            for name, path in (("flawed", FLAWED), ("corrected", CORRECTED))}


@pytest.fixture(scope="session")
def semantic_panel_run(tmp_path_factory, semantic_runs):
    """Semantic run of the flawed report with an imported LLM panel whose scores sit BELOW the rule-based ones,
    so the LLM half of every blended dimension loses points that no rule finding covers."""
    _, first = semantic_runs["flawed"]
    with open(os.path.join(first, "panel_brief.json"), encoding="utf-8") as fh:
        brief = json.load(fh)
    text = re.sub(r"\s+", " ", brief["report_text"])
    quote = next(s for s in re.split(r"(?<=[.!?])\s+", text) if len(s) > 60)[:120]
    dims = brief["schema"]["properties"]["dimensions"]["items"]["properties"]["name"]["enum"]
    panel_dir = tmp_path_factory.mktemp("panel")
    for persona, score in (("pm", 40), ("editor", 45)):
        payload = {"dimensions": [{"name": d, "score": score, "evidence_quote": quote,
                                   "issues": [f"{persona}: the {d} argument is not convincing"],
                                   "improvements": [f"Strengthen the {d} section"]} for d in dims]}
        with open(panel_dir / f"panel_{persona}.json", "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
    out = str(tmp_path_factory.mktemp("semantic_panel"))
    return _grade(FLAWED, out, "semantic", panel_file=str(panel_dir)), out


def _have_edgar_cache() -> bool:
    return os.path.exists(os.path.join(CACHE, "companyfacts_0000320193.json"))


@pytest.fixture(scope="session")
def full_run_flawed(tmp_path_factory):
    if not _have_edgar_cache():
        pytest.skip("full mode needs the SEC EDGAR cache (run the CLI once with internet)")
    out = str(tmp_path_factory.mktemp("full_flawed"))
    return _grade(FLAWED, out, "full"), out
