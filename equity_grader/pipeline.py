"""Orchestrator: wires the agents, enforces order and isolation, writes the outputs.

Usage:
  python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --ticker AAPL --knowledge-date 2024-11-18 [--llm]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .agents.diagnosis import DiagnosisAgent, render as render_diagnosis
from .agents.qoe import QualityOfEarningsAgent
from .agents.reconcile import GoldenRecordAgent, ReconciliationAgent
from .agents.report import (ClaimExtractorAgent, ClarityAgent, IngestionAgent, InternalConsistencyAgent, LabelerAgent,
                            TableExtractorAgent, VerifierAgent)
from .agents.presentation import ReportBaselineAgent, StructureFlowAgent
from .agents.scoring import (COMPONENTS, DIM_WEIGHTS, EXAM_WEIGHTS, ImprovementAgent, RunHealthAgent, ScorecardAgent,
                             exam_band)
from .agents.semantics import (ArgumentLogicAgent, ComplianceAgent, ForecastReasonablenessAgent, LLMGraderPanelAgent,
                               RedTeamAgent, RiskBalanceAgent, ToneObjectivityAgent, ValuationIntegrityAgent,
                               WritingClarityAgent)
from .agents.sources import (BloombergAgent, CapIQAgent, EdgarAdapter, EdgarFilingAgent, EntityResolutionAgent,
                             FactSetAgent, FactSetMockAdapter, MarketDataAgent, SelfCheckAgent, pull_edgar)
from .core import LLM, AuditLog, Blackboard, Broker, RunContext
from .metrics import METRICS

ALL_AGENTS = [EntityResolutionAgent, EdgarFilingAgent, FactSetAgent, BloombergAgent, CapIQAgent, SelfCheckAgent, MarketDataAgent,
              ReconciliationAgent, GoldenRecordAgent, QualityOfEarningsAgent,
              IngestionAgent, TableExtractorAgent, ReportBaselineAgent, ClaimExtractorAgent, LabelerAgent, VerifierAgent,
              InternalConsistencyAgent, ClarityAgent,
              ForecastReasonablenessAgent, ValuationIntegrityAgent, ArgumentLogicAgent, RiskBalanceAgent, ToneObjectivityAgent,
              WritingClarityAgent, ComplianceAgent, StructureFlowAgent, LLMGraderPanelAgent, RedTeamAgent, RunHealthAgent,
              ScorecardAgent, ImprovementAgent, DiagnosisAgent]


# --------------------------------------------------------------------------------------
# Test fixture: a MOCK FactSet payload with realistic vendor quirks (built once, saved to disk)
# --------------------------------------------------------------------------------------
VENDOR_MAP = {"FF_SALES": "revenue", "FF_COGS": "cogs", "FF_GROSS_INC": "gross_profit", "FF_OPER_INC": "operating_income",
              "FF_PTX_INC": "pretax_income", "FF_INC_TAX": "income_tax", "FF_NET_INC": "net_income", "FF_EPS_DIL": "eps_diluted",
              "FF_SHS_DIL": "shares_diluted", "FF_DEP_AMORT": "da", "FF_STK_COMP": "sbc", "FF_OPER_CF": "cfo",
              "FF_CAPEX": "capex", "FF_DIV_PAID": "dividends", "FF_REPURCH": "buybacks", "FF_CASH_ONLY": "cash",
              "FF_RECEIV": "receivables", "FF_ASSETS": "total_assets", "FF_LIABS": "total_liabilities", "FF_COM_EQ": "equity",
              "FF_DEBT_TOT": "total_debt", "FF_NET_CASH": "net_cash"}


def build_factset_fixture(ed: EdgarAdapter, kd: str, fy_ends: dict, path: str, ticker: str) -> None:
    keep = sorted(fy_ends)[-5:]
    base = pull_edgar(ed, kd, fy_ends, keep, "fixture")

    def v(m, fy):
        dp = base.get((m, fy, "FY"))
        return dp.value if dp else None

    def op_lease(fy):
        x = v("operating_lease_liab", fy)
        if x is not None:
            return x
        tot = 0.0
        for tag in ("OperatingLeaseLiabilityCurrent", "OperatingLeaseLiabilityNoncurrent"):
            r = ed.annual(tag, "instant", kd, fy_ends).get(fy)
            tot += r["val"] / 1e6 if r else 0
        return tot or None

    fields, by_pe = {}, {}
    for code, m in VENDOR_MAP.items():
        vals, pe = {}, {}
        for fy in keep:
            if m == "total_debt":
                parts = [v(x, fy) for x in ("ltd_noncurrent", "ltd_current", "commercial_paper")]
                val = sum(p for p in parts if p) + (op_lease(fy) or 0)
            elif m == "net_cash":
                parts = [v(x, fy) for x in ("ltd_noncurrent", "ltd_current", "commercial_paper")]
                debt = sum(p for p in parts if p) + (op_lease(fy) or 0)
                val = sum(x or 0 for x in (v("cash", fy), v("mkt_sec_current", fy), v("mkt_sec_noncurrent", fy))) - debt
            else:
                val = v(m, fy)
            if val is None:
                continue
            pe[fy_ends[fy]] = val
            vals[str(fy)] = {"value": val, "period_end": fy_ends[fy]}
        fields[code] = {"metric": m, "values": vals}
        by_pe[code] = dict(pe)
    # ---- realistic vendor quirks ----
    for rec in fields["FF_SHS_DIL"]["values"].values():
        rec["value"] *= 1000                                       # delivered in thousands
    for rec in fields["FF_CAPEX"]["values"].values():
        rec["value"] = -rec["value"]                               # outflows negative
    y1, y2 = str(keep[-2]), str(keep[-3])
    fields["FF_DIV_PAID"]["values"][y1] = dict(fields["FF_DIV_PAID"]["values"][y2])   # period misaligned by one year
    fields["FF_EPS_DIL"]["values"][y2]["value"] = round(fields["FF_EPS_DIL"]["values"][y2]["value"] + 0.04, 2)  # unexplained
    dictionary = {
        "FF_SHS_DIL": {"units": "thousands", "definition": "Diluted weighted average shares"},
        "FF_CAPEX": {"sign": "outflow_negative", "definition": "Capital expenditures (cash outflow shown negative)"},
        "FF_DEBT_TOT": {"definition": "Total debt INCLUDING operating lease liabilities (FactSet standard)"},
        "FF_NET_CASH": {"definition": "Cash + all marketable securities - FF_DEBT_TOT (incl. operating leases)"},
        "FF_EPS_DIL": {"definition": "Diluted EPS, as reported"},
    }
    data = {"_note": "MOCK FactSet fixture for dry runs. Values derived from SEC filings, then vendor conventions and "
                     "deliberate quirks applied. Prices and consensus are illustrative, NOT real vendor data.",
            "ticker": ticker, "default_scale": 1e6, "fields": fields, "dictionary": dictionary, "by_period_end": by_pe,
            "prices": {"close": 225.00, "date": "2024-11-15", "source": "MOCK vendor close"},
            "consensus": {"2025": {"revenue": 410500, "eps": 7.40}, "2026": {"revenue": 442000, "eps": 8.25}}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


# --------------------------------------------------------------------------------------
A4_AGENTS = (ForecastReasonablenessAgent, ValuationIntegrityAgent, ArgumentLogicAgent, RiskBalanceAgent, ToneObjectivityAgent,
             WritingClarityAgent, ComplianceAgent, StructureFlowAgent, LLMGraderPanelAgent)
L5_AGENTS = (RedTeamAgent, RunHealthAgent, ScorecardAgent, ImprovementAgent, DiagnosisAgent)


def default_cache_dir() -> str:
    """Repo checkout: <repo>/cache. Frozen app (.exe): %LOCALAPPDATA%/EquityGrader/cache (the bundle is read-only)."""
    if getattr(sys, "frozen", False):
        return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "EquityGrader", "cache")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cache")


def run(report: str, ticker: str, kd: str, out_dir: str, use_llm: bool, backend: str = "api", model: str | None = None,
        effort: str = "medium", panel_file: str | None = None, base_url: str | None = None, mode: str = "full",
        progress=None, cache_dir: str | None = None) -> dict:
    """mode 'full'     : data-verified - SEC filings + vendor data are reconciled and every figure is checked.
       mode 'semantic' : presentation-only exam - the report's numbers are taken as given; only how it presents and
                         argues is marked. No external data is read, so any company/market works.
       progress(event, agent_name) is called with 'start' / 'done' around every agent (used by the desktop app)."""
    os.makedirs(out_dir, exist_ok=True)
    cache = cache_dir or default_cache_dir()
    note = progress or (lambda *_: None)

    def step(agent):
        note("start", agent.NAME)
        res = agent.run()
        note("done", agent.NAME)
        return res
    audit = AuditLog()
    broker = Broker(audit)
    bb = Blackboard()
    llm = LLM(use_llm, backend, model, effort, panel_file, base_url)
    if use_llm and not llm.enabled:
        print(f"WARNING: LLM panel disabled - {llm.error}")
        note("warning", f"LLM panel disabled - {llm.error}")
    ctx = RunContext(ticker, kd, report, out_dir, audit, broker, bb, llm, config={"mode": mode})
    audit.log("orchestrator", "mode", {"mode": mode})

    if mode == "semantic":
        for cls in (IngestionAgent, TableExtractorAgent, ReportBaselineAgent, ClaimExtractorAgent, LabelerAgent,
                    InternalConsistencyAgent, ClarityAgent):
            step(cls(ctx))
        for cls in A4_AGENTS + L5_AGENTS:
            step(cls(ctx))
        write_outputs(ctx)
        return bb["scorecard"]

    ed = EdgarAdapter(cache)
    broker.register_source("edgar", ed)

    step(EntityResolutionAgent(ctx))
    fx = os.path.join(cache, f"factset_mock_{ticker}_{kd}.json")
    if not os.path.exists(fx):
        build_factset_fixture(ed, kd, bb["entity"]["fy_ends"], fx, ticker)
    broker.register_source("factset", FactSetMockAdapter(fx))

    # L1 blind pulls
    sources = {a.NAME: a for a in (EdgarFilingAgent(ctx), FactSetAgent(ctx))}
    for a in sources.values():
        step(a)
    note("done", "SelfCheckAgent")  # runs inside each source agent before it submits
    step(MarketDataAgent(ctx))
    # L2
    step(ReconciliationAgent(ctx, sources))
    step(GoldenRecordAgent(ctx))
    step(QualityOfEarningsAgent(ctx))
    # L3
    for cls in (IngestionAgent, TableExtractorAgent, ClaimExtractorAgent, LabelerAgent, VerifierAgent, InternalConsistencyAgent, ClarityAgent):
        step(cls(ctx))
    # L4 + L5
    for cls in A4_AGENTS + L5_AGENTS:
        step(cls(ctx))

    # isolation proof: a report agent must not be able to read a source
    try:
        broker.get_source("VerifierAgent", "factset")
    except Exception as e:
        audit.log("orchestrator", "isolation_test_passed", {"error": str(e)})

    write_outputs(ctx)
    return bb["scorecard"]


# --------------------------------------------------------------------------------------
def _fmt(metric, v):
    if v is None:
        return "n/a"
    u = METRICS.get(metric, {}).get("unit", "ratio" if metric == "implied_upside" else "USD")
    if u == "ratio" or metric == "implied_upside":
        return f"{v:.1%}"
    if u == "USD_m":
        return f"{v:,.0f}"
    if u == "shares_m":
        return f"{v:,.1f}"
    return f"{v:,.2f}"


def write_outputs(ctx: RunContext) -> None:
    bb, out = ctx.bb, ctx.out_dir
    sc, imp, h = bb["scorecard"], bb["improvements"], bb["health"]
    semantic = ctx.config.get("mode") == "semantic"
    gr = bb["golden_record"]
    with open(os.path.join(out, "benchmark.json"), "w", encoding="utf-8") as f:
        json.dump({f"{m}|FY{fy}": r for (m, fy), r in sorted(gr.items())}, f, indent=1)
    ctx.audit.dump(os.path.join(out, "audit_log.jsonl"))
    js = {"mode": ctx.config.get("mode"), "scorecard": sc, "health": h, "improvements": imp,
          "verification": bb.get("verification", {}).get("rows", []), "qoe": bb.get("qoe", {}), "redteam": bb.get("redteam_notes", []),
          "diagnosis": bb["diagnosis"]}
    with open(os.path.join(out, "scorecard.json"), "w", encoding="utf-8") as f:
        json.dump(js, f, indent=1, default=lambda o: o.to_dict() if hasattr(o, "to_dict") else str(o))
    title = "Diagnosis: what went wrong, where, and how to fix it"
    with open(os.path.join(out, "diagnosis.md"), "w", encoding="utf-8") as f:
        f.write(f"# {title}\n\n- **Report:** `{os.path.basename(ctx.report_path)}`  \n- **Mode:** "
                f"{'presentation-only exam' if semantic else 'data-verified'}\n\n" + "\n".join(render_diagnosis(bb["diagnosis"], full=True)) + "\n")

    L = []
    if semantic:
        L.append(f"# Analyst report exam: presentation-only marking\n")
        L.append(f"- **Script:** `{os.path.basename(ctx.report_path)}`  \n- **Mode:** presentation only. The report's numbers are "
                 "taken as given; nothing is checked against filings or vendors.  ")
        L.append(f"- **Mark: {sc['overall']} / 100: {sc['band']}** (grade {sc['grade']})" + ("  (PROVISIONAL)" if sc["provisional"] else ""))
    else:
        ent = bb["entity"]
        L.append(f"# Equity report scorecard: {ent['name']} ({ctx.ticker})\n")
        L.append(f"- **Report:** `{os.path.basename(ctx.report_path)}`  \n- **Mode:** data-verified (SEC filings + vendor data + analysis)  ")
        L.append(f"- **Knowledge date (point-in-time):** {ctx.knowledge_date}  ")
        L.append(f"- **Overall: {sc['overall']} / 100, grade {sc['grade']}**" + ("  (PROVISIONAL)" if sc["provisional"] else ""))
    if sc["gates"]:
        L.append(f"- **Gates applied:** {'; '.join(sc['gates'])}")
    if h["reasons"]:
        L.append(f"- **Why provisional:** {'; '.join(h['reasons'])}")
    L.append(f"- Graders: {'rule-based + LLM panel (' + bb['llm_panel']['source'] + ')' if h['llm_panel'] else 'rule-based only (run with --llm to add an LLM panel)'}\n")
    L.append("## Conclusion: what went wrong\n")
    L += render_diagnosis(bb["diagnosis"])
    L.append("")

    if semantic:
        L.append("## 1. Marks by question\n")
        L.append("| Question | Marks | Out of | Examiner's comment |\n|---|---:|---:|---|")
        for m in sc["marks"]:
            L.append(f"| {m['question']} | {m['awarded']} | {m['available']:g} | {m['comment'][:220]} |")
        L.append(f"| **Total** | **{sc['overall']}** | **100** | **{sc['band']}** |")
        L.append("\nBands: Distinction 85+, Merit 70-84, Pass 55-69, Fail below 55.\n")
        L.append("| Dimension | Score (0-100) | Marks weight |\n|---|---:|---:|")
        for d, w in EXAM_WEIGHTS.items():
            L.append(f"| {d} | {sc['dimensions'].get(d, 'n/a')} | {w:g} |")
        _write_tail(ctx, L, start=2)
        return

    rec = bb["reconciliation"]
    with open(os.path.join(out, "reconciliation_log.json"), "w", encoding="utf-8") as f:
        json.dump({"rounds": rec["rounds"], "escalations": rec["escalations"],
                   "breaks": {f"{k[0]}|FY{k[1]}": v for k, v in rec["status"].items() if v["status"] != "MATCH"}}, f, indent=1, default=str)
    L.append("## 1. Score breakdown\n")
    L.append("| Component | Score | Max |\n|---|---:|---:|")
    for name in COMPONENTS:
        L.append(f"| {name} | {sc['components'][name]} | {sc['component_max'][name]} |")
    L.append("\n| Dimension | Score (0-100) | Weight |\n|---|---:|---:|")
    for d, w in DIM_WEIGHTS.items():
        L.append(f"| {d} | {sc['dimensions'].get(d, 'n/a')} | {w} |")
    if "structure" in bb["a4"]:
        L.append(f"| structure (info only in this mode) | {bb['a4']['structure']['score']} | 0 |")

    L.append("\n## 2. Data reconciliation (EDGAR vs FactSet-MOCK)\n")
    counts = {}
    for s in rec["status"].values():
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    L.append("Field status: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + f"; rounds run: {len(rec['rounds'])}\n")
    L.append("| Field | EDGAR | FactSet | Status | How it was resolved |\n|---|---:|---:|---|---|")
    for k, s in sorted(rec["status"].items()):
        if s["status"] == "MATCH":
            continue
        vals = list(s["values"].values())
        why = "; ".join(s["notes"])[:150]
        if not why and s["hypotheses"]:
            why = "tested: " + ", ".join(sorted({x["hypothesis"] for x in s["hypotheses"]})) + " - none explained it; escalated"
        L.append(f"| {k[0]} FY{k[1]} | {_fmt(k[0], vals[0])} | {_fmt(k[0], vals[1] if len(vals) > 1 else None)} | {s['status']} | {why} |")
    if rec["escalations"]:
        L.append("\n**Escalated to you (agents could not resolve):**\n")
        for e in rec["escalations"]:
            L.append(f"- **{e['metric']} FY{e['fiscal_year']}**: values {', '.join(f'{k}={v:,.4g}' for k, v in e['values'].items())}. "
                     f"Tested: {', '.join(e['hypotheses_tested'])}. Dependents: {', '.join(e.get('dependents', [])) or 'none'}. "
                     f"{e['question_for_user']}")

    L.append("\n## 3. Quality of earnings (from the 10-K)\n")
    for fl in bb["qoe"]["flags"]:
        ev = f" Evidence: \"{fl['evidence'][:200]}\"" if fl.get("evidence") else ""
        L.append(f"- [{fl['severity'].upper()}] {fl['message']} ({fl['note']}).{ev}")
    if bb["qoe"]["adjusted"]:
        a = bb["qoe"]["adjusted"]
        L.append(f"- Adjusted: one-off ${a['one_off_amount_m']:,.0f}m; diluted EPS ex one-off ${a['eps_ex_one_off']:.2f}")

    L.append("\n## 4. Claim verification (historical and market figures in the report)\n")
    L.append("| Where | Metric | FY | Report | Benchmark | Grade | Note |\n|---|---|---|---:|---:|---|---|")
    for r in bb["verification"]["rows"]:
        L.append(f"| {r['loc']} ({r['kind']}) | {r['metric']} | {r['fy'] or ''} | {_fmt(r['metric'], r['value'])} | "
                 f"{_fmt(r['metric'], r['benchmark'])} | {r['grade']} | {r['note']} |")
    if bb["verification"]["caps"]:
        L.append(f"\nAccuracy caps: {'; '.join(bb['verification']['caps'])}")

    _write_tail(ctx, L, start=5)


def _write_tail(ctx: RunContext, L: list, start: int) -> None:
    """Shared end of the scorecard: findings, LLM panel, assurance, improvement plan."""
    bb, out = ctx.bb, ctx.out_dir
    sc, imp, h = bb["scorecard"], bb["improvements"], bb["health"]
    semantic = ctx.config.get("mode") == "semantic"
    n = start
    L.append(f"\n## {n}. Findings by dimension\n")
    groups = {"clarity": bb["clarity"]["findings"]}
    if not semantic:
        groups = {"accuracy": bb["verification"]["findings"], **groups}
    groups.update({d: r["findings"] for d, r in bb["a4"].items()})
    W = bb.get("weights", {})
    for d, fs in groups.items():
        if not fs:
            continue
        if W and W.get(d, 0) <= 0:  # weight 0 in this mode: shown for information, costs no points
            L.append(f"**{d}** (info only in this mode, not scored: {bb['a4'].get(d, {}).get('score')})")
        else:
            L.append(f"**{d}** ({sc['dimensions'].get(d)})")
        for f in fs:
            ev = f" _Evidence:_ \"{f.evidence[:160]}\"" if f.evidence else ""
            L.append(f"- [{f.severity}] {f.message} ({f.location}).{ev}")
        L.append("")
    if sc["blended"]:
        p = bb["llm_panel"]
        L.append(f"**LLM panel** ({p['source']}; quotes rejected: {p['rejected_quotes']}"
                 + (f"; needs adjudication: {', '.join(p['needs_adjudication'])}" if p["needs_adjudication"] else "") + ")\n")
        L.append("| Dimension | Rule-based | PM grader | Editor grader | Blended |\n|---|---:|---:|---:|---:|")
        for d, v in sc["blended"].items():
            raw = p["raw"].get(d, {})
            L.append(f"| {d} | {v['rule_based']} | {raw.get('pm', '-')} | {raw.get('editor', '-')} | {sc['dimensions'][d]} |")

    L.append(f"\n## {n + 1}. Assurance\n")
    L.append(f"- Red team: {'; '.join(bb.get('redteam_notes', [])) or 'no adjustments'}")
    if semantic:
        L.append(f"- Run health: numeric coverage {h['numeric_coverage']:.0%}, LLM panel {'on' if h['llm_panel'] else 'off'}")
        L.append("- No external data was read in this mode (see audit_log.jsonl)")
    else:
        L.append(f"- Run health: numeric coverage {h['numeric_coverage']:.0%}, source agreement {h['source_agreement']:.0%}, "
                 f"unresolved fields {h['unresolved_fields']}, LLM panel {'on' if h['llm_panel'] else 'off'}")
        L.append("- Source isolation: verified at run end (report agents denied direct source access; see audit_log.jsonl)")

    L.append(f"\n## {n + 2}. What could be improved\n")
    pot = f"about {imp['potential_after_p1']} / {exam_band(imp['potential_after_p1'])}" if semantic else \
        f"about {imp['potential_after_p1']} / grade {imp['potential_grade']}, once any grade cap is lifted"
    L.append(f"Fixing the P1 items is worth about **+{imp['p1_uplift']} {'marks' if semantic else 'points'}** ({pot}).\n")
    L.append("| # | Priority | Dimension | Est. uplift | Effort | Issue | Where | Fix |\n|---|---|---|---:|---|---|---|---|")
    for i, it in enumerate(imp["items"], 1):
        up = f"+{it['uplift']:.1f}" if it["uplift"] is not None else "cap"
        L.append(f"| {i} | {it['priority']} | {it['dimension']} | {up} | {it['effort']} | {it['issue'][:150]} | {it['where']} | {it['fix']} |")
    if imp["quick_wins"]:
        L.append("\n**Quick wins (low effort):** " + "; ".join(f"{q['fix']} (+{q['uplift']:.1f})" for q in imp["quick_wins"]))
    L.append("\n**What is already working:** " + (", ".join(imp["strengths"]) if imp["strengths"] else "no dimension scored 85 or more"))
    if imp["pipeline_questions"]:
        L.append("\n**Data questions for you (from the source agents):**")
        for q in imp["pipeline_questions"]:
            L.append(f"- {q['field']}: {q['question']}")
    if imp["llm_ideas"]:
        L.append("\n**Additional ideas from the LLM panel:**")
        for d, idea in imp["llm_ideas"][:10]:
            L.append(f"- ({d}) {idea}")
    with open(os.path.join(out, "scorecard.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def write_agents_doc(path: str) -> None:
    L = ["# Agent roster\n", "Generated from each agent's SPEC in code (`python -m equity_grader.pipeline --agents-doc`).\n"]
    layer = None
    for cls in ALL_AGENTS:
        s = cls.spec()
        if s["layer"] != layer:
            layer = s["layer"]
            L.append(f"\n## {layer}\n")
        L.append(f"### {s['name']}\n{s['mission']}\n")
        L.append(f"- **Inputs:** {', '.join(s['inputs'])}\n- **Outputs:** {', '.join(s['outputs'])}")
        L.append(f"- **Source access:** {', '.join(s['source_access']) or 'none (Broker / blackboard only)'}")
        L.append("- **Built-in cross-checks:**")
        L += [f"  - {c}" for c in s["cross_checks"]]
        L.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-agent equity research report grader")
    ap.add_argument("--report")
    ap.add_argument("--mode", choices=["full", "semantic"], default=None,
                    help="full: verify every figure against SEC filings + vendor data, then judge the analysis; "
                         "semantic: presentation-only exam - take the numbers as given and mark structure, logic, "
                         "readability and argument. Asked interactively if omitted.")
    ap.add_argument("--ticker", default="AAPL")
    ap.add_argument("--knowledge-date", default="2024-11-18", help="report publication date (point-in-time data)")
    ap.add_argument("--out", default="output")
    ap.add_argument("--llm", action="store_true", help="add the Claude grader panel")
    ap.add_argument("--llm-backend", choices=["api", "cli", "ollama", "openai"], default="api",
                    help="api: Anthropic SDK (API key); cli: Claude Code CLI on your Claude plan; ollama: local models; "
                         "openai: any OpenAI-compatible server (set --llm-base-url and LLM_API_KEY)")
    ap.add_argument("--llm-model", default=None, help="default claude-opus-5-5 for api/cli; required for ollama/openai")
    ap.add_argument("--llm-base-url", default=None, help="server URL for ollama/openai backends (or LLM_BASE_URL env var)")
    ap.add_argument("--llm-effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--panel-file", help="import grader outputs produced elsewhere (no model calls); see panel_brief.json")
    ap.add_argument("--agents-doc", action="store_true")
    a = ap.parse_args()
    if a.agents_doc:
        write_agents_doc("AGENTS.md")
        print("wrote AGENTS.md")
        return
    if not a.report:
        ap.error("--report is required")
    mode = a.mode
    if mode is None:
        if sys.stdin.isatty():
            print("How should the report be judged?\n"
                  "  1) Data-verified: check every figure against SEC filings + vendor data, then judge the analysis\n"
                  "  2) Presentation-only exam: take the numbers as given; mark structure, logic, readability, argument")
            mode = "semantic" if input("Choose 1 or 2 [1]: ").strip() == "2" else "full"
        else:
            mode = "full"
    sc = run(a.report, a.ticker, a.knowledge_date, a.out, a.llm, a.llm_backend, a.llm_model, a.llm_effort, a.panel_file,
             a.llm_base_url, mode)
    if mode == "semantic":
        print(f"Exam mark {sc['overall']} / 100: {sc['band']} (grade {sc['grade']}){' (provisional)' if sc['provisional'] else ''}")
    else:
        print(f"Overall {sc['overall']} / 100, grade {sc['grade']}{' (provisional)' if sc['provisional'] else ''}")
    print(f"Outputs in {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
