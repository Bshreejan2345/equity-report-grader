"""Layer 5 - scoring, assurance and feedback.

RunHealthAgent   : is this run trustworthy enough to publish a score? (coverage, source agreement, LLM status)
ScorecardAgent   : weights, gates, grade; blends rule-based and LLM-panel scores
ImprovementAgent : turns every deduction into a prioritized 'what to improve' list with estimated score uplift
"""
from __future__ import annotations

import re

from ..core import Agent, Finding

DIM_WEIGHTS = {  # FULL (data-verified) mode: overall points per dimension (sum = 100)
    "accuracy": 35, "clarity": 15, "forecast": 10, "valuation": 10, "logic": 10, "risk": 10,
    "tone": 4, "writing": 3, "compliance": 3,
}
COMPONENTS = {"Data accuracy": ["accuracy"], "Data clarity": ["clarity"],
              "Analysis (forecast, valuation, logic, risk/QoE)": ["forecast", "valuation", "logic", "risk"],
              "Communication (tone, writing, compliance)": ["tone", "writing", "compliance"]}
# SEMANTIC (presentation-only) mode: marked like an exam paper, numbers taken as given
EXAM_QUESTIONS = [
    ("Q1 Structure and logical flow", {"structure": 20}),
    ("Q2 Argument quality and use of evidence", {"logic": 20}),
    ("Q3 Readability and writing", {"writing": 15}),
    ("Q4 Data presentation and internal consistency", {"clarity": 15}),
    ("Q5 Forecast and valuation reasoning", {"forecast": 7.5, "valuation": 7.5}),
    ("Q6 Balance and risk discussion", {"risk": 10}),
    ("Q7 Tone and professional standards", {"tone": 3, "compliance": 2}),
]
EXAM_WEIGHTS = {d: w for _, ws in EXAM_QUESTIONS for d, w in ws.items()}
EFFORT = {"accuracy": "medium", "clarity": "low", "forecast": "high", "valuation": "medium", "logic": "medium",
          "risk": "medium", "tone": "low", "writing": "low", "compliance": "low", "structure": "medium"}


def grade(s: float) -> str:
    return "A" if s >= 85 else "B" if s >= 75 else "C" if s >= 65 else "D" if s >= 50 else "F"


def exam_band(s: float) -> str:
    return "Distinction" if s >= 85 else "Merit" if s >= 70 else "Pass" if s >= 55 else "Fail"


def weights_for(mode: str) -> dict:
    return EXAM_WEIGHTS if mode == "semantic" else DIM_WEIGHTS


class RunHealthAgent(Agent):
    NAME = "RunHealthAgent"
    LAYER = "L5 Assurance"
    MISSION = "Decide whether the run is reliable: extraction coverage, source agreement, unresolved breaks, LLM availability."
    INPUTS = ["document", "claims", "reconciliation", "LLM panel status"]
    OUTPUTS = ["health metrics", "provisional flag + reasons"]
    CROSS_CHECKS = ["Numeric coverage >= 50% of numeric tokens mapped to claims", "Source agreement >= 90% of compared fields",
                    "No UNRESOLVED benchmark used by a report claim", "LLM panel ran (else rule-based only, flagged)"]

    def run(self) -> dict:
        bb = self.ctx.bb
        raw = bb["document"]["raw_text"]
        toks = [t for t in re.findall(r"\$?\d[\d,]*\.?\d*\s?(?:%|bn|m|x)?", raw)
                if not re.fullmatch(r"(19|20)\d{2}", t.strip()) and len(t.strip()) > 1]
        captured = {c["raw"].split("|")[-1].strip() for c in bb.get("claims", [])}
        coverage = sum(1 for t in toks if t.strip() in captured or any(t.strip() in c for c in captured)) / max(len(toks), 1)
        llm = bb.get("llm_panel", {})
        if self.ctx.config.get("mode") == "semantic":
            reasons = []
            if not bb.get("golden_record"):
                reasons.append("no financial table found: forecast/consistency checks had no numbers to work with")
            h = {"mode": "semantic", "numeric_coverage": round(coverage, 3), "source_agreement": None, "unresolved_fields": 0,
                 "unresolved_used_by_report": [], "llm_panel": llm.get("enabled", False),
                 "llm_note": None if llm.get("enabled") else "rule-based graders only (LLM panel not run)",
                 "provisional": bool(reasons), "reasons": reasons}
            bb["health"] = h
            self.log("health", **h)
            return h
        st = bb["reconciliation"]["status"].values()
        good = sum(s["status"] in ("MATCH", "MATCH_AFTER_NORMALIZATION", "EXPLAINED_VARIANCE") for s in st)
        agreement = good / max(len(st), 1)
        unresolved = {(s["metric"], s["fy"]) for s in st if s["status"] == "UNRESOLVED"}
        used = sorted({f"{r['metric']} FY{r['fy']}" for r in bb["verification"]["rows"] if (r["metric"], r["fy"]) in unresolved})
        reasons = []
        if coverage < 0.5:
            reasons.append(f"numeric coverage {coverage:.0%} < 50%")
        if agreement < 0.9:
            reasons.append(f"source agreement {agreement:.0%} < 90%")
        if used:
            reasons.append(f"report claims rely on unresolved benchmark(s): {', '.join(used)}")
        h = {"mode": "full", "numeric_coverage": round(coverage, 3), "source_agreement": round(agreement, 3), "unresolved_fields": len(unresolved),
             "unresolved_used_by_report": used, "llm_panel": llm.get("enabled", False),
             "llm_note": None if llm.get("enabled") else "rule-based graders only (LLM panel not run)",
             "provisional": bool(reasons), "reasons": reasons}
        bb["health"] = h
        self.log("health", **h)
        return h


class ScorecardAgent(Agent):
    NAME = "ScorecardAgent"
    LAYER = "L5 Assurance"
    MISSION = "Combine dimension scores with fixed weights, apply gates, and grade the report."
    INPUTS = ["accuracy", "clarity", "A4 dimension scores", "LLM panel", "QoE coverage", "run health"]
    OUTPUTS = ["overall score + grade", "component table", "gates applied"]
    CROSS_CHECKS = ["Weights sum to 100", "Gate: critical EPS/valuation error -> grade capped at C",
                    "Gate: red QoE flag unaddressed -> -5", "LLM blend only where the panel produced a verified score"]

    def run(self) -> dict:
        bb = self.ctx.bb
        mode = self.ctx.config.get("mode", "full")
        W = weights_for(mode)
        bb["weights"] = W
        dims = {"clarity": bb["clarity"]["score"]}
        if mode != "semantic":
            dims["accuracy"] = bb["verification"]["score"]
        panel = bb.get("llm_panel", {}).get("scores", {}) if bb.get("llm_panel", {}).get("enabled") else {}
        blended = {}
        for d, res in list(bb["a4"].items()) + ([("clarity", bb["clarity"])] if mode == "semantic" else []):
            dims[d] = res["score"]
            if d in panel:
                blended[d] = {"rule_based": res["score"], "llm": panel[d]}
                dims[d] = round(0.5 * res["score"] + 0.5 * panel[d], 1)
        assert abs(sum(W.values()) - 100) < 1e-9
        overall = sum(W[d] * dims.get(d, 0) / 100 for d in W)
        if mode == "semantic":
            marks = []
            for q, ws in EXAM_QUESTIONS:
                got = sum(w * dims.get(d, 0) / 100 for d, w in ws.items())
                fs = [f for d in ws for f in (bb["a4"].get(d, {}).get("findings", []) if d != "clarity" else bb["clarity"]["findings"])
                      if f.deduction > 0]
                fs.sort(key=lambda f: -f.deduction)
                comment = "; ".join(f.message for f in fs[:2]) if fs else "Strong answer: no deductions."
                marks.append({"question": q, "awarded": round(got, 1), "available": sum(ws.values()), "comment": comment})
            sc = {"mode": "semantic", "overall": round(overall, 1), "grade": grade(overall), "band": exam_band(overall),
                  "dimensions": dims, "marks": marks, "gates": [], "blended": blended,
                  "provisional": bb["health"]["provisional"], "components": {}, "component_max": {}}
            bb["scorecard"] = sc
            self.log("scored", overall=sc["overall"], band=sc["band"])
            return sc
        gates = []
        crit = [f for f in bb["verification"]["findings"] if f.severity == "critical"]
        if crit:
            overall = min(overall, 74.9)
            gates.append(f"Critical data error ({crit[0].message.split(':')[0]}): grade capped at C")
        red_unaddressed = [f for f in bb["a4"].get("risk", {}).get("findings", []) if f.severity == "critical" and "QoE" in f.message]
        if red_unaddressed:
            overall -= 5
            gates.append("Red QoE flag not addressed: -5")
        comps = {name: round(sum(DIM_WEIGHTS[d] * dims[d] / 100 for d in ds), 1) for name, ds in COMPONENTS.items()}
        maxes = {name: sum(DIM_WEIGHTS[d] for d in ds) for name, ds in COMPONENTS.items()}
        sc = {"mode": "full", "overall": round(overall, 1), "grade": grade(overall), "dimensions": dims, "components": comps,
              "component_max": maxes, "gates": gates, "blended": blended, "provisional": bb["health"]["provisional"]}
        bb["scorecard"] = sc
        self.log("scored", overall=sc["overall"], grade=sc["grade"], gates=gates)
        return sc


class ImprovementAgent(Agent):
    NAME = "ImprovementAgent"
    LAYER = "L5 Assurance"
    MISSION = ("Turn every deduction into an actionable fix with location, estimated overall-score uplift, priority and effort; "
               "list quick wins, strengths, and the data-pipeline questions that need the user.")
    INPUTS = ["all findings", "dimension scores", "weights", "escalations", "LLM panel ideas"]
    OUTPUTS = ["prioritized improvement plan", "score if P1 fixes are made"]
    CROSS_CHECKS = ["Uplift per finding = its share of the dimension's lost points x dimension weight",
                    "Sum of uplifts <= points lost", "Every item has a location and a concrete fix"]

    def run(self) -> dict:
        bb = self.ctx.bb
        sc = bb["scorecard"]
        dims = sc["dimensions"]
        W = bb.get("weights", DIM_WEIGHTS)
        ver = bb.get("verification", {})
        by_dim: dict[str, list[Finding]] = {"clarity": bb["clarity"]["findings"]}
        if ver:
            by_dim["accuracy"] = ver["findings"]
        for d, res in bb["a4"].items():
            by_dim[d] = res["findings"]
        items = []
        cap_extra = {"accuracy": max(0.0, ver.get("score_uncapped", 0) - ver.get("score", 0))} if ver else {}
        panel = bb.get("llm_panel", {})
        llm_findings = []
        for d, fs in by_dim.items():
            if W.get(d, 0) <= 0:  # informational only in this mode (e.g. structure in full mode): no fix items
                continue
            fs = [f for f in fs if f.deduction > 0]
            extra = cap_extra.get(d, 0.0)
            crit = [f for f in fs if f.severity == "critical"]
            tot = sum(f.deduction for f in fs)
            lost = 100 - dims.get(d, 100) - extra   # points lost to the findings themselves
            bl = sc.get("blended", {}).get(d)
            if bl:  # 50/50 blend: rule findings own the rule half; the LLM panel owns the LLM half
                lost = max(0.0, 0.5 * (100 - bl["rule_based"])) if tot else 0.0
                llm_lost = max(0.0, 0.5 * (100 - bl["llm"]))
                if llm_lost > 0:
                    issue = panel.get("issues", {}).get(d) or f"LLM panel marked {d} at {bl['llm']:.0f}/100"
                    f = Finding(agent="LLMGraderPanelAgent", dimension=d, severity="minor" if llm_lost < 10 else "major",
                                message=f"LLM panel ({d}): {issue}", evidence=panel.get("quotes", {}).get(d, ""),
                                location="LLM grader panel", deduction=round(2 * llm_lost, 2),
                                fix=panel.get("fixes", {}).get(d) or f"Address the panel's {d} comments.")
                    llm_findings.append((d, f))
                    uplift = llm_lost * W.get(d, 0) / 100
                    items.append({"priority": "P1" if uplift >= 1.5 else "P2" if uplift >= 0.5 else "P3", "dimension": d,
                                  "uplift": round(uplift, 2), "effort": EFFORT.get(d, "medium"), "issue": f.message,
                                  "where": f.location, "fix": f.fix, "evidence": f.evidence, "severity": f.severity})
            for f in fs:
                uplift = (f.deduction / tot) * lost * W.get(d, 0) / 100 if tot else 0
                if f in crit and extra:  # a score cap is lifted only by fixing the critical finding(s)
                    uplift += extra / len(crit) * W.get(d, 0) / 100
                prio = "P1" if f.severity == "critical" or uplift >= 1.5 else "P2" if uplift >= 0.5 else "P3"
                items.append({"priority": prio, "dimension": d, "uplift": round(uplift, 2), "effort": EFFORT.get(d, "medium"),
                              "issue": f.message, "where": f.location, "fix": f.fix, "evidence": f.evidence, "severity": f.severity})
        for g in sc["gates"]:
            fix = ("Fix the critical data/valuation error to lift the grade cap." if "capped" in g
                   else "Address the red QoE flag in the text to remove the penalty.")
            items.append({"priority": "P1", "dimension": "gate", "uplift": None if "capped" in g else 5.0, "effort": "medium",
                          "issue": g, "where": "scorecard", "fix": fix, "evidence": "", "severity": "critical"})
        order = {"P1": 0, "P2": 1, "P3": 2}
        items.sort(key=lambda x: (order[x["priority"]], -(x["uplift"] or 0)))
        p1_uplift = sum(i["uplift"] or 0 for i in items if i["priority"] == "P1")
        potential = min(100.0, sc["overall"] + p1_uplift)
        if sc["gates"] and potential > 74.9:
            pass  # gate lifted once the critical data errors are fixed
        quick, seen = [], set()
        for i in items:
            if i["effort"] == "low" and (i["uplift"] or 0) > 0 and i["fix"] not in seen:
                seen.add(i["fix"])
                quick.append(i)
        quick = quick[:6]
        strengths = [d for d, s in dims.items() if s >= 85 and W.get(d, 0) > 0]
        pipeline = [{"field": f"{e['metric']} FY{e['fiscal_year']}", "question": e["question_for_user"],
                     "tested": e["hypotheses_tested"]} for e in bb.get("reconciliation", {}).get("escalations", [])]
        llm_ideas = bb.get("llm_panel", {}).get("improvements", [])
        plan = {"items": items, "p1_uplift": round(p1_uplift, 1), "potential_after_p1": round(potential, 1),
                "potential_grade": grade(potential), "quick_wins": quick, "strengths": strengths,
                "pipeline_questions": pipeline, "llm_ideas": llm_ideas}
        bb["improvements"] = plan
        bb["llm_findings"] = llm_findings  # synthetic panel findings, so DiagnosisAgent can attribute the LLM half
        self.log("plan", items=len(items), p1_uplift=plan["p1_uplift"], potential=plan["potential_after_p1"])
        return plan
