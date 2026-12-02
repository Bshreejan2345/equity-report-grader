# Analyst report exam: presentation-only marking

- **Script:** `dummy_AAPL_initiation_corrected.pdf`  
- **Mode:** presentation only. The report's numbers are taken as given; nothing is checked against filings or vendors.  
- **Mark: 88.3 / 100: Distinction** (grade A)
- Graders: rule-based only (run with --llm to add an LLM panel)

## Conclusion: what went wrong

Score 88.3 / 100 (Distinction). The report's call is Buy with a $260 target. The main problem: structure and flow (2 issue(s), about 3.1 points). Next: forecasts are not anchored to the company's history (2.9); the valuation does not support the price target (1.9). Most serious single error: DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p3). The argument first breaks at link 6, Forecast -> valuation: DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p3). Everything after it inherits the problem, and 1 later link(s) are also weak or broken. Fixing the top 3 cause(s) is worth about +7.9, taking the report to about 96 (Distinction).

**Thesis as written:** "We initiate coverage of Apple with a Buy rating and a price target of $260, based on a DCF cross-checked with a 33x FY25E P/E."

### Root causes (ranked by points lost)

| # | Root cause | Points lost | Issues | Where | Checked against | How to fix |
|---|---|---:|---:|---|---|---|
| 1 | Structure and flow | 3.1 | 2 | body, p1 | report text (StructureFlowAgent rules); report text (WritingClarityAgent rules) | Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures. Develop each key takeaway in the body and link paragraphs with transitions. |
| 2 | Forecasts are not anchored to the company's history | 2.9 | 5 | forecast, p1-p2, report | the report's own historical (A) columns vs its estimate (E) columns | Show the base rate (3-year growth and peak margins) next to each forecast. Bridge every step-change: units x price by segment, mix and cost drivers for margins. |
| 3 | The valuation does not support the price target | 1.9 | 1 | p3 | the report's own valuation inputs, recomputed | Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target. Recompute the upside as target / price - 1 and check the rating against your own rating bands. |
| 4 | One-sided: risks and the bear case are missing | 1.2 | 2 | risk section | report text (RiskBalanceAgent rules) | List 3-5 specific risks, each with its EPS or price-target impact. Add a bear case with its value and probability, including failure of the core thesis driver. |
| 5 | Narrative figures do not match the numbers | 0.8 | 1 | p1 | report text (WritingClarityAgent rules) | Generate every narrative number from the model or the summary table (one source of truth). Before publishing, tie each number in the text to a table row or filing line. |
| 6 | Data presentation and copy-editing | 0.8 | 1 | p3 | report text (WritingClarityAgent rules) | Define every non-GAAP metric and reconcile it to GAAP. Give every figure a unit, currency and period, and every table a source line. |
| 7 | Required disclosures are missing | 0.6 | 4 | disclosures | report text (ComplianceAgent rules) | Add the missing disclosure sections from the compliance checklist. |
| 8 | Opinions are asserted without evidence | 0.2 | 1 | p1 | report text (ToneObjectivityAgent rules) | Attach a number, source or data point to each opinion, or cut it. Cite a source for every statistic and superlative. |
| 9 | Promotional tone | 0.2 | 1 | title | report text (ToneObjectivityAgent rules) | Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...'). |

### Where the logic breaks down (argument chain)

| # | Link | Status | Why | Where |
|---|---|---|---|---|
| 1 | Headline and thesis | WEAK | Headline states a forecast/opinion as fact | title |
| 2 | Thesis -> supporting points | WEAK | Paragraphs do not connect: few transitions between ideas | body |
| 3 | Points -> evidence | WEAK | Rhetoric in place of analysis: underscores, franchise | p1 |
| 4 | Evidence -> numbers | holds | no issues found |  |
| 5 | Numbers -> forecast | WEAK | Key model assumptions (tax rate, share count / buybacks) not disclosed | report |
| 6 | Forecast -> valuation | **BREAKS** | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p3 |
| 7 | Valuation -> target, upside, rating | holds | no issues found |  |
| 8 | Counter-case | WEAK | Risks are not linked to the price target | risk section |

**First break: link 6 (Forecast -> valuation).** DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 _Quote:_ "EV 2,910 + net cash 50 (bn) / 15,417m shares" **Fix:** Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target.

Full diagnosis with every issue, quote and source: `diagnosis.md`.

## 1. Marks by question

| Question | Marks | Out of | Examiner's comment |
|---|---:|---:|---|
| Q1 Structure and logical flow | 18.4 | 20 | Paragraphs do not connect: few transitions between ideas |
| Q2 Argument quality and use of evidence | 20.0 | 20 | Strong answer: no deductions. |
| Q3 Readability and writing | 12.0 | 15 | 2 sentence(s) jump back to an earlier year mid-paragraph; Arithmetic does not foot: 6.08 + 0.66 = 6.74, not 6.75 |
| Q4 Data presentation and internal consistency | 15.0 | 15 | Strong answer: no deductions. |
| Q5 Forecast and valuation reasoning | 10.2 | 15 | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260; Key model assumptions (tax rate, share count / buybacks) not disclosed |
| Q6 Balance and risk discussion | 8.8 | 10 | Risks are not linked to the price target; Risk categories not covered: valuation / multiple |
| Q7 Tone and professional standards | 3.9 | 5 | Missing: named analyst / contact; Missing: investment-banking / compensation disclosure |
| **Total** | **88.3** | **100** | **Distinction** |

Bands: Distinction 85+, Merit 70-84, Pass 55-69, Fail below 55.

| Dimension | Score (0-100) | Marks weight |
|---|---:|---:|
| structure | 92 | 20 |
| logic | 100 | 20 |
| writing | 80 | 15 |
| clarity | 100.0 | 15 |
| forecast | 61 | 7.5 |
| valuation | 75 | 7.5 |
| risk | 88 | 10 |
| tone | 84 | 3 |
| compliance | 70 | 2 |

## 2. Findings by dimension

**forecast** (61)
- [minor] FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) (p1-p2). _Evidence:_ "Revenue | 426,228"
- [minor] Key model assumptions (tax rate, share count / buybacks) not disclosed (report). _Evidence:_ "no forecast tax-rate and/or share-count assumption found"
- [minor] Divergence from consensus is explained circularly (no evidence behind the 'because') (forecast). _Evidence:_ "Our FY25E EPS of $7.80 is 5% above consensus of $7.40 because we expect a stronger upgrade cycle than consensus."
- [minor] Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1-p2). _Evidence:_ "Gross margin | 48.5%"
- [minor] Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% (p1-p2). _Evidence:_ "Operating margin | 33.0%"

**valuation** (75)
- [critical] DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p3). _Evidence:_ "EV 2,910 + net cash 50 (bn) / 15,417m shares"

**risk** (88)
- [minor] Risk categories not covered: valuation / multiple (risk section). _Evidence:_ "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in"
- [minor] Risks are not linked to the price target (risk section). _Evidence:_ "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in"

**tone** (84)
- [minor] Rhetoric in place of analysis: underscores, franchise (p1). _Evidence:_ "EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise."
- [minor] Headline states a forecast/opinion as fact (title). _Evidence:_ "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting"

**writing** (80)
- [minor] 2 sentence(s) jump back to an earlier year mid-paragraph (p1). _Evidence:_ "Revenue was $383.3bn in FY23 before returning to growth."
- [minor] Arithmetic does not foot: 6.08 + 0.66 = 6.74, not 6.75 (p1). _Evidence:_ "GAAP-to-adjusted EPS reconciliation for FY24: GAAP diluted EPS $6.08 plus the one-time tax charge of $0.66 per share equals adjusted EPS of $6.75."
- [minor] Table captions stacked: a caption is not directly above its table (p3). _Evidence:_ "Table 2: DCF summary (USD bn) | Table 3: Price target sensitivity to WACC and terminal growt"

**compliance** (70)
- [minor] Missing: named analyst / contact (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: investment-banking / compensation disclosure (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: price / rating history (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: valuation-method and risks-to-target statement (disclosures). _Evidence:_ "not found in disclosures"

**structure** (92)
- [minor] Paragraphs do not connect: few transitions between ideas (body). _Evidence:_ "0 of 17 paragraphs open with a link to the previous idea"


## 3. Assurance

- Red team: no adjustments
- Run health: numeric coverage 63%, LLM panel off
- No external data was read in this mode (see audit_log.jsonl)

## 4. What could be improved

Fixing the P1 items is worth about **+5.0 marks** (about 93.3 / Distinction).

| # | Priority | Dimension | Est. uplift | Effort | Issue | Where | Fix |
|---|---|---|---:|---|---|---|---|
| 1 | P1 | valuation | +1.9 | medium | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p3 | Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target. |
| 2 | P1 | structure | +1.6 | medium | Paragraphs do not connect: few transitions between ideas | body | Open paragraphs with a link ('As a result…', 'However…', 'This matters because…'). |
| 3 | P1 | writing | +1.5 | low | 2 sentence(s) jump back to an earlier year mid-paragraph | p1 | Discuss periods in order (prior year, then current year, then forecasts). |
| 4 | P2 | risk | +0.8 | medium | Risks are not linked to the price target | risk section | State each risk's impact on the $ target (or the bear-case value). |
| 5 | P2 | writing | +0.8 | low | Arithmetic does not foot: 6.08 + 0.66 = 6.74, not 6.75 | p1 | Make the figures foot or note that totals differ due to rounding. |
| 6 | P2 | writing | +0.8 | low | Table captions stacked: a caption is not directly above its table | p3 | Place each caption immediately above its own table. |
| 7 | P2 | forecast | +0.6 | high | Key model assumptions (tax rate, share count / buybacks) not disclosed | report | List the forecast tax rate, share count and buyback assumptions behind EPS. |
| 8 | P2 | forecast | +0.6 | high | Divergence from consensus is explained circularly (no evidence behind the 'because') | forecast | Back the variant view with data: surveys, channel checks, sell-through, pricing. |
| 9 | P2 | forecast | +0.6 | high | Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1-p2 | Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak. |
| 10 | P2 | forecast | +0.6 | high | Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1-p2 | Justify the margin step-up with a mix/cost bridge or show a scenario where operating margin stays at peak. |
| 11 | P2 | forecast | +0.5 | high | FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) | p1-p2 | Bridge the growth: units x price by segment, or show the base rate and why this year differs. |
| 12 | P3 | risk | +0.4 | medium | Risk categories not covered: valuation / multiple | risk section | Cover each standard risk category or say why it does not apply. |
| 13 | P3 | tone | +0.2 | low | Rhetoric in place of analysis: underscores, franchise | p1 | Replace adjectives with the number that supports them. |
| 14 | P3 | tone | +0.2 | low | Headline states a forecast/opinion as fact | title | Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle'). |
| 15 | P3 | compliance | +0.2 | low | Missing: named analyst / contact | disclosures | Add the named analyst / contact section. |
| 16 | P3 | compliance | +0.2 | low | Missing: investment-banking / compensation disclosure | disclosures | Add the investment-banking / compensation disclosure section. |
| 17 | P3 | compliance | +0.1 | low | Missing: price / rating history | disclosures | Add the price / rating history section. |
| 18 | P3 | compliance | +0.1 | low | Missing: valuation-method and risks-to-target statement | disclosures | Add the valuation-method and risks-to-target statement section. |

**Quick wins (low effort):** Discuss periods in order (prior year, then current year, then forecasts). (+1.5); Make the figures foot or note that totals differ due to rounding. (+0.8); Place each caption immediately above its own table. (+0.8); Replace adjectives with the number that supports them. (+0.2); Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle'). (+0.2); Add the named analyst / contact section. (+0.2)

**What is already working:** clarity, logic, risk, structure
