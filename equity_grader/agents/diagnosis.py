"""Layer 5 - DiagnosisAgent: the examiner's conclusion.

The scorecard lists every deduction (often 50+ of them). This agent explains what actually went wrong:
  1. Root causes: the findings are grouped into a handful of underlying problems, ranked by the points they cost.
     Each cause carries its evidence (report location + quote), the SOURCE it was checked against (SEC filing
     accession and XBRL tag, 10-K note, vendor field, or the report's own table) and a step-by-step fix.
  2. The argument chain: headline -> thesis -> evidence -> numbers -> forecast -> valuation -> target/rating -> counter-case.
     Each link HOLDS, is WEAK or BREAKS, and the first break is named with its location and quote. This is the
     'where does the logic break down' answer, and is the core of the conclusion in semantic (exam) mode.
  3. A plain-language verdict paragraph.
Rule-based and deterministic: every sentence is assembled from findings that other agents already evidenced.
"""
from __future__ import annotations

import re

from ..core import Agent, Finding
from ..metrics import METRICS
from .scoring import exam_band

# --------------------------------------------------------------------------------------
# Root causes: first match wins, so the specific causes come before the catch-alls
# --------------------------------------------------------------------------------------
CAUSES = [
    {"id": "valuation", "title": "The valuation does not support the price target",
     "why": "The price target is the report's conclusion. If it cannot be rebuilt from the report's own inputs, "
            "the rating rests on an unchecked number.",
     "match": lambda d, m: d == "valuation" or re.match(r"(implied_upside|share_price)\b", m) or "implied_upside" in m,
     "steps": ["Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target.",
               "Recompute the upside as target / price - 1 and check the rating against your own rating bands.",
               "Keep terminal growth at or below long-run nominal GDP (about 3%) and below WACC; add a WACC x growth sensitivity grid."]},
    {"id": "one_off", "title": "The earnings story ignores a one-off item",
     "why": "Reported EPS was moved by a non-recurring item. Explaining the move with an operating cause, or growing "
            "forecasts off the depressed base, misleads the reader about the underlying trend.",
     "match": lambda d, m: re.search(r"one-?off|one-time|tax charge|tax item|adjusted base|ex-charge|red qoe", m, re.I),
     "steps": ["Name the one-off item and its size, citing the filing note.",
               "Show EPS excluding the item next to reported EPS.",
               "Re-attribute the EPS change to the item, and base forecast growth on the adjusted figure."]},
    {"id": "capital_returns", "title": "The cash-return claim is not backed by cash flow",
     "why": "Saying free cash flow funds dividends and buybacks implies the payout is sustainable. If returns exceed FCF, "
            "part is paid from the balance sheet.",
     "match": lambda d, m: re.search(r"funds shareholder returns|capital return|dividends \+ buybacks", m, re.I),
     "steps": ["State dividends + buybacks as a multiple of FCF for the latest year.",
               "Say how the excess is funded (net cash, debt) and for how long that can continue."]},
    {"id": "figures", "title": "Narrative figures do not match the numbers",
     "why": "The text quotes figures that differ from the tables or the filings, so arguments built on them are wrong "
            "even where the model is right.",
     "match": lambda d, m: d == "accuracy" or re.search(r"quoted as|differ between narrative|contradict the report's own|"
                                                        r"rest on misstated|own table|does not foot|says \w+ went", m, re.I),
     "steps": ["Generate every narrative number from the model or the summary table (one source of truth).",
               "Before publishing, tie each number in the text to a table row or filing line."]},
    {"id": "forecast", "title": "Forecasts are not anchored to the company's history",
     "why": "Forecasts that break from the track record need a quantified reason; otherwise the target inherits an "
            "unsupported step-change.",
     "match": lambda d, m: d == "forecast",
     "steps": ["Show the base rate (3-year growth and peak margins) next to each forecast.",
               "Bridge every step-change: units x price by segment, mix and cost drivers for margins.",
               "Add bull / base / bear cases and disclose the tax-rate and share-count assumptions."]},
    {"id": "balance", "title": "One-sided: risks and the bear case are missing",
     "why": "A reader cannot judge the call without knowing what would make it wrong and what that would cost.",
     "match": lambda d, m: d == "risk" or (d == "tone" and re.search(r"one-sided", m, re.I)),
     "steps": ["List 3-5 specific risks, each with its EPS or price-target impact.",
               "Add a bear case with its value and probability, including failure of the core thesis driver.",
               "Address every earnings-quality flag in the text."]},
    {"id": "evidence", "title": "Opinions are asserted without evidence",
     "why": "Claims without a number, source or data point are opinions; the reader has to take them on trust.",
     "match": lambda d, m: d == "logic" or (d == "tone" and re.search(r"rhetoric", m, re.I)),
     "steps": ["Attach a number, source or data point to each opinion, or cut it.",
               "Cite a source for every statistic and superlative."]},
    {"id": "tone", "title": "Promotional tone",
     "why": "Absolute or promotional language signals advocacy rather than analysis and undermines credibility.",
     "match": lambda d, m: d == "tone",
     "steps": ["Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...')."]},
    {"id": "structure", "title": "Structure and flow",
     "why": "The reader should get the conclusion first and see each point built up in order.",
     "match": lambda d, m: d == "structure" or (d == "writing" and re.search(r"choppy|jump back|earlier year", m, re.I)),
     "steps": ["Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures.",
               "Develop each key takeaway in the body and link paragraphs with transitions."]},
    {"id": "presentation", "title": "Data presentation and copy-editing",
     "why": "Undefined metrics, missing units and sources, and typos make figures hard to trust or reuse.",
     "match": lambda d, m: d in ("clarity", "writing"),
     "steps": ["Define every non-GAAP metric and reconcile it to GAAP.",
               "Give every figure a unit, currency and period, and every table a source line.",
               "Run a copy-edit pass."]},
    {"id": "disclosures", "title": "Required disclosures are missing",
     "why": "Without the standard disclosures the report cannot be distributed.",
     "match": lambda d, m: d == "compliance",
     "steps": ["Add the missing disclosure sections from the compliance checklist."]},
]

# --------------------------------------------------------------------------------------
# The argument chain (in reading order). A finding can weaken more than one link.
# --------------------------------------------------------------------------------------
CHAIN = [
    ("Headline and thesis", "Is the call stated up front, as a view?",
     lambda d, m: re.search(r"no explicit thesis|conclusion is not up front|missing core section\(s\):.*(summary|thesis)|"
                            r"headline states|conflicting ratings", m, re.I)),
    ("Thesis -> supporting points", "Is each thesis point developed, in a sensible order?",
     lambda d, m: (d == "structure" and re.search(r"takeaway|transitions|out of logical order|walls of text", m, re.I))
     or (d == "writing" and re.search(r"choppy", m, re.I))),
    ("Points -> evidence", "Is each point backed by a number, source or data point?",
     lambda d, m: re.search(r"opinion statements|unsourced statistic|unsupported superlative|rhetoric", m, re.I)),
    ("Evidence -> numbers", "Are the figures the argument uses correct and consistent?",
     lambda d, m: (d == "accuracy" and not re.match(r"(implied_upside|share_price)\b", m))
     or re.search(r"quoted as|contradict the report's own|rest on misstated|says \w+ went|attributes the|funds shareholder", m, re.I)),
    ("Numbers -> forecast", "Do the forecasts follow from the history?",
     lambda d, m: d == "forecast"),
    ("Forecast -> valuation", "Does the valuation follow from the forecasts and sound assumptions?",
     lambda d, m: d == "valuation" and re.search(r"dcf|terminal|wacc|sensitivity|p/e|re-rat|multiple", m, re.I)),
    ("Valuation -> target, upside, rating", "Do target, price, upside and rating agree?",
     lambda d, m: re.search(r"upside|rating", m, re.I) and d in ("valuation", "accuracy", "gate")),
    ("Counter-case", "Does the report say what would make it wrong?",
     lambda d, m: d == "risk" or re.search(r"one-sided", m, re.I)),
]


def _fmt(metric: str, v) -> str:
    if v is None:
        return "n/a"
    u = METRICS.get(metric, {}).get("unit", "ratio" if metric == "implied_upside" else "USD")
    if u == "ratio":
        return f"{v:.1%}"
    if u == "USD_m":
        return f"${v:,.0f}m"
    if u == "shares_m":
        return f"{v:,.1f}m shares"
    return f"${v:,.2f}"


class DiagnosisAgent(Agent):
    NAME = "DiagnosisAgent"
    LAYER = "L5 Assurance"
    MISSION = ("Write the conclusion: group every deduction into a few root causes ranked by points lost, give each its evidence, "
               "the source it was checked against and a step-by-step fix, and trace the argument chain to show where the logic "
               "first breaks down.")
    INPUTS = ["all findings", "improvement plan (uplift per finding)", "verification rows", "golden record + provenance",
              "QoE flags + 10-K accession", "valuation parameters", "document"]
    OUTPUTS = ["verdict paragraph", "root causes with evidence, sources and fixes", "argument chain with first break point",
               "diagnosis.md"]
    CROSS_CHECKS = ["Every finding is assigned to exactly one root cause (none dropped)",
                    "Points per cause = sum of ImprovementAgent uplifts, so causes add up to the points lost",
                    "Every source cited is a filing accession/XBRL tag, a 10-K note, a vendor field or a report location - never a guess",
                    "A chain link BREAKS on a critical or major finding; minor findings only make it WEAK",
                    "The most serious single error (critical first) is named in the verdict even if its cause ranks lower",
                    "Specific corrections quote the report's wording and the value it should be"]

    # ---------------------------------------------------------------------------------- run
    def run(self) -> dict:
        bb = self.ctx.bb
        semantic = self.ctx.config.get("mode") == "semantic"
        sc, imp = bb["scorecard"], bb["improvements"]
        findings = self._all_findings()
        uplift = {}
        for it in imp["items"]:
            uplift.setdefault((it["dimension"], it["issue"]), it["uplift"] or 0.0)

        causes = {c["id"]: {"id": c["id"], "title": c["title"], "why": c["why"], "steps": list(c["steps"]),
                            "points": 0.0, "symptoms": [], "caps_grade": False} for c in CAUSES}
        for d, f in findings:
            cid = next((c["id"] for c in CAUSES if c["match"](d, f.message)), "presentation")
            causes[cid]["symptoms"].append(self._symptom(d, f, uplift.get((d, f.message), 0.0), semantic))
            causes[cid]["points"] += uplift.get((d, f.message), 0.0)
        for g in sc.get("gates", []):
            cid = "valuation" if re.search(r"implied_upside|valuation|dcf", g, re.I) else "one_off" if "QoE" in g else "figures"
            causes[cid]["caps_grade"] = causes[cid]["caps_grade"] or "capped" in g
            if "QoE" in g:
                causes[cid]["points"] += 5.0
        corr = self._corrections(semantic)
        corrections = [t for _, t in corr]
        for cid in ("valuation", "figures"):
            mine = [t for c, t in corr if c == cid]
            if mine:
                causes[cid]["steps"] = ["Make these corrections: " + "; ".join(mine[:6]) + "."] + causes[cid]["steps"]
        ranked = sorted((c for c in causes.values() if c["symptoms"]), key=lambda c: (-c["points"], -len(c["symptoms"])))
        for c in ranked:
            c["points"] = round(c["points"], 1)
            c["symptoms"].sort(key=lambda s: -s["uplift"])
            c["where"] = sorted({s["where"] for s in c["symptoms"] if s["where"]})[:5]
            c["sources"] = list(dict.fromkeys(s["source"] for s in c["symptoms"] if s["source"]))[:5]

        chain = self._chain(findings)
        first_break = next((l for l in chain if l["status"] == "BREAKS"), None)
        diag = {"mode": "semantic" if semantic else "full", "verdict": self._verdict(sc, ranked, chain, first_break, semantic),
                "root_causes": ranked, "chain": chain, "first_break": first_break,
                "corrections": corrections, "thesis": self._thesis(),
                "findings_total": len(findings)}
        bb["diagnosis"] = diag
        self.log("diagnosis", causes=[(c["id"], c["points"]) for c in ranked],
                 first_break=first_break["link"] if first_break else None)
        return diag

    # ---------------------------------------------------------------------------------- inputs
    def _all_findings(self) -> list[tuple[str, Finding]]:
        bb = self.ctx.bb
        W = bb.get("weights", {})
        out = [("clarity", f) for f in bb["clarity"]["findings"]]
        if bb.get("verification"):
            out += [("accuracy", f) for f in bb["verification"]["findings"]]
        for d, r in bb["a4"].items():
            out += [(d, f) for f in r["findings"]]
        out += bb.get("llm_findings", [])
        # weight-0 dimensions (e.g. structure in full mode) are informational: they cost no points, so no root cause
        return [(d, f) for d, f in out if f.deduction > 0 and (not W or W.get(d, 0) > 0)]

    def _thesis(self) -> dict:
        doc = self.ctx.bb["document"]
        texts = [b for b in doc["blocks"] if b["type"] == "text" and b["text"].strip()]
        headline = texts[0]["text"].strip()[:200] if texts else ""
        thesis = next((s for b in texts[1:] for s in re.split(r"(?<=[.!?])\s+", b["text"])
                       if re.search(r"\b(we (believe|see|expect|think|initiate|argue)|in our view|thesis|investment case)\b", s, re.I)
                       and len(s.split()) >= 6), "")
        vp = self.ctx.bb.get("valuation_params", {})
        return {"headline": headline, "thesis": thesis[:260],
                "rating": vp.get("rating", {}).get("value"), "target": vp.get("price_target", {}).get("value"),
                "price": vp.get("current_price", {}).get("value"), "upside": vp.get("upside", {}).get("value")}

    # ---------------------------------------------------------------------------------- sources
    def _symptom(self, d: str, f: Finding, up: float, semantic: bool) -> dict:
        return {"dimension": d, "severity": f.severity, "issue": f.message, "where": f.location, "quote": f.evidence[:220],
                "fix": f.fix, "uplift": round(up, 2), "agent": f.agent, "source": self._source(d, f, semantic)}

    def _source(self, d: str, f: Finding, semantic: bool) -> str:
        bb = self.ctx.bb
        m = f.message
        if semantic:
            if re.search(r"quoted as|own table|contradict", m):
                return f"the report's own table vs its text ({f.location})"
            if d == "forecast":
                return "the report's own historical (A) columns vs its estimate (E) columns"
            if d == "valuation":
                return "the report's own valuation inputs, recomputed"
            return f"report text ({f.agent} rules)"
        mm = re.match(r"(\w+) FY(\d{4}):", m)
        if d == "accuracy" and mm:
            return self._provenance(mm.group(1), int(mm.group(2)))
        if m.startswith("implied_upside"):
            return "recomputed from the report's own target and price (price checked against the vendor close, MOCK)"
        qoe = bb.get("qoe", {})
        fil = qoe.get("filing") or {}
        acc = f"{fil.get('form', '10-K')} accession {fil['accession']}" if fil.get("accession") else "the latest 10-K"
        for fl in qoe.get("flags", []):
            key = {"one_off_tax_charge": r"one-?off|one-time|tax charge|tax item|adjusted base",
                   "capital_return": r"capital return|shareholder returns|dividends \+ buybacks",
                   "receivables_build": r"DSO|receivable"}.get(fl["code"])
            if key and re.search(key, m, re.I):
                q = f': "{fl["evidence"][:140]}"' if fl.get("evidence") else ""
                return f"SEC {acc}, {fl['note']}{q}"
        if re.search(r"says \w+ went", m):
            mm = re.search(r"Says (\w+) went \w+ in FY(\d{4})", m)
            return self._provenance(mm.group(1), int(mm.group(2))) if mm else "golden record (SEC filing)"
        if d == "forecast":
            return "company history from the golden record (SEC 10-K XBRL, reconciled with FactSet)"
        if d == "logic" and "misstated" in m:
            return "claim verification table (each figure vs the SEC filing)"
        if d == "valuation":
            return "the report's own valuation inputs, recomputed"
        return f"report text ({f.agent} rules)"

    def _provenance(self, metric: str, fy: int) -> str:
        gr = self.ctx.bb.get("golden_record", {})
        g = gr.get((metric, fy))
        if not g:
            return f"no benchmark for {metric} FY{fy}"
        agree = ", ".join(a.replace("Agent", "") for a in g.get("agree", []))
        tail = f"; agreed by {agree}; status {g['status']}" if agree else f"; status {g['status']}"
        ref = g.get("source_ref", "")
        if ref.startswith("derived"):
            defn = METRICS.get(metric, {}).get("definition", "")
            inputs = []
            for tok in dict.fromkeys(re.findall(r"[a-z_]+", defn)):
                base = re.sub(r"_t$", "", tok)
                for y in ([fy, fy - 1] if "_t-1" in defn else [fy]):
                    r = gr.get((base, y), {}).get("source_ref", "")
                    if r and not r.startswith("derived"):
                        inputs.append(f"{base} FY{y} [{r}]")
            return f"derived as {defn} from SEC 10-K XBRL " + ("; ".join(inputs[:3]) or "inputs") + tail
        return f"SEC 10-K XBRL {ref} (FY{fy}, period end {g.get('period_end')}){tail}"

    # ---------------------------------------------------------------------------------- specific corrections
    def _corrections(self, semantic: bool) -> list[tuple[str, str]]:
        """(cause id, 'location: wording -> correct value') for every figure a reader could fix directly."""
        bb = self.ctx.bb
        out = []
        if not semantic:
            for r in bb.get("verification", {}).get("rows", []):
                if r["grade"] in ("material", "minor", "label_error", "rounding") and r["benchmark"] is not None:
                    what = f"{r['metric']}{' FY' + str(r['fy']) if r['fy'] else ''}"
                    extra = f", {r['note']}" if r["grade"] == "label_error" else ""
                    cid = "valuation" if r["metric"] in ("implied_upside", "share_price") else "figures"
                    out.append((cid, f"{r['loc']}: '{r['raw']}' should be {_fmt(r['metric'], r['benchmark'])} ({what}{extra})"))
            return out
        for f in bb["clarity"]["findings"]:
            mm = re.match(r"(\w+) FY(\d{4}) quoted as (.+?) and (.+)$", f.message)
            if not mm:
                continue
            a, b = mm.group(3), mm.group(4)
            if "|" in a:  # table value is the anchor; the text value is the one to fix
                out.append(("figures", f"{f.location.split(' vs ')[-1]}: '{b.strip()}' should match the table "
                                       f"({a.split('|')[-1].strip()}) for {mm.group(1)} FY{mm.group(2)}"))
            else:
                out.append(("figures", f"{f.location}: {mm.group(1)} FY{mm.group(2)} is quoted as both {a} and {b}; pick one"))
        for f in bb["a4"].get("valuation", {}).get("findings", []):
            mm = re.match(r"Stated upside ([\d.]+%) but (.+?) = ([\d.\-]+%)", f.message)
            if mm:
                out.append(("valuation", f"{f.location}: upside '{mm.group(1)}' should be {mm.group(3)} ({mm.group(2)})"))
        return out

    # ---------------------------------------------------------------------------------- argument chain
    def _chain(self, findings: list[tuple[str, Finding]]) -> list[dict]:
        th = self._thesis()
        gates = [("gate", Finding(agent="ScorecardAgent", dimension="gate", severity="critical", message=g, deduction=0))
                 for g in self.ctx.bb["scorecard"].get("gates", [])]
        chain = []
        for i, (link, question, pred) in enumerate(CHAIN, 1):
            hits = [(d, f) for d, f in findings + gates if pred(d, f.message)]
            ded = sum(f.deduction for _, f in hits)
            # a link breaks only on a critical or major error; minor issues weaken it but the argument still stands
            status = "BREAKS" if any(f.severity in ("critical", "major") for _, f in hits) else "WEAK" if hits else "HOLDS"
            rank = {"critical": 0, "major": 1, "minor": 2, "info": 3}
            worst = sorted(hits, key=lambda x: (rank.get(x[1].severity, 3), -x[1].deduction))
            entry = {"n": i, "link": link, "question": question, "status": status, "deductions": round(ded, 1),
                     "issues": [{"issue": f.message, "where": f.location, "quote": f.evidence[:200], "fix": f.fix}
                                for _, f in worst[:3]]}
            if i == 1:
                entry["anchor"] = th["thesis"] or th["headline"]
            chain.append(entry)
        return chain

    # ---------------------------------------------------------------------------------- verdict
    def _verdict(self, sc: dict, ranked: list, chain: list, first_break: dict | None, semantic: bool) -> str:
        th = self._thesis()
        score = f"{sc['overall']} / 100 ({sc['band']})" if semantic else f"{sc['overall']} / 100 (grade {sc['grade']})"
        call = ""
        if th["rating"] or th["target"]:
            call = f" The report's call is {th['rating'] or 'unrated'}" + (f" with a ${th['target']:,.0f} target" if th["target"] else "") + "."
        parts = [f"Score {score}.{call}"]
        if not ranked:
            parts.append("No deductions: the report holds together.")
            return " ".join(parts)
        top = ranked[0]
        parts.append(f"The main problem: {top['title'].lower()} ({len(top['symptoms'])} issue(s), about {top['points']:.1f} points"
                     + (", and it caps the grade" if top["caps_grade"] else "") + ").")
        if len(ranked) > 1:
            parts.append("Next: " + "; ".join(f"{c['title'].lower()} ({c['points']:.1f})" for c in ranked[1:3]) + ".")
        crit = [s for c in ranked for s in c["symptoms"] if s["severity"] == "critical"]
        if crit:
            s = max(crit, key=lambda x: x["uplift"])
            parts.append(f"Most serious single error: {s['issue']}" + (f" ({s['where']})" if s["where"] else "") + ".")
        if first_break:
            iss = first_break["issues"][0] if first_break["issues"] else {}
            parts.append(f"The argument first breaks at link {first_break['n']}, {first_break['link']}: "
                         f"{iss.get('issue', '')}" + (f" ({iss['where']})" if iss.get("where") else "") + ".")
            later = [l["link"] for l in chain if l["n"] > first_break["n"] and l["status"] != "HOLDS"]
            if later:
                parts.append(f"Everything after it inherits the problem, and {len(later)} later link(s) are also weak or broken.")
        else:
            weak = [l["link"] for l in chain if l["status"] == "WEAK"]
            parts.append("The argument holds end to end" + (f", with weak links at {', '.join(weak)}." if weak else "."))
        gain = sum(c["points"] for c in ranked[:3])
        tgt = min(100.0, sc["overall"] + gain)
        parts.append(f"Fixing the top {min(3, len(ranked))} cause(s) is worth about +{gain:.1f}, taking the report to about "
                     + (f"{tgt:.0f} ({exam_band(tgt)})." if semantic else f"{tgt:.0f}."))
        return " ".join(parts)


# --------------------------------------------------------------------------------------
# Markdown rendering (used in scorecard.md and diagnosis.md)
# --------------------------------------------------------------------------------------
ICON = {"HOLDS": "holds", "WEAK": "WEAK", "BREAKS": "**BREAKS**"}


def _c(s, n: int = 400) -> str:
    """Safe markdown table cell: escape pipes, drop newlines, trim."""
    return str(s or "").replace("\n", " ").replace("|", "\\|")[:n]


def render(diag: dict, full: bool = False) -> list[str]:
    L = [diag["verdict"], ""]
    th = diag["thesis"]
    if th.get("thesis") or th.get("headline"):
        L.append(f"**Thesis as written:** \"{(th['thesis'] or th['headline'])[:220]}\"\n")
    L.append("### Root causes (ranked by points lost)\n")
    L.append("| # | Root cause | Points lost | Issues | Where | Checked against | How to fix |\n|---|---|---:|---:|---|---|---|")
    for i, c in enumerate(diag["root_causes"], 1):
        src = "; ".join(c["sources"][:2])
        L.append(f"| {i} | {c['title']}{' (caps the grade)' if c['caps_grade'] else ''} | {c['points']:.1f} | {len(c['symptoms'])} | "
                 f"{_c(', '.join(c['where']), 60)} | {_c(src, 260)} | {_c(' '.join(c['steps'][:2]), 420)} |")
    L.append("\n### Where the logic breaks down (argument chain)\n")
    L.append("| # | Link | Status | Why | Where |\n|---|---|---|---|---|")
    for l in diag["chain"]:
        why = l["issues"][0]["issue"] if l["issues"] else "no issues found"
        L.append(f"| {l['n']} | {l['link']} | {ICON[l['status']]} | {_c(why, 170)} | {_c(l['issues'][0]['where'] if l['issues'] else '')} |")
    if diag["first_break"]:
        fb = diag["first_break"]
        q = fb["issues"][0]["quote"] if fb["issues"] else ""
        L.append(f"\n**First break: link {fb['n']} ({fb['link']}).** {fb['issues'][0]['issue'] if fb['issues'] else ''}"
                 + (f" _Quote:_ \"{q[:200]}\"" if q else "") + (f" **Fix:** {fb['issues'][0]['fix']}" if fb["issues"] else ""))
    if not full:
        L.append("\nFull diagnosis with every issue, quote and source: `diagnosis.md`.")
        return L
    L.append("\n## Root causes in detail\n")
    for i, c in enumerate(diag["root_causes"], 1):
        L.append(f"### {i}. {c['title']} (about {c['points']:.1f} points{', caps the grade' if c['caps_grade'] else ''})\n")
        L.append(f"**Why it matters:** {c['why']}\n")
        L.append("**How to fix it:**")
        L += [f"{k}. {s}" for k, s in enumerate(c["steps"], 1)]
        L.append("\n**What went wrong, where, and the source:**\n")
        L.append("| Issue | Where | Quote from the report | Checked against | Uplift |\n|---|---|---|---|---:|")
        for s in c["symptoms"]:
            L.append(f"| {_c(s['issue'], 160)} | {_c(s['where'])} | {_c(s['quote'], 140)} | {_c(s['source'], 220)} | +{s['uplift']:.1f} |")
        L.append("")
    L.append("## Argument chain in detail\n")
    for l in diag["chain"]:
        L.append(f"**{l['n']}. {l['link']}: {l['status']}** ({l['question']})")
        if l.get("anchor"):
            L.append(f"- Thesis: \"{l['anchor'][:220]}\"")
        for iss in l["issues"]:
            L.append(f"- {iss['issue']} ({iss['where']})" + (f". Quote: \"{iss['quote'][:160]}\"" if iss["quote"] else "")
                     + f". Fix: {iss['fix']}")
        L.append("")
    return L
