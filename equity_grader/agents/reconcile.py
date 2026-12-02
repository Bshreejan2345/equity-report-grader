"""Layer 2 - reconciliation and the golden record.

ReconciliationAgent : diff the blind submissions, run error-fingerprint tests, ask each source agent to verify
                      hypotheses against ITS OWN source, iterate (max 3 rounds), escalate what is left.
GoldenRecordAgent   : publish the benchmark the report is checked against (primary filing is the anchor).
"""
from __future__ import annotations

from ..core import (STATUS_EXPLAINED, STATUS_MATCH, STATUS_MATCH_NORM, STATUS_SINGLE, STATUS_UNRESOLVED, Agent,
                    DataPoint)
from ..metrics import METRICS, within_tol

PRIMARY = "EdgarFilingAgent"

DEPENDS = {
    "fcf": [("cfo", 0), ("capex", 0)], "ebitda": [("operating_income", 0), ("da", 0)],
    "net_cash": [("total_debt", 0)], "revenue_growth": [("revenue", 0), ("revenue", -1)],
    "eps_growth": [("eps_diluted", 0), ("eps_diluted", -1)], "gross_margin": [("gross_profit", 0), ("revenue", 0)],
    "operating_margin": [("operating_income", 0), ("revenue", 0)], "net_margin": [("net_income", 0), ("revenue", 0)],
    "effective_tax_rate": [("income_tax", 0), ("pretax_income", 0)],
}


def fingerprints(metric: str, fy: int, a: float, b: float, a_sub: dict, b_sub: dict) -> list[str]:
    """Ordered hypotheses for why primary value `a` differs from vendor value `b`."""
    hyps = []
    if a and b:
        r = abs(b / a)
        for k in (1e3, 1e6, 1e-3, 1e-6):
            if abs(r / k - 1) < 0.01:
                hyps.append("scale")
        if abs(b + a) / max(abs(a), 1e-9) < 0.005:
            hyps.append("sign")
        if METRICS[metric]["unit"] == "USD" and any(abs(r - k) < 0.01 or abs(1 / r - k) < 0.01 for k in (2, 3, 4, 7, 10, 20)):
            hyps.append("split_or_adr_ratio")
    for off in (-1, 1):
        other = a_sub.get((metric, fy + off, "FY"))
        if other and other.value is not None and within_tol(METRICS[metric]["unit"], other.value, b):
            hyps.append("period_shift")
            break
    hyps += ["definition_difference", "restatement", "mapping_error"]
    seen, out = set(), []
    for h in hyps:
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out


class ReconciliationAgent(Agent):
    NAME = "ReconciliationAgent"
    LAYER = "L2 Reconciliation"
    MISSION = ("Make all source agents agree before a benchmark exists. Diff blind submissions, generate error "
               "fingerprints, have each agent test hypotheses against its own source only, iterate up to 3 rounds, "
               "then escalate residual breaks with a structured memo (never without hypotheses tested).")
    INPUTS = ["blind submissions from every registered source agent"]
    OUTPUTS = ["field status (MATCH / MATCH_AFTER_NORMALIZATION / EXPLAINED_VARIANCE / UNRESOLVED)",
               "reconciliation log", "escalation memos for the user"]
    CROSS_CHECKS = ["Fingerprints: scale, sign, period shift, split/ADR ratio, definition, restatement, mapping",
                    "Derived fields inherit the status of their inputs", "Vendors can never outvote the primary filing",
                    "Escalation rejected unless >=2 hypotheses were tested"]
    MAX_ROUNDS = 3

    def __init__(self, ctx, source_agents: dict) -> None:
        super().__init__(ctx)
        self.agents = source_agents  # name -> agent instance

    def run(self) -> dict:
        subs = self.ctx.bb["submissions"]
        prim = subs[PRIMARY]
        vendors = [n for n in subs if n != PRIMARY]
        status: dict[tuple, dict] = {}
        log: list[dict] = []
        for rnd in range(1, self.MAX_ROUNDS + 1):
            breaks = 0
            changed = False
            for vname in vendors:
                vsub = subs[vname]
                for key, vdp in sorted(vsub.items()):
                    pdp = prim.get(key)
                    if pdp is None or pdp.value is None or vdp.value is None:
                        continue
                    st = status.setdefault(key, {"metric": key[0], "fy": key[1], "status": STATUS_MATCH, "notes": [],
                                                 "values": {}, "hypotheses": []})
                    st["values"][PRIMARY], st["values"][vname] = pdp.value, vdp.value
                    unit = METRICS[key[0]]["unit"]
                    if within_tol(unit, pdp.value, vdp.value):
                        if st.get("_corrected") and st["status"] != STATUS_MATCH_NORM:
                            st["status"] = STATUS_MATCH_NORM
                            st["notes"] += [n for n in vdp.notes if n not in st["notes"]]
                        if vdp.notes and st["status"] == STATUS_MATCH:
                            st["status"] = STATUS_MATCH_NORM
                            st["notes"] += vdp.notes
                        continue
                    if st["status"] == STATUS_EXPLAINED:
                        continue
                    breaks += 1
                    # derived field whose input is already explained/unresolved -> inherit
                    inherited = self._inherit(key, status)
                    if inherited:
                        st["status"] = inherited[0]
                        if inherited[1] not in st["notes"]:
                            st["notes"].append(inherited[1])
                        continue
                    hyps = fingerprints(key[0], key[1], pdp.value, vdp.value, prim, vsub)
                    resolved = False
                    for h in hyps:
                        rp = self.agents[PRIMARY].verify_hypothesis(key[0], key[1], h, pdp.value, vdp.value)
                        rv = self.agents[vname].verify_hypothesis(key[0], key[1], h, vdp.value, pdp.value)
                        st["hypotheses"].append({"round": rnd, "hypothesis": h, PRIMARY: rp, vname: rv})
                        if rv["verdict"] == "corrected" and rv["corrected"] is not None:
                            vdp.notes.append(f"corrected in round {rnd}: {rv['evidence']}")
                            vdp.value = rv["corrected"]
                            st["_corrected"] = True
                            changed = True
                            resolved = True
                            break
                        if "explained" in (rp["verdict"], rv["verdict"]):
                            st["status"] = STATUS_EXPLAINED
                            st["notes"].append(f"{h}: " + " | ".join(r["evidence"] for r in (rp, rv) if r["verdict"] == "explained"))
                            resolved = True
                            break
                        if h == "mapping_error":
                            break
                    if not resolved:
                        st["status"] = STATUS_UNRESOLVED
            if changed:
                for vname in vendors:  # recompute vendor derived metrics after corrections
                    ag = self.agents[vname]
                    for k in [k for k, v in subs[vname].items() if v.basis == "derived"]:
                        del subs[vname][k]
                    ag._add_derived(subs[vname])
            log.append({"round": rnd, "breaks": breaks, "changed": changed})
            self.log("round", round=rnd, breaks=breaks, changed=changed)
            if not changed:
                break
        # mark everything that was matched outright
        escalations = [self._memo(k, st) for k, st in status.items() if st["status"] == STATUS_UNRESOLVED and st["hypotheses"]]
        for esc in escalations:  # attach dependents that inherited the break
            esc["dependents"] = [f"{k[0]} FY{k[1]}" for k, st in status.items()
                                 if any(f"from {esc['metric']} FY{esc['fiscal_year']}" in n for n in st["notes"])]
        for st in status.values():
            st.pop("_corrected", None)
        self.ctx.bb["reconciliation"] = {"status": status, "rounds": log, "escalations": escalations}
        counts: dict[str, int] = {}
        for st in status.values():
            counts[st["status"]] = counts.get(st["status"], 0) + 1
        self.log("summary", **counts, escalations=len(escalations))
        return self.ctx.bb["reconciliation"]

    def _inherit(self, key, status):
        m, fy, _ = key
        for dep, off in DEPENDS.get(m, []):
            s = status.get((dep, fy + off, "FY"))
            if s and s["status"] in (STATUS_EXPLAINED, STATUS_UNRESOLVED):
                return s["status"], f"inherits {s['status']} from {dep} FY{fy + off}"
        return None

    def _memo(self, key, st) -> dict:
        tested = sorted({h["hypothesis"] for h in st["hypotheses"]})
        vals = st["values"]
        a, b = list(vals.values())[:2]
        return {
            "metric": key[0], "fiscal_year": key[1], "values": vals, "residual": b - a,
            "hypotheses_tested": tested, "valid_escalation": len(tested) >= 2,
            "agent_findings": [{"hypothesis": h["hypothesis"], **{k: v["evidence"] for k, v in h.items() if isinstance(v, dict)}}
                               for h in st["hypotheses"]],
            "recommendation": "Benchmark uses the primary-filing value (legal source). Ask the vendor to confirm the "
                              "field; if the vendor value is correct, the 10-K/A or a later restatement should show it.",
            "question_for_user": f"Do you accept the filing value {a:,.4g} for {key[0]} FY{key[1]} as the benchmark, "
                                 f"or do you have a source explaining the vendor's {b:,.4g}?",
        }


class GoldenRecordAgent(Agent):
    NAME = "GoldenRecordAgent"
    LAYER = "L2 Reconciliation"
    MISSION = "Publish the benchmark (golden record) with value, status, agreeing sources and a confidence score per field."
    INPUTS = ["submissions", "reconciliation status"]
    OUTPUTS = ["benchmark.json"]
    CROSS_CHECKS = ["Primary filing value is the anchor", "Confidence = agree_share x (1 if filing agrees else 0.7) x (1 - 0.1 x rounds)",
                    "Single-source fields capped at 0.85 confidence"]

    def run(self) -> dict:
        subs = self.ctx.bb["submissions"]
        prim = subs[PRIMARY]
        rec = self.ctx.bb["reconciliation"]["status"]
        gr: dict[tuple, dict] = {}
        n_src = len(subs)
        for key, dp in prim.items():
            st = rec.get(key)
            agree = [PRIMARY] + [n for n, s in subs.items() if n != PRIMARY and key in s and s[key].value is not None
                                 and within_tol(METRICS[key[0]]["unit"], s[key].value, dp.value)]
            if st is None:
                status, conf = STATUS_SINGLE, 0.85
            else:
                status = st["status"]
                rounds = max([h["round"] for h in st["hypotheses"]], default=0)
                conf = (len(agree) / n_src) * 1.0 * (1 - 0.1 * rounds)
                if status == STATUS_EXPLAINED:
                    conf = max(conf, 0.8)
            gr[(key[0], key[1])] = {"value": dp.value, "unit": dp.unit, "status": status, "agree": agree,
                                     "confidence": round(conf, 3), "source_ref": dp.source_ref,
                                     "period_end": dp.period_end, "notes": (st or {}).get("notes", [])}
        self.ctx.bb["golden_record"] = gr
        self.ctx.bb["last_actual_fy"] = max((k[1] for k in gr), default=int(self.ctx.knowledge_date[:4]) - 1)
        self.log("published", fields=len(gr))
        return gr
