"""Regression: the corrected AAPL report must beat the flawed one in presentation-only (semantic) mode."""
from __future__ import annotations

import json
import os

SEVERE = ("critical", "major")


def _severe(run):
    return sum(1 for i in run["improvements"]["items"] if i["severity"] in SEVERE and i["dimension"] != "gate")


def test_corrected_scores_strictly_higher(semantic_runs):
    flawed, corrected = semantic_runs["flawed"][0]["scorecard"], semantic_runs["corrected"][0]["scorecard"]
    assert corrected["overall"] > flawed["overall"]
    assert corrected["band"] == "Distinction"
    assert flawed["band"] != "Distinction"


def test_corrected_has_fewer_severe_findings(semantic_runs):
    assert _severe(semantic_runs["corrected"][0]) < _severe(semantic_runs["flawed"][0])


def test_planted_errors_still_caught(semantic_runs):
    md = open(os.path.join(semantic_runs["flawed"][1], "scorecard.md"), encoding="utf-8").read()
    assert "Stated upside" in md            # upside does not match target / price
    assert "quoted as" in md                # narrative vs table drift
    assert "no-brainer" in md.lower()       # promotional language


def test_outputs_are_valid(semantic_runs):
    for run, out in semantic_runs.values():
        for f in ("scorecard.md", "scorecard.json", "diagnosis.md", "audit_log.jsonl", "panel_brief.json"):
            p = os.path.join(out, f)
            assert os.path.getsize(p) > 0, f
        with open(os.path.join(out, "scorecard.json"), encoding="utf-8") as fh:
            sc = json.load(fh)
        assert 0 <= sc["scorecard"]["overall"] <= 100
        assert sum(m["available"] for m in sc["scorecard"]["marks"]) == 100
        assert sc["diagnosis"]["verdict"]
        md = open(os.path.join(out, "scorecard.md"), encoding="utf-8").read()
        assert "Conclusion: what went wrong" in md
        with open(os.path.join(out, "audit_log.jsonl"), encoding="utf-8") as fh:
            for line in fh:
                json.loads(line)
