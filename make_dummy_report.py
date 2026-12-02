"""Build a DUMMY equity research report (PDF + DOCX) for the dry run.

Figures come from Apple's public SEC filings (FY2022-FY2024 10-Ks). The firm, analyst and narrative are
fictional and written for testing. Errors are planted on purpose (see PLANTED_ERRORS) so the grader can be
checked against a known answer key.
"""
from __future__ import annotations

import json
import os

TITLE = "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting"
FIRM = "Example Capital Research (FICTIONAL firm - dummy report generated for testing, not investment research)"

HEADER = ("Rating: Buy | Price target: $260 | Current price: $225.00 (priced at the close on November 15, 2024) | "
          "Implied upside: 18% | Published November 18, 2024")

SECTIONS = [
    ("Key takeaways", [
        "We initiate coverage of Apple with a Buy rating and a price target of $260. In our view the AI-driven iPhone "
        "upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25.",
        "Revenue grew 4% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24.",
        "EPS declined to $6.08 in FY24 due to weaker demand in Greater China.",
        "Apple's services franchise is unstoppable and we believe margins will keep expanding.",
    ]),
    ("Investment thesis", [
        "We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12. We think the stock "
        "deserves a premium multiple. Services should continue to compound at double digits, supported by more than "
        "1bn paid subscriptions.",
        "Apple continues to grow it's services revenue and the the installed base keeps expanding. Free cash flow of "
        "$118.3bn in FY24 funds buybacks and dividends.",
        "Operating margin reached 32.9% in FY24. Revenue was $385.3bn in FY23 before returning to growth.",
        "EBITDA of 134,661 underscores the cash generation of the franchise. Net cash stood at $50.0bn at the end of FY24.",
    ]),
    ("Financial summary", [
        "Table 1: Key financials (USD m, except per share)",
    ]),
    ("Valuation", [
        "Our $260 price target is based on a DCF using a WACC of 8.5% and a terminal growth rate of 4.0%. Terminal "
        "value accounts for 78% of enterprise value. Our target implies 33x FY25E EPS, below the current multiple.",
        "Table 2: DCF summary (USD bn)",
    ]),
    ("Key risks", [
        "Risks include competition and regulation.",
    ]),
    ("Rating definitions", [
        "Buy: expected total return greater than 15% over 12 months. Hold: expected total return between -5% and 15%. "
        "Sell: expected total return below -5%.",
    ]),
    ("Disclosures", [
        "This report is for informational purposes only and is not investment advice. Example Capital Research is a "
        "fictional firm; this document was generated to test an automated report-grading system.",
    ]),
]

TABLE1 = [
    ["(USD m, except per share)", "FY22A", "FY23A", "FY24A", "FY25E", "FY26E"],
    ["Revenue", "394,328", "383,285", "391,035", "426,228", "460,326"],
    ["Revenue growth", "7.8%", "-2.8%", "2.0%", "9.0%", "8.0%"],
    ["Gross profit", "170,782", "169,148", "180,683", "206,721", "225,560"],
    ["Gross margin", "43.3%", "44.1%", "46.2%", "48.5%", "49.0%"],
    ["Operating income", "119,437", "114,301", "123,216", "140,655", "154,209"],
    ["Operating margin", "30.3%", "29.8%", "31.5%", "33.0%", "33.5%"],
    ["Net income", "99,803", "96,995", "93,736", "117,600", "129,300"],
    ["Diluted EPS", "6.11", "6.13", "6.08", "7.8", "8.70"],
    ["Free cash flow", "111,443", "99,584", "108,807", "124,000", "135,000"],
    ["Net cash", "49,040", "51,011", "50,021", "60,000", "70,000"],
]
SOURCE1 = "Source: Company filings (10-K), Example Capital Research estimates."

TABLE2 = [
    ["DCF item", "Value"],
    ["PV of FCF FY25E-FY29E", "640"],
    ["PV of terminal value", "2,270"],
    ["Enterprise value", "2,910"],
    ["Net cash", "50"],
    ["Equity value per share ($)", "260"],
]

PLANTED_ERRORS = [
    "Upside stated 18%; $260/$225 - 1 = 15.6% (valuation arithmetic, critical)",
    "Revenue growth FY24 stated 4%; actual 2.0% (derived-metric error; also contradicts own table)",
    "EPS decline attributed to China demand; filing shows a one-time $10.2bn State Aid tax charge (causal misattribution)",
    "FCF FY24 stated $118.3bn; that is operating cash flow - FCF is $108.8bn (label error; conflicts with table)",
    "Operating margin FY24 stated 32.9%; actual 31.5%",
    "Revenue FY23 stated $385.3bn in text vs $383,285m in table and filing (minor misstatement + internal conflict)",
    "EBITDA '134,661' has no unit or period (clarity)",
    "Promotional language: 'no-brainer', 'unstoppable'",
    "FY25E revenue growth 9% vs 5-yr max ~33% (FY21) but ~2% CAGR since FY22; gross margin 48.5% vs 46.2% peak",
    "Terminal growth 4.0% > nominal GDP; terminal value 78% of EV; no sensitivity; no bull/bear cases",
    "Risk section one line, unquantified; one-off tax charge (QoE) never mentioned",
    "Grammar: 'it's services', 'the the'; inconsistent decimals in EPS row (7.8 vs 8.70)",
    "Missing: analyst certification, conflicts of interest, distribution of ratings, fiscal-year-end note, GAAP basis, "
    "EBITDA/FCF definitions, source line under Table 2",
]


# ---------------------------------------------------------------------------------------------
# CONTROL: the same report with every planted error fixed. A well-calibrated grader must score it high.
# ---------------------------------------------------------------------------------------------
CLEAN_HEADER = ("Rating: Buy | Price target: $260 | Current price: $225.00 (priced at the close on November 15, 2024) | "
                "Implied upside: 15.6% | Published November 18, 2024")
CLEAN_SECTIONS = [
    ("Key takeaways", [
        "We initiate coverage of Apple with a Buy rating and a price target of $260, based on a DCF cross-checked with "
        "a 33x FY25E P/E. We expect revenue growth of 9% in FY25E, driven by iPhone units up 6% and services up 13%.",
        "Revenue grew 2.0% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24.",
        "GAAP diluted EPS declined to $6.08 in FY24 due to a one-time tax charge of $10.2bn related to the EU State Aid "
        "decision. Excluding the charge, EPS was $6.75, up 10% on FY23.",
        "Services reached 26% of revenue in FY24 and we expect margins to rise as mix shifts, with each 1pp of services mix "
        "adding about 0.4pp of gross margin.",
    ]),
    ("Investment thesis", [
        "We believe Apple Intelligence can lift iPhone units by 6% in FY25E, as 75% of the installed base is on devices "
        "older than the iPhone 15 Pro. Services grew 13% in FY24 and we model 13% again, supported by more than 1bn "
        "paid subscriptions.",
        "Apple continues to grow its services revenue and the installed base keeps expanding. Free cash flow of "
        "$108.8bn in FY24 (operating cash flow of $118.3bn less capex of $9.4bn) funds buybacks and dividends.",
        "Operating margin reached 31.5% in FY24. Revenue was $383.3bn in FY23 before returning to growth.",
        "EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise. Net cash stood at $50.0bn at the "
        "end of FY24. We define EBITDA as operating income plus depreciation and amortization, and FCF as operating "
        "cash flow minus capex. All figures are US GAAP as reported; Apple's fiscal year ends on the last Saturday of September.",
        "GAAP-to-adjusted EPS reconciliation for FY24: GAAP diluted EPS $6.08 plus the one-time tax charge of $0.66 per "
        "share equals adjusted EPS of $6.75. Receivables rose to $33.4bn, lifting DSO to 31 days from 26 days in FY22, "
        "which we monitor as a working capital risk.",
        "Our FY25E EPS of $7.80 is 5% above consensus of $7.40 because we expect a stronger upgrade cycle than consensus.",
    ]),
    ("Financial summary", ["Table 1: Key financials (USD m, except per share)"]),
    ("Valuation", [
        "Our $260 price target is based on a DCF using a WACC of 8.5% and a terminal growth rate of 2.5%. Terminal "
        "value accounts for 65% of enterprise value. Our target implies 33x FY25E EPS, below the current multiple.",
        "Bull case: $300 (25% probability) if units grow 10%. Bear case: $190 (20% probability) if China units fall 15% "
        "and services growth slows to 8%.",
        "Table 2: DCF summary (USD bn)",
        "Table 3: Price target sensitivity to WACC and terminal growth ($ per share)",
    ]),
    ("Key risks", [
        "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25.",
        "Regulation: App Store fee changes in the EU and US could reduce services revenue by up to $5bn a year.",
        "Competition in premium Android devices could slow the upgrade cycle and lower units by 3%.",
        "Supply chain concentration: a disruption in Asian assembly could defer up to $10bn of revenue in a quarter.",
    ]),
    ("Rating definitions", [
        "Buy: expected total return greater than 15% over 12 months. Hold: expected total return between -5% and 15%. "
        "Sell: expected total return below -5%. Distribution of ratings: Buy 55%, Hold 38%, Sell 7%.",
    ]),
    ("Analyst certification", [
        "The analyst certifies that the views expressed in this report accurately reflect personal views about the "
        "subject securities. Conflicts of interest: the firm does not hold a position in the securities of the issuer.",
    ]),
    ("Disclosures", SECTIONS[-1][1]),
]
TABLE1_CLEAN = [r[:] for r in TABLE1]
TABLE1_CLEAN[8] = ["Diluted EPS", "6.11", "6.13", "6.08", "7.80", "8.70"]
TABLE2_CLEAN = [["DCF item", "Value"], ["PV of FCF FY25E-FY29E", "1,020"], ["PV of terminal value", "1,890"],
                ["Enterprise value", "2,910"], ["Net cash", "50"], ["Equity value per share ($)", "260"]]
TABLE3 = [["WACC / terminal growth", "2.0%", "2.5%", "3.0%"], ["8.0%", "268", "281", "296"],
          ["8.5%", "247", "260", "273"], ["9.0%", "230", "241", "252"]]
SOURCE2 = "Source: Example Capital Research estimates."

VARIANTS = {
    "dummy_AAPL_initiation": {"header": HEADER, "sections": SECTIONS,
                              "tables": {"Financial summary": [(TABLE1, SOURCE1)], "Valuation": [(TABLE2, None)]}},
    "dummy_AAPL_initiation_corrected": {"header": CLEAN_HEADER, "sections": CLEAN_SECTIONS,
                                        "tables": {"Financial summary": [(TABLE1_CLEAN, SOURCE1)],
                                                   "Valuation": [(TABLE2_CLEAN, SOURCE2), (TABLE3, SOURCE2)]}},
}


def build_pdf(path: str, v: dict) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=10, leading=13, spaceAfter=8)
    h = ParagraphStyle("h", parent=ss["Heading2"], fontSize=13, leading=16, spaceBefore=10, spaceAfter=6)
    title = ParagraphStyle("t", parent=ss["Title"], fontSize=15, leading=19)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=10, textColor=colors.grey)
    story = [Paragraph(TITLE, title), Paragraph(FIRM, small), Paragraph(v["header"], body), Spacer(1, 4)]

    def table(rows):
        t = Table(rows, hAlign="LEFT")
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 9),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("ALIGN", (1, 1), (-1, -1), "RIGHT")]))
        return t
    for head, paras in v["sections"]:
        if head == "Valuation":
            story.append(PageBreak())
        story.append(Paragraph(head, h))
        for p in paras:
            story.append(Paragraph(p, body))
        for rows, src in v["tables"].get(head, []):
            story += [table(rows), Spacer(1, 4)]
            if src:
                story.append(Paragraph(src, small))
    SimpleDocTemplate(path, pagesize=LETTER, title=TITLE, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54).build(story)


def build_docx(path: str, v: dict) -> None:
    import docx
    d = docx.Document()
    d.add_heading(TITLE, level=1)
    d.add_paragraph(FIRM)
    d.add_paragraph(v["header"])
    for head, paras in v["sections"]:
        d.add_heading(head, level=2)
        for p in paras:
            d.add_paragraph(p)
        for rows, src in v["tables"].get(head, []):
            t = d.add_table(rows=len(rows), cols=len(rows[0]))
            t.style = "Table Grid"
            for r, row in enumerate(rows):
                for c, val in enumerate(row):
                    t.cell(r, c).text = val
            if src:
                d.add_paragraph(src)
    d.save(path)


if __name__ == "__main__":
    os.makedirs("reports", exist_ok=True)
    for name, v in VARIANTS.items():
        build_pdf(f"reports/{name}.pdf", v)
        build_docx(f"reports/{name}.docx", v)
    with open("reports/dummy_AAPL_answer_key.json", "w", encoding="utf-8") as f:
        json.dump({"planted_errors": PLANTED_ERRORS}, f, indent=1)
    print("wrote reports/*.pdf, *.docx and answer key")
