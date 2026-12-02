"""Extraction and sourcing hardening: hypotheticals per clause, period binding, one-off amount and sign,
FactSet period re-pull gating, entity-resolution tag fallback, golden-record default year."""
from __future__ import annotations

import pytest

from conftest import make_ctx
from equity_grader.agents.qoe import QualityOfEarningsAgent, nearest_amount
from equity_grader.agents.reconcile import GoldenRecordAgent
from equity_grader.agents.report import ClaimExtractorAgent, is_hypothetical_at
from equity_grader.agents.sources import EntityResolutionAgent, FactSetAgent
from equity_grader.core import DataPoint


# ----------------------------------------------------------------------------------- hypotheticals
def test_hypothetical_is_per_clause():
    s = "Revenue was $391bn; a bear case could cut it to $350bn."
    assert not is_hypothetical_at(s, s.index("$391"))
    assert is_hypothetical_at(s, s.index("$350"))


def _claims(tmp_path, *paragraphs):
    ctx = make_ctx(tmp_path, bb={"document": {"blocks": [{"type": "text", "text": t, "loc": f"p{i + 1}"}
                                                         for i, t in enumerate(paragraphs)]}})
    ClaimExtractorAgent(ctx).run()
    return ctx.bb["claims"]


def test_fact_kept_and_hypothetical_dropped_in_one_sentence(tmp_path):
    claims = _claims(tmp_path, "EPS was $6.08 in FY24, but a bear case could cut EPS to $5.50 in FY25.")
    eps = {c["value"] for c in claims if c["metric"] == "eps_diluted"}
    assert 6.08 in eps and 5.50 not in eps


# ----------------------------------------------------------------------------------- period binding
def test_later_period_in_same_sentence_beats_previous_sentence(tmp_path):
    claims = _claims(tmp_path, "In FY23 the iPhone cycle slowed. Revenue reached $391.0bn in FY24.")
    rev = [c for c in claims if c["metric"] == "revenue"]
    assert rev and rev[0]["fy"] == 2024


def test_comparison_period_does_not_capture_the_figure(tmp_path):
    claims = _claims(tmp_path, "In FY24 sales rose. Receivables rose to $33.4bn, lifting DSO to 31 days from 26 days in FY22.")
    rec = [c for c in claims if c["metric"] == "receivables"]
    assert rec and rec[0]["fy"] == 2024


# ----------------------------------------------------------------------------------- QoE one-off amount + sign
def test_nearest_amount_charge():
    s = "Results included a one-time income tax charge of $10.2 billion related to the State Aid Decision."
    assert nearest_amount(s, s.index("one-time")) == (pytest.approx(10200.0), True)


def test_nearest_amount_picks_closest_and_reads_benefit():
    s = ("Net sales were $391.0 billion; the Company recorded a one-time tax benefit of $1.5 billion from the release "
         "of a valuation allowance.")
    amt, add_back = nearest_amount(s, s.index("one-time"))
    assert amt == pytest.approx(1500.0) and add_back is False


def test_nearest_amount_settlement_is_a_charge():
    s = "A non-recurring litigation settlement of $450 million was expensed in the fourth quarter."
    assert nearest_amount(s, s.index("non-recurring")) == (pytest.approx(450.0), True)


class FakeEdgar:
    def __init__(self, text="", annual_tag=None):
        self.text, self.annual_tag = text, annual_tag

    def latest_10k(self, kd):
        return {"accession": "0000000000-24-000001", "doc": "x.htm", "filed": "2024-11-01"}

    def filing_text(self, acc, doc):
        return self.text

    def resolve_ticker(self, t):
        return {"cik": "0000000001", "name": "Test Bank"}

    def annual(self, tag, kind, kd, fy_ends=None):
        if tag != self.annual_tag:
            return {}
        return {fy: {"end": f"{fy}-12-31", "val": 1.0, "filed": f"{fy + 1}-02-15"} for fy in (2021, 2022, 2023)}


def test_qoe_scan_signs_a_one_time_tax_benefit(tmp_path):
    ctx = make_ctx(tmp_path)
    ctx.broker.register_source("edgar", FakeEdgar("The Company recorded a one-time tax benefit of $2.0 billion "
                                                  "from the release of a valuation allowance."))
    flags = []
    found = QualityOfEarningsAgent(ctx)._scan_filing(flags)
    assert found["tax_charge_m"] == pytest.approx(-2000.0)
    assert "flattered" in flags[0]["message"]


# ----------------------------------------------------------------------------------- FactSet period re-pull gate
class FakeFactSet:
    data = {"default_scale": 1e6}

    def fields(self):
        return {"FF_DIV_PAID": {"metric": "dividends"}}

    def dictionary(self, code):
        return {"definition": "Cash dividends paid, as reported"}

    def by_period_end(self, code, end):
        return 15025.0


def _factset_ctx(tmp_path):
    ctx = make_ctx(tmp_path, bb={"entity": {"fy_ends": {2023: "2023-09-30"}}})
    ctx.broker.register_source("factset", FakeFactSet())
    dp = DataPoint("dividends", 2023, 14841.0, "FactSetAgent", period_end="2022-09-24", unit="USD_m")
    ctx.bb["submissions"] = {"FactSetAgent": {("dividends", 2023, "FY"): dp}}
    return ctx


@pytest.mark.parametrize("hyp", ["scale", "sign", "definition_difference", "restatement", "mapping_error"])
def test_period_repull_not_used_for_other_hypotheses(tmp_path, hyp):
    res = FactSetAgent(_factset_ctx(tmp_path)).verify_hypothesis("dividends", 2023, hyp, 14841.0, 15025.0)
    assert res["verdict"] != "corrected"


def test_period_repull_for_period_shift(tmp_path):
    res = FactSetAgent(_factset_ctx(tmp_path)).verify_hypothesis("dividends", 2023, "period_shift", 14841.0, 15025.0)
    assert res["verdict"] == "corrected" and res["corrected"] == pytest.approx(15025.0)


# ----------------------------------------------------------------------------------- entity resolution + golden record
@pytest.mark.parametrize("tag", ["Revenues", "InterestAndDividendIncomeOperating", "NetIncomeLoss"])
def test_entity_resolution_falls_back_through_revenue_tags(tmp_path, tag):
    ctx = make_ctx(tmp_path)
    ctx.broker.register_source("edgar", FakeEdgar(annual_tag=tag))
    ent = EntityResolutionAgent(ctx).run()
    assert ent["fye_tag"] == tag and sorted(ent["fy_ends"]) == [2021, 2022, 2023]


def test_entity_resolution_explains_when_no_tag_found(tmp_path):
    ctx = make_ctx(tmp_path)
    ctx.broker.register_source("edgar", FakeEdgar(annual_tag="NoSuchTag"))
    with pytest.raises(ValueError, match="no annual 10-K"):
        EntityResolutionAgent(ctx).run()


def test_golden_record_empty_defaults_last_actual_year(tmp_path):
    ctx = make_ctx(tmp_path, bb={"submissions": {"EdgarFilingAgent": {}}, "reconciliation": {"status": {}}})
    GoldenRecordAgent(ctx).run()
    assert ctx.bb["last_actual_fy"] == 2023
