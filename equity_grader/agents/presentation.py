"""Presentation-only ("exam") mode agents.

ReportBaselineAgent : takes the report's OWN tables as the data ("these are the numbers") and builds the record the
                      analysis agents read through the Broker - no SEC filings or vendors are consulted.
StructureFlowAgent  : grades how the report is organised: section order, conclusion up front, thesis developed in the
                      body, paragraph transitions, walls of text, one consistent rating.
"""
from __future__ import annotations

import re
from datetime import date

from ..core import Agent, Finding
from ..metrics import METRICS, derive
from .semantics import DISCLOSURE_HEAD, A4Agent, sections

STOP = {"which", "their", "there", "these", "those", "about", "would", "could", "should", "while", "where", "after",
        "before", "because", "between", "through", "rating", "target", "price", "report", "coverage", "initiate"}


class ReportBaselineAgent(Agent):
    NAME = "ReportBaselineAgent"
    LAYER = "L3 Report verification"
    MISSION = ("Presentation-only mode: treat the report's own historical table figures as the data, so every analysis agent "
               "judges the report against itself rather than against filings or vendors.")
    INPUTS = ["table claims"]
    OUTPUTS = ["as-presented record (status AS_PRESENTED)", "last actual fiscal year"]
    CROSS_CHECKS = ["Only columns marked A (or before the first E column) are treated as history",
                    "Derived ratios recomputed from the report's own rows", "No external source is read"]

    def run(self) -> dict:
        claims = [c for c in self.ctx.bb.get("claims", []) if c["kind"] == "table"]
        years_a = [c["fy"] for c in claims if c["ae"] == "A"]
        years_e = [c["fy"] for c in claims if c["ae"] == "E"]
        if years_a:
            last = max(years_a)
        elif years_e:
            last = min(years_e) - 1
        elif claims:
            last = max(c["fy"] for c in claims)
        else:
            last = date.fromisoformat(self.ctx.knowledge_date).year - 1
        rec: dict[tuple, dict] = {}
        for c in claims:
            if c["fy"] <= last and (c["metric"], c["fy"]) not in rec:
                rec[(c["metric"], c["fy"])] = {"value": c["value"], "unit": METRICS[c["metric"]]["unit"], "status": "AS_PRESENTED",
                                               "agree": ["report"], "confidence": 1.0, "source_ref": f"report {c['loc']}",
                                               "period_end": None, "notes": []}
        for fy in sorted({k[1] for k in rec}):
            for m, v in derive(lambda m, fy=fy: rec.get((m, fy), {}).get("value")).items():
                if v is not None and (m, fy) not in rec:
                    rec[(m, fy)] = {"value": v, "unit": METRICS[m]["unit"], "status": "AS_PRESENTED_DERIVED", "agree": ["report"],
                                    "confidence": 1.0, "source_ref": "derived from report rows", "period_end": None, "notes": []}
            for m, base in (("revenue_growth", "revenue"), ("eps_growth", "eps_diluted")):
                a, b = rec.get((base, fy - 1)), rec.get((base, fy))
                if a and b and a["value"] and (m, fy) not in rec:
                    rec[(m, fy)] = {"value": b["value"] / a["value"] - 1, "unit": "ratio", "status": "AS_PRESENTED_DERIVED",
                                    "agree": ["report"], "confidence": 1.0, "source_ref": "derived from report rows",
                                    "period_end": None, "notes": []}
        self.ctx.bb["golden_record"] = rec
        self.ctx.bb["last_actual_fy"] = last
        self.log("baseline", fields=len(rec), last_actual_fy=last)
        return rec


class StructureFlowAgent(A4Agent):
    NAME = "StructureFlowAgent"
    DIMENSION = "structure"
    MISSION = "Grade organisation and logical flow: does the report lead with its conclusion, follow a sensible order and build its argument?"
    INPUTS = ["document sections", "valuation parameters"]
    OUTPUTS = ["structure score", "findings with locations"]
    CROSS_CHECKS = ["Core sections present: summary, thesis, valuation, risks",
                    "Canonical order: summary > thesis > financials > valuation > risks > disclosures",
                    "Rating and target within the first 15% of the text", "Each key takeaway is developed later in the body",
                    "Paragraph transitions (connectives) between ideas", "No section is a 450+ word wall of text",
                    "One consistent rating throughout"]
    CANON = [("summary", r"key takeaways|summary|highlights|overview|executive"),
             ("thesis", r"thesis|investment case|why we|our view"),
             ("financials", r"financial|results|earnings|estimates|forecast|model|outlook"),
             ("valuation", r"valuation|price target|dcf|multiple"),
             ("risks", r"risk"),
             ("disclosures", DISCLOSURE_HEAD + r"|rating definitions|analyst certification")]
    CONNECT = r"^(however|therefore|as a result|in addition|moreover|meanwhile|by contrast|similarly|this|these|that|" \
              r"consequently|overall|in short|importantly|first|second|third|finally|beyond|against|on the other hand|" \
              r"taken together|that said|still|yet|crucially|for example|for instance)\b"

    def run(self) -> dict:
        doc = self.ctx.bb["document"]
        secs = [(h, bl) for h, bl in sections(doc) if h != "_front"]
        f: list[Finding] = []

        def cat(h):  # most specific first, so "Financial summary" is financials, not the summary
            for i in (5, 4, 3, 2, 1, 0):
                if re.search(self.CANON[i][1], h, re.I):
                    return i
            return None
        mapped = [(h, cat(h)) for h, _ in secs]
        present = {self.CANON[i][0] for _, i in mapped if i is not None}
        missing = [c for c in ("summary", "thesis", "valuation", "risks") if c not in present]
        if missing:
            f.append(self.finding(dimension=self.DIMENSION, severity="major" if len(missing) > 1 else "minor",
                                  deduction=8 * len(missing), location="report", evidence=f"headings: {', '.join(h for h, _ in secs)[:160]}",
                                  message=f"Missing core section(s): {', '.join(missing)}",
                                  fix="Use the standard skeleton: key takeaways, thesis, financials, valuation, risks, disclosures."))
        idx = [(h, i) for h, i in mapped if i is not None]
        inv = [(a[0], b[0]) for a, b in zip(idx, idx[1:]) if b[1] < a[1]]
        if inv:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(18, 6 * len(inv)), location="report",
                                  evidence="; ".join(f"'{b}' after '{a}'" for a, b in inv[:3]),
                                  message=f"{len(inv)} section(s) out of logical order",
                                  fix="Order sections so each builds on the previous: summary, thesis, financials, valuation, risks."))
        raw = doc["raw_text"]
        head = raw[:max(400, int(len(raw) * 0.15))].lower()
        if not (re.search(r"\b(buy|hold|sell|overweight|underweight|neutral|outperform|underperform)\b", head)
                and re.search(r"target", head)):
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=10, location="opening",
                                  evidence=head[:120], message="Conclusion is not up front: rating and price target are not in the opening",
                                  fix="State the rating, target and the one-line reason in the first lines."))
        walls = [(h, n) for h, bl in secs for n in [sum(len(b["text"].split()) for b in bl if b["type"] == "text")] if n > 450]
        if walls:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(10, 5 * len(walls)), location=walls[0][0],
                                  evidence=f"'{walls[0][0]}': {walls[0][1]} words", message=f"{len(walls)} section(s) are walls of text (450+ words)",
                                  fix="Break long sections with sub-headings or a summary table."))
        narr = [b["text"] for h, bl in secs if not re.search(DISCLOSURE_HEAD + r"|rating definitions|certification", h, re.I)
                for b in bl if b["type"] == "text" and not re.match(r"\s*(table|source|figure)\b", b["text"], re.I)]
        if len(narr) >= 5:
            linked = sum(1 for t in narr[1:] if re.search(self.CONNECT, t.strip(), re.I))
            if linked / (len(narr) - 1) < 0.15:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="body",
                                      evidence=f"{linked} of {len(narr) - 1} paragraphs open with a link to the previous idea",
                                      message="Paragraphs do not connect: few transitions between ideas",
                                      fix="Open paragraphs with a link ('As a result…', 'However…', 'This matters because…')."))
        summ = next((bl for h, bl in secs if cat(h) == 0), None)
        if summ:
            later = " ".join(b["text"] for h, bl in secs if cat(h) not in (0, 5) for b in bl if b["type"] == "text").lower()
            undeveloped = []
            for b in summ:
                if b["type"] != "text":
                    continue
                words = [w for w in re.findall(r"[a-z]{6,}", b["text"].lower()) if w not in STOP]
                if words and not any(w in later for w in words):
                    undeveloped.append(b["text"])
            if undeveloped:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(15, 5 * len(undeveloped)),
                                      location="key takeaways", evidence=undeveloped[0][:160],
                                      message=f"{len(undeveloped)} key takeaway(s) are never developed in the body",
                                      fix="Give every summary point its own supporting paragraph later in the report."))
        ratings = {m.group(1).lower() for m in re.finditer(
            r"(?:rating[:\s]+|initiate[^.]{0,40}?\bat\s|initiat\w+[^.]{0,40}?\bwith an?\s|reiterate\s(?:our\s)?)"
            r"(buy|hold|sell|overweight|underweight|neutral|outperform|underperform)\b", raw, re.I)}
        if len(ratings) > 1:
            f.append(self.finding(dimension=self.DIMENSION, severity="critical", deduction=15, location="report",
                                  evidence=", ".join(sorted(ratings)), message=f"Conflicting ratings in one report: {', '.join(sorted(ratings))}",
                                  fix="Use one rating consistently."))
        return self.result(f, 7, {"sections": [h for h, _ in secs]})
