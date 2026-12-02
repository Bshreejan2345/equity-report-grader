# Analyst report exam: presentation-only marking

- **Script:** `dummy_AAPL_initiation.pdf`  
- **Mode:** presentation only. The report's numbers are taken as given; nothing is checked against filings or vendors.  
- **Mark: 54.1 / 100: Fail** (grade D)
- Graders: rule-based only (run with --llm to add an LLM panel)

## Conclusion: what went wrong

Score 54.1 / 100 (Fail). The report's call is Buy with a $260 target. The main problem: narrative figures do not match the numbers (6 issue(s), about 8.8 points). Next: data presentation and copy-editing (8.6); one-sided: risks and the bear case are missing (7.8). Most serious single error: DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p2). The argument first breaks at link 4, Evidence -> numbers: 4 argument(s) cite figures that contradict the report's own tables (p1 vs p1). Everything after it inherits the problem, and 4 later link(s) are also weak or broken. Fixing the top 3 cause(s) is worth about +25.2, taking the report to about 79 (Merit).

**Thesis as written:** "We initiate coverage of Apple with a Buy rating and a price target of $260."

### Root causes (ranked by points lost)

| # | Root cause | Points lost | Issues | Where | Checked against | How to fix |
|---|---|---:|---:|---|---|---|
| 1 | Narrative figures do not match the numbers | 8.8 | 6 | p1 vs p1 | the report's own table vs its text (p1 vs p1); report text (WritingClarityAgent rules) | Make these corrections: p1: '$385.3bn' should match the table (383,285) for revenue FY2023; p1: '4%' should match the table (2.0%) for revenue_growth FY2024; p1: '32.9%' should match the table (31.5%) for operating_margin FY2024; p1: '$118.3bn' should match the table (108,807) for fcf FY2024. Generate every narrative number from the model or the summary table (one source of truth). |
| 2 | Data presentation and copy-editing | 8.6 | 9 | p1, p2, report | report text (WritingClarityAgent rules); report text (ClarityAgent rules) | Define every non-GAAP metric and reconcile it to GAAP. Give every figure a unit, currency and period, and every table a source line. |
| 3 | One-sided: risks and the bear case are missing | 7.8 | 8 | report, risk section | report text (RiskBalanceAgent rules); report text (ToneObjectivityAgent rules) | List 3-5 specific risks, each with its EPS or price-target impact. Add a bear case with its value and probability, including failure of the core thesis driver. |
| 4 | The valuation does not support the price target | 5.8 | 5 | p1, p2, valuation | the report's own valuation inputs, recomputed | Make these corrections: p1: upside '18.0%' should be 15.6% (target $260 / price $225.00 - 1). Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target. |
| 5 | Structure and flow | 4.8 | 4 | body, key takeaways, p1 | report text (StructureFlowAgent rules); report text (WritingClarityAgent rules) | Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures. Develop each key takeaway in the body and link paragraphs with transitions. |
| 6 | Opinions are asserted without evidence | 4.0 | 3 | p1 | report text (ArgumentLogicAgent rules); report text (ToneObjectivityAgent rules) | Attach a number, source or data point to each opinion, or cut it. Cite a source for every statistic and superlative. |
| 7 | Forecasts are not anchored to the company's history | 3.7 | 5 | p1, report | the report's own historical (A) columns vs its estimate (E) columns | Show the base rate (3-year growth and peak margins) next to each forecast. Bridge every step-change: units x price by segment, mix and cost drivers for margins. |
| 8 | Required disclosures are missing | 1.4 | 7 | disclosures | report text (ComplianceAgent rules) | Add the missing disclosure sections from the compliance checklist. |
| 9 | Promotional tone | 1.0 | 3 | p1, title | report text (ToneObjectivityAgent rules) | Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...'). |

### Where the logic breaks down (argument chain)

| # | Link | Status | Why | Where |
|---|---|---|---|---|
| 1 | Headline and thesis | WEAK | Headline states a forecast/opinion as fact | title |
| 2 | Thesis -> supporting points | WEAK | Choppy narrative: paragraphs read as disconnected one-liners | p1 |
| 3 | Points -> evidence | WEAK | Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 |
| 4 | Evidence -> numbers | **BREAKS** | 4 argument(s) cite figures that contradict the report's own tables | p1 vs p1 |
| 5 | Numbers -> forecast | **BREAKS** | Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1 |
| 6 | Forecast -> valuation | **BREAKS** | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p2 |
| 7 | Valuation -> target, upside, rating | **BREAKS** | Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% | p1 |
| 8 | Counter-case | **BREAKS** | Risk section lists only 1 risk(s) in 5 words | risk section |

**First break: link 4 (Evidence -> numbers).** 4 argument(s) cite figures that contradict the report's own tables _Quote:_ "revenue FY2023 quoted as Revenue | 383,285 and $385.3bn; revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4%; operating_margin FY2024 quoted as Operating margin | 31.5% and 32.9%" **Fix:** Make every narrative figure match the tables before building the argument on it.

Full diagnosis with every issue, quote and source: `diagnosis.md`.

## 1. Marks by question

| Question | Marks | Out of | Examiner's comment |
|---|---:|---:|---|
| Q1 Structure and logical flow | 17.4 | 20 | Paragraphs do not connect: few transitions between ideas; 1 key takeaway(s) are never developed in the body |
| Q2 Argument quality and use of evidence | 12.4 | 20 | 4 argument(s) cite figures that contradict the report's own tables; 0 unsourced statistic(s) and 2 unsupported superlative(s) |
| Q3 Readability and writing | 8.0 | 15 | 2 grammar/spelling issue(s); 4 figure(s) differ between narrative and tables |
| Q4 Data presentation and internal consistency | 6.4 | 15 | Uses EBITDA/adjusted metrics without a GAAP reconciliation; EBITDA / FCF used without definitions |
| Q5 Forecast and valuation reasoning | 5.5 | 15 | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260; Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% |
| Q6 Balance and risk discussion | 2.7 | 10 | Risk section lists only 1 risk(s) in 5 words; No bear/downside case |
| Q7 Tone and professional standards | 1.8 | 5 | Promotional/absolute language: no-brainer, unstoppable; Missing: analyst certification |
| **Total** | **54.1** | **100** | **Fail** |

Bands: Distinction 85+, Merit 70-84, Pass 55-69, Fail below 55.

| Dimension | Score (0-100) | Marks weight |
|---|---:|---:|
| structure | 87 | 20 |
| logic | 62.0 | 20 |
| writing | 53 | 15 |
| clarity | 42.6 | 15 |
| forecast | 51 | 7.5 |
| valuation | 22 | 7.5 |
| risk | 27 | 10 |
| tone | 40 | 3 |
| compliance | 30 | 2 |

## 2. Findings by dimension

**clarity** (42.6)
- [minor] Number '134,661' for ebitda has no unit/currency or period (p1). _Evidence:_ "EBITDA of 134,661 underscores the cash generation of the franchise."
- [major] Uses EBITDA/adjusted metrics without a GAAP reconciliation (report).
- [minor] Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated (report).
- [minor] 1 table(s) without a 'Source:' line (p2).
- [minor] Inconsistent decimals in rows: Diluted EPS (p1).
- [minor] EBITDA / FCF used without definitions (report).
- [minor] Fiscal calendar not stated (fiscal year end / 52-53 week convention) (report).
- [major] revenue FY2023 quoted as Revenue | 383,285 and $385.3bn (p1 vs p1). _Evidence:_ "Revenue | 383,285 || Revenue was $385.3bn in FY23 before returning to growth."
- [major] revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4% (p1 vs p1). _Evidence:_ "Revenue growth | 2.0% || Revenue grew 4% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24."
- [major] operating_margin FY2024 quoted as Operating margin | 31.5% and 32.9% (p1 vs p1). _Evidence:_ "Operating margin | 31.5% || Operating margin reached 32.9% in FY24."
- [major] fcf FY2024 quoted as Free cash flow | 108,807 and $118.3bn (p1 vs p1). _Evidence:_ "Free cash flow | 108,807 || Free cash flow of $118.3bn in FY24 funds buybacks and dividends."

**forecast** (51)
- [minor] FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) (p1). _Evidence:_ "Revenue | 426,228"
- [minor] Key model assumptions (tax rate, share count / buybacks) not disclosed (report). _Evidence:_ "no forecast tax-rate and/or share-count assumption found"
- [major] Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1). _Evidence:_ "Gross margin | 48.5%"
- [major] Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% (p1). _Evidence:_ "Operating margin | 33.0%"
- [major] Single-point forecasts only: no bull/base/bear range (report).

**valuation** (22)
- [critical] Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% (p1). _Evidence:_ "Implied upside: 18%"
- [major] Terminal growth 4.0% above long-run nominal GDP (~3%) (p2). _Evidence:_ "terminal growth rate of 4.0%"
- [major] Terminal value is 78% of EV - target is mostly a perpetuity assumption (p2). _Evidence:_ "Terminal value accounts for 78%"
- [critical] DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p2). _Evidence:_ "EV 2,910 + net cash 50 (bn) / 15,417m shares"
- [minor] No valuation sensitivity (WACC x terminal growth) (valuation).

**logic** (62.0)
- [minor] 1 of 5 opinion statements have no supporting evidence nearby (p1). _Evidence:_ "Apple's services franchise is unstoppable and we believe margins will keep expanding."
- [major] 4 argument(s) cite figures that contradict the report's own tables (p1 vs p1). _Evidence:_ "revenue FY2023 quoted as Revenue | 383,285 and $385.3bn; revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4%; operating_margin FY2024 quoted as Operati"
- [minor] 0 unsourced statistic(s) and 2 unsupported superlative(s) (p1). _Evidence:_ "We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12."

**risk** (27)
- [major] Risk section lists only 1 risk(s) in 5 words (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Risks are not quantified (risk section). _Evidence:_ "Risks include competition and regulation."
- [major] No bear/downside case (report).
- [minor] Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Risks are not linked to the price target (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Failure of the core thesis driver is not listed as a risk (risk section). _Evidence:_ "thesis drivers: ai, upgrade cycle"
- [minor] Only 2/22 sentences acknowledge risks or negatives (one-sided) (report).

**tone** (40)
- [major] Promotional/absolute language: no-brainer, unstoppable (p1). _Evidence:_ "In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25."
- [minor] Rhetoric in place of analysis: underscores, deserves a premium, franchise (p1). _Evidence:_ "EBITDA of 134,661 underscores the cash generation of the franchise."
- [minor] Headline states a forecast/opinion as fact (title). _Evidence:_ "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting"
- [minor] 1 forecast statement(s) written as certainty ('will ...') (p1). _Evidence:_ "In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25."
- [major] One-sided: almost no counter-arguments or conditions that would invalidate the thesis (report). _Evidence:_ "1 of 22 narrative sentences carry a counterpoint"

**writing** (53)
- [major] 2 grammar/spelling issue(s) (report). _Evidence:_ "repeated word 'the the'; 'it's services' should be 'its'"
- [major] 4 figure(s) differ between narrative and tables (p1 vs p1). _Evidence:_ "revenue FY2023 quoted as Revenue | 383,285 and $385.3bn"
- [minor] 2 number-formatting issue(s) (missing units, inconsistent decimals) (report). _Evidence:_ "134,661"
- [minor] Choppy narrative: paragraphs read as disconnected one-liners (p1). _Evidence:_ "11 paragraphs, 23 words on average"
- [minor] 1 sentence(s) jump back to an earlier year mid-paragraph (p1). _Evidence:_ "Revenue was $385.3bn in FY23 before returning to growth."

**compliance** (30)
- [major] Missing: analyst certification (disclosures). _Evidence:_ "not found in disclosures"
- [major] Missing: conflicts of interest / holdings (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: distribution of ratings (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: named analyst / contact (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: investment-banking / compensation disclosure (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: price / rating history (disclosures). _Evidence:_ "not found in disclosures"
- [minor] Missing: valuation-method and risks-to-target statement (disclosures). _Evidence:_ "not found in disclosures"

**structure** (87)
- [minor] Paragraphs do not connect: few transitions between ideas (body). _Evidence:_ "0 of 11 paragraphs open with a link to the previous idea"
- [minor] 1 key takeaway(s) are never developed in the body (key takeaways). _Evidence:_ "EPS declined to $6.08 in FY24 due to weaker demand in Greater China."


## 3. Assurance

- Red team: no adjustments
- Run health: numeric coverage 76%, LLM panel off
- No external data was read in this mode (see audit_log.jsonl)

## 4. What could be improved

Fixing the P1 items is worth about **+19.2 marks** (about 73.3 / Merit).

| # | Priority | Dimension | Est. uplift | Effort | Issue | Where | Fix |
|---|---|---|---:|---|---|---|---|
| 1 | P1 | logic | +4.0 | medium | 4 argument(s) cite figures that contradict the report's own tables | p1 vs p1 | Make every narrative figure match the tables before building the argument on it. |
| 2 | P1 | logic | +2.0 | medium | 0 unsourced statistic(s) and 2 unsupported superlative(s) | p1 | Cite a source (filing page, survey, data provider) for every statistic and comparative claim. |
| 3 | P1 | valuation | +1.9 | medium | DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p2 | Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target. |
| 4 | P1 | writing | +1.8 | low | 2 grammar/spelling issue(s) | report | Run a copy-edit pass before publishing. |
| 5 | P1 | writing | +1.8 | low | 4 figure(s) differ between narrative and tables | p1 vs p1 | Generate narrative numbers from the model/table so they cannot drift. |
| 6 | P1 | logic | +1.6 | medium | 1 of 5 opinion statements have no supporting evidence nearby | p1 | Attach a number, source or data point to each opinion, or cut it. |
| 7 | P1 | structure | +1.6 | medium | Paragraphs do not connect: few transitions between ideas | body | Open paragraphs with a link ('As a result…', 'However…', 'This matters because…'). |
| 8 | P1 | valuation | +1.5 | medium | Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% | p1 | Recompute the upside from the stated target and price. |
| 9 | P1 | risk | +1.5 | medium | Risk section lists only 1 risk(s) in 5 words | risk section | List 3-5 specific risks with their EPS/price-target impact. |
| 10 | P1 | writing | +1.5 | low | Choppy narrative: paragraphs read as disconnected one-liners | p1 | Build each paragraph around one argument: claim, evidence, implication. |
| 11 | P2 | clarity | +1.2 | low | Uses EBITDA/adjusted metrics without a GAAP reconciliation | report | Add a GAAP-to-adjusted reconciliation table. |
| 12 | P2 | clarity | +1.2 | low | EBITDA / FCF used without definitions | report | Define EBITDA and FCF (e.g. FCF = CFO - capex). |
| 13 | P2 | risk | +1.2 | medium | No bear/downside case | report | Add a bear case with its price target and probability. |
| 14 | P2 | risk | +1.2 | medium | Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple | risk section | Cover each standard risk category or say why it does not apply. |
| 15 | P2 | writing | +1.2 | low | 2 number-formatting issue(s) (missing units, inconsistent decimals) | report | One number style throughout: units, currency and decimals on every figure. |
| 16 | P2 | valuation | +1.1 | medium | Terminal growth 4.0% above long-run nominal GDP (~3%) | p2 | Use 2-3% terminal growth or justify a higher perpetual rate. |
| 17 | P2 | clarity | +1.0 | low | 1 table(s) without a 'Source:' line | p2 | Add a source line (company filings / estimates) under every table and chart. |
| 18 | P2 | risk | +1.0 | medium | Risks are not quantified | risk section | Quantify each risk (e.g. '-10% China units = -$0.25 EPS'). |
| 19 | P2 | structure | +1.0 | medium | 1 key takeaway(s) are never developed in the body | key takeaways | Give every summary point its own supporting paragraph later in the report. |
| 20 | P2 | forecast | +0.9 | high | Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1 | Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak. |
| 21 | P2 | forecast | +0.9 | high | Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1 | Justify the margin step-up with a mix/cost bridge or show a scenario where operating margin stays at peak. |
| 22 | P2 | risk | +0.8 | medium | Risks are not linked to the price target | risk section | State each risk's impact on the $ target (or the bear-case value). |
| 23 | P2 | risk | +0.8 | medium | Failure of the core thesis driver is not listed as a risk | risk section | Add a risk for the thesis not playing out (ai): impact and early warning signs. |
| 24 | P2 | risk | +0.8 | medium | Only 2/22 sentences acknowledge risks or negatives (one-sided) | report | Balance the narrative: give the counter-argument for each thesis point. |
| 25 | P2 | clarity | +0.8 | low | Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated | report | State that EPS is GAAP diluted (or define the adjustment). |
| 26 | P2 | clarity | +0.8 | low | revenue FY2023 quoted as Revenue | 383,285 and $385.3bn | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 27 | P2 | clarity | +0.8 | low | revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4% | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 28 | P2 | clarity | +0.8 | low | operating_margin FY2024 quoted as Operating margin | 31.5% and 32.9% | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 29 | P2 | clarity | +0.8 | low | fcf FY2024 quoted as Free cash flow | 108,807 and $118.3bn | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 30 | P2 | forecast | +0.8 | high | Single-point forecasts only: no bull/base/bear range | report | Add bull/base/bear cases with probabilities and the price target under each. |
| 31 | P2 | valuation | +0.8 | medium | Terminal value is 78% of EV - target is mostly a perpetuity assumption | p2 | Extend the explicit forecast period or cross-check with multiples. |
| 32 | P2 | writing | +0.8 | low | 1 sentence(s) jump back to an earlier year mid-paragraph | p1 | Discuss periods in order (prior year, then current year, then forecasts). |
| 33 | P2 | clarity | +0.6 | low | Fiscal calendar not stated (fiscal year end / 52-53 week convention) | report | State the fiscal year end (e.g. 'FY ends last Saturday of September'). |
| 34 | P2 | forecast | +0.6 | high | Key model assumptions (tax rate, share count / buybacks) not disclosed | report | List the forecast tax rate, share count and buyback assumptions behind EPS. |
| 35 | P2 | valuation | +0.6 | medium | No valuation sensitivity (WACC x terminal growth) | valuation | Add a WACC/terminal-growth sensitivity grid. |
| 36 | P2 | tone | +0.6 | low | Promotional/absolute language: no-brainer, unstoppable | p1 | Replace absolutes with probabilistic, evidence-backed wording. |
| 37 | P2 | forecast | +0.5 | high | FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) | p1 | Bridge the growth: units x price by segment, or show the base rate and why this year differs. |
| 38 | P3 | tone | +0.5 | low | One-sided: almost no counter-arguments or conditions that would invalidate the thesis | report | Pair each thesis point with what would prove it wrong. |
| 39 | P3 | compliance | +0.4 | low | Missing: analyst certification | disclosures | Add the analyst certification section. |
| 40 | P3 | clarity | +0.4 | low | Number '134,661' for ebitda has no unit/currency or period | p1 | State unit, currency and fiscal period, e.g. '$134.7bn (FY24A)'. |
| 41 | P3 | clarity | +0.4 | low | Inconsistent decimals in rows: Diluted EPS | p1 | Use consistent decimals per row. |
| 42 | P3 | tone | +0.4 | low | Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 | Replace adjectives with the number that supports them. |
| 43 | P3 | compliance | +0.3 | low | Missing: conflicts of interest / holdings | disclosures | Add the conflicts of interest / holdings section. |
| 44 | P3 | tone | +0.2 | low | Headline states a forecast/opinion as fact | title | Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle'). |
| 45 | P3 | compliance | +0.2 | low | Missing: named analyst / contact | disclosures | Add the named analyst / contact section. |
| 46 | P3 | compliance | +0.2 | low | Missing: investment-banking / compensation disclosure | disclosures | Add the investment-banking / compensation disclosure section. |
| 47 | P3 | tone | +0.1 | low | 1 forecast statement(s) written as certainty ('will ...') | p1 | Frame forecasts as expectations with conditions ('we expect ... if ...'). |
| 48 | P3 | compliance | +0.1 | low | Missing: distribution of ratings | disclosures | Add the distribution of ratings section. |
| 49 | P3 | compliance | +0.1 | low | Missing: price / rating history | disclosures | Add the price / rating history section. |
| 50 | P3 | compliance | +0.1 | low | Missing: valuation-method and risks-to-target statement | disclosures | Add the valuation-method and risks-to-target statement section. |

**Quick wins (low effort):** Run a copy-edit pass before publishing. (+1.8); Generate narrative numbers from the model/table so they cannot drift. (+1.8); Build each paragraph around one argument: claim, evidence, implication. (+1.5); Add a GAAP-to-adjusted reconciliation table. (+1.2); Define EBITDA and FCF (e.g. FCF = CFO - capex). (+1.2); One number style throughout: units, currency and decimals on every figure. (+1.2)

**What is already working:** structure
