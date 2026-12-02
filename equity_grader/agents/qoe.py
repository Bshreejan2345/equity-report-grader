"""Layer 2b - Quality of Earnings from the golden record and the notes to the accounts (primary filing only)."""
from __future__ import annotations

import re

from ..core import Agent

ONE_OFF_TERMS = r"(one-time|one time|non-recurring|nonrecurring|State Aid|impairment|restructuring|litigation settlement|special charge)"
NEG_WINDOW = r"(no|not|did not identify|there were no|without)"
AMOUNT_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(billion|million|bn|m)\b", re.I)
BENEFIT_RE = re.compile(r"\b(benefit|credit|release|reversal|gain)s?\b", re.I)
CHARGE_RE = re.compile(r"\b(charge|expense|provision|settlement|write-?down|impairment|loss)s?\b", re.I)


def nearest_amount(sentence: str, pos: int) -> tuple[float | None, bool]:
    """Dollar amount (USD m) closest to character `pos` (the one-off keyword), and whether it should be ADDED BACK
    to reported earnings (a charge/expense/provision/settlement) or removed (a benefit/credit/release/gain).
    The sign is read from the words nearest the amount; ambiguous wording defaults to a charge."""
    best = None
    for m in AMOUNT_RE.finditer(sentence):
        dist = 0 if m.start() <= pos <= m.end() else min(abs(m.start() - pos), abs(m.end() - pos))
        if best is None or dist < best[0]:
            best = (dist, m)
    if best is None:
        return None, True
    m = best[1]
    unit = m.group(2).lower()
    amt = float(m.group(1).replace(",", "")) * (1000 if unit in ("billion", "bn") else 1)
    lo, hi = max(0, min(m.start(), pos) - 60), max(m.end(), pos) + 60
    ctx = sentence[lo:hi]
    centre = (m.start() + m.end()) / 2 - lo

    def closest(rx):
        return min((abs((h.start() + h.end()) / 2 - centre) for h in rx.finditer(ctx)), default=None)
    b, c = closest(BENEFIT_RE), closest(CHARGE_RE)
    add_back = not (b is not None and (c is None or b < c))
    return amt, add_back


class QualityOfEarningsAgent(Agent):
    NAME = "QualityOfEarningsAgent"
    LAYER = "L2 Reconciliation"
    MISSION = ("Flag earnings-quality issues using reconciled numbers plus the notes/MD&A/auditor sections of the primary "
               "filing: accruals, cash conversion, working capital, one-offs, tax, capital returns, auditor and governance red flags.")
    INPUTS = ["golden record", "latest 10-K text (EDGAR only)"]
    OUTPUTS = ["QoE flags (info/watch/red) with note evidence", "adjusted figures (e.g. EPS ex one-offs)"]
    CROSS_CHECKS = ["Ratio flags must be confirmed by >=2 years of data", "Text flags must quote the filing sentence",
                    "Negation check: 'no material weakness' is not a flag", "Vendor ratios cross-checked vs filing ratios"]
    SOURCE_ACCESS = ["edgar"]

    def run(self) -> dict:
        gr = self.ctx.bb["golden_record"]
        years = sorted({fy for (_, fy) in gr})

        def g(m, fy):
            r = gr.get((m, fy))
            return r["value"] if r else None

        flags: list[dict] = []
        ratios: dict[str, dict] = {}
        for fy in years:
            ni, cfo, ta, ta0 = g("net_income", fy), g("cfo", fy), g("total_assets", fy), g("total_assets", fy - 1)
            rev, rec, sbc = g("revenue", fy), g("receivables", fy), g("sbc", fy)
            r = ratios.setdefault(str(fy), {})
            if ni and cfo:
                r["cfo_to_ni"] = cfo / ni
            if ni is not None and cfo is not None and ta and ta0:
                r["accruals_ratio"] = (ni - cfo) / ((ta + ta0) / 2)
            if rev and rec:
                r["dso_days"] = rec / rev * 365
            if rev and sbc:
                r["sbc_pct_rev"] = sbc / rev
            etr = g("effective_tax_rate", fy)
            if etr is not None:
                r["effective_tax_rate"] = etr
            fcf, div, bb = g("fcf", fy), g("dividends", fy), g("buybacks", fy)
            if fcf and div is not None and bb is not None:
                r["capital_return_to_fcf"] = (div + bb) / fcf

        last = str(years[-1])
        lr = ratios.get(last, {})
        cfo_hist = [ratios[str(y)].get("cfo_to_ni") for y in years[-3:] if ratios.get(str(y), {}).get("cfo_to_ni")]
        if cfo_hist and all(x < 0.8 for x in cfo_hist):
            flags.append(self._flag("red", "cash_conversion", f"CFO/NI below 0.8 for {len(cfo_hist)} years", "cash flow statement"))
        elif lr.get("cfo_to_ni"):
            flags.append(self._flag("info", "cash_conversion", f"CFO/NI FY{last} = {lr['cfo_to_ni']:.2f}x (healthy if >1)", "cash flow statement"))
        etrs = [ratios[str(y)].get("effective_tax_rate") for y in years[:-1] if ratios.get(str(y), {}).get("effective_tax_rate")]
        if etrs and lr.get("effective_tax_rate") and lr["effective_tax_rate"] - sum(etrs) / len(etrs) > 0.05:
            flags.append(self._flag("watch", "tax_spike",
                                    f"FY{last} effective tax rate {lr['effective_tax_rate']:.1%} vs prior avg {sum(etrs) / len(etrs):.1%}"
                                    " - likely one-off tax item; EPS comparisons need adjusting", "income tax note"))
        dsos = [ratios[str(y)].get("dso_days") for y in years if ratios.get(str(y), {}).get("dso_days")]
        if len(dsos) >= 3 and dsos[-1] > dsos[-3] * 1.15:
            flags.append(self._flag("watch", "receivables_build", f"DSO up {dsos[-3]:.0f} -> {dsos[-1]:.0f} days", "receivables"))
        if lr.get("capital_return_to_fcf", 0) > 1.0:
            flags.append(self._flag("watch", "capital_return", f"Dividends + buybacks = {lr['capital_return_to_fcf']:.2f}x FCF "
                                    "(funded partly from balance sheet)", "cash flow statement"))
        one_offs = self._scan_filing(flags)
        if any(f["code"] == "one_off_tax_charge" for f in flags):  # same root cause: keep one flag
            spike = next((f for f in flags if f["code"] == "tax_spike"), None)
            if spike:
                flags.remove(spike)
                next(f for f in flags if f["code"] == "one_off_tax_charge")["message"] += f" ({spike['message'].split(' - ')[0]})"
        adj = {}
        if one_offs.get("tax_charge_m") and g("net_income", years[-1]) and g("shares_diluted", years[-1]):
            adj["eps_ex_one_off"] = (g("net_income", years[-1]) + one_offs["tax_charge_m"]) / g("shares_diluted", years[-1])
            adj["one_off_amount_m"] = one_offs["tax_charge_m"]
        out = {"flags": flags, "ratios": ratios, "adjusted": adj, "one_off_keywords": one_offs.get("keywords", []),
               "filing": one_offs.get("filing")}
        self.ctx.bb["qoe"] = out
        self.log("qoe", flags=[f"{f['severity']}:{f['code']}" for f in flags], adjusted=adj)
        return out

    def _flag(self, severity, code, message, note, evidence="") -> dict:
        return {"severity": severity, "code": code, "message": message, "note": note, "evidence": evidence}

    def _scan_filing(self, flags: list[dict]) -> dict:
        ed = self.ctx.broker.get_source(self.NAME, "edgar")
        found: dict = {"keywords": []}
        try:
            tk = ed.latest_10k(self.ctx.knowledge_date)
            text = ed.filing_text(tk["accession"], tk["doc"]) if tk else ""
            if tk:
                found["filing"] = {"form": tk.get("form", "10-K"), "accession": tk["accession"], "filed": tk.get("filed")}
        except Exception as e:  # network
            self.log("filing_text_unavailable", error=str(e))
            return found
        sentences = re.split(r"(?<=[.;])\s+", text)
        # positive assertions only - boilerplate ("assessing the risk that a material weakness exists", cover-page
        # check boxes "whether any ... restatements") must not raise a flag
        positive = (
            (r"(identified|disclosed|existence of|we have|there (is|was|were))\s(a|certain|two|several)?\s?material weakness"
             r"|internal control over financial reporting (was|is) not effective", "red", "material_weakness"),
            (r"substantial doubt about (the company's|our|its) ability to continue as a going concern", "red", "going_concern"),
            (r"(restated|restatement of) (our|the company's|its|previously issued)[^.]{0,40}financial statements", "watch", "restatement"),
        )
        boiler = r"indicate by check mark|assessing the risk that|whether any|could|may |if we|in the event"
        for pat, sev, code in positive:
            for s in sentences:
                low = s.lower()
                m = re.search(pat, low)
                if m and len(s) < 600 and not re.search(boiler, low):
                    if re.search(NEG_WINDOW + r"\W+(\w+\W+){0,3}$", low[:m.start()]):
                        continue
                    flags.append(self._flag(sev, code, f"Filing states: {code.replace('_', ' ')}", "10-K", s[:240]))
                    break
        for s in sentences:
            if re.search(ONE_OFF_TERMS, s, re.I) and AMOUNT_RE.search(s) and len(s) < 500:
                kwm = re.search(ONE_OFF_TERMS, s, re.I)
                kw = kwm.group(1)
                found["keywords"].append(kw.lower())
                if "tax" in s.lower() and "tax_charge_m" not in found and ("one-time" in s.lower() or "state aid" in s.lower()):
                    amt, add_back = nearest_amount(s, kwm.start())
                    if amt is None:
                        continue
                    # positive = add back to reported NI (a charge); negative = remove a one-off benefit
                    found["tax_charge_m"] = amt if add_back else -amt
                    what = ("depressed by a non-recurring charge" if add_back else "flattered by a non-recurring benefit")
                    flags.append(self._flag("watch", "one_off_tax_charge", f"One-time tax item of ${amt:,.0f}m disclosed "
                                            f"- reported EPS is {what}", "income tax note / MD&A", s[:240]))
                if len(found["keywords"]) > 12:
                    break
        found["keywords"] = sorted(set(found["keywords"]))
        return found
