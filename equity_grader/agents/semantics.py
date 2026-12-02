"""Layer 4 - analysis, logic and communication (the redesigned 'semantics agent').

The single semantics agent is split into specialists, each producing evidence-anchored findings:
  ForecastReasonablenessAgent, ValuationIntegrityAgent, ArgumentLogicAgent, RiskBalanceAgent,
  ToneObjectivityAgent, WritingClarityAgent, ComplianceAgent
then cross-checked by:
  LLMGraderPanelAgent (2 independent Claude graders + adjudicator, quotes verified against the text)
  RedTeamAgent (challenges every score/deduction before the scorecard is built)
Historical data is requested through the Broker (golden record) - never from a source directly.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, datetime

from ..core import Agent, Finding
from .report import _decimals

OPINION = r"\b(we believe|we expect|we think|we see|we view|our view|in our view|should|will|likely|we forecast|we estimate|thesis|we argue|we are confident)\b"
EVIDENCE = r"(\d|%|\$|\breported\b|\baccording to\b|\bfiling\b|\b10-k\b|\bdata\b|\bsurvey\b|\bguidance\b)"
PROMO = ["guaranteed", "no-brainer", "unstoppable", "can't lose", "cannot lose", "risk-free", "sure thing", "must-own",
         "must own", "skyrocket", "explode higher", "once-in-a-lifetime", "certain to", "bulletproof", "slam dunk"]
POS = ["strong", "robust", "growth", "improve", "upside", "beat", "accelerat", "outperform", "leading", "resilient", "attractive",
       "expand", "momentum", "opportunity", "record", "best"]
NEG = ["weak", "decline", "risk", "pressure", "headwind", "miss", "slow", "concern", "downside", "uncertain", "contract",
       "deteriorat", "challenge", "competition", "regulat", "fine", "lawsuit"]
MISSPELL = ["recieve", "seperate", "definately", "occured", "accomodate", "untill", "wich", "teh", "managment", "guidence",
            "revenu ", "acheive", "beleive", "significent", "forseeable", "compnay"]
COMMON_ACR = {"EPS", "FCF", "EBITDA", "EBIT", "GAAP", "USD", "FY", "AI", "CEO", "CFO", "EU", "US", "DCF", "WACC", "PE", "EV",
              "TV", "R&D", "SG&A", "COGS", "CFO", "TTM", "YOY", "IFRS", "SEC", "NASDAQ", "AAPL", "ROIC", "PT", "Q", "A", "E", "LTM"}
DISCLOSURE_HEAD = r"disclosure|certification|rating definitions|important|disclaimer|distribution of ratings"


_QUOTE_MAP = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "“": '"', "”": '"',
                            "„": '"', "–": "-", "—": "-", "−": "-", " ": " ", "ﬁ": "fi",
                            "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "…": "..."})


def _norm_quote(s: str) -> str:
    s = (s or "").translate(_QUOTE_MAP).lower()
    s = re.sub(r"[^\w%$.\s-]", " ", s)          # drop quote marks / brackets / commas
    s = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", s)     # keep decimal points only
    return re.sub(r"\s+", " ", s).strip()


def _quote_in_text(quote: str, raw_text: str, min_ratio: float = 0.85) -> bool:
    """Is a grader's evidence quote really in the report? Tolerates whitespace, curly quotes/dashes, ligatures and
    punctuation differences: exact substring after normalising, else >=85% SequenceMatcher overlap with a window."""
    from difflib import SequenceMatcher
    q, t = _norm_quote(quote), _norm_quote(raw_text)
    if len(q) < 12:
        return False
    if q in t:
        return True
    sm = SequenceMatcher(None, t, q, autojunk=False)
    m = sm.find_longest_match(0, len(t), 0, len(q))
    if m.size < 8:
        return False
    start = max(0, m.a - m.b - 20)
    window = t[start:start + len(q) + 40]
    sm = SequenceMatcher(None, window, q, autojunk=False)
    return sum(b.size for b in sm.get_matching_blocks()) / len(q) >= min_ratio


def sections(doc: dict) -> list[tuple[str, list[dict]]]:
    out: list[tuple[str, list[dict]]] = [("_front", [])]
    for b in doc["blocks"]:
        if b["type"] == "text":
            t = b["text"].strip()
            is_head = (b.get("style", "").startswith("Heading") or
                       (len(t.split()) <= 8 and not t.endswith((".", ":", ",")) and t[:1].isupper() and not re.match(r"^[\d$(]", t)
                        and not re.search(r"\d{2,}", t)))
            if is_head:
                out.append((t, []))
                continue
        out[-1][1].append(b)
    return out


def narrative_sentences(doc: dict) -> list[tuple[str, str, int]]:
    """(sentence, loc, block_index) for narrative sections only (disclosures excluded)."""
    res = []
    bi = 0
    for head, blocks in sections(doc):
        if re.search(DISCLOSURE_HEAD, head, re.I):
            continue
        for b in blocks:
            bi += 1
            if b["type"] != "text":
                continue
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", b["text"]):
                if len(s.split()) >= 4:
                    res.append((s.strip(), b["loc"], bi))
    return res


class A4Agent(Agent):
    LAYER = "L4 Analysis & communication"
    DIMENSION = ""

    def result(self, findings: list[Finding], checks_run: int, extra: dict | None = None) -> dict:
        score = max(0.0, 100.0 - sum(f.deduction for f in findings))
        out = {"dimension": self.DIMENSION, "score": round(score, 1), "findings": findings, "checks_run": checks_run, **(extra or {})}
        self.ctx.bb.setdefault("a4", {})[self.DIMENSION] = out
        self.log("scored", score=out["score"], findings=len(findings), checks=checks_run)
        return out

    def history(self, metric: str) -> dict[int, float]:
        return self.ctx.broker.request_history(self.NAME, self.ctx.bb, metric)

    def estimates(self, metric: str) -> dict[int, dict]:
        out = {}
        for c in self.ctx.bb.get("claims", []):
            if c["metric"] == metric and c.get("claim_type") == "estimate" and c["fy"]:
                if c["fy"] not in out or c["kind"] == "table":
                    out[c["fy"]] = c
        return dict(sorted(out.items()))

    def text(self) -> str:
        return self.ctx.bb["document"]["raw_text"]


# ======================================================================================
class ForecastReasonablenessAgent(A4Agent):
    NAME = "ForecastReasonablenessAgent"
    DIMENSION = "forecast"
    MISSION = "Test the analyst's forecasts against the company's own history and consensus; demand a reason for every outlier."
    INPUTS = ["estimate claims", "history via Broker (golden record)", "consensus via MarketDataAgent"]
    OUTPUTS = ["forecast score", "findings (growth / margin / consensus divergence / scenarios)"]
    CROSS_CHECKS = ["Year-1 growth vs recent max and 3-yr CAGR", "Named drivers must sum to total growth (pp contributions)",
                    "EPS growth shown on the adjusted base when the base year had a one-off",
                    "Tax rate and share-count assumptions disclosed", "Consensus divergence backed by evidence, not circular",
                    "Margins vs historical peak (+1pp band)",
                    "EPS vs consensus (>10% gap needs a variant-perception explanation)", "Bull/base/bear range present",
                    "Forecast base year uses the reported actual, not the report's own (possibly wrong) actual"]

    def run(self) -> dict:
        f: list[Finding] = []
        checks = 0
        txt = self.text().lower()
        last = self.ctx.bb["last_actual_fy"]
        rev_h = self.history("revenue")
        growth_h = [rev_h[y] / rev_h[y - 1] - 1 for y in rev_h if y - 1 in rev_h]
        rev_e = self.estimates("revenue")
        just = re.search(r"(upgrade cycle|driven by|because|due to|catalyst|launch|pricing|we model|assum)", txt)
        if rev_e and last in rev_h and growth_h:
            checks += 1
            fy1 = min(rev_e)
            g = rev_e[fy1]["value"] / rev_h[last] - 1
            base = max(min(rev_h), last - 3)  # recent 3-year base rate, not distorted by one-off boom years
            recent = [rev_h[y] / rev_h[y - 1] - 1 for y in range(base + 1, last + 1) if y - 1 in rev_h]
            gmax, cagr = max(recent), (rev_h[last] / rev_h[base]) ** (1 / max(1, last - base)) - 1
            bridge = re.search(r"(units?|asp|average selling price|price increase|bridge)[^.]{0,80}\d", txt)
            if g > gmax + 0.03:
                f.append(self.finding(dimension=self.DIMENSION, severity="major" if not just else "minor", deduction=15 if not just else 7,
                                      location=rev_e[fy1]["loc"], evidence=rev_e[fy1]["raw"],
                                      message=f"FY{fy1}E revenue growth {g:.1%} vs recent max {gmax:.1%} and {last - base}-yr CAGR {cagr:.1%}"
                                              + (" (a driver is named, but not quantified)" if just else " with no stated driver"),
                                      fix="Bridge the growth: units x price by segment, or show the base rate and why this year differs."))
            elif g > cagr + 0.04 and not bridge:
                f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=15, location=rev_e[fy1]["loc"],
                                      message=f"FY{fy1}E revenue growth {g:.1%} is {g - cagr:+.1%} above the {last - base}-yr CAGR "
                                              f"{cagr:.1%} with no quantified revenue bridge", evidence=rev_e[fy1]["raw"],
                                      fix="Add a revenue bridge (units x ASP by product, services growth) for the forecast year."))
            elif g > cagr + 0.04 and not re.search(r"(contribut\w*|adds?)\s[^.]{0,25}\d+(\.\d+)?\s?(pp|percentage points?)[^.]{0,30}growth"
                                                   r"|\d+(\.\d+)?\s?(pp|percentage points?) of (revenue |sales )?growth", txt):
                # drivers are named but never shown to add up to the total
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=10, location=rev_e[fy1]["loc"],
                                      evidence=(bridge.group(0) if bridge else rev_e[fy1]["raw"])[:120],
                                      message=f"FY{fy1}E growth drivers are stated but not shown to sum to the {g:.1%} total "
                                              "(no segment weights or point contributions)",
                                      fix="Show each driver's contribution in percentage points (weight x growth) and the residual."))
        # EPS growth vs an adjusted base when the last actual year had a one-off
        adj = self.ctx.bb.get("qoe", {}).get("adjusted", {})
        eps_h, eps_e1 = self.history("eps_diluted"), self.estimates("eps_diluted")
        if adj.get("eps_ex_one_off") and eps_e1 and last in eps_h:
            checks += 1
            fy1 = min(eps_e1)
            g_gaap, g_adj = eps_e1[fy1]["value"] / eps_h[last] - 1, eps_e1[fy1]["value"] / adj["eps_ex_one_off"] - 1
            if g_gaap - g_adj > 0.05 and not re.search(r"(adjusted|normali[sz]ed|ex-?charge|underlying)[^.]{0,80}(growth|fy\d{2}e)|"
                                                       r"(fy\d{2}e)[^.]{0,80}(adjusted|normali[sz]ed|ex-?charge) (base|eps)", txt):
                f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=10, location=eps_e1[fy1]["loc"],
                                      evidence=eps_e1[fy1]["raw"],
                                      message=f"FY{fy1}E EPS growth is {g_gaap:+.0%} on GAAP FY{last} but {g_adj:+.0%} on the adjusted base "
                                              f"(${adj['eps_ex_one_off']:.2f}); the report never separates normalisation from operating growth",
                                      fix="Show EPS growth on the adjusted base and split it into one-off reversal vs operating growth."))
        checks += 1
        if eps_e1 and not (re.search(r"tax rate", txt) and re.search(r"share count|buyback|repurchas|diluted shares", txt)):
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="report",
                                  evidence="no forecast tax-rate and/or share-count assumption found",
                                  message="Key model assumptions (tax rate, share count / buybacks) not disclosed",
                                  fix="List the forecast tax rate, share count and buyback assumptions behind EPS."))
        circ = next((s for s in re.split(r"(?<=[.!?])\s+", self.text()) if re.search(r"consensus", s, re.I)
                     and re.search(r"\bbecause\b", s, re.I)
                     and not re.search(r"\d|survey|data|channel check|sell-through|carrier", s.split("because", 1)[-1], re.I)), None)
        if circ:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="forecast", evidence=circ[:160],
                                  message="Divergence from consensus is explained circularly (no evidence behind the 'because')",
                                  fix="Back the variant view with data: surveys, channel checks, sell-through, pricing."))
        for mm, label in (("gross_margin", "Gross margin"), ("operating_margin", "Operating margin")):
            h, e = self.history(mm), self.estimates(mm)
            if h and e:
                checks += 1
                peak = max(h.values())
                over = {fy: c for fy, c in e.items() if c["value"] > peak + 0.01}
                if over:
                    fy, c = next(iter(over.items()))
                    mix = re.search(r"margin[^.]{0,80}(\bmix\b|pricing power|cost)[^.]{0,60}\d", txt)
                    f.append(self.finding(dimension=self.DIMENSION, severity="minor" if mix else "major", deduction=8 if mix else 12,
                                          location=c["loc"], evidence=c["raw"],
                                          message=f"{label} FY{fy}E {c['value']:.1%} exceeds historical peak {peak:.1%} by {c['value'] - peak:.1%}",
                                          fix=f"Justify the margin step-up with a mix/cost bridge or show a scenario where {label.lower()} stays at peak."))
        cons = self.ctx.bb.get("market", {}).get("consensus", {})
        eps_e = self.estimates("eps_diluted")
        if eps_e and cons:
            checks += 1
            for fy, c in eps_e.items():
                ce = cons.get(str(fy), {}).get("eps")
                if ce and abs(c["value"] / ce - 1) > 0.10:
                    explained = re.search(r"(above|below|vs\.?|versus|ahead of) (the )?consensus", txt)
                    if not explained:
                        f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=10, location=c["loc"], evidence=c["raw"],
                                              message=f"FY{fy}E EPS ${c['value']:.2f} is {c['value'] / ce - 1:+.0%} vs consensus ${ce:.2f} (MOCK) with no explanation",
                                              fix="State where and why you differ from consensus (variant perception), with the numbers."))
                    break
        checks += 1
        if not re.search(r"bull case|bear case|scenario", txt):
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=10, location="report",
                                  message="Single-point forecasts only: no bull/base/bear range",
                                  fix="Add bull/base/bear cases with probabilities and the price target under each."))
        return self.result(f, checks)


# ======================================================================================
class ValuationIntegrityAgent(A4Agent):
    NAME = "ValuationIntegrityAgent"
    DIMENSION = "valuation"
    MISSION = "Check that the price target follows from a sound, internally consistent valuation and matches the rating."
    INPUTS = ["valuation parameters", "estimates", "market data"]
    OUTPUTS = ["valuation score", "findings"]
    CROSS_CHECKS = ["Rating consistent with implied upside under the firm's own rating bands",
                    "Terminal growth <= long-run nominal GDP (3%) and < WACC", "Terminal value share of EV <= 75%",
                    "WACC within 6-12%", "Target P/E vs current P/E re-rating needs justification",
                    "Price dated within 5 days of publication", "Sensitivity table present",
                    "DCF tie-out: PV(FCF) + PV(TV) = EV and (EV + net cash) / diluted shares = target"]

    def run(self) -> dict:
        vp = self.ctx.bb.get("valuation_params", {})
        md = self.ctx.bb.get("market", {})
        txt = self.text().lower()
        f: list[Finding] = []
        checks = 0

        def add(sev, ded, msg, fix, key=None):
            f.append(self.finding(dimension=self.DIMENSION, severity=sev, deduction=ded, message=msg, fix=fix,
                                  location=vp.get(key, {}).get("loc", "valuation"), evidence=vp.get(key, {}).get("raw", "")))
        checks += 1
        if "price_target" not in vp:
            add("critical", 40, "No price target found", "State a 12-month price target and the method behind it.")
            return self.result(f, checks)
        if not re.search(r"\bdcf\b|discounted cash flow|p/e|ev/ebitda|multiple", txt):
            add("major", 20, "Valuation method not stated", "Name the method(s) and show the key inputs.")
        price = vp.get("current_price", {}).get("value") or md.get("price")
        pt = vp["price_target"]["value"]
        implied = pt / price - 1 if price else None
        # presentation-only mode has no data verifier, so the report's own upside arithmetic is checked here
        if self.ctx.config.get("mode") == "semantic" and implied is not None and "upside" in vp:
            checks += 1
            stated = vp["upside"]["value"] / 100
            if abs(stated - implied) > 0.006:
                add("critical" if abs(stated - implied) > 0.02 else "minor", 20 if abs(stated - implied) > 0.02 else 5,
                    f"Stated upside {stated:.1%} but target ${pt:,.0f} / price ${price:,.2f} - 1 = {implied:.1%}",
                    "Recompute the upside from the stated target and price.", "upside")
        rating = (vp.get("rating", {}).get("value") or "").lower()
        thr = vp.get("buy_threshold", {}).get("value", 0.10)
        checks += 1
        if implied is not None and rating in ("buy", "overweight", "outperform") and implied < thr:
            add("major", 15, f"Rating '{rating}' but implied upside {implied:.1%} is below the firm's Buy threshold {thr:.0%}",
                "Align the rating with the upside or raise the target with evidence.", "rating")
        elif implied is not None and rating in ("sell", "underweight", "underperform") and implied > 0:
            add("major", 15, f"Sell-type rating with positive implied upside {implied:.1%}", "Align rating and target.", "rating")
        tg, wacc = vp.get("terminal_growth", {}).get("value"), vp.get("wacc", {}).get("value")
        if tg is not None:
            checks += 1
            if wacc is not None and tg >= wacc:
                add("critical", 30, f"Terminal growth {tg}% >= WACC {wacc}% (model breaks)", "Terminal growth must be below WACC.", "terminal_growth")
            elif tg > 3.5:
                add("major", 15, f"Terminal growth {tg:.1f}% above long-run nominal GDP (~3%)",
                    "Use 2-3% terminal growth or justify a higher perpetual rate.", "terminal_growth")
            elif tg > 3.0:
                add("minor", 5, f"Terminal growth {tg:.1f}% at the top of the normal range", "Show sensitivity to 2-3%.", "terminal_growth")
        if wacc is not None:
            checks += 1
            if not 6 <= wacc <= 12:
                add("minor", 5, f"WACC {wacc}% outside 6-12% range", "Show the WACC build (rf, ERP, beta, cost of debt).", "wacc")
        tv = vp.get("tv_share", {}).get("value")
        if tv is not None:
            checks += 1
            if tv > 75:
                add("major", 10, f"Terminal value is {tv:.0f}% of EV - target is mostly a perpetuity assumption",
                    "Extend the explicit forecast period or cross-check with multiples.", "tv_share")
        eps_e = self.estimates("eps_diluted")
        eps_h = self.history("eps_diluted")
        if eps_e and eps_h and price:
            checks += 1
            fy1 = min(eps_e)
            tpe, cpe = pt / eps_e[fy1]["value"], price / eps_h[max(eps_h)]
            if tpe > cpe * 1.15 and not re.search(r"re-?rat", txt):
                add("minor", 6, f"Target implies {tpe:.1f}x FY{fy1}E EPS vs {cpe:.1f}x current trailing - unexplained re-rating",
                    "Explain why the multiple should expand, or cross-check vs peers/history.")
        pdv = vp.get("price_date", {}).get("value")
        if pdv:
            checks += 1
            try:
                d = datetime.strptime(pdv.replace(",", ""), "%B %d %Y").date() if not re.match(r"\d{4}-", pdv) else date.fromisoformat(pdv)
                lag = (date.fromisoformat(self.ctx.knowledge_date) - d).days
                if lag > 5:
                    add("minor", 5, f"Price is {lag} days stale at publication", "Re-price at the latest close before publishing.", "price_date")
            except ValueError:
                pass
        # DCF bridge tie-out: (PV FCF + PV TV = EV) and (EV + net cash) / diluted shares = target per share
        dcf = self._dcf_table()
        if dcf:
            checks += 1
            ev, nc, ps, pv_f, pv_t, scale = (dcf.get(k) for k in ("ev", "net_cash", "per_share", "pv_fcf", "pv_tv", "scale"))
            if pv_f is not None and pv_t is not None and ev and abs(pv_f + pv_t - ev) / ev > 0.01:
                add("major", 12, f"DCF table: PV of FCF {pv_f:,.0f} + PV of TV {pv_t:,.0f} != EV {ev:,.0f}",
                    "Fix the DCF table so its components add up.")
            shares = self.ctx.bb.get("market", {}).get("shares_out_m") or (self.history("shares_diluted") or {0: None}).get(
                max(self.history("shares_diluted") or {0: None}))
            if not shares:  # report-only fallback: diluted shares implied by its own net income / EPS
                ni, eps = self.history("net_income"), self.history("eps_diluted")
                y = max(set(ni) & set(eps), default=None)
                shares = ni[y] / eps[y] if y and eps[y] else None
            if ev and nc is not None and shares:
                implied = (ev + nc) * scale / shares
                stated = ps or pt
                if abs(implied / stated - 1) > 0.05:
                    f.append(self.finding(dimension=self.DIMENSION, severity="critical", deduction=25, location=dcf["loc"],
                                          evidence=f"EV {ev:,.0f} + net cash {nc:,.0f} ({'bn' if scale == 1000 else 'm'}) / {shares:,.0f}m shares",
                                          message=f"DCF does not tie: (EV + net cash) / diluted shares = ${implied:,.0f} per share, "
                                                  f"but the report states ${stated:,.0f}",
                                          fix="Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target."))
        checks += 1
        if "sensitivity" not in txt:
            add("minor", 8, "No valuation sensitivity (WACC x terminal growth)", "Add a WACC/terminal-growth sensitivity grid.")
        return self.result(f, checks, {"implied_upside": implied})

    def _dcf_table(self) -> dict | None:
        recent: list[str] = []
        for b in self.ctx.bb["document"]["blocks"]:
            if b["type"] == "text":
                recent = (recent + [b["text"]])[-4:]
                continue
            caps = [t for t in recent if re.search(r"dcf|discounted cash flow", t, re.I)]
            prev = caps[-1] if caps else (recent[-1] if recent else "")
            out: dict = {"loc": b["loc"]}
            for r in b["rows"]:
                if len(r) < 2:
                    continue
                lab, cell = r[0].lower(), r[-1].replace(",", "").replace("$", "").strip()
                try:
                    v = float(cell)
                except ValueError:
                    continue
                for key, pat in (("ev", r"^enterprise value"), ("net_cash", r"^net cash"), ("pv_fcf", r"pv of (fcf|free cash)"),
                                 ("pv_tv", r"pv of terminal"), ("per_share", r"per share")):
                    if re.search(pat, lab):
                        out[key] = v
                if re.match(r"^net debt", lab):
                    out["net_cash"] = -v
            if "ev" in out:
                out["scale"] = 1000.0 if re.search(r"\b(bn|billion)\b", prev + " " + " ".join(b["rows"][0]), re.I) else 1.0
                return out
        return None


# ======================================================================================
class ArgumentLogicAgent(A4Agent):
    NAME = "ArgumentLogicAgent"
    DIMENSION = "logic"
    MISSION = ("Map the argument: thesis -> claims -> evidence. Find unsupported opinions, statements that contradict "
               "reported direction (said 'rose', actually fell), and causes misattributed (ignoring QoE one-offs).")
    INPUTS = ["narrative sentences", "direction statements", "golden record via Broker", "QoE flags"]
    OUTPUTS = ["logic score", "claim-evidence coverage", "contradiction findings"]
    CROSS_CHECKS = ["Narrative arguments built on misstated figures (from VerifierAgent)",
                    "'FCF funds returns' tested against the QoE capital-return ratio",
                    "Unsourced statistics and superlatives",
                    "Every opinion sentence needs evidence in itself or an adjacent sentence",
                    "Direction statements re-tested against the golden record",
                    "Causal statements about a metric hit by a one-off must mention the one-off",
                    "Thesis stated up front"]

    def run(self) -> dict:
        f: list[Finding] = []
        sents = narrative_sentences(self.ctx.bb["document"])
        op_idx = [i for i, (s, _, _) in enumerate(sents) if re.search(OPINION, s, re.I)]
        supported = 0
        unsupported = []
        for i in op_idx:
            s, loc, bi = sents[i]
            ok = bool(re.search(EVIDENCE, s, re.I)) or any(
                0 <= j < len(sents) and sents[j][2] == bi and re.search(EVIDENCE, sents[j][0], re.I) for j in (i - 1, i + 1))
            supported += ok
            if not ok:
                unsupported.append((s, loc))
        cov = supported / len(op_idx) if op_idx else 1.0
        if cov < 0.9:
            ded = round((1 - cov) * 40, 1)
            f.append(self.finding(dimension=self.DIMENSION, severity="major" if cov < 0.7 else "minor", deduction=ded,
                                  location=unsupported[0][1] if unsupported else "",
                                  message=f"{len(unsupported)} of {len(op_idx)} opinion statements have no supporting evidence nearby",
                                  evidence=" | ".join(s[:90] for s, _ in unsupported[:3]),
                                  fix="Attach a number, source or data point to each opinion, or cut it."))
        last = self.ctx.bb["last_actual_fy"]
        qoe = self.ctx.bb.get("qoe", {})
        one_off = any(fl["code"] == "one_off_tax_charge" for fl in qoe.get("flags", []))
        checked = 0
        for d in self.ctx.bb.get("directions", []):
            m, fy = d["metric"], d["fy"] or last
            if fy > last:
                continue
            h = self.history(m)
            if fy in h and fy - 1 in h:
                checked += 1
                actual = "up" if h[fy] > h[fy - 1] else "down"
                if actual != d["direction"]:
                    f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=15, location=d["loc"], evidence=d["sentence"][:200],
                                          message=f"Says {m} went {d['direction']} in FY{fy}; filings show it went {actual} "
                                                  f"({h[fy - 1]:,.2f} -> {h[fy]:,.2f})",
                                          fix="Correct the direction and the narrative that depends on it."))
                elif one_off and fy == last and m in ("eps_diluted", "net_income") and d["direction"] == "down" and d["cause"] \
                        and not re.search(r"tax|one-?time|one-?off|state aid|non-?recurring|charge", d["cause"], re.I):
                    adj = qoe.get("adjusted", {})
                    f.append(self.finding(dimension=self.DIMENSION, severity="critical", deduction=20, location=d["loc"], evidence=d["sentence"][:200],
                                          message=f"Attributes the FY{fy} {m} decline to '{d['cause'][:60]}', but the filing shows a one-time tax charge "
                                                  f"of ${adj.get('one_off_amount_m', 0):,.0f}m; ex-charge EPS was ${adj.get('eps_ex_one_off', 0):.2f}",
                                          fix="Attribute the decline to the one-off charge and show EPS ex-charge."))
        # presentation-only mode: arguments that contradict the report's OWN tables. Single owner: the deduction
        # belongs to InternalConsistencyAgent (clarity); this is an info cross-reference only.
        if self.ctx.config.get("mode") == "semantic":
            conf = [x for x in self.ctx.bb.get("consistency_findings", []) if "quoted as" in x.message or "own table" in x.message]
            if conf:
                f.append(self.finding(dimension=self.DIMENSION, severity="info", deduction=0,
                                      location=conf[0].location, evidence="; ".join(x.message for x in conf[:3])[:200],
                                      message=f"{len(conf)} argument(s) cite figures that contradict the report's own tables",
                                      fix="Make every narrative figure match the tables before building the argument on it."))
        # argument built on misstated figures (narrative claims the verifier graded wrong)
        bad = [r for r in self.ctx.bb.get("verification", {}).get("rows", [])
               if r["kind"] == "text" and r["grade"] in ("material", "label_error", "minor")]
        if bad:
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=min(20, 5 * len(bad)), location=bad[0]["loc"],
                                  evidence="; ".join(r["raw"] for r in bad[:4]),
                                  message=f"{len(bad)} narrative argument(s) rest on misstated figures",
                                  fix="Re-derive every narrative figure from the model before drawing conclusions from it."))
        # 'FCF funds buybacks and dividends' when capital returns exceeded FCF
        cr = self.ctx.bb.get("qoe", {}).get("ratios", {}).get(str(last), {}).get("capital_return_to_fcf")
        if cr and cr > 1.0:
            s = next(((s, loc) for s, loc, _ in sents if re.search(r"(fcf|free cash flow)", s, re.I)
                      and re.search(r"\b(fund|cover|support|pay for)\w*", s, re.I) and re.search(r"buyback|dividend|return", s, re.I)), None)
            if s:
                f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=10, location=s[1], evidence=s[0][:160],
                                      message=f"Claims FCF funds shareholder returns, but dividends + buybacks were {cr:.2f}x FCF in FY{last}",
                                      fix="Say returns exceeded FCF and were partly funded from the balance sheet; discuss sustainability."))
        # unsourced statistics and superlatives (asserted, not evidenced)
        claimed = {(c.get("sentence") or "")[:80] for c in self.ctx.bb.get("claims", [])}
        unsourced = [(s, loc) for s, loc, _ in sents if re.search(r"\d+(\.\d+)?\s?%", s) and s[:80] not in claimed
                     and not re.search(r"FY\d{2}E|we (model|expect|forecast|estimate)|source|according to|survey|data from|\(.*\d{4}.*\)"
                                       r"|wacc|terminal|price target|upside|multiple|dcf|probability|total return|distribution of ratings", s, re.I)
                     and not re.search(r"\b(could|would|if|might)\b", s, re.I)]
        sup = [(s, loc) for s, loc, _ in sents if re.search(r"\b(largest|biggest|highest|strongest|best|record|premium multiple)\b", s, re.I)
               and not re.search(r"source|according to|survey|data", s, re.I)]
        if unsourced or sup:
            ex = (unsourced + sup)[0]
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(15, 5 * (len(unsourced) + len(sup))),
                                  location=ex[1], evidence=ex[0][:160],
                                  message=f"{len(unsourced)} unsourced statistic(s) and {len(sup)} unsupported superlative(s)",
                                  fix="Cite a source (filing page, survey, data provider) for every statistic and comparative claim."))
        doc = self.ctx.bb["document"]
        first = " ".join(b["text"] for b in doc["blocks"][:max(4, len(doc["blocks"]) // 5)] if b["type"] == "text").lower()
        if not re.search(r"thesis|investment case|key (points|takeaways)|summary|why we", first):
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=10, location="page 1",
                                  message="No explicit thesis/summary up front", fix="Open with 3 numbered thesis points."))
        return self.result(f, 3 + checked, {"evidence_coverage": round(cov, 3), "opinions": len(op_idx)})


# ======================================================================================
class RiskBalanceAgent(A4Agent):
    NAME = "RiskBalanceAgent"
    DIMENSION = "risk"
    MISSION = "Check balance: specific, quantified risks, a bear case, and whether the report addresses the QoE flags."
    INPUTS = ["document sections", "QoE flags"]
    OUTPUTS = ["risk & QoE-coverage score", "findings"]
    CROSS_CHECKS = ["Risk section >= 3 distinct risks", "Risks quantified or linked to sensitivity",
                    "Standard categories covered (regulation, competition, demand, supply chain, valuation)",
                    "Risks linked to the price target", "Failure of the core thesis driver listed as a risk",
                    "Bear/downside case present", "Every watch/red QoE flag addressed in the text",
                    "Share of cautionary sentences >= 10%"]
    FLAG_WORDS = {"one_off_tax_charge": r"tax charge|state aid|one-?time|one-?off|tax", "tax_spike": r"tax rate|tax",
                  "material_weakness": r"material weakness|internal control", "going_concern": r"going concern",
                  "receivables_build": r"receivable|dso|working capital", "cash_conversion": r"cash conversion|cash flow",
                  "restatement": r"restat",
                  "capital_return": r"(buyback|dividend|capital return|shareholder return)[^.]{0,100}(exceed|above|more than|balance sheet|net cash|debt|1\.\d+x)"}
    # standard risk categories a complete risk section should cover
    CATEGORIES = {"regulation / legal": r"regulat|antitrust|legal|lawsuit|doj|dma|app store fee",
                  "competition": r"competit", "demand / macro": r"demand|macro|recession|consumer|china",
                  "supply chain / operations": r"supply|manufactur|assembl|component|tariff",
                  "valuation / multiple": r"valuation|multiple|de-?rat|terminal"}

    def run(self) -> dict:
        f: list[Finding] = []
        doc = self.ctx.bb["document"]
        txt = self.text().lower()
        risk_secs = [(h, bl) for h, bl in sections(doc) if re.search(r"risk", h, re.I) and not re.search(DISCLOSURE_HEAD, h, re.I)]
        rtext = " ".join(b["text"] for _, bl in risk_secs for b in bl if b["type"] == "text")
        items = [s for s in re.split(r"(?<=[.!?;])\s+|•", rtext) if len(s.split()) >= 4]
        if not risk_secs:
            f.append(self.finding(dimension=self.DIMENSION, severity="critical", deduction=30, location="report",
                                  message="No risk section", fix="Add a key-risks section with 3-5 specific, quantified risks."))
        elif len(items) < 3:
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=15, location="risk section",
                                  message=f"Risk section lists only {len(items)} risk(s) in {len(rtext.split())} words",
                                  evidence=rtext[:160], fix="List 3-5 specific risks with their EPS/price-target impact."))
        if risk_secs and not re.search(r"\d", rtext):
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=10, location="risk section",
                                  message="Risks are not quantified", evidence=rtext[:160],
                                  fix="Quantify each risk (e.g. '-10% China units = -$0.25 EPS')."))
        if not re.search(r"bear case|downside (case|scenario)|downside risk to our", txt):
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=12, location="report",
                                  message="No bear/downside case", fix="Add a bear case with its price target and probability."))
        for fl in self.ctx.bb.get("qoe", {}).get("flags", []):
            if fl["severity"] in ("watch", "red"):
                pat = self.FLAG_WORDS.get(fl["code"], fl["code"].replace("_", " "))
                if not re.search(pat, txt):
                    sev, ded = ("critical", 25) if fl["severity"] == "red" else ("major", 12)
                    f.append(self.finding(dimension=self.DIMENSION, severity=sev, deduction=ded, location="report",
                                          message=f"QoE flag not addressed: {fl['message']}", evidence=fl.get("evidence", "")[:200],
                                          fix=f"Discuss the {fl['code'].replace('_', ' ')} ({fl['note']}) and its effect on earnings/valuation."))
        if risk_secs:
            rl = rtext.lower()
            missing = [c for c, p in self.CATEGORIES.items() if not re.search(p, rl)]
            if missing:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(16, 4 * len(missing)),
                                      location="risk section", evidence=rtext[:120],
                                      message=f"Risk categories not covered: {', '.join(missing)}",
                                      fix="Cover each standard risk category or say why it does not apply."))
            if not re.search(r"price target|\bpt\b|per share|\$\d+ (bear|downside)|downside to", rl):
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="risk section",
                                      evidence=rtext[:120], message="Risks are not linked to the price target",
                                      fix="State each risk's impact on the $ target (or the bear-case value)."))
            # the core thesis driver must itself appear as a risk ("what if the thesis fails")
            front = " ".join(b["text"] for h, bl in sections(doc)[:3] for b in bl if b["type"] == "text").lower()
            drivers = [d for d in ("ai", "upgrade cycle", "services", "margin", "pricing", "launch", "share gain")
                       if re.search(r"\b" + d + r"\b", front)]
            if drivers and not any(re.search(r"\b" + d + r"\b", rl) for d in drivers[:2]):
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="risk section",
                                      evidence=f"thesis drivers: {', '.join(drivers[:2])}",
                                      message="Failure of the core thesis driver is not listed as a risk",
                                      fix=f"Add a risk for the thesis not playing out ({drivers[0]}): impact and early warning signs."))
        sents = narrative_sentences(doc)
        neg = sum(1 for s, _, _ in sents if any(w in s.lower() for w in NEG))
        if sents and neg / len(sents) < 0.10:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="report",
                                  message=f"Only {neg}/{len(sents)} sentences acknowledge risks or negatives (one-sided)",
                                  fix="Balance the narrative: give the counter-argument for each thesis point."))
        return self.result(f, 5, {"risk_items": len(items)})


# ======================================================================================
class ToneObjectivityAgent(A4Agent):
    NAME = "ToneObjectivityAgent"
    DIMENSION = "tone"
    MISSION = "Measure objectivity: promotional/absolute language, tone vs rating, tone vs the reported numbers."
    INPUTS = ["narrative sentences", "rating", "golden record"]
    OUTPUTS = ["tone score", "net-tone metric", "findings"]
    CROSS_CHECKS = ["Promotional/absolute lexicon hits (10 pts each)", "Rhetoric without analysis ('underscores', 'deserves a premium')",
                    "Headline states a forecast as fact", "Forecasts stated with certainty ('will drive') instead of 'we expect'",
                    "Counter-arguments present (however/but/bear case); skipped when RiskBalanceAgent already charged one-sidedness",
                    "Net tone sign consistent with rating",
                    "Upbeat tone while headline EPS fell must acknowledge the decline"]
    RHETORIC = ["underscores", "deserves a premium", "franchise", "game-changer", "best-in-class", "dominant", "massive",
                "incredible", "unmatched", "second to none", "powerhouse", "juggernaut"]
    HEADLINE_FACT = r"\b(is just starting|will|is here|cannot|can't|unstoppable|no-brainer|guaranteed|must[- ]own|inevitabl\w*)\b"

    def run(self) -> dict:
        f: list[Finding] = []
        doc = self.ctx.bb["document"]
        sents = narrative_sentences(doc)
        body = " ".join(s for s, _, _ in sents).lower()

        def first(word):
            return next(((s, loc) for s, loc, _ in sents if word in s.lower()), ("", ""))
        hits = [w for w in PROMO if w in body]
        if hits:
            s, loc = first(hits[0])
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=min(40, 10 * len(hits)), location=loc,
                                  message=f"Promotional/absolute language: {', '.join(hits)}", evidence=s[:160],
                                  fix="Replace absolutes with probabilistic, evidence-backed wording."))
        rh = [w for w in self.RHETORIC if w in body]
        if rh:
            s, loc = first(rh[0])
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(16, 4 * len(rh)), location=loc,
                                  message=f"Rhetoric in place of analysis: {', '.join(rh)}", evidence=s[:160],
                                  fix="Replace adjectives with the number that supports them."))
        title = next((b["text"] for b in doc["blocks"] if b["type"] == "text"), "")
        if re.search(self.HEADLINE_FACT, title, re.I):
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="title", evidence=title[:160],
                                  message="Headline states a forecast/opinion as fact",
                                  fix="Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle')."))
        certain = [(s, loc) for s, loc, _ in sents if re.search(r"\bwill\s+(?!be able)\w+", s, re.I)
                   and re.search(r"FY\d{2}E|\bE\b|forecast|growth|margin|cycle|expand|drive|reach|trigger", s, re.I)
                   and not re.search(r"\b(we expect|we estimate|we forecast|likely|could|may|should|we believe)\b[^.]{0,40}\bwill\b", s, re.I)]
        if certain:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(20, 5 * len(certain)), location=certain[0][1],
                                  message=f"{len(certain)} forecast statement(s) written as certainty ('will ...')",
                                  evidence=certain[0][0][:160], fix="Frame forecasts as expectations with conditions ('we expect ... if ...')."))
        counter = sum(1 for s, _, _ in sents if re.search(r"\b(however|but|although|while|bear case|downside|risk)\b", s, re.I))
        risk = self.ctx.bb.get("a4", {}).get("risk", {})
        balanced = re.search(r"bear case|downside (case|scenario)", body) and risk.get("risk_items", 0) >= 3
        # single owner: if RiskBalanceAgent already deducted for low cautionary coverage, don't charge again
        risk_owns = any("one-sided" in x.message.lower() for x in risk.get("findings", []))
        if sents and counter / len(sents) < 0.10 and not balanced and not risk_owns:
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=15, location="report",
                                  evidence=f"{counter} of {len(sents)} narrative sentences carry a counterpoint",
                                  message="One-sided: almost no counter-arguments or conditions that would invalidate the thesis",
                                  fix="Pair each thesis point with what would prove it wrong."))
        pos = sum(body.count(w) for w in POS)
        neg = sum(body.count(w) for w in NEG)
        net = (pos - neg) / max(pos + neg, 1)
        rating = (self.ctx.bb.get("valuation_params", {}).get("rating", {}).get("value") or "").lower()
        if rating in ("buy", "overweight", "outperform") and net < -0.2 or rating in ("sell", "underweight") and net > 0.2:
            f.append(self.finding(dimension=self.DIMENSION, severity="major", deduction=15, location="report",
                                  message=f"Tone (net {net:+.2f}) contradicts the '{rating}' rating", fix="Align narrative and rating."))
        eps = self.history("eps_diluted")
        last = max(eps) if eps else None
        if last and last - 1 in eps and eps[last] < eps[last - 1] and net > 0.5 and not re.search(r"eps (declined|fell|was down)|lower eps", body):
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=6, location="report",
                                  message=f"Very upbeat tone (net {net:+.2f}) while FY{last} EPS fell and the decline is not acknowledged",
                                  fix="Acknowledge the EPS decline and its cause."))
        return self.result(f, 3, {"net_tone": round(net, 2), "pos_terms": pos, "neg_terms": neg})


# ======================================================================================
class WritingClarityAgent(A4Agent):
    NAME = "WritingClarityAgent"
    DIMENSION = "writing"
    MISSION = "Score readability, grammar/spelling, structure (key points first, rating/target on page 1) and jargon."
    INPUTS = ["document"]
    OUTPUTS = ["writing score", "findings with exact locations"]
    CROSS_CHECKS = ["Flesch reading ease and sentence length", "Repeated words / its-it's / common misspellings (6 pts each)",
                    "Narrative vs table drift: info cross-reference only (deducted once, under clarity)",
                    "Paragraph fragmentation",
                    "Chronological order of periods", "Prose arithmetic foots", "Table captions sit above their tables",
                    "Rating, target and price on page 1", "Undefined acronyms"]

    def run(self) -> dict:
        f: list[Finding] = []
        doc = self.ctx.bb["document"]
        sents = narrative_sentences(doc)
        words = [w for s, _, _ in sents for w in re.findall(r"[A-Za-z']+", s)]
        if words:
            syl = sum(max(1, len(re.findall(r"[aeiouy]+", w.lower())) - (1 if w.lower().endswith("e") else 0)) for w in words)
            asl = len(words) / max(len(sents), 1)
            fre = 206.835 - 1.015 * asl - 84.6 * syl / len(words)
            long_s = [(s, loc) for s, loc, _ in sents if len(s.split()) > 40]
            if fre < 25:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="report",
                                      message=f"Hard to read (Flesch {fre:.0f})", fix="Shorter sentences, fewer nested clauses."))
            if long_s:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(10, 3 * len(long_s)), location=long_s[0][1],
                                      message=f"{len(long_s)} sentence(s) over 40 words", evidence=long_s[0][0][:160],
                                      fix="Split long sentences; one idea per sentence."))
        else:
            fre, asl = None, None
        full = " ".join(b["text"] for b in doc["blocks"] if b["type"] == "text")
        errs = []
        for b in doc["blocks"]:  # within a block only: a heading followed by the same word is not a typo
            if b["type"] == "text":
                for m in re.finditer(r"\b([A-Za-z]+)\s+\1\b", b["text"], re.I):
                    errs.append(f"repeated word '{m.group(0)}'")
        for m in re.finditer(r"\bit's\s+(revenue|margin|margins|shares|earnings|growth|valuation|balance|services|products|own)\b", full, re.I):
            errs.append(f"'{m.group(0)}' should be 'its'")
        for w in MISSPELL:
            if w in full.lower():
                errs.append(f"misspelling '{w.strip()}'")
        if errs:
            f.append(self.finding(dimension=self.DIMENSION, severity="major" if len(errs) > 1 else "minor",
                                  deduction=min(24, 6 * len(errs)), location="report",
                                  message=f"{len(errs)} grammar/spelling issue(s)", evidence="; ".join(errs[:6]),
                                  fix="Run a copy-edit pass before publishing."))
        bb = self.ctx.bb
        conf = [x for x in bb.get("consistency_findings", []) if "quoted as" in x.message or "own table" in x.message]
        if conf:  # single owner: InternalConsistencyAgent (clarity) deducts; info cross-reference here
            f.append(self.finding(dimension=self.DIMENSION, severity="info", deduction=0, location=conf[0].location,
                                  message=f"{len(conf)} figure(s) differ between narrative and tables (scored under clarity)",
                                  evidence=conf[0].message[:160],
                                  fix="Generate narrative numbers from the model/table so they cannot drift."))
        # unlabeled numbers and inconsistent decimals are owned by ClarityAgent: no deduction here
        # fragmented narrative: thesis paragraphs that are one or two short sentences
        narr = [b for h, bl in sections(doc) if h != "_front" and not re.search(DISCLOSURE_HEAD + r"|risk|rating", h, re.I)
                for b in bl if b["type"] == "text" and not re.match(r"\s*(table|source|figure)\b", b["text"], re.I)]
        if len(narr) >= 3:
            avg_words = sum(len(b["text"].split()) for b in narr) / len(narr)
            if avg_words < 30:
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=10, location=narr[0]["loc"],
                                      evidence=f"{len(narr)} paragraphs, {avg_words:.0f} words on average",
                                      message="Choppy narrative: paragraphs read as disconnected one-liners",
                                      fix="Build each paragraph around one argument: claim, evidence, implication."))
        # chronology: an older actual year discussed right after a newer one, inside one paragraph
        last = bb.get("last_actual_fy", 9999)
        ooo = []
        for b in narr:
            seen = []
            for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", b["text"]):
                ys = [int("20" + m.group(1)[-2:]) for m in re.finditer(r"\bFY\s?'?(\d{2}|20\d{2})\b(?!E)", s)
                      if not re.search(r"\b(on|vs\.?|versus|from|than|over|against)\s*$", s[:m.start()], re.I)]  # comparison base
                ys = [y for y in ys if y <= last]
                if ys and seen and ys[0] < seen[-1]:
                    ooo.append((s, b["loc"]))
                seen += ys[:1]
        if ooo:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(10, 5 * len(ooo)), location=ooo[0][1],
                                  evidence=ooo[0][0][:160], message=f"{len(ooo)} sentence(s) jump back to an earlier year mid-paragraph",
                                  fix="Discuss periods in order (prior year, then current year, then forecasts)."))
        # arithmetic in prose must foot: "$a plus $b equals $c"
        for s, loc, _ in sents:
            if re.search(r"\bplus\b|\bless\b|\bminus\b", s, re.I) and re.search(r"\bequals?\b|=", s):
                raw = re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", s)
                nums = [float(x.replace(",", "")) for x in raw]
                if len(nums) >= 3:
                    sign = -1 if re.search(r"\bless\b|\bminus\b", s, re.I) else 1
                    a, b2, c = nums[:3]
                    half_unit = 0.5 * 10 ** (-_decimals(raw[2])) + 1e-9  # tolerance = rounding of the stated total
                    if abs(a + sign * b2 - c) > half_unit and "round" not in s.lower():
                        f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=5, location=loc, evidence=s[:160],
                                              message=f"Arithmetic does not foot: {a} {'+' if sign > 0 else '-'} {b2} = {a + sign * b2:.2f}, not {c}",
                                              fix="Make the figures foot or note that totals differ due to rounding."))
                        break
        # table captions must sit directly above their own table
        blocks = doc["blocks"]
        for i, b in enumerate(blocks[:-1]):
            if b["type"] == "text" and re.match(r"\s*table\s+\d+", b["text"], re.I) and blocks[i + 1]["type"] == "text" \
                    and re.match(r"\s*table\s+\d+", blocks[i + 1]["text"], re.I):
                f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=5, location=b["loc"],
                                      evidence=f"{b['text'][:60]} | {blocks[i + 1]['text'][:60]}",
                                      message="Table captions stacked: a caption is not directly above its table",
                                      fix="Place each caption immediately above its own table."))
                break
        page1 = " ".join(b["text"] for b in doc["blocks"] if b["type"] == "text" and b["loc"] in ("p1",) or
                         (doc["format"] != ".pdf" and b in doc["blocks"][:12] and b["type"] == "text")).lower()
        missing = [k for k, p in (("rating", r"\b(buy|hold|sell|overweight|underweight|neutral)\b"), ("price target", r"target"),
                                  ("price", r"price")) if not re.search(p, page1)]
        if missing:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=8, location="page 1",
                                  message=f"Page 1 missing: {', '.join(missing)}", fix="Put rating, target, price and date in a header box on page 1."))
        acr = {a for a in re.findall(r"\b[A-Z]{2,5}\b", full) if a not in COMMON_ACR and not re.search(r"\(" + a + r"\)", full)}
        if len(acr) > 2:
            f.append(self.finding(dimension=self.DIMENSION, severity="minor", deduction=min(8, len(acr)), location="report",
                                  message=f"Undefined acronyms: {', '.join(sorted(acr)[:8])}", fix="Define acronyms at first use."))
        return self.result(f, 5, {"flesch": round(fre, 1) if fre else None, "avg_sentence_len": round(asl, 1) if asl else None})


# ======================================================================================
class ComplianceAgent(A4Agent):
    NAME = "ComplianceAgent"
    DIMENSION = "compliance"
    MISSION = "Check required research disclosures are present (certification, rating definitions, conflicts, price date, distribution, disclaimer)."
    INPUTS = ["document"]
    OUTPUTS = ["compliance score", "missing items"]
    CROSS_CHECKS = ["Checklist driven (FINRA 2241 / MiFID II style items); presence only, not legal sign-off",
                    "A missing pricing date is charged once, by ClarityAgent",
                    "10 items: certification, rating definitions, conflicts, price date, distribution, disclaimer, "
                    "named analyst, IB/compensation, price/rating history, risks-to-target statement"]

    def run(self) -> dict:
        low = self.text().lower()
        f: list[Finding] = []
        items = [
            ("analyst certification", r"analyst certification|certif(y|ies) that the views", 20),
            ("rating definitions", r"rating definitions|ratings? (system|key)|buy:.*hold:", 15),
            ("conflicts of interest / holdings", r"conflicts? of interest|holds? (a )?position|beneficial(ly)? own", 15),
            ("price date", r"as of|priced at (the )?close", 5),
            ("distribution of ratings", r"distribution of ratings", 5),
            ("general disclaimer", r"not (an offer|investment advice)|informational purposes", 10),
            ("named analyst / contact", r"analysts?:\s*[A-Z]|[\w.]+@[\w.]+|\bCFA\b|research analyst,", 10),
            ("investment-banking / compensation disclosure", r"investment[- ]banking|compensation (from|for)|received compensation", 10),
            ("price / rating history", r"rating history|price target history|price chart", 5),
            ("valuation-method and risks-to-target statement", r"risks? to (the |our )?(price target|rating)|valuation method", 5),
        ]
        raw = self.text()
        # single owner: a missing pricing date is deducted by ClarityAgent; don't charge for it twice
        clarity_owns_price_date = any("without a pricing date" in x.message
                                      for x in self.ctx.bb.get("clarity", {}).get("findings", []))
        for name, pat, ded in items:
            if name == "price date" and clarity_owns_price_date:
                continue
            if not re.search(pat, low if name != "named analyst / contact" else raw, re.S):
                f.append(self.finding(dimension=self.DIMENSION, severity="major" if ded >= 15 else "minor", deduction=ded,
                                      location="disclosures", evidence="not found in disclosures", message=f"Missing: {name}",
                                      fix=f"Add the {name} section."))
        return self.result(f, len(items))


# ======================================================================================
class LLMGraderPanelAgent(A4Agent):
    NAME = "LLMGraderPanelAgent"
    DIMENSION = "_panel"
    MISSION = ("Two independent Claude graders (buy-side PM persona, editor/compliance persona) score the A4 rubric with "
               "verbatim evidence quotes; an adjudicator resolves gaps >15 pts; blended 50/50 with the rule-based score.")
    INPUTS = ["report text", "golden-record summary", "QoE flags", "rule-based A4 scores"]
    OUTPUTS = ["LLM scores per dimension", "verified evidence quotes", "extra improvement ideas"]
    CROSS_CHECKS = ["Quotes must appear verbatim in the report or the score is discarded",
                    "Grader disagreement >15 -> adjudicator call", "Runs only when an API credential is available"]
    DIMS_FULL = ["forecast", "valuation", "logic", "risk", "tone", "writing", "compliance"]
    DIMS_SEMANTIC = ["structure", "logic", "writing", "clarity", "forecast", "valuation", "risk", "tone", "compliance"]

    def run(self) -> dict:
        llm = self.ctx.llm
        semantic = self.ctx.config.get("mode") == "semantic"
        self.DIMS = self.DIMS_SEMANTIC if semantic else self.DIMS_FULL
        schema = {"type": "object", "additionalProperties": False, "required": ["dimensions"],
                  "properties": {"dimensions": {"type": "array", "items": {
                      "type": "object", "additionalProperties": False,
                      "required": ["name", "score", "evidence_quote", "issues", "improvements"],
                      "properties": {"name": {"type": "string", "enum": self.DIMS}, "score": {"type": "integer"},
                                     "evidence_quote": {"type": "string"}, "issues": {"type": "array", "items": {"type": "string"}},
                                     "improvements": {"type": "array", "items": {"type": "string"}}}}}}}
        gr = self.ctx.bb["golden_record"]
        last = self.ctx.bb["last_actual_fy"]
        facts = {m: round(r["value"], 4) for (m, fy), r in gr.items() if fy == last and m in
                 ("revenue", "net_income", "eps_diluted", "gross_margin", "operating_margin", "fcf", "net_cash", "revenue_growth", "eps_growth")}
        ctx = (f"Reported facts FY{last} (USD m / ratios, from SEC filings): {facts}\nQoE flags: "
               f"{[fl['message'] for fl in self.ctx.bb.get('qoe', {}).get('flags', [])]}\n")
        rubric = ("Score each dimension 0-100: forecast (reasonable vs history, explained), valuation (sound, consistent with rating), "
                  "logic (claims supported, causes correct), risk (balanced, quantified, QoE addressed), tone (objective), "
                  "writing (clear, correct), compliance (required disclosures). For each give one VERBATIM quote from the report "
                  "as evidence, the issues, and concrete improvements.")
        personas = {"pm": "You are a skeptical buy-side portfolio manager grading sell-side equity research.",
                    "editor": "You are a research editor and compliance reviewer grading sell-side equity research."}
        if semantic:
            ctx = ("PRESENTATION-ONLY EXAM: treat every number in the report as given and correct; do NOT check figures "
                   "against outside data or your own knowledge. Judge only how the report presents itself and argues "
                   "with its own numbers.\n")
            rubric = ("Mark this analyst report like an exam script. Score each dimension 0-100: structure (logical order, "
                      "conclusion up front, thesis developed, transitions), logic (claims supported by the report's own evidence, "
                      "no contradictions, sound causal reasoning), writing (readable, concise, correct grammar), clarity "
                      "(numbers labelled with units and periods, tables clear and consistent with text), forecast (forecasts "
                      "explained and consistent with the report's own history), valuation (method explained, internally "
                      "consistent with target and rating), risk (balanced, specific, quantified), tone (objective, not "
                      "promotional), compliance (standard disclosures present). For each give one VERBATIM quote from the "
                      "report as evidence, the issues, and concrete improvements.")
            personas = {"pm": "You are a demanding examiner marking a sell-side analyst's report as an exam script; "
                              "you care most about whether the argument is convincing and well organised.",
                        "editor": "You are a research editor marking a sell-side analyst's report as an exam script; "
                                  "you care most about readability, clarity of data presentation and professional standards."}
        # brief for external graders (e.g. Claude Code subagents on a subscription) - identical inputs to the API path
        with open(os.path.join(self.ctx.out_dir, "panel_brief.json"), "w", encoding="utf-8") as fh:
            json.dump({"personas": personas, "rubric": rubric, "context": ctx, "schema": schema, "report_text": self.text()}, fh, indent=1)
        external = None
        if llm.panel_file:
            if os.path.isdir(llm.panel_file):  # folder with panel_pm.json / panel_editor.json / panel_adjudicator.json
                external = {}
                for k in ("pm", "editor", "adjudicator"):
                    p = os.path.join(llm.panel_file, f"panel_{k}.json")
                    if os.path.exists(p):
                        with open(p, encoding="utf-8") as fh:
                            external[k] = json.load(fh)
            else:
                with open(llm.panel_file, encoding="utf-8") as fh:
                    external = json.load(fh)
        elif not llm.enabled:
            self.log("skipped", reason=llm.error or "LLM disabled (run with --llm to enable)")
            self.ctx.bb["llm_panel"] = {"enabled": False, "reason": llm.error or "disabled"}
            return self.ctx.bb["llm_panel"]
        runs = {}
        for key, sysmsg in personas.items():
            res = external.get(key) if external else llm.json_call(sysmsg, f"{rubric}\n\n{ctx}\nREPORT:\n{self.text()}", schema)
            if res is None:  # one persona failing must not drop the other
                self.log("persona_failed", persona=key, error=llm.error)
                continue
            valid = {}
            for d in res.get("dimensions", []):
                if _quote_in_text(d.get("evidence_quote", ""), self.text()):
                    valid[d["name"]] = d
                else:
                    self.log("quote_rejected", persona=key, dimension=d["name"])
            runs[key] = valid
        panel = {"enabled": bool(runs), "scores": {}, "improvements": [], "error": llm.error, "raw": {},
                 "source": f"panel file {os.path.basename(llm.panel_file)}" if external else f"{llm.backend}:{llm.MODEL}/{llm.effort}",
                 "needs_adjudication": [], "rejected_quotes": sum(len(self.DIMS) - len(v) for v in runs.values()),
                 "issues": {}, "quotes": {}}
        for dim in self.DIMS:
            vals = [r[dim]["score"] for r in runs.values() if dim in r]
            panel["raw"][dim] = {k: r[dim]["score"] for k, r in runs.items() if dim in r}
            if len(vals) == 2 and abs(vals[0] - vals[1]) > 15:
                if external:
                    adj = external.get("adjudicator")
                    if not adj:
                        panel["needs_adjudication"].append(dim)
                else:
                    adj = llm.json_call("You are the adjudicator. Re-grade only where the two graders disagree.",
                                        f"{rubric}\nGraders disagree on {dim}: {vals}.\n{ctx}\nREPORT:\n{self.text()}", schema)
                if adj:
                    v3 = next((d["score"] for d in adj["dimensions"] if d["name"] == dim), None)
                    if v3 is not None:
                        vals = sorted(vals + [v3])[1:2]
            if vals:
                panel["scores"][dim] = sum(vals) / len(vals)
            for r in runs.values():
                if dim in r:
                    panel["improvements"] += [(dim, i) for i in r[dim]["improvements"][:2]]
            graded = sorted((r[dim] for r in runs.values() if dim in r), key=lambda x: x["score"])  # harshest grader first
            if graded:
                panel["issues"][dim] = next((i for g in graded for i in g.get("issues", []) if i), "")
                panel["quotes"][dim] = graded[0].get("evidence_quote", "")
                fix = next((i for g in graded for i in g.get("improvements", []) if i), "")
                panel.setdefault("fixes", {})[dim] = fix
        self.ctx.bb["llm_panel"] = panel
        self.log("panel", scores=panel["scores"], error=llm.error)
        return panel


# ======================================================================================
class RedTeamAgent(Agent):
    NAME = "RedTeamAgent"
    LAYER = "L5 Assurance"
    MISSION = "Challenge the graders before the scorecard: remove unevidenced deductions, catch untested or gamed scores, discount findings built on unresolved benchmarks."
    INPUTS = ["all findings and dimension scores", "reconciliation status"]
    OUTPUTS = ["adjusted findings", "red-team notes"]
    CROSS_CHECKS = ["Deduction without evidence or location -> removed",
                    "Accuracy finding on an UNRESOLVED benchmark -> halved and marked provisional",
                    "High risk score with a thin risk section (<60 words) -> capped at 70 (keyword-stuffing guard)",
                    "Dimension with zero checks run -> marked untested"]

    def run(self) -> list[str]:
        notes = []
        bb = self.ctx.bb
        ver = bb.get("verification", {})
        halved = False
        for f in ver.get("findings", []):
            st = f.message
            for (m, fy), g in bb["golden_record"].items():
                if g["status"] == "UNRESOLVED" and st.startswith(f"{m} FY{fy}:"):
                    f.deduction = round(f.deduction / 2, 2)
                    f.message += " [PROVISIONAL: benchmark unresolved between sources]"
                    notes.append(f"Halved deduction on {m} FY{fy}: benchmark is UNRESOLVED")
                    halved = True
        if halved and ver.get("rows"):  # the score must follow the halved deductions (and caps re-applied)
            from .report import VerifierAgent
            score, uncapped, caps = VerifierAgent.score_rows(
                ver["rows"], lambda r: 0.5 if r.get("benchmark_status") == "UNRESOLVED" else 1.0)
            ver["score"], ver["score_uncapped"], ver["caps"] = round(score, 1), round(uncapped, 1), caps
            notes.append(f"Accuracy score recomputed after halving: {ver['score']}")
        for dim, res in bb.get("a4", {}).items():
            keep = []
            for f in res["findings"]:
                if f.deduction > 0 and not (f.evidence or f.location):
                    notes.append(f"Dropped unevidenced deduction in {dim}: {f.message[:60]}")
                    continue
                keep.append(f)
            res["findings"] = keep
            res["score"] = round(max(0.0, 100 - sum(f.deduction for f in keep)), 1)
            if res.get("checks_run", 1) == 0:
                res["untested"] = True
                notes.append(f"{dim} had no executable checks - marked untested")
        risk = bb.get("a4", {}).get("risk")
        if risk and risk["score"] > 70 and risk.get("risk_items", 0) < 3:
            risk["score"] = 70.0
            notes.append("Risk score capped at 70: thin risk section")
        bb["redteam_notes"] = notes
        self.log("challenged", notes=notes)
        return notes
