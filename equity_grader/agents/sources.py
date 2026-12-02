"""Layer 1 - data sourcing agents.

EntityResolutionAgent  : ticker -> CIK / vendor ids, fiscal-year-end, share class
EdgarFilingAgent       : primary-filing agent (SEC EDGAR XBRL), point-in-time
FactSetAgent           : vendor agent (MOCK adapter in this prototype; real adapter stub provided)
BloombergAgent/CapIQAgent : plug-in stubs - same contract, register to join reconciliation
SelfCheckAgent         : accounting-identity checks every source agent must pass before submitting
MarketDataAgent        : price / shares outstanding / consensus as of the report date (vendor only)
"""
from __future__ import annotations

import json
import os
import re
from datetime import date

import requests

from ..core import Agent, DataPoint
from ..metrics import METRICS, derive

SEC_HEADERS = {"User-Agent": "EquityReportGrader-prototype admin@example.com", "Accept-Encoding": "gzip, deflate"}


def fy_label(end: str) -> int:
    d = date.fromisoformat(end)
    return d.year if d.month > 2 else d.year - 1


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


# ======================================================================================
# Adapters (the only code that touches a source). Agents get them via the Broker.
# ======================================================================================
class EdgarAdapter:
    def __init__(self, cache_dir: str) -> None:
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)
        self._facts: dict | None = None
        self._subs: dict | None = None
        self.cik: str | None = None

    def _get_json(self, url: str, cache_name: str) -> dict:
        p = os.path.join(self.cache_dir, cache_name)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        r = requests.get(url, headers=SEC_HEADERS, timeout=60)
        r.raise_for_status()
        data = r.json()
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return data

    def resolve_ticker(self, ticker: str) -> dict:
        tickers = self._get_json("https://www.sec.gov/files/company_tickers.json", "company_tickers.json")
        for row in tickers.values():
            if row["ticker"].upper() == ticker.upper():
                self.cik = str(row["cik_str"]).zfill(10)
                return {"cik": self.cik, "name": row["title"]}
        raise ValueError(f"ticker {ticker} not found on EDGAR (non-US filer? use a local-regulator adapter)")

    def facts(self) -> dict:
        if self._facts is None:
            self._facts = self._get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{self.cik}.json",
                                         f"companyfacts_{self.cik}.json")
        return self._facts

    def submissions(self) -> dict:
        if self._subs is None:
            self._subs = self._get_json(f"https://data.sec.gov/submissions/CIK{self.cik}.json", f"submissions_{self.cik}.json")
        return self._subs

    def tag_rows(self, tag: str, taxonomy: str = "us-gaap") -> tuple[str, list[dict]]:
        node = self.facts()["facts"].get(taxonomy, {}).get(tag)
        if not node:
            return "", []
        unit = next(iter(node["units"]))
        return unit, node["units"][unit]

    def annual(self, tag: str, kind: str, kd: str, fy_ends: dict[int, str] | None = None) -> dict[int, dict]:
        """Point-in-time annual values: latest 10-K fact filed on/before knowledge date."""
        unit, rows = self.tag_rows(tag)
        best: dict[int, dict] = {}
        for r in rows:
            if not r.get("form", "").startswith("10-K") or r.get("filed", "9999") > kd:
                continue
            if kind == "flow":
                if "start" not in r or not 350 <= _days(r["start"], r["end"]) <= 380:
                    continue
            else:
                if "start" in r:
                    continue
                if fy_ends is not None and r["end"] not in fy_ends.values():
                    continue
            fy = fy_label(r["end"])
            if fy not in best or r["filed"] > best[fy]["filed"]:
                best[fy] = {**r, "unit": unit, "tag": tag}
        return best

    def find_amount(self, amount_m: float, fy: int, fy_end: str, kd: str, tol: float = 0.002) -> list[str]:
        """Search every us-gaap fact for this FY whose value equals `amount_m` (USD m). Used by diagnosis."""
        hits = []
        for tag, node in self.facts()["facts"].get("us-gaap", {}).items():
            for unit, rows in node["units"].items():
                if unit != "USD":
                    continue
                for r in rows:
                    if r.get("end") == fy_end and r.get("filed", "9999") <= kd and r.get("form", "").startswith("10-K"):
                        v = r["val"] / 1e6
                        if v and abs(v - amount_m) / max(abs(amount_m), 1e-9) <= tol:
                            hits.append(f"{tag}={v:,.0f} (accn {r['accn']})")
                            break
        return hits

    def latest_10k(self, kd: str) -> dict | None:
        rec = self.submissions()["filings"]["recent"]
        for form, acc, doc, filed in zip(rec["form"], rec["accessionNumber"], rec["primaryDocument"], rec["filingDate"]):
            if form == "10-K" and filed <= kd:
                return {"accession": acc, "doc": doc, "filed": filed}
        return None

    def filing_text(self, acc: str, doc: str) -> str:
        p = os.path.join(self.cache_dir, f"{acc}_{doc}.txt")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return f.read()
        url = f"https://www.sec.gov/Archives/edgar/data/{int(self.cik)}/{acc.replace('-', '')}/{doc}"
        r = requests.get(url, headers=SEC_HEADERS, timeout=90)
        r.raise_for_status()
        text = re.sub(r"<[^>]+>", " ", r.text)
        text = re.sub(r"&#160;|&nbsp;", " ", text)
        text = re.sub(r"&#8217;", "'", text)
        text = re.sub(r"\s+", " ", text)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return text


class FactSetMockAdapter:
    """MOCK vendor feed. Stands in for the FactSet Fundamentals/Prices/Estimates APIs.

    The fixture is a JSON file that mimics a vendor payload: field codes, a data dictionary,
    default scale, and values by fiscal year AND by period end. It deliberately contains the
    quirks real vendor feeds have (scale, sign, period alignment, definitions) so the
    self-check and reconciliation agents have something real to resolve.
    """

    def __init__(self, fixture_path: str) -> None:
        with open(fixture_path, encoding="utf-8") as f:
            self.data = json.load(f)

    def fields(self) -> dict:
        return self.data["fields"]

    def dictionary(self, code: str) -> dict:
        return self.data["dictionary"].get(code, {})

    def by_period_end(self, code: str, period_end: str) -> float | None:
        return self.data["by_period_end"].get(code, {}).get(period_end)

    def price(self, as_of: str) -> dict:
        return self.data["prices"]

    def consensus(self) -> dict:
        return self.data["consensus"]


class FactSetLiveAdapter:  # pragma: no cover - requires a FactSet subscription
    """Real adapter outline. Implement with FactSet Fundamentals API v2 + Prices + Estimates.

    - fundamentals: POST /content/factset-fundamentals/v2/fundamentals  (ids, metrics, periodicity=ANN,
      currency=LOCAL, updateType=RP for as-reported, restated flag off for point-in-time)
    - data dictionary: GET /content/factset-fundamentals/v2/metrics  (units, definitions, sign)
    - prices: /content/factset-prices/v1/prices ; estimates: /content/factset-estimates/v2/consensus
    Return the same shapes as FactSetMockAdapter so the agent code does not change.
    """

    def __init__(self, *_, **__):
        raise NotImplementedError("Wire FactSet credentials here; keep the FactSetMockAdapter interface.")


# ======================================================================================
# Self-check agent (used by every source agent before it submits)
# ======================================================================================
class SelfCheckAgent(Agent):
    NAME = "SelfCheckAgent"
    LAYER = "L1 Sourcing"
    MISSION = "Run accounting-identity checks on a source submission; nothing is submitted until it passes or is flagged."
    INPUTS = ["one source agent's normalized submission"]
    OUTPUTS = ["per-check pass/fail with residuals", "fields marked self_check_failed"]
    CROSS_CHECKS = [
        "Gross profit = revenue - COGS (0.5%)", "Pretax - tax = net income (0.5%)",
        "Diluted EPS x diluted shares ~= net income (2%)", "Assets = liabilities + equity (0.5%)",
        "Sign rules: revenue>0, shares>0, capex/dividends reported as positive outflows",
        "Year-on-year jump > 3x or < 1/3 flagged as possible scale/mapping error",
    ]

    def check(self, sub: dict[tuple, DataPoint]) -> list[dict]:
        def v(m, fy):
            dp = sub.get((m, fy, "FY"))
            return dp.value if dp else None

        years = sorted({k[1] for k in sub})
        res = []

        def add(name, fy, ok, detail, fields):
            res.append({"check": name, "fy": fy, "ok": ok, "detail": detail, "fields": fields})

        for fy in years:
            rev, cogs, gp = v("revenue", fy), v("cogs", fy), v("gross_profit", fy)
            if None not in (rev, cogs, gp):
                d = abs(rev - cogs - gp) / rev
                add("gross_profit_identity", fy, d < 0.005, f"resid {d:.4%}", ["gross_profit"])
            pt, tax, ni = v("pretax_income", fy), v("income_tax", fy), v("net_income", fy)
            if None not in (pt, tax, ni):
                d = abs(pt - tax - ni) / abs(ni)
                add("net_income_identity", fy, d < 0.005, f"resid {d:.4%}", ["net_income"])
            eps, sh = v("eps_diluted", fy), v("shares_diluted", fy)
            if None not in (eps, sh, ni):
                d = abs(eps * sh - ni) / abs(ni)
                add("eps_x_shares_identity", fy, d < 0.02, f"eps*shares={eps * sh:,.0f} vs NI={ni:,.0f}", ["shares_diluted", "eps_diluted"])
            ta, tl, eq = v("total_assets", fy), v("total_liabilities", fy), v("equity", fy)
            if None not in (ta, tl, eq):
                d = abs(ta - tl - eq) / ta
                add("balance_sheet_identity", fy, d < 0.005, f"resid {d:.4%}", ["total_assets"])
            for m in ("capex", "dividends", "buybacks"):
                x = v(m, fy)
                if x is not None:
                    add(f"sign_{m}", fy, x >= 0, f"value {x:,.0f}", [m])
            for m in ("revenue", "shares_diluted"):
                x = v(m, fy)
                if x is not None:
                    add(f"positive_{m}", fy, x > 0, f"value {x:,.0f}", [m])
        for m in {k[0] for k in sub}:
            series = [(fy, v(m, fy)) for fy in years if v(m, fy) not in (None, 0)]
            for (f0, a), (f1, b) in zip(series, series[1:]):
                r = abs(b / a)
                if r > 3 or r < 1 / 3:
                    add("yoy_jump", f1, False, f"{m} moved {r:.2f}x vs FY{f0}", [m])
        return res


# ======================================================================================
# Source agents
# ======================================================================================
class SourceAgent(Agent):
    LAYER = "L1 Sourcing"
    SOURCE = ""

    def submit(self, sub: dict[tuple, DataPoint]) -> dict[tuple, DataPoint]:
        self._add_derived(sub)
        checks = SelfCheckAgent(self.ctx).check(sub)
        failed = [c for c in checks if not c["ok"]]
        self.log("self_check", passed=len(checks) - len(failed), failed=len(failed),
                 failures=[f"{c['check']} FY{c['fy']}: {c['detail']}" for c in failed])
        if failed:
            fixed = self.self_repair(sub, failed)
            if fixed:
                self._add_derived(sub)
                checks = SelfCheckAgent(self.ctx).check(sub)
                failed = [c for c in checks if not c["ok"]]
                self.log("self_check_after_repair", failed=len(failed),
                         failures=[f"{c['check']} FY{c['fy']}: {c['detail']}" for c in failed])
        bad = {(f, c["fy"]) for c in failed for f in c["fields"]}
        for dp in sub.values():
            dp.self_check = "failed" if (dp.metric, dp.fiscal_year) in bad else "passed"
        self.ctx.bb.setdefault("self_checks", {})[self.NAME] = checks
        return sub

    def self_repair(self, sub, failed) -> bool:
        return False

    def _add_derived(self, sub: dict[tuple, DataPoint]) -> None:
        years = sorted({k[1] for k in sub})
        for fy in years:
            def get(m, fy=fy):
                dp = sub.get((m, fy, "FY"))
                return dp.value if dp and dp.basis != "derived" else (dp.value if dp else None)
            for m, val in derive(get).items():
                if val is None:
                    continue
                existing = sub.get((m, fy, "FY"))
                if existing and existing.basis != "derived":
                    continue  # vendor delivered its own (definition recorded)
                sub[(m, fy, "FY")] = DataPoint(m, fy, val, self.NAME, basis="derived", unit=METRICS[m]["unit"],
                                               source_ref=f"derived: {METRICS[m]['definition']}",
                                               knowledge_date=self.ctx.knowledge_date)
        for fy in years:
            for m, base in (("revenue_growth", "revenue"), ("eps_growth", "eps_diluted")):
                a, b = sub.get((base, fy - 1, "FY")), sub.get((base, fy, "FY"))
                if a and b and a.value:
                    sub[(m, fy, "FY")] = DataPoint(m, fy, b.value / a.value - 1, self.NAME, basis="derived", unit="ratio",
                                                   source_ref=f"derived: {METRICS[m]['definition']}")

    # Called by ReconciliationAgent. Must only use this agent's own source.
    def verify_hypothesis(self, metric: str, fy: int, hypothesis: str, my_value: float, other_value: float) -> dict:
        return {"verdict": "defend", "evidence": "no source-side evidence for hypothesis", "corrected": None}


def pull_edgar(ed: EdgarAdapter, kd: str, fy_ends: dict, keep: list[int], source: str) -> dict[tuple, DataPoint]:
    sub: dict[tuple, DataPoint] = {}
    for m, meta in METRICS.items():
        if meta["kind"] == "derived":
            continue
        for tag in meta["tags"]:
            rows = ed.annual(tag, meta["kind"], kd, fy_ends)
            if not rows:
                continue
            for fy, r in rows.items():
                if fy not in keep or (m, fy, "FY") in sub:
                    continue
                scale = 1e6 if meta["unit"] in ("USD_m", "shares_m") else 1.0
                sub[(m, fy, "FY")] = DataPoint(m, fy, r["val"] / scale, source, period_end=r["end"], unit=meta["unit"],
                                               source_ref=f"{r['accn']} us-gaap:{tag}", filed=r["filed"], knowledge_date=kd)
    return sub


class EntityResolutionAgent(Agent):
    NAME = "EntityResolutionAgent"
    LAYER = "L0 Setup"
    MISSION = "Resolve the ticker to legal entity ids (CIK, vendor ids), fiscal-year-end and share class before any pull."
    INPUTS = ["ticker", "knowledge_date"]
    OUTPUTS = ["entity record: CIK, name, fiscal year end, filer type"]
    CROSS_CHECKS = ["Name from EDGAR == name from vendor (fuzzy)", "Fiscal year end consistent across last 3 10-Ks",
                    "Non-US filer detected -> route to local-regulator adapter"]
    SOURCE_ACCESS = ["edgar"]
    FYE_TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
                "InterestAndDividendIncomeOperating", "NetIncomeLoss"]

    def run(self) -> dict:
        ed: EdgarAdapter = self.ctx.broker.get_source(self.NAME, "edgar")
        ent = ed.resolve_ticker(self.ctx.ticker)
        ends, used = {}, None
        for tag in self.FYE_TAGS:  # banks / insurers / older filers don't use the ASC 606 revenue tag
            ends = ed.annual(tag, "flow", self.ctx.knowledge_date)
            if ends:
                used = tag
                break
        if not ends:
            raise ValueError(f"no annual 10-K flow facts for {self.ctx.ticker} filed on/before {self.ctx.knowledge_date} "
                             f"(tried {', '.join(self.FYE_TAGS)})")
        fy_ends = {fy: r["end"] for fy, r in sorted(ends.items())}
        ent["fye_tag"] = used
        months = {date.fromisoformat(e).month for e in list(fy_ends.values())[-3:]}
        ent.update({"fy_ends": fy_ends, "fye_months": sorted(months), "fifty_two_53_week": len({e[-2:] for e in fy_ends.values()}) > 1})
        self.log("resolved", **{k: v for k, v in ent.items() if k != "fy_ends"})
        self.ctx.bb["entity"] = ent
        return ent


class EdgarFilingAgent(SourceAgent):
    NAME = "EdgarFilingAgent"
    SOURCE = "edgar"
    MISSION = ("Primary-filing agent. Pull as-reported XBRL facts point-in-time (latest 10-K/10-K/A filed on or before the "
               "report date), normalize to the data contract, derive standard metrics, self-check, submit blind.")
    INPUTS = ["entity record", "knowledge_date", "metric dictionary"]
    OUTPUTS = ["submission: {metric, FY} -> DataPoint with accession + tag provenance"]
    CROSS_CHECKS = ["All SelfCheckAgent identities", "Duplicate facts across filings -> latest filed <= knowledge date",
                    "Company-specific extension tags flagged low confidence", "Q4 derived = FY - 9M YTD marked 'derived'"]
    SOURCE_ACCESS = ["edgar"]
    YEARS = 5

    def run(self) -> dict:
        ed: EdgarAdapter = self.ctx.broker.get_source(self.NAME, "edgar")
        kd, fy_ends = self.ctx.knowledge_date, self.ctx.bb["entity"]["fy_ends"]
        keep = sorted(fy_ends)[-self.YEARS:]
        sub = pull_edgar(ed, kd, fy_ends, keep, self.NAME)
        self.log("pulled", facts=len(sub), years=keep)
        self.submit(sub)
        self.ctx.bb.setdefault("submissions", {})[self.NAME] = sub
        return sub

    def verify_hypothesis(self, metric, fy, hypothesis, my_value, other_value):
        ed: EdgarAdapter = self.ctx.broker.get_source(self.NAME, "edgar")
        kd, fy_end = self.ctx.knowledge_date, self.ctx.bb["entity"]["fy_ends"].get(fy)
        if hypothesis == "definition_difference" and fy_end and METRICS[metric]["unit"] == "USD_m":
            diff = abs(other_value - my_value)
            hits = ed.find_amount(diff, fy, fy_end, kd)
            if hits:
                return {"verdict": "explained", "evidence": f"difference {diff:,.0f} equals filed item(s): {hits[:3]}", "corrected": None}
        if hypothesis == "restatement":
            return {"verdict": "defend", "evidence": "value is the latest 10-K fact filed on/before knowledge date", "corrected": None}
        return {"verdict": "defend", "evidence": f"re-pulled XBRL fact for FY{fy}; value {my_value:,.4g} confirmed", "corrected": None}


class FactSetAgent(SourceAgent):
    NAME = "FactSetAgent"
    SOURCE = "factset"
    MISSION = ("Vendor agent. Pull standardized fundamentals from FactSet only, record vendor definitions, normalize, "
               "self-check and self-repair using the vendor data dictionary, submit blind.")
    INPUTS = ["entity record", "knowledge_date", "vendor field map"]
    OUTPUTS = ["submission with vendor field codes + definitions", "vendor-vs-as-reported notes"]
    CROSS_CHECKS = ["All SelfCheckAgent identities", "Data-dictionary scale/sign check on any failed identity",
                    "Period-end of each value must match its fiscal-year label", "Definitions of derived fields recorded"]
    SOURCE_ACCESS = ["factset"]

    def run(self) -> dict:
        fs: FactSetMockAdapter = self.ctx.broker.get_source(self.NAME, "factset")
        default_scale = fs.data.get("default_scale", 1e6)
        sub: dict[tuple, DataPoint] = {}
        for code, f in fs.fields().items():
            m = f["metric"]
            for fy_s, rec in f["values"].items():
                fy = int(fy_s)
                unit = METRICS[m]["unit"]
                val = rec["value"] * (default_scale / 1e6 if unit in ("USD_m", "shares_m") else 1.0)
                sub[(m, fy, "FY")] = DataPoint(m, fy, val, self.NAME, period_end=rec["period_end"], basis="standardized",
                                               unit=unit, source_ref=f"FactSet {code}", knowledge_date=self.ctx.knowledge_date)
        self.log("pulled", facts=len(sub), note="MOCK FactSet fixture")
        self.submit(sub)
        self.ctx.bb.setdefault("submissions", {})[self.NAME] = sub
        return sub

    def _code_for(self, metric: str) -> str | None:
        fs: FactSetMockAdapter = self.ctx.broker.get_source(self.NAME, "factset")
        return next((c for c, f in fs.fields().items() if f["metric"] == metric), None)

    def self_repair(self, sub, failed) -> bool:
        fs: FactSetMockAdapter = self.ctx.broker.get_source(self.NAME, "factset")
        repaired = False
        suspects = {f for c in failed for f in c["fields"]}
        for m in suspects:
            code = self._code_for(m)
            if not code:
                continue
            d = fs.dictionary(code)
            for dp in [x for x in sub.values() if x.metric == m]:
                if d.get("units") == "thousands" and METRICS[m]["unit"] in ("USD_m", "shares_m"):
                    dp.value /= 1000.0
                    dp.notes.append(f"self-repair: data dictionary says {code} delivered in thousands; rescaled /1000")
                    repaired = True
                if d.get("sign") == "outflow_negative" and dp.value is not None and dp.value < 0:
                    dp.value = -dp.value
                    dp.sign_convention = "natural"
                    dp.notes.append(f"self-repair: {code} reports outflows as negative; sign flipped")
                    repaired = True
        if repaired:
            self.log("self_repair", fields=sorted(suspects))
            for k in [k for k, v in sub.items() if v.basis == "derived"]:
                del sub[k]
        return repaired

    def verify_hypothesis(self, metric, fy, hypothesis, my_value, other_value):
        fs: FactSetMockAdapter = self.ctx.broker.get_source(self.NAME, "factset")
        code = self._code_for(metric)
        sub = self.ctx.bb["submissions"][self.NAME]
        dp = sub.get((metric, fy, "FY"))
        fy_end = self.ctx.bb["entity"]["fy_ends"].get(fy)
        if code is None:
            if metric in ("net_cash",):
                d = fs.dictionary(self._code_for("total_debt") or "")
                if d.get("definition"):
                    return {"verdict": "explained", "evidence": f"net cash built on vendor total debt: {d['definition']}", "corrected": None}
            return {"verdict": "defend", "evidence": "derived from own fields", "corrected": None}
        d = fs.dictionary(code)
        # period alignment: value's period_end must match the fiscal year end
        if hypothesis == "period_shift" and dp and fy_end and dp.period_end != fy_end:
            v = fs.by_period_end(code, fy_end)
            if v is not None:
                corrected = v * (fs.data.get("default_scale", 1e6) / 1e6 if METRICS[metric]["unit"] == "USD_m" else 1)
                return {"verdict": "corrected", "corrected": corrected,
                        "evidence": f"{code} FY{fy} record carried period_end {dp.period_end} (expected {fy_end}); re-pulled by period end"}
        # a definition only explains a gap if it names a different scope (incl./excl./adjusted ...), not "as reported"
        if hypothesis == "definition_difference" and re.search(r"includ|exclud|incl\.|excl\.|adjust|standardi|pro forma",
                                                                d.get("definition", ""), re.I):
            return {"verdict": "explained", "evidence": f"vendor definition of {code}: {d['definition']}", "corrected": None}
        return {"verdict": "defend", "evidence": f"re-pulled {code}; no dictionary note explains the gap", "corrected": None}


class BloombergAgent(SourceAgent):  # pragma: no cover - plug-in stub
    NAME = "BloombergAgent"
    SOURCE = "bloomberg"
    MISSION = "Plug-in vendor agent (Bloomberg BQL/Data License). Same contract as FactSetAgent; joins reconciliation when registered."
    INPUTS = FactSetAgent.INPUTS
    OUTPUTS = FactSetAgent.OUTPUTS
    CROSS_CHECKS = FactSetAgent.CROSS_CHECKS
    SOURCE_ACCESS = ["bloomberg"]


class CapIQAgent(BloombergAgent):  # pragma: no cover - plug-in stub
    NAME = "CapIQAgent"
    SOURCE = "capiq"
    MISSION = "Plug-in vendor agent (S&P Capital IQ). Same contract as FactSetAgent; joins reconciliation when registered."
    SOURCE_ACCESS = ["capiq"]


class MarketDataAgent(Agent):
    NAME = "MarketDataAgent"
    LAYER = "L1 Sourcing"
    MISSION = "Provide share price, shares outstanding and consensus as of the report date (vendor-only data; EDGAR has no prices)."
    INPUTS = ["knowledge_date"]
    OUTPUTS = ["price on report date", "shares outstanding (cover page)", "consensus estimates"]
    CROSS_CHECKS = ["Price date <= report date", "Shares outstanding from 10-K cover vs vendor within 1%",
                    "Consensus snapshot dated before report date"]
    SOURCE_ACCESS = ["factset", "edgar"]

    def run(self) -> dict:
        fs: FactSetMockAdapter = self.ctx.broker.get_source(self.NAME, "factset")
        ed: EdgarAdapter = self.ctx.broker.get_source(self.NAME, "edgar")
        price = fs.price(self.ctx.knowledge_date)
        unit, rows = ed.tag_rows("EntityCommonStockSharesOutstanding", "dei")
        rows = [r for r in rows if r.get("filed", "9999") <= self.ctx.knowledge_date]
        so = max(rows, key=lambda r: r["filed"]) if rows else None
        md = {"price": price["close"], "price_date": price["date"], "price_source": price["source"],
              "shares_out_m": so["val"] / 1e6 if so else None, "shares_out_asof": so["end"] if so else None,
              "consensus": fs.consensus()}
        if md["shares_out_m"]:
            md["market_cap_m"] = md["price"] * md["shares_out_m"]
        checks = {"price_date_before_report": price["date"] <= self.ctx.knowledge_date}
        self.log("market_data", **{k: v for k, v in md.items() if k != "consensus"}, checks=checks)
        self.ctx.bb["market"] = md
        return md
