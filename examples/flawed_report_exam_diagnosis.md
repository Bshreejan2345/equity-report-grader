# Diagnosis: what went wrong, where, and how to fix it

- **Report:** `dummy_AAPL_initiation.pdf`  
- **Mode:** presentation-only exam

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

## Root causes in detail

### 1. Narrative figures do not match the numbers (about 8.8 points)

**Why it matters:** The text quotes figures that differ from the tables or the filings, so arguments built on them are wrong even where the model is right.

**How to fix it:**
1. Make these corrections: p1: '$385.3bn' should match the table (383,285) for revenue FY2023; p1: '4%' should match the table (2.0%) for revenue_growth FY2024; p1: '32.9%' should match the table (31.5%) for operating_margin FY2024; p1: '$118.3bn' should match the table (108,807) for fcf FY2024.
2. Generate every narrative number from the model or the summary table (one source of truth).
3. Before publishing, tie each number in the text to a table row or filing line.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 4 argument(s) cite figures that contradict the report's own tables | p1 vs p1 | revenue FY2023 quoted as Revenue \| 383,285 and $385.3bn; revenue_growth FY2024 quoted as Revenue growth \| 2.0% and 4%; operating_margin FY | the report's own table vs its text (p1 vs p1) | +4.0 |
| 4 figure(s) differ between narrative and tables | p1 vs p1 | revenue FY2023 quoted as Revenue \| 383,285 and $385.3bn | report text (WritingClarityAgent rules) | +1.8 |
| revenue FY2023 quoted as Revenue \| 383,285 and $385.3bn | p1 vs p1 | Revenue \| 383,285 \|\| Revenue was $385.3bn in FY23 before returning to growth. | the report's own table vs its text (p1 vs p1) | +0.8 |
| revenue_growth FY2024 quoted as Revenue growth \| 2.0% and 4% | p1 vs p1 | Revenue growth \| 2.0% \|\| Revenue grew 4% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24. | the report's own table vs its text (p1 vs p1) | +0.8 |
| operating_margin FY2024 quoted as Operating margin \| 31.5% and 32.9% | p1 vs p1 | Operating margin \| 31.5% \|\| Operating margin reached 32.9% in FY24. | the report's own table vs its text (p1 vs p1) | +0.8 |
| fcf FY2024 quoted as Free cash flow \| 108,807 and $118.3bn | p1 vs p1 | Free cash flow \| 108,807 \|\| Free cash flow of $118.3bn in FY24 funds buybacks and dividends. | the report's own table vs its text (p1 vs p1) | +0.8 |

### 2. Data presentation and copy-editing (about 8.6 points)

**Why it matters:** Undefined metrics, missing units and sources, and typos make figures hard to trust or reuse.

**How to fix it:**
1. Define every non-GAAP metric and reconcile it to GAAP.
2. Give every figure a unit, currency and period, and every table a source line.
3. Run a copy-edit pass.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 2 grammar/spelling issue(s) | report | repeated word 'the the'; 'it's services' should be 'its' | report text (WritingClarityAgent rules) | +1.8 |
| Uses EBITDA/adjusted metrics without a GAAP reconciliation | report |  | report text (ClarityAgent rules) | +1.2 |
| EBITDA / FCF used without definitions | report |  | report text (ClarityAgent rules) | +1.2 |
| 2 number-formatting issue(s) (missing units, inconsistent decimals) | report | 134,661 | report text (WritingClarityAgent rules) | +1.2 |
| 1 table(s) without a 'Source:' line | p2 |  | report text (ClarityAgent rules) | +1.0 |
| Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated | report |  | report text (ClarityAgent rules) | +0.8 |
| Fiscal calendar not stated (fiscal year end / 52-53 week convention) | report |  | report text (ClarityAgent rules) | +0.6 |
| Number '134,661' for ebitda has no unit/currency or period | p1 | EBITDA of 134,661 underscores the cash generation of the franchise. | report text (ClarityAgent rules) | +0.4 |
| Inconsistent decimals in rows: Diluted EPS | p1 |  | report text (ClarityAgent rules) | +0.4 |

### 3. One-sided: risks and the bear case are missing (about 7.8 points)

**Why it matters:** A reader cannot judge the call without knowing what would make it wrong and what that would cost.

**How to fix it:**
1. List 3-5 specific risks, each with its EPS or price-target impact.
2. Add a bear case with its value and probability, including failure of the core thesis driver.
3. Address every earnings-quality flag in the text.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Risk section lists only 1 risk(s) in 5 words | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +1.5 |
| No bear/downside case | report |  | report text (RiskBalanceAgent rules) | +1.2 |
| Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +1.2 |
| Risks are not quantified | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +1.0 |
| Risks are not linked to the price target | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +0.8 |
| Failure of the core thesis driver is not listed as a risk | risk section | thesis drivers: ai, upgrade cycle | report text (RiskBalanceAgent rules) | +0.8 |
| Only 2/22 sentences acknowledge risks or negatives (one-sided) | report |  | report text (RiskBalanceAgent rules) | +0.8 |
| One-sided: almost no counter-arguments or conditions that would invalidate the thesis | report | 1 of 22 narrative sentences carry a counterpoint | report text (ToneObjectivityAgent rules) | +0.5 |

### 4. The valuation does not support the price target (about 5.8 points)

**Why it matters:** The price target is the report's conclusion. If it cannot be rebuilt from the report's own inputs, the rating rests on an unchecked number.

**How to fix it:**
1. Make these corrections: p1: upside '18.0%' should be 15.6% (target $260 / price $225.00 - 1).
2. Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target.
3. Recompute the upside as target / price - 1 and check the rating against your own rating bands.
4. Keep terminal growth at or below long-run nominal GDP (about 3%) and below WACC; add a WACC x growth sensitivity grid.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p2 | EV 2,910 + net cash 50 (bn) / 15,417m shares | the report's own valuation inputs, recomputed | +1.9 |
| Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% | p1 | Implied upside: 18% | the report's own valuation inputs, recomputed | +1.5 |
| Terminal growth 4.0% above long-run nominal GDP (~3%) | p2 | terminal growth rate of 4.0% | the report's own valuation inputs, recomputed | +1.1 |
| Terminal value is 78% of EV - target is mostly a perpetuity assumption | p2 | Terminal value accounts for 78% | the report's own valuation inputs, recomputed | +0.8 |
| No valuation sensitivity (WACC x terminal growth) | valuation |  | the report's own valuation inputs, recomputed | +0.6 |

### 5. Structure and flow (about 4.8 points)

**Why it matters:** The reader should get the conclusion first and see each point built up in order.

**How to fix it:**
1. Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures.
2. Develop each key takeaway in the body and link paragraphs with transitions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Paragraphs do not connect: few transitions between ideas | body | 0 of 11 paragraphs open with a link to the previous idea | report text (StructureFlowAgent rules) | +1.6 |
| Choppy narrative: paragraphs read as disconnected one-liners | p1 | 11 paragraphs, 23 words on average | report text (WritingClarityAgent rules) | +1.5 |
| 1 key takeaway(s) are never developed in the body | key takeaways | EPS declined to $6.08 in FY24 due to weaker demand in Greater China. | report text (StructureFlowAgent rules) | +1.0 |
| 1 sentence(s) jump back to an earlier year mid-paragraph | p1 | Revenue was $385.3bn in FY23 before returning to growth. | report text (WritingClarityAgent rules) | +0.8 |

### 6. Opinions are asserted without evidence (about 4.0 points)

**Why it matters:** Claims without a number, source or data point are opinions; the reader has to take them on trust.

**How to fix it:**
1. Attach a number, source or data point to each opinion, or cut it.
2. Cite a source for every statistic and superlative.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 0 unsourced statistic(s) and 2 unsupported superlative(s) | p1 | We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12. | report text (ArgumentLogicAgent rules) | +2.0 |
| 1 of 5 opinion statements have no supporting evidence nearby | p1 | Apple's services franchise is unstoppable and we believe margins will keep expanding. | report text (ArgumentLogicAgent rules) | +1.6 |
| Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 | EBITDA of 134,661 underscores the cash generation of the franchise. | report text (ToneObjectivityAgent rules) | +0.4 |

### 7. Forecasts are not anchored to the company's history (about 3.7 points)

**Why it matters:** Forecasts that break from the track record need a quantified reason; otherwise the target inherits an unsupported step-change.

**How to fix it:**
1. Show the base rate (3-year growth and peak margins) next to each forecast.
2. Bridge every step-change: units x price by segment, mix and cost drivers for margins.
3. Add bull / base / bear cases and disclose the tax-rate and share-count assumptions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1 | Gross margin \| 48.5% | the report's own historical (A) columns vs its estimate (E) columns | +0.9 |
| Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1 | Operating margin \| 33.0% | the report's own historical (A) columns vs its estimate (E) columns | +0.9 |
| Single-point forecasts only: no bull/base/bear range | report |  | the report's own historical (A) columns vs its estimate (E) columns | +0.8 |
| Key model assumptions (tax rate, share count / buybacks) not disclosed | report | no forecast tax-rate and/or share-count assumption found | the report's own historical (A) columns vs its estimate (E) columns | +0.6 |
| FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) | p1 | Revenue \| 426,228 | the report's own historical (A) columns vs its estimate (E) columns | +0.5 |

### 8. Required disclosures are missing (about 1.4 points)

**Why it matters:** Without the standard disclosures the report cannot be distributed.

**How to fix it:**
1. Add the missing disclosure sections from the compliance checklist.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Missing: analyst certification | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.4 |
| Missing: conflicts of interest / holdings | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.3 |
| Missing: named analyst / contact | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.2 |
| Missing: investment-banking / compensation disclosure | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.2 |
| Missing: distribution of ratings | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: price / rating history | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: valuation-method and risks-to-target statement | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |

### 9. Promotional tone (about 1.0 points)

**Why it matters:** Absolute or promotional language signals advocacy rather than analysis and undermines credibility.

**How to fix it:**
1. Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...').

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Promotional/absolute language: no-brainer, unstoppable | p1 | In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25. | report text (ToneObjectivityAgent rules) | +0.6 |
| Headline states a forecast/opinion as fact | title | Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting | report text (ToneObjectivityAgent rules) | +0.2 |
| 1 forecast statement(s) written as certainty ('will ...') | p1 | In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25. | report text (ToneObjectivityAgent rules) | +0.1 |

## Argument chain in detail

**1. Headline and thesis: WEAK** (Is the call stated up front, as a view?)
- Thesis: "We initiate coverage of Apple with a Buy rating and a price target of $260."
- Headline states a forecast/opinion as fact (title). Quote: "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting". Fix: Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle').

**2. Thesis -> supporting points: WEAK** (Is each thesis point developed, in a sensible order?)
- Choppy narrative: paragraphs read as disconnected one-liners (p1). Quote: "11 paragraphs, 23 words on average". Fix: Build each paragraph around one argument: claim, evidence, implication.
- Paragraphs do not connect: few transitions between ideas (body). Quote: "0 of 11 paragraphs open with a link to the previous idea". Fix: Open paragraphs with a link ('As a result…', 'However…', 'This matters because…').
- 1 key takeaway(s) are never developed in the body (key takeaways). Quote: "EPS declined to $6.08 in FY24 due to weaker demand in Greater China.". Fix: Give every summary point its own supporting paragraph later in the report.

**3. Points -> evidence: WEAK** (Is each point backed by a number, source or data point?)
- Rhetoric in place of analysis: underscores, deserves a premium, franchise (p1). Quote: "EBITDA of 134,661 underscores the cash generation of the franchise.". Fix: Replace adjectives with the number that supports them.
- 0 unsourced statistic(s) and 2 unsupported superlative(s) (p1). Quote: "We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12.". Fix: Cite a source (filing page, survey, data provider) for every statistic and comparative claim.
- 1 of 5 opinion statements have no supporting evidence nearby (p1). Quote: "Apple's services franchise is unstoppable and we believe margins will keep expanding.". Fix: Attach a number, source or data point to each opinion, or cut it.

**4. Evidence -> numbers: BREAKS** (Are the figures the argument uses correct and consistent?)
- 4 argument(s) cite figures that contradict the report's own tables (p1 vs p1). Quote: "revenue FY2023 quoted as Revenue | 383,285 and $385.3bn; revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4%; operating_margin FY2024 quoted as Operati". Fix: Make every narrative figure match the tables before building the argument on it.
- revenue FY2023 quoted as Revenue | 383,285 and $385.3bn (p1 vs p1). Quote: "Revenue | 383,285 || Revenue was $385.3bn in FY23 before returning to growth.". Fix: Use one number per metric/period throughout; tie text to the summary table.
- revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4% (p1 vs p1). Quote: "Revenue growth | 2.0% || Revenue grew 4% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24.". Fix: Use one number per metric/period throughout; tie text to the summary table.

**5. Numbers -> forecast: BREAKS** (Do the forecasts follow from the history?)
- Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1). Quote: "Gross margin | 48.5%". Fix: Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak.
- Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% (p1). Quote: "Operating margin | 33.0%". Fix: Justify the margin step-up with a mix/cost bridge or show a scenario where operating margin stays at peak.
- Single-point forecasts only: no bull/base/bear range (report). Fix: Add bull/base/bear cases with probabilities and the price target under each.

**6. Forecast -> valuation: BREAKS** (Does the valuation follow from the forecasts and sound assumptions?)
- DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p2). Quote: "EV 2,910 + net cash 50 (bn) / 15,417m shares". Fix: Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target.
- Terminal growth 4.0% above long-run nominal GDP (~3%) (p2). Quote: "terminal growth rate of 4.0%". Fix: Use 2-3% terminal growth or justify a higher perpetual rate.
- Terminal value is 78% of EV - target is mostly a perpetuity assumption (p2). Quote: "Terminal value accounts for 78%". Fix: Extend the explicit forecast period or cross-check with multiples.

**7. Valuation -> target, upside, rating: BREAKS** (Do target, price, upside and rating agree?)
- Stated upside 18.0% but target $260 / price $225.00 - 1 = 15.6% (p1). Quote: "Implied upside: 18%". Fix: Recompute the upside from the stated target and price.

**8. Counter-case: BREAKS** (Does the report say what would make it wrong?)
- Risk section lists only 1 risk(s) in 5 words (risk section). Quote: "Risks include competition and regulation.". Fix: List 3-5 specific risks with their EPS/price-target impact.
- One-sided: almost no counter-arguments or conditions that would invalidate the thesis (report). Quote: "1 of 22 narrative sentences carry a counterpoint". Fix: Pair each thesis point with what would prove it wrong.
- No bear/downside case (report). Fix: Add a bear case with its price target and probability.

