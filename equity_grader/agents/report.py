"""Layer 3 - report verification (Agent 3 and its sub-agents).

IngestionAgent          : any format -> ordered blocks (text/table) with locations (page / block)
TableExtractorAgent     : tables -> labeled numeric claims (metric, FY, A/E, unit)
ClaimExtractorAgent     : prose -> numeric claims, growth/margin claims, direction statements, valuation parameters
LabelerAgent            : classify claim type (historical / estimate / market / valuation / guidance) + label completeness
VerifierAgent           : check historical + market claims against the golden record; recompute derived; accuracy score
InternalConsistencyAgent: same figure quoted differently, table arithmetic, text vs table
ClarityAgent            : data-clarity rubric score
"""
from __future__ import annotations

import json
import os
import re

from ..core import Agent
from ..metrics import METRICS, within_tol

PERIOD_RE = re.compile(r"^\s*(?:FY\s?'?)?(\d{2}|20\d{2})\s?([AE])?\s*$", re.I)
TEXT_PERIOD_RE = re.compile(r"\bFY\s?'?(\d{2}|20\d{2})\s?([AE])?\b|\bfiscal(?: year)?\s(20\d{2})\b", re.I)
MONEY_RE = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(trillion|tn|billion|bn|b|million|mn|m)?\b", re.I)
PCT_RE = re.compile(r"(-?\d[\d,]*(?:\.\d+)?)\s?%")
UP_WORDS = r"(grew|grow|grows|rose|rise|rising|increase[ds]?|up|expand(?:ed|s)?|improv(?:ed|es)|higher|accelerat\w*)"
DOWN_WORDS = r"(declin\w*|fell|fall|falls|decreas\w*|down|contract\w*|lower|shrank|drop\w*)"
HYPO_RE = re.compile(r"\b(could|would|might|if|up to|bull case|bear case)\b", re.I)
ADJ_RE = re.compile(r"\b(adjusted|excluding|ex-\w+|underlying|core|pro forma|non-gaap)\b", re.I)
BASE_PREP_RE = re.compile(r"\b(on|vs\.?|versus|from|than|over|against)\s*$", re.I)
CLAUSE_SPLIT_RE = re.compile(r"[;:]|\s[-–—]\s|\b(?:but|while|whereas|although|though)\b", re.I)


def is_hypothetical_at(sent: str, pos: int) -> bool:
    """Is the number at `pos` inside a hypothetical clause ('could cut EPS by $0.25')? Checked on the clause that
    holds the number, not the whole sentence, so 'Revenue was $391bn; a bear case could cut it to $350bn' keeps $391bn."""
    starts = [m.end() for m in CLAUSE_SPLIT_RE.finditer(sent) if m.end() <= pos]
    ends = [m.start() for m in CLAUSE_SPLIT_RE.finditer(sent) if m.start() > pos]
    lo, hi = (max(starts) if starts else 0), (min(ends) if ends else len(sent))
    return bool(HYPO_RE.search(sent[lo:hi]))


def _fy(yy: str) -> int:
    y = int(yy)
    return 2000 + y if y < 100 else y


def _num(s: str) -> float | None:
    s = s.strip().replace("$", "").replace(",", "").replace("x", "")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").strip()
    pct = s.endswith("%")
    s = s.rstrip("%").strip()
    try:
        v = float(s)
    except ValueError:
        return None
    v = -v if neg else v
    return v / 100 if pct else v


def _decimals(s: str) -> int:
    m = re.search(r"\.(\d+)", s)
    return len(m.group(1)) if m else 0


ALIASES = sorted(((a, m) for m, meta in METRICS.items() for a in meta.get("aliases", [])), key=lambda x: -len(x[0]))


def match_metric(label: str) -> str | None:
    lab = label.lower().strip()
    lab = re.sub(r"\(.*?\)", lambda mm: mm.group(0) if "diluted" in mm.group(0) else "", lab).strip()
    for a, m in ALIASES:
        if lab == a or lab.startswith(a + " ") or lab == a + "s":
            return m
    for a, m in ALIASES:
        if re.search(r"\b" + re.escape(a) + r"\b", lab):
            return m
    return None


# ======================================================================================
class IngestionAgent(Agent):
    NAME = "IngestionAgent"
    LAYER = "L3 Report verification"
    MISSION = "Convert any report format (PDF, DOCX, HTML, XML, JSON, TXT/MD) into ordered text/table blocks with locations."
    INPUTS = ["report file"]
    OUTPUTS = ["document: blocks[{type, text|rows, loc}], raw_text, page count"]
    CROSS_CHECKS = ["Numeric-token coverage: numbers in raw text vs numbers captured downstream (target >=90%)",
                    "Scanned PDF detection (no text layer) -> OCR route", "Table count sanity vs text 'Table'/'Figure' mentions"]

    def run(self) -> dict:
        p = self.ctx.report_path
        ext = os.path.splitext(p)[1].lower()
        blocks: list[dict] = []
        pages = 1
        if ext == ".pdf":
            import pdfplumber
            with pdfplumber.open(p) as pdf:
                pages = len(pdf.pages)
                for i, page in enumerate(pdf.pages, 1):
                    tables = page.find_tables()
                    bboxes = [t.bbox for t in tables]

                    def outside(obj, bbs=bboxes):
                        return not any(b[0] - 1 <= obj["x0"] <= b[2] + 1 and b[1] - 1 <= obj["top"] <= b[3] + 1 for b in bbs)
                    fp = page.filter(lambda o: o.get("object_type") != "char" or outside(o))
                    lines = fp.extract_text_lines(return_chars=True)
                    sizes = [round(ln["chars"][0]["size"]) for ln in lines if ln["chars"]]
                    body_size = max(set(sizes), key=sizes.count) if sizes else 10
                    cur, prev = None, None
                    page_blocks = []
                    for ln in lines:
                        size = round(ln["chars"][0]["size"]) if ln["chars"] else body_size
                        new = prev is None or ln["top"] - prev["bottom"] > 4 or size != prev["size"]
                        if new:
                            cur = {"type": "text", "text": ln["text"].strip(), "loc": f"p{i}", "_top": ln["top"],
                                   "style": "Heading" if size > body_size + 1 else "Body"}
                            page_blocks.append(cur)
                        else:
                            cur["text"] += " " + ln["text"].strip()
                        prev = {"bottom": ln["bottom"], "size": size}
                    for t in tables:
                        rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in t.extract()]
                        page_blocks.append({"type": "table", "rows": rows, "loc": f"p{i}", "_top": t.bbox[1]})
                    page_blocks.sort(key=lambda x: x["_top"])  # reading order: tables sit between their paragraphs
                    for pb in page_blocks:
                        pb.pop("_top")
                    # a table continued from the previous page (no header row, same column count) is merged into it
                    if page_blocks and page_blocks[0]["type"] == "table" and blocks and blocks[-1]["type"] == "table":
                        prev_t, cont = blocks[-1], page_blocks[0]
                        if len(prev_t["rows"][0]) == len(cont["rows"][0]) and \
                                sum(bool(PERIOD_RE.match(c or "")) for c in cont["rows"][0]) < 2:
                            prev_t["rows"] += cont["rows"]
                            prev_t["loc"] += f"-p{i}"
                            page_blocks = page_blocks[1:]
                    blocks += page_blocks
            if not any(b["type"] == "text" and b["text"] for b in blocks):
                self.log("scanned_pdf", note="no text layer: route to OCR (not implemented in prototype)")
        elif ext == ".docx":
            import docx
            d = docx.Document(p)
            body = d.element.body
            ti = pi = 0
            for el in body.iterchildren():
                tag = el.tag.split("}")[-1]
                if tag == "p":
                    para = d.paragraphs[pi]
                    pi += 1
                    if para.text.strip():
                        blocks.append({"type": "text", "text": para.text.strip(), "loc": f"para{pi}", "style": para.style.name})
                elif tag == "tbl":
                    t = d.tables[ti]
                    ti += 1
                    blocks.append({"type": "table", "rows": [[c.text.strip() for c in r.cells] for r in t.rows], "loc": f"table{ti}"})
        elif ext in (".html", ".htm", ".xml"):
            raw = open(p, encoding="utf-8", errors="ignore").read()
            for k, tbl in enumerate(re.findall(r"<table.*?</table>", raw, re.S | re.I), 1):
                rows = [[re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S | re.I)]
                        for tr in re.findall(r"<tr.*?</tr>", tbl, re.S | re.I)]
                blocks.append({"type": "table", "rows": rows, "loc": f"table{k}"})
            raw = re.sub(r"<table.*?</table>", " ", raw, flags=re.S | re.I)
            for k, para in enumerate(re.split(r"</p>|<br\s*/?>|</h\d>|\n\s*\n", raw), 1):
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", para)).strip()
                if t:
                    blocks.append({"type": "text", "text": t, "loc": f"block{k}"})
        elif ext == ".json":
            data = json.load(open(p, encoding="utf-8"))

            def walk(o, path=""):
                if isinstance(o, dict):
                    for k, v in o.items():
                        walk(v, f"{path}.{k}" if path else k)
                elif isinstance(o, list):
                    for i, v in enumerate(o):
                        walk(v, f"{path}[{i}]")
                else:
                    blocks.append({"type": "text", "text": f"{path}: {o}", "loc": path})
            walk(data)
        else:
            for k, para in enumerate(re.split(r"\n\s*\n", open(p, encoding="utf-8", errors="ignore").read()), 1):
                if para.strip():
                    blocks.append({"type": "text", "text": re.sub(r"\s+", " ", para).strip(), "loc": f"block{k}"})
        raw_text = "\n".join(b["text"] if b["type"] == "text" else "\n".join(" | ".join(r) for r in b["rows"]) for b in blocks)
        doc = {"blocks": blocks, "raw_text": raw_text, "pages": pages, "format": ext}
        self.ctx.bb["document"] = doc
        self.log("ingested", format=ext, blocks=len(blocks), tables=sum(b["type"] == "table" for b in blocks), pages=pages)
        return doc


# ======================================================================================
class TableExtractorAgent(Agent):
    NAME = "TableExtractorAgent"
    LAYER = "L3 Report verification"
    MISSION = "Rebuild financial tables into labeled claims: row label -> metric, column header -> fiscal period (A/E), caption -> units."
    INPUTS = ["document blocks"]
    OUTPUTS = ["table claims with loc + precision"]
    CROSS_CHECKS = ["Header must contain >=2 period labels", "Unit hint required (caption or header) else claim flagged unlabeled",
                    "Row arithmetic re-checked by InternalConsistencyAgent"]

    def run(self) -> list[dict]:
        doc = self.ctx.bb["document"]
        claims: list[dict] = []
        prev_text = ""
        for b in doc["blocks"]:
            if b["type"] == "text":
                prev_text = b["text"]
                continue
            rows = b["rows"]
            hdr_i, periods = None, {}
            for i, r in enumerate(rows[:3]):
                ps = {j: PERIOD_RE.match(c) for j, c in enumerate(r) if c and PERIOD_RE.match(c)}
                if len(ps) >= 2:
                    hdr_i, periods = i, {j: (_fy(m.group(1)), (m.group(2) or "").upper()) for j, m in ps.items()}
                    break
            if hdr_i is None:
                continue
            hint = (prev_text + " " + " ".join(rows[hdr_i][:1])).lower()
            scale = 1000.0 if re.search(r"\b(bn|billion)\b", hint) else 1.0
            unit_given = bool(re.search(r"(usd|\$|us\$)\s?(m|mn|bn|million|billion)|in millions|in billions", hint))
            for r in rows[hdr_i + 1:]:
                if not r or not r[0]:
                    continue
                metric = match_metric(r[0])
                if metric is None:
                    continue
                unit = METRICS[metric]["unit"]
                for j, (fy, ae) in periods.items():
                    if j >= len(r):
                        continue
                    cell = r[j]
                    v = _num(cell)
                    if v is None:
                        continue
                    if unit in ("USD_m", "shares_m"):
                        v *= scale
                        precision = 0.5 * 10 ** (-_decimals(cell)) * scale
                    elif unit == "ratio":
                        if "%" not in cell and v > 1.5:
                            v /= 100
                        precision = 0.5 * 10 ** (-_decimals(cell)) / 100
                    else:
                        precision = 0.5 * 10 ** (-_decimals(cell))
                    claims.append({"metric": metric, "fy": fy, "ae": ae, "value": v, "raw": f"{r[0]} | {cell}",
                                   "loc": b["loc"], "kind": "table", "period_given": True,
                                   "unit_given": unit_given or unit in ("USD", "ratio"), "precision": precision})
        self.ctx.bb.setdefault("claims", []).extend(claims)
        self.log("table_claims", n=len(claims))
        return claims


# ======================================================================================
class ClaimExtractorAgent(Agent):
    NAME = "ClaimExtractorAgent"
    LAYER = "L3 Report verification"
    MISSION = ("Extract numeric claims from prose (value, growth, margin), direction statements (X rose/fell in FY) and "
               "valuation parameters (price, target, upside, rating, WACC, terminal growth, TV share).")
    INPUTS = ["document text blocks"]
    OUTPUTS = ["text claims", "direction statements", "valuation parameters"]
    CROSS_CHECKS = ["Each % growth claim recomputed from its implied base", "Numbers without a metric alias recorded as unlabeled",
                    "Second pass with LLM extractor when enabled; disagreements re-read"]

    def run(self) -> list[dict]:
        doc = self.ctx.bb["document"]
        claims, directions, unlabeled = [], [], []
        val: dict = {}
        for b in doc["blocks"]:
            if b["type"] != "text":
                continue
            text = b["text"]
            self._valuation(text, b["loc"], val)
            prev = (None, "")  # period carried from the previous sentence in this block
            for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
                periods = [(m.start(), m.end(), _fy(m.group(1) or m.group(3)), (m.group(2) or "").upper(),
                            bool(BASE_PREP_RE.search(sent[max(0, m.start() - 10):m.start()])))
                           for m in TEXT_PERIOD_RE.finditer(sent)]
                alias_pos = [(m.start(), m.end(), met) for a, met in ALIASES for m in re.finditer(r"\b" + re.escape(a) + r"\b", sent, re.I)]
                alias_pos.sort()

                def metric_near(pos):
                    # an alias binds to the FIRST number after it: skip if another number sits in between
                    before = [x for x in alias_pos if x[1] <= pos and pos - x[1] <= 70
                              and not re.search(r"\d", TEXT_PERIOD_RE.sub("", sent[x[1]:pos]))]
                    if before:
                        return max(before, key=lambda x: x[1])
                    after = [x for x in alias_pos if x[0] >= pos and x[0] - pos <= 25]
                    return after[0] if after else None

                def period_for(start, end):
                    m = re.match(r"\s*(?:in|for|during)\s+(?:FY\s?'?(\d{2}|20\d{2})\s?([AE])?|fiscal(?: year)? (20\d{2}))", sent[end:], re.I)
                    if m:
                        return _fy(m.group(1) or m.group(3)), (m.group(2) or "").upper()
                    before = [p for p in periods if p[1] <= start and not p[4]]
                    if before:
                        p = max(before, key=lambda x: x[1])
                        return p[2], p[3]
                    # a later period in this sentence binds unless a comparison or a new clause sits in between
                    # ("$33.4bn, lifting DSO to 31 days from 26 days in FY22": FY22 belongs to the DSO comparison)
                    after = [p for p in periods if p[0] >= end and not p[4]
                             and not re.search(r"\b(from|vs\.?|versus|than|compared|against|over|while|whereas|but)\b|;",
                                               sent[end:p[0]], re.I)]
                    if after:
                        return after[0][2], after[0][3]
                    return prev if prev[0] else (None, "")  # ... then the period carried from the previous one

                def basis_of(alias, start):
                    local = sent[max(0, (alias[0] if alias else start) - 30):start]
                    if re.search(r"consensus", sent[max(0, start - 25):start], re.I):
                        return "consensus"
                    return "adjusted" if ADJ_RE.search(local) else "reported"

                def add(met, value, m, prec, unit_given=True, alias=None):
                    fy, ae = period_for(m.start(), m.end())
                    claims.append({"metric": met, "fy": fy, "ae": ae, "value": value, "raw": m.group(0), "loc": b["loc"],
                                   "kind": "text", "period_given": fy is not None, "unit_given": unit_given, "precision": prec,
                                   "basis": basis_of(alias, m.start()), "sentence": sent[:220]})

                # hypotheticals ("could cut EPS by $0.25") are not claims of fact: checked per clause, not per sentence
                for m in MONEY_RE.finditer(sent):
                    if is_hypothetical_at(sent, m.start()):
                        continue
                    al = metric_near(m.start())
                    v = _num(m.group(1))
                    mult = {"trillion": 1e6, "tn": 1e6, "billion": 1e3, "bn": 1e3, "b": 1e3, "million": 1, "mn": 1, "m": 1}.get((m.group(2) or "").lower())
                    if al is None or v is None:
                        continue
                    unit = METRICS[al[2]]["unit"]
                    if unit == "USD_m":
                        if mult is None:
                            continue  # "$225" next to revenue is not a revenue figure
                        add(al[2], v * mult, m, 0.5 * 10 ** (-_decimals(m.group(1))) * mult, alias=al)
                    elif unit == "USD" and mult is None:  # "$10.2bn" is never a per-share figure
                        add(al[2], v, m, 0.5 * 10 ** (-_decimals(m.group(1))), alias=al)
                for m in PCT_RE.finditer(sent):
                    if is_hypothetical_at(sent, m.start()):
                        continue
                    pre = sent[max(0, m.start() - 30):m.start()].lower()
                    al = metric_near(m.start())
                    v = _num(m.group(0))
                    if al is None or v is None:
                        continue
                    prec = 0.5 * 10 ** (-_decimals(m.group(1))) / 100
                    direction = "up" if re.search(UP_WORDS, pre) else "down" if re.search(DOWN_WORDS, pre) else None
                    if direction and al[2] in ("revenue", "eps_diluted"):
                        add("revenue_growth" if al[2] == "revenue" else "eps_growth", v if direction == "up" else -v, m, prec, alias=al)
                    elif METRICS[al[2]]["unit"] == "ratio":
                        add(al[2], v, m, prec, alias=al)
                # bare large numbers with a metric but no unit/currency -> unlabeled
                for m in re.finditer(r"(?<![\$\d.,])(\d{1,3}(?:,\d{3})+)(?![\d%]|\s?(?:bn|billion|m\b|million))", sent):
                    al = metric_near(m.start())
                    if al and not is_hypothetical_at(sent, m.start()):
                        fy, _ = period_for(m.start(), m.end())
                        unlabeled.append({"metric": al[2], "fy": fy, "raw": m.group(0), "loc": b["loc"], "sentence": sent[:200]})
                        add(al[2], _num(m.group(1)), m, 0.5, unit_given=False, alias=al)
                # direction statements without numbers (for logic checks)
                for a_start, a_end, met in [a for a in alias_pos if not is_hypothetical_at(sent, a[0])]:
                    tail = sent[a_end:a_end + 40].lower()
                    d = "up" if re.match(r"\s*(\w+\s){0,2}" + UP_WORDS, tail) else "down" if re.match(r"\s*(\w+\s){0,2}" + DOWN_WORDS, tail) else None
                    if d:
                        fy, _ = period_for(a_start, a_end)
                        cause = re.search(r"\b(due to|driven by|because of|as a result of|reflecting)\b(.*)", sent[a_end:], re.I)
                        directions.append({"metric": met, "fy": fy, "direction": d, "sentence": sent[:260], "loc": b["loc"],
                                           "cause": cause.group(2).strip()[:160] if cause else None})
                own = [p for p in periods if not p[4]]
                if own:
                    prev = (own[-1][2], own[-1][3])
        self.ctx.bb.setdefault("claims", []).extend(claims)
        self.ctx.bb["directions"] = directions
        self.ctx.bb["unlabeled_numbers"] = unlabeled
        self.ctx.bb["valuation_params"] = val
        self.log("text_claims", n=len(claims), directions=len(directions), unlabeled=len(unlabeled), valuation=list(val))
        return claims

    def _valuation(self, text: str, loc: str, val: dict) -> None:
        t = text
        pats = {
            "price_target": r"(?:price target|target price|PT)[:\s]+(?:of\s|is\s|to\s)?\$\s?(\d[\d,.]*)",
            "current_price": r"(?:current price|share price|last price|closing price|priced at)[:\s]+(?:of\s)?\$\s?(\d[\d,.]*)",
            "upside": r"(?:implied\s)?(?:upside|downside)[:\s]+(?:of\s)?(\d[\d.]*)\s?%|(\d[\d.]*)\s?%\s(?:implied\s)?(?:upside|downside)",
            "wacc": r"WACC\s(?:of\s)?(\d[\d.]*)\s?%",
            "terminal_growth": r"terminal (?:growth|growth rate)\s(?:rate\s)?(?:of\s)?(\d[\d.]*)\s?%",
            "tv_share": r"terminal value (?:accounts for|represents|is)\s(?:about\s|roughly\s)?(\d[\d.]*)\s?%",
            "rating": r"\b(?:rating[:\s]+|we (?:initiate|rate)[^.]{0,40}?\bwith an?\s|reiterate\s(?:our\s)?)(Buy|Overweight|Outperform|Hold|Neutral|Equal[- ]weight|Sell|Underweight|Underperform)\b",
            "price_date": r"(?:as of|priced (?:at|as of) (?:the )?close(?: on)?|price as of)\s([A-Z][a-z]+ \d{1,2},? \d{4}|\d{4}-\d{2}-\d{2})",
        }
        for k, p in pats.items():
            if k in val:
                continue
            m = re.search(p, t, re.I)
            if m:
                g = next(x for x in m.groups() if x)
                val[k] = {"value": g if k in ("rating", "price_date") else float(g.replace(",", "").rstrip(".")),
                          "loc": loc, "raw": m.group(0)}
        m = re.search(r"Buy[^.]{0,30}?(?:>|greater than|more than|above)\s?(\d+)\s?%", t, re.I)
        if m and "buy_threshold" not in val:
            val["buy_threshold"] = {"value": float(m.group(1)) / 100, "loc": loc, "raw": m.group(0)}


# ======================================================================================
class LabelerAgent(Agent):
    NAME = "LabelerAgent"
    LAYER = "L3 Report verification"
    MISSION = "Classify every claim (historical / estimate / market / guidance / consensus) and score label completeness."
    INPUTS = ["claims", "last actual fiscal year from golden record"]
    OUTPUTS = ["claims with claim_type", "label-completeness stats"]
    CROSS_CHECKS = ["'E' columns or FY > last reported FY are estimates (never 'verified')",
                    "A claim labeled 'A' for a year not yet reported is itself an error",
                    "Ambiguous period -> unlabeled (no guessing)"]

    def run(self) -> list[dict]:
        last = self.ctx.bb["last_actual_fy"]
        claims = self.ctx.bb.get("claims", [])
        for c in claims:
            s = (c.get("sentence") or "").lower()
            if c.get("basis") in ("adjusted", "consensus"):
                c["claim_type"] = c["basis"]
            elif c["fy"] is None:
                c["claim_type"] = "unlabeled"
            elif c["ae"] == "E" or c["fy"] > last:
                c["claim_type"] = "guidance" if re.search(r"\b(guid\w*|outlook)\b[^.]{0,30}$", s[:s.find(c["raw"].lower())] if c["raw"].lower() in s else "") else "estimate"
            else:
                c["claim_type"] = "historical"
            if c["ae"] == "A" and c["fy"] and c["fy"] > last:
                c["label_error"] = f"FY{c['fy']} marked actual but last reported FY is {last}"
        stats = {t: sum(c["claim_type"] == t for c in claims) for t in {c["claim_type"] for c in claims}}
        self.ctx.bb["label_stats"] = stats
        self.log("labeled", **stats)
        return claims


# ======================================================================================
class VerifierAgent(Agent):
    NAME = "VerifierAgent"
    LAYER = "L3 Report verification"
    MISSION = ("Check every historical claim against the golden record (never the report's own math), recompute derived "
               "figures, verify market/valuation arithmetic, and produce the Data Accuracy score weighted by materiality.")
    INPUTS = ["labeled claims", "golden record", "market data", "valuation parameters"]
    OUTPUTS = ["claim-by-claim verification table", "accuracy findings", "Data Accuracy score (0-100)"]
    CROSS_CHECKS = ["Tolerance = max(metric tolerance, displayed precision)",
                    "Label-error test: value equals another metric/year in the golden record",
                    "Upside = target / price - 1 recomputed", "Price checked vs vendor close on/before report date",
                    "Unverifiable share >20% caps score at 70; headline/valuation material error caps at 50"]
    PENALTY = {"correct": 0.0, "rounding": 0.1, "label_error": 0.5, "minor": 0.6, "material": 1.0, "unverifiable": 0.3}

    def run(self) -> dict:
        gr = self.ctx.bb["golden_record"]
        md = self.ctx.bb.get("market", {})
        rows, findings = [], []
        seen = set()
        for c in self.ctx.bb.get("claims", []):
            if c["claim_type"] != "historical":
                continue
            sig = (c["metric"], c["fy"], round(c["value"], 6), c["loc"], c["kind"])
            if sig in seen:
                continue
            seen.add(sig)
            g = gr.get((c["metric"], c["fy"]))
            mat = METRICS[c["metric"]]["materiality"]
            if g is None:
                grade, truth, note = "unverifiable", None, "no benchmark value"
            else:
                truth = g["value"]
                unit = METRICS[c["metric"]]["unit"]
                tol_ok = within_tol(unit, truth, c["value"]) or abs(truth - c["value"]) <= c["precision"] + 1e-9
                if tol_ok:
                    grade, note = "correct", ""
                elif abs(truth - c["value"]) <= 2 * c["precision"]:
                    grade, note = "rounding", "rounded beyond displayed precision"
                else:
                    other = self._label_match(c, gr)
                    if unit == "ratio":  # margins/growth graded in percentage points
                        pp = abs(truth - c["value"])
                        minor_ok, note_txt = pp <= 0.005, f"off by {pp * 100:.1f}pp"
                    else:
                        rel = abs(truth - c["value"]) / max(abs(truth), 1e-9)
                        minor_ok, note_txt = rel <= 0.05, f"off by {rel:.1%}"
                    if other:
                        grade, note = "label_error", f"value equals {other}"
                    elif minor_ok:
                        grade, note = "minor", note_txt
                    else:
                        grade, note = "material", note_txt
            rows.append({**{k: c[k] for k in ("metric", "fy", "value", "raw", "loc", "kind")}, "benchmark": truth,
                         "grade": grade, "note": note, "materiality": mat,
                         "benchmark_status": g["status"] if g else None})
        # adjusted (non-GAAP) claims: verified against the QoE agent's adjusted figures, never against GAAP
        adj = self.ctx.bb.get("qoe", {}).get("adjusted", {})
        last = self.ctx.bb["last_actual_fy"]
        for c in self.ctx.bb.get("claims", []):
            if c.get("claim_type") != "adjusted" or c["fy"] != last or not adj.get("eps_ex_one_off"):
                continue
            prev_eps = gr.get(("eps_diluted", last - 1), {}).get("value")
            bench = {"eps_diluted": adj["eps_ex_one_off"],
                     "eps_growth": adj["eps_ex_one_off"] / prev_eps - 1 if prev_eps else None}.get(c["metric"])
            if bench is None:
                continue
            tol = max(c["precision"], 0.01 if c["metric"] == "eps_diluted" else 0.005)
            grade = "correct" if abs(bench - c["value"]) <= tol + 1e-9 else "minor" if abs(bench - c["value"]) <= 3 * tol else "material"
            rows.append({**{k: c[k] for k in ("metric", "fy", "value", "raw", "loc", "kind")}, "benchmark": bench, "grade": grade,
                         "note": "adjusted basis: ex one-off (QoE agent)", "materiality": METRICS[c["metric"]]["materiality"]})
        # market + valuation arithmetic
        vp = self.ctx.bb.get("valuation_params", {})
        if "current_price" in vp and md.get("price"):
            p, t = vp["current_price"]["value"], md["price"]
            grade = "correct" if abs(p - t) / t <= 0.01 else "minor" if abs(p - t) / t <= 0.05 else "material"
            rows.append({"metric": "share_price", "fy": None, "value": p, "raw": vp["current_price"]["raw"], "loc": vp["current_price"]["loc"],
                         "kind": "text", "benchmark": t, "grade": grade, "note": f"vendor close {md['price_date']} (MOCK)", "materiality": 3})
        if {"price_target", "current_price", "upside"} <= vp.keys():
            implied = vp["price_target"]["value"] / vp["current_price"]["value"] - 1
            stated = vp["upside"]["value"] / 100
            grade = "correct" if abs(implied - stated) <= 0.006 else "minor" if abs(implied - stated) <= 0.02 else "material"
            rows.append({"metric": "implied_upside", "fy": None, "value": stated, "raw": vp["upside"]["raw"], "loc": vp["upside"]["loc"],
                         "kind": "text", "benchmark": implied, "grade": grade,
                         "note": f"target {vp['price_target']['value']} / price {vp['current_price']['value']} - 1 = {implied:.1%}", "materiality": 3})
        score, uncapped, caps = self.score_rows(rows)
        den = sum(r["materiality"] for r in rows) or 1
        for r in rows:
            if r["grade"] in ("correct",):
                continue
            ded = 100 * r["materiality"] * self.PENALTY[r["grade"]] / den
            sev = {"rounding": "minor", "unverifiable": "minor", "minor": "minor", "label_error": "major", "material": "major"}[r["grade"]]
            if r["grade"] == "material" and r["materiality"] >= 3:
                sev = "critical"
            bench = r["benchmark"]
            fy = f" FY{r['fy']}" if r["fy"] else ""
            findings.append(self.finding(
                dimension="accuracy", severity=sev, location=r["loc"], deduction=round(ded, 2),
                message=f"{r['metric']}{fy}: report says {self._fmt(r['metric'], r['value'])}, benchmark {self._fmt(r['metric'], bench)} ({r['grade']}; {r['note']})",
                evidence=r["raw"],
                fix=self._fix(r)))
        out = {"rows": rows, "score": round(score, 1), "score_uncapped": round(uncapped, 1), "caps": caps, "findings": findings}
        self.ctx.bb["verification"] = out
        self.log("verified", claims=len(rows), score=out["score"], grades={g: sum(r["grade"] == g for r in rows) for g in self.PENALTY})
        return out

    @classmethod
    def score_rows(cls, rows: list[dict], weight=None) -> tuple[float, float, list[str]]:
        """Materiality-weighted accuracy score plus caps. `weight(row)` scales a row's penalty (RedTeam halves
        rows whose benchmark is UNRESOLVED); returns (score, uncapped score, caps applied)."""
        weight = weight or (lambda r: 1.0)
        num = sum(r["materiality"] * cls.PENALTY[r["grade"]] * weight(r) for r in rows)
        den = sum(r["materiality"] for r in rows) or 1
        score = uncapped = 100 * (1 - num / den)
        caps = []
        unverifiable = sum(r["grade"] == "unverifiable" for r in rows) / max(len(rows), 1)
        if unverifiable > 0.2 and score > 70:
            score = 70.0
            caps.append("unverifiable share > 20%: cap 70")
        has_eps_val_error = any(r["grade"] == "material" and r["materiality"] >= 3
                                and r["metric"] in ("implied_upside", "eps_diluted") for r in rows)
        if has_eps_val_error and score > 50:
            score = 50.0
            caps.append("material error in EPS / valuation input: cap 50")
        return score, uncapped, caps

    @staticmethod
    def _fmt(metric, v):
        if v is None:
            return "n/a"
        u = METRICS.get(metric, {}).get("unit", "ratio" if metric == "implied_upside" else "USD")
        if metric == "implied_upside" or u == "ratio":
            return f"{v:.1%}"
        if u == "USD_m":
            return f"${v:,.0f}m"
        return f"{v:,.2f}"

    def _label_match(self, c, gr):
        unit = METRICS[c["metric"]]["unit"]
        for (m, fy), g in gr.items():
            if (m, fy) == (c["metric"], c["fy"]) or METRICS[m]["unit"] != unit:
                continue
            if (fy == c["fy"] or m == c["metric"]) and within_tol(unit, g["value"], c["value"]):
                return f"{m} FY{fy}"
        return None

    def _fix(self, r):
        if r["metric"] == "implied_upside":
            return "Recompute upside from the stated target and price; make rating consistent with the corrected upside."
        if r["grade"] == "label_error":
            return f"Relabel or replace the figure: it is {r['note'].replace('value equals ', '')}, not {r['metric']}."
        if r["metric"] in ("revenue_growth", "eps_growth", "gross_margin", "operating_margin", "net_margin"):
            return "Recompute the derived ratio from reported figures and state the formula."
        return "Tie the figure to the 10-K and cite the source/page."


# ======================================================================================
class InternalConsistencyAgent(Agent):
    NAME = "InternalConsistencyAgent"
    LAYER = "L3 Report verification"
    MISSION = "Check the report against itself: same metric/period quoted differently, table arithmetic (incl. forecasts), text vs table."
    INPUTS = ["claims"]
    OUTPUTS = ["consistency findings"]
    CROSS_CHECKS = ["Same (metric, FY) must agree within displayed precision", "Gross profit = revenue - COGS in every column",
                    "Margins/growth in tables = computed from the table's own rows", "EBITDA >= EBIT; FCF <= CFO"]

    def run(self) -> list[dict]:
        claims = [c for c in self.ctx.bb.get("claims", []) if c["fy"] and c.get("unit_given", True)
                  and c.get("basis", "reported") == "reported"]
        findings = []
        by = {}
        for c in claims:
            by.setdefault((c["metric"], c["fy"]), []).append(c)
        for (m, fy), cs in by.items():
            vals = cs[0]
            for other in cs[1:]:
                tol = max(vals["precision"], other["precision"]) * 1.01
                if abs(vals["value"] - other["value"]) > tol and not within_tol(METRICS[m]["unit"], vals["value"], other["value"]):
                    findings.append(self.finding(dimension="clarity", severity="major", deduction=6,
                                                 location=f"{vals['loc']} vs {other['loc']}",
                                                 message=f"{m} FY{fy} quoted as {vals['raw']} and {other['raw']}",
                                                 evidence=f"{vals.get('sentence', vals['raw'])[:120]} || {other.get('sentence', other['raw'])[:120]}",
                                                 fix="Use one number per metric/period throughout; tie text to the summary table."))
                    break
        tab = {(c["metric"], c["fy"]): c for c in claims if c["kind"] == "table"}
        for fy in sorted({k[1] for k in tab}):
            def t(m):
                c = tab.get((m, fy))
                return c["value"] if c else None
            rev, gp, cogs, oi, ni = t("revenue"), t("gross_profit"), t("cogs"), t("operating_income"), t("net_income")
            if rev and gp and cogs and abs(rev - cogs - gp) / rev > 0.002:
                findings.append(self._arith(fy, "revenue - COGS != gross profit", tab.get(("gross_profit", fy))))
            for mm, num in (("gross_margin", gp), ("operating_margin", oi), ("net_margin", ni)):
                stated = t(mm)
                if stated is not None and num and rev and abs(stated - num / rev) > 0.0015:
                    findings.append(self._arith(fy, f"{mm} {stated:.1%} but table rows imply {num / rev:.1%}", tab.get((mm, fy))))
            fcf, cfo, ebitda = t("fcf"), t("cfo"), t("ebitda")
            if fcf and cfo and fcf > cfo * 1.001:
                findings.append(self._arith(fy, "FCF exceeds operating cash flow", tab.get(("fcf", fy))))
            if ebitda and oi and ebitda < oi:
                findings.append(self._arith(fy, "EBITDA below EBIT", tab.get(("ebitda", fy))))
            g, r0 = t("revenue_growth"), tab.get(("revenue", fy - 1))
            if g is not None and rev and r0 and abs(g - (rev / r0["value"] - 1)) > 0.0015:
                findings.append(self._arith(fy, f"revenue growth {g:.1%} but table implies {rev / r0['value'] - 1:.1%}", tab.get(("revenue_growth", fy))))
        # text growth claims vs the report's own table (skip if already reported as a direct conflict)
        reported = {f.message.split(" quoted as")[0] for f in findings}
        for c in self.ctx.bb.get("claims", []):
            if c["kind"] == "text" and c["metric"] == "revenue_growth" and c["fy"] and f"revenue_growth FY{c['fy']}" not in reported:
                a, b = tab.get(("revenue", c["fy"] - 1)), tab.get(("revenue", c["fy"]))
                if a and b and abs((b["value"] / a["value"] - 1) - c["value"]) > 0.006:
                    findings.append(self.finding(dimension="clarity", severity="major", deduction=6, location=c["loc"],
                                                 message=f"Text says revenue growth FY{c['fy']} {c['value']:.1%}; own table implies {b['value'] / a['value'] - 1:.1%}",
                                                 evidence=c.get("sentence", "")[:200], fix="Recompute growth from the table and correct the text."))
        self.ctx.bb["consistency_findings"] = findings
        self.log("consistency", findings=len(findings))
        return findings

    def _arith(self, fy, msg, c):
        return self.finding(dimension="clarity", severity="major", deduction=5, location=(c or {}).get("loc", "table"),
                            message=f"Table arithmetic FY{fy}: {msg}", evidence=(c or {}).get("raw", ""),
                            fix="Fix the model output or the table row so the rows add up.")


# ======================================================================================
class ClarityAgent(Agent):
    NAME = "ClarityAgent"
    LAYER = "L3 Report verification"
    MISSION = "Score how clearly the report presents data (labels, GAAP vs non-GAAP, sources, conflicts, tables, definitions, fiscal calendar)."
    INPUTS = ["document", "claims", "consistency findings"]
    OUTPUTS = ["Data Clarity score (0-100)", "clarity findings"]
    CROSS_CHECKS = ["Every rubric item is a measured count, not an opinion", "Conflicts come from InternalConsistencyAgent only"]

    def run(self) -> dict:
        doc = self.ctx.bb["document"]
        text = doc["raw_text"]
        low = text.lower()
        claims = self.ctx.bb.get("claims", [])
        f: list = []
        # 1 labels (25)
        lab_ok = [c for c in claims if c["period_given"] and c["unit_given"]]
        share = len(lab_ok) / max(len(claims), 1)
        s1 = 25 * share
        for u in self.ctx.bb.get("unlabeled_numbers", [])[:5]:
            f.append(self.finding(dimension="clarity", severity="minor", deduction=3, location=u["loc"],
                                  message=f"Number '{u['raw']}' for {u['metric']} has no unit/currency" + ("" if u["fy"] else " or period"),
                                  evidence=u["sentence"][:160], fix="State unit, currency and fiscal period, e.g. '$134.7bn (FY24A)'."))
        nolab = [c for c in claims if not c["period_given"] and c["unit_given"]]
        for c in nolab[:3]:
            f.append(self.finding(dimension="clarity", severity="minor", deduction=2, location=c["loc"],
                                  message=f"{c['metric']} figure {c['raw']} has no fiscal period", evidence=c.get("sentence", "")[:160],
                                  fix="Add the fiscal period (FY/Q, A or E) next to every figure."))
        # 2 GAAP vs non-GAAP (20)
        s2 = 20
        uses_adj = re.search(r"\b(adjusted|non-gaap|ebitda|core eps|underlying)\b", low)
        if uses_adj and not re.search(r"reconcil", low):
            s2 -= 10
            f.append(self.finding(dimension="clarity", severity="major", deduction=10, location="report",
                                  message="Uses EBITDA/adjusted metrics without a GAAP reconciliation",
                                  fix="Add a GAAP-to-adjusted reconciliation table."))
        if not re.search(r"\bgaap\b|\bifrs\b|as reported", low):
            s2 -= 6
            f.append(self.finding(dimension="clarity", severity="minor", deduction=6, location="report",
                                  message="Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated",
                                  fix="State that EPS is GAAP diluted (or define the adjustment)."))
        # 3 sources + price date (15)
        s3 = 15
        blocks = doc["blocks"]
        unsourced = [b["loc"] for i, b in enumerate(blocks) if b["type"] == "table" and len(b["rows"]) >= 2
                     and not any(x["type"] == "text" and re.match(r"\s*sources?:", x["text"], re.I) for x in blocks[i + 1:i + 3])]
        if unsourced:
            s3 -= 8
            f.append(self.finding(dimension="clarity", severity="minor", deduction=8, location=", ".join(unsourced),
                                  message=f"{len(unsourced)} table(s) without a 'Source:' line",
                                  fix="Add a source line (company filings / estimates) under every table and chart."))
        if "price_date" not in self.ctx.bb.get("valuation_params", {}):
            s3 -= 7
            f.append(self.finding(dimension="clarity", severity="minor", deduction=7, location="page 1",
                                  message="Share price is quoted without a pricing date", fix="Add 'Priced as of <date> close'."))
        # 4 conflicts (15)
        conf = self.ctx.bb.get("consistency_findings", [])
        s4 = max(0, 15 - 5 * len(conf))
        # 5 table readability (10)
        s5 = 10
        for b in doc["blocks"]:
            if b["type"] == "table" and b["rows"]:
                if not any(PERIOD_RE.match(c or "") for c in b["rows"][0]):
                    continue
                decs = {}
                for r in b["rows"][1:]:
                    ds = {_decimals(c) for c in r[1:] if _num(c or "") is not None}
                    if len(ds) > 1:
                        decs[r[0]] = ds
                if decs:
                    s5 -= 3
                    f.append(self.finding(dimension="clarity", severity="minor", deduction=3, location=b["loc"],
                                          message=f"Inconsistent decimals in rows: {', '.join(list(decs)[:3])}",
                                          fix="Use consistent decimals per row."))
                    break
        # 6 definitions (10)
        s6 = 10
        if re.search(r"\b(ebitda|free cash flow|fcf)\b", low) and not re.search(r"(ebitda|free cash flow|fcf)[^.]{0,40}(defined as|is calculated as|=)|we define (ebitda|free cash flow|fcf)", low):
            s6 -= 10
            f.append(self.finding(dimension="clarity", severity="minor", deduction=10, location="report",
                                  message="EBITDA / FCF used without definitions", fix="Define EBITDA and FCF (e.g. FCF = CFO - capex)."))
        # 7 fiscal calendar (5)
        s7 = 5 if re.search(r"fiscal year end|year[- ]end(?:s|ing)? (?:in )?(?:late )?(?:january|february|march|april|may|june|july|august|september|october|november|december)|fy ends", low) else 0
        if not s7:
            f.append(self.finding(dimension="clarity", severity="minor", deduction=5, location="report",
                                  message="Fiscal calendar not stated (fiscal year end / 52-53 week convention)",
                                  fix="State the fiscal year end (e.g. 'FY ends last Saturday of September')."))
        score = s1 + s2 + s3 + s4 + s5 + s6 + s7
        f += conf
        # label-completeness deduction only for findings already listed; fold rest into score
        out = {"score": round(score, 1), "components": {"labels": round(s1, 1), "gaap_vs_adjusted": s2, "sources_price_date": s3,
                                                         "no_conflicts": s4, "tables": s5, "definitions": s6, "fiscal_calendar": s7},
               "findings": f}
        self.ctx.bb["clarity"] = out
        self.log("clarity", score=out["score"], components=out["components"])
        return out
