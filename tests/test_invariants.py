"""Scoring invariants: caps, red-team rescoring, uplift accounting, single-owner deductions, weight-0 dimensions,
LLM-panel attribution and quote verification."""
from __future__ import annotations

import pytest

from conftest import make_ctx
from equity_grader.agents.report import VerifierAgent
from equity_grader.agents.scoring import weights_for
from equity_grader.agents.semantics import RedTeamAgent, _quote_in_text
from equity_grader.core import Finding


def row(metric, grade, materiality=3, status="MATCH"):
    return {"metric": metric, "fy": 2024, "grade": grade, "materiality": materiality, "benchmark_status": status}


# ----------------------------------------------------------------------------------- verifier caps
def test_eps_cap_applies_and_is_labelled_only_when_it_binds():
    rows = [row("eps_diluted", "material")] + [row("revenue", "correct") for _ in range(9)]
    score, uncapped, caps = VerifierAgent.score_rows(rows)
    assert uncapped == pytest.approx(90.0)
    assert score == 50.0
    assert caps == ["material error in EPS / valuation input: cap 50"]


def test_eps_cap_label_absent_when_score_already_below_50():
    rows = [row("eps_diluted", "material"), row("revenue", "material")]
    score, uncapped, caps = VerifierAgent.score_rows(rows)
    assert score == uncapped == 0.0
    assert caps == []  # the cap did not change anything, so it must not be reported


def test_material_error_outside_eps_or_valuation_does_not_trigger_eps_cap():
    rows = [row("revenue", "material")] + [row("net_income", "correct") for _ in range(9)]
    score, _, caps = VerifierAgent.score_rows(rows)
    assert score == pytest.approx(90.0)
    assert caps == []


# ----------------------------------------------------------------------------------- red team
def test_redteam_recomputes_accuracy_after_halving_unresolved(tmp_path):
    rows = [row("eps_diluted", "minor", status="UNRESOLVED")] + [row("revenue", "correct") for _ in range(3)]
    score, uncapped, caps = VerifierAgent.score_rows(rows)
    f = Finding(agent="VerifierAgent", dimension="accuracy", severity="minor", message="eps_diluted FY2024: report says x",
                evidence="$6.11", location="p1", deduction=round(100 - score, 2))
    ctx = make_ctx(tmp_path, bb={
        "verification": {"rows": rows, "findings": [f], "score": round(score, 1), "score_uncapped": round(uncapped, 1), "caps": caps},
        "golden_record": {("eps_diluted", 2024): {"status": "UNRESOLVED"}}, "a4": {}})
    RedTeamAgent(ctx).run()
    ver = ctx.bb["verification"]
    assert f.deduction == pytest.approx(round((100 - score) / 2, 2))
    assert ver["score"] == pytest.approx(round(100 - (100 - score) / 2, 1))  # score follows the halved deduction
    assert ver["score_uncapped"] >= ver["score"]


# ----------------------------------------------------------------------------------- uplift accounting
def _check_uplifts(run: dict) -> None:
    sc, items = run["scorecard"], run["improvements"]["items"]
    W = weights_for(sc["mode"])
    total = 0.0
    for d, w in W.items():
        lost = (100 - sc["dimensions"].get(d, 100)) * w / 100
        got = sum(i["uplift"] or 0 for i in items if i["dimension"] == d)
        assert got <= lost + 0.05, f"{d}: uplifts {got:.2f} exceed points lost {lost:.2f}"
        total += got
    assert total <= 100 - sc["overall"] + 0.1 or sc.get("gates")


@pytest.mark.parametrize("name", ["flawed", "corrected"])
def test_sum_of_uplifts_never_exceeds_points_lost(semantic_runs, name):
    _check_uplifts(semantic_runs[name][0])


def test_every_item_has_location_and_fix(semantic_runs):
    for it in semantic_runs["flawed"][0]["improvements"]["items"]:
        assert it["where"] and it["fix"], it


# ----------------------------------------------------------------------------------- LLM panel attribution
def test_llm_half_of_blended_dimension_is_attributed(semantic_panel_run):
    run, _ = semantic_panel_run
    sc, items = run["scorecard"], run["improvements"]["items"]
    assert sc["blended"], "panel file should have produced blended dimensions"
    synth = [i for i in items if i["issue"].startswith("LLM panel (")]
    assert {i["dimension"] for i in synth} == {d for d, b in sc["blended"].items() if b["llm"] < 100}
    for i in synth:
        b = sc["blended"][i["dimension"]]
        w = weights_for("semantic")[i["dimension"]]
        assert i["uplift"] == pytest.approx(0.5 * (100 - b["llm"]) * w / 100, abs=0.01)
    _check_uplifts(run)
    # the diagnosis picks the synthetic findings up, so its causes still add up
    causes = run["diagnosis"]["root_causes"]
    assert any(s["agent"] == "LLMGraderPanelAgent" for c in causes for s in c["symptoms"])


# ----------------------------------------------------------------------------------- single owner
def test_narrative_table_drift_deducted_only_by_clarity(semantic_runs):
    run, out = semantic_runs["flawed"]
    with open(f"{out}/scorecard.md", encoding="utf-8") as fh:
        md = fh.read()
    assert "quoted as" in md  # clarity (InternalConsistency) still owns and reports it
    for it in run["improvements"]["items"]:
        if it["dimension"] in ("logic", "writing"):
            assert "differ between narrative and tables" not in it["issue"]
            assert "contradict the report's own tables" not in it["issue"]
            assert "number-formatting" not in it["issue"]


def test_one_sided_charged_once(semantic_runs):
    items = semantic_runs["flawed"][0]["improvements"]["items"]
    one_sided = [i for i in items if "one-sided" in i["issue"].lower()]
    assert len({i["dimension"] for i in one_sided}) <= 1


def test_price_date_has_one_owner(semantic_runs):
    items = semantic_runs["flawed"][0]["improvements"]["items"]
    owners = {i["dimension"] for i in items if "pricing date" in i["issue"] or i["issue"] == "Missing: price date"}
    assert len(owners) <= 1


# ----------------------------------------------------------------------------------- weight-0 dimensions
def test_structure_is_info_only_in_full_mode(full_run_flawed):
    run, out = full_run_flawed
    assert not [i for i in run["improvements"]["items"] if i["dimension"] == "structure"]
    for c in run["diagnosis"]["root_causes"]:
        assert all(s["dimension"] != "structure" for s in c["symptoms"])
    with open(f"{out}/scorecard.md", encoding="utf-8") as fh:
        md = fh.read()
    assert "structure (info only in this mode)" in md  # the score is still shown
    _check_uplifts(run)


# ----------------------------------------------------------------------------------- quote verification
REPORT = "We initiate coverage of Apple with a Buy rating — the ﬁrst “AI” cycle.\nRevenue grew 2.0% to $391.0bn."


@pytest.mark.parametrize("quote", [
    "We initiate coverage of Apple with a Buy rating - the first \"AI\" cycle",   # dashes, ligature, quotes
    "we initiate   coverage of apple with a buy rating",                         # whitespace and case
    "Revenue grew 2.0% to $391.0bn",
    "We initiate coverage of Apple with Buy rating, the first AI cycle",         # small wording slip (>=85%)
])
def test_quote_accepted(quote):
    assert _quote_in_text(quote, REPORT)


@pytest.mark.parametrize("quote", ["Revenue grew 9.0% to $420.0bn on strong services demand",
                                   "Management guided to double-digit growth", "Buy"])
def test_quote_rejected(quote):
    assert not _quote_in_text(quote, REPORT)
