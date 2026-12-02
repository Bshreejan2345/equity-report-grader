# Diagnosis: what went wrong, where, and how to fix it

- **Report:** `dummy_AAPL_initiation.pdf`  
- **Mode:** data-verified

Score 37.8 / 100 (grade F). The report's call is Buy with a $260 target. The main problem: the valuation does not support the price target (5 issue(s), about 21.4 points, and it caps the grade). Next: narrative figures do not match the numbers (8.1); one-sided: risks and the bear case are missing (8.1). Most serious single error: implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) (p1). The argument first breaks at link 4, Evidence -> numbers: Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 (p1). Everything after it inherits the problem, and 4 later link(s) are also weak or broken. Fixing the top 3 cause(s) is worth about +37.6, taking the report to about 75.

**Thesis as written:** "We initiate coverage of Apple with a Buy rating and a price target of $260."

### Root causes (ranked by points lost)

| # | Root cause | Points lost | Issues | Where | Checked against | How to fix |
|---|---|---:|---:|---|---|---|
| 1 | The valuation does not support the price target (caps the grade) | 21.4 | 5 | p1, p2, valuation | recomputed from the report's own target and price (price checked against the vendor close, MOCK); the report's own valuation inputs, recomputed | Make these corrections: p1: 'Implied upside: 18%' should be 15.6% (implied_upside). Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target. |
| 2 | Narrative figures do not match the numbers | 8.1 | 10 | p1, p1 vs p1 | claim verification table (each figure vs the SEC filing); report text (InternalConsistencyAgent rules) | Make these corrections: p1: '4%' should be 2.0% (revenue_growth FY2024); p1: '$118.3bn' should be $108,807m (fcf FY2024, value equals cfo FY2024); p1: '32.9%' should be 31.5% (operating_margin FY2024); p1: '$385.3bn' should be $383,285m (revenue FY2023). Generate every narrative number from the model or the summary table (one source of truth). |
| 3 | One-sided: risks and the bear case are missing | 8.1 | 9 | report, risk section | report text (RiskBalanceAgent rules); SEC 10-K accession 0000320193-24-000123, receivables | List 3-5 specific risks, each with its EPS or price-target impact. Add a bear case with its value and probability, including failure of the core thesis driver. |
| 4 | Data presentation and copy-editing | 6.3 | 9 | p1, p2, report | report text (ClarityAgent rules); report text (WritingClarityAgent rules) | Define every non-GAAP metric and reconcile it to GAAP. Give every figure a unit, currency and period, and every table a source line. |
| 5 | Forecasts are not anchored to the company's history | 5.6 | 5 | p1, report | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | Show the base rate (3-year growth and peak margins) next to each forecast. Bridge every step-change: units x price by segment, mix and cost drivers for margins. |
| 6 | The earnings story ignores a one-off item | 4.2 | 3 | p1, report | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | Name the one-off item and its size, citing the filing note. Show EPS excluding the item next to reported EPS. |
| 7 | Opinions are asserted without evidence | 2.5 | 3 | p1 | report text (ArgumentLogicAgent rules); report text (ToneObjectivityAgent rules) | Attach a number, source or data point to each opinion, or cut it. Cite a source for every statistic and superlative. |
| 8 | The cash-return claim is not backed by cash flow | 2.1 | 2 | p1, report | SEC 10-K accession 0000320193-24-000123, cash flow statement | State dividends + buybacks as a multiple of FCF for the latest year. Say how the excess is funded (net cash, debt) and for how long that can continue. |
| 9 | Required disclosures are missing | 2.0 | 7 | disclosures | report text (ComplianceAgent rules) | Add the missing disclosure sections from the compliance checklist. |
| 10 | Promotional tone | 1.4 | 3 | p1, title | report text (ToneObjectivityAgent rules) | Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...'). |
| 11 | Structure and flow | 0.5 | 4 | body, key takeaways, p1 | report text (WritingClarityAgent rules); report text (StructureFlowAgent rules) | Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures. Develop each key takeaway in the body and link paragraphs with transitions. |

### Where the logic breaks down (argument chain)

| # | Link | Status | Why | Where |
|---|---|---|---|---|
| 1 | Headline and thesis | WEAK | Headline states a forecast/opinion as fact | title |
| 2 | Thesis -> supporting points | WEAK | Choppy narrative: paragraphs read as disconnected one-liners | p1 |
| 3 | Points -> evidence | WEAK | Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 |
| 4 | Evidence -> numbers | **BREAKS** | Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 | p1 |
| 5 | Numbers -> forecast | **BREAKS** | FY2025E revenue growth 9.0% is +6.8% above the 3-yr CAGR 2.2% with no quantified revenue bridge | p1 |
| 6 | Forecast -> valuation | **BREAKS** | DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 | p2 |
| 7 | Valuation -> target, upside, rating | **BREAKS** | implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) | p1 |
| 8 | Counter-case | **BREAKS** | Risk section lists only 1 risk(s) in 5 words | risk section |

**First break: link 4 (Evidence -> numbers).** Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 _Quote:_ "EPS declined to $6.08 in FY24 due to weaker demand in Greater China." **Fix:** Attribute the decline to the one-off charge and show EPS ex-charge.

## Root causes in detail

### 1. The valuation does not support the price target (about 21.4 points, caps the grade)

**Why it matters:** The price target is the report's conclusion. If it cannot be rebuilt from the report's own inputs, the rating rests on an unchecked number.

**How to fix it:**
1. Make these corrections: p1: 'Implied upside: 18%' should be 15.6% (implied_upside).
2. Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target.
3. Recompute the upside as target / price - 1 and check the rating against your own rating bands.
4. Keep terminal growth at or below long-run nominal GDP (about 3%) and below WACC; add a WACC x growth sensitivity grid.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) | p1 | Implied upside: 18% | recomputed from the report's own target and price (price checked against the vendor close, MOCK) | +14.9 |
| DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 | p2 | EV 2,910 + net cash 50 (bn) / 15,116m shares | the report's own valuation inputs, recomputed | +2.8 |
| Terminal growth 4.0% above long-run nominal GDP (~3%) | p2 | terminal growth rate of 4.0% | the report's own valuation inputs, recomputed | +1.7 |
| Terminal value is 78% of EV - target is mostly a perpetuity assumption | p2 | Terminal value accounts for 78% | the report's own valuation inputs, recomputed | +1.1 |
| No valuation sensitivity (WACC x terminal growth) | valuation |  | the report's own valuation inputs, recomputed | +0.9 |

### 2. Narrative figures do not match the numbers (about 8.1 points)

**Why it matters:** The text quotes figures that differ from the tables or the filings, so arguments built on them are wrong even where the model is right.

**How to fix it:**
1. Make these corrections: p1: '4%' should be 2.0% (revenue_growth FY2024); p1: '$118.3bn' should be $108,807m (fcf FY2024, value equals cfo FY2024); p1: '32.9%' should be 31.5% (operating_margin FY2024); p1: '$385.3bn' should be $383,285m (revenue FY2023).
2. Generate every narrative number from the model or the summary table (one source of truth).
3. Before publishing, tie each number in the text to a table row or filing line.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 5 narrative argument(s) rest on misstated figures | p1 | 4%; $118.3bn; 32.9%; $385.3bn | claim verification table (each figure vs the SEC filing) | +2.1 |
| revenue FY2023 quoted as Revenue \| 383,285 and $385.3bn | p1 vs p1 | Revenue \| 383,285 \|\| Revenue was $385.3bn in FY23 before returning to growth. | report text (InternalConsistencyAgent rules) | +0.8 |
| revenue_growth FY2024 quoted as Revenue growth \| 2.0% and 4% | p1 vs p1 | Revenue growth \| 2.0% \|\| Revenue grew 4% to $391.0bn in FY24, while gross margin expanded to 46.2% in FY24. | report text (InternalConsistencyAgent rules) | +0.8 |
| operating_margin FY2024 quoted as Operating margin \| 31.5% and 32.9% | p1 vs p1 | Operating margin \| 31.5% \|\| Operating margin reached 32.9% in FY24. | report text (InternalConsistencyAgent rules) | +0.8 |
| fcf FY2024 quoted as Free cash flow \| 108,807 and $118.3bn | p1 vs p1 | Free cash flow \| 108,807 \|\| Free cash flow of $118.3bn in FY24 funds buybacks and dividends. | report text (InternalConsistencyAgent rules) | +0.8 |
| revenue_growth FY2024: report says 4.0%, benchmark 2.0% (material; off by 2.0pp) | p1 | 4% | derived as revenue_t / revenue_t-1 - 1 from SEC 10-K XBRL revenue FY2024 [0000320193-24-000123 us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax]; revenue FY2023 [0000320193-24-000123 us-gaap:RevenueFromContrac | +0.7 |
| operating_margin FY2024: report says 32.9%, benchmark 31.5% (material; off by 1.4pp) | p1 | 32.9% | derived as operating_income / revenue from SEC 10-K XBRL operating_income FY2024 [0000320193-24-000123 us-gaap:OperatingIncomeLoss]; revenue FY2024 [0000320193-24-000123 us-gaap:RevenueFromContractWithCustomerExcludingAs | +0.7 |
| revenue FY2023: report says $385,300m, benchmark $383,285m (minor; off by 0.5%) | p1 | $385.3bn | SEC 10-K XBRL 0000320193-24-000123 us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax (FY2023, period end 2023-09-30); agreed by EdgarFiling, FactSet; status MATCH | +0.6 |
| fcf FY2024: report says $118,300m, benchmark $108,807m (label_error; value equals cfo FY2024) | p1 | $118.3bn | derived as cfo - capex from SEC 10-K XBRL cfo FY2024 [0000320193-24-000123 us-gaap:NetCashProvidedByUsedInOperatingActivities]; capex FY2024 [0000320193-24-000123 us-gaap:PaymentsToAcquirePropertyPlantAndEquipment]; agre | +0.5 |
| 4 figure(s) differ between narrative and tables | p1 vs p1 | revenue FY2023 quoted as Revenue \| 383,285 and $385.3bn | report text (WritingClarityAgent rules) | +0.4 |

### 3. One-sided: risks and the bear case are missing (about 8.1 points)

**Why it matters:** A reader cannot judge the call without knowing what would make it wrong and what that would cost.

**How to fix it:**
1. List 3-5 specific risks, each with its EPS or price-target impact.
2. Add a bear case with its value and probability, including failure of the core thesis driver.
3. Address every earnings-quality flag in the text.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Risk section lists only 1 risk(s) in 5 words | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +1.3 |
| No bear/downside case | report |  | report text (RiskBalanceAgent rules) | +1.1 |
| QoE flag not addressed: DSO up 26 -> 31 days | report |  | SEC 10-K accession 0000320193-24-000123, receivables | +1.1 |
| Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +1.1 |
| Risks are not quantified | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +0.9 |
| Risks are not linked to the price target | risk section | Risks include competition and regulation. | report text (RiskBalanceAgent rules) | +0.7 |
| Failure of the core thesis driver is not listed as a risk | risk section | thesis drivers: ai, upgrade cycle | report text (RiskBalanceAgent rules) | +0.7 |
| Only 2/22 sentences acknowledge risks or negatives (one-sided) | report |  | report text (RiskBalanceAgent rules) | +0.7 |
| One-sided: almost no counter-arguments or conditions that would invalidate the thesis | report | 1 of 22 narrative sentences carry a counterpoint | report text (ToneObjectivityAgent rules) | +0.7 |

### 4. Data presentation and copy-editing (about 6.3 points)

**Why it matters:** Undefined metrics, missing units and sources, and typos make figures hard to trust or reuse.

**How to fix it:**
1. Define every non-GAAP metric and reconcile it to GAAP.
2. Give every figure a unit, currency and period, and every table a source line.
3. Run a copy-edit pass.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Uses EBITDA/adjusted metrics without a GAAP reconciliation | report |  | report text (ClarityAgent rules) | +1.2 |
| EBITDA / FCF used without definitions | report |  | report text (ClarityAgent rules) | +1.2 |
| 1 table(s) without a 'Source:' line | p2 |  | report text (ClarityAgent rules) | +1.0 |
| Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated | report |  | report text (ClarityAgent rules) | +0.8 |
| Fiscal calendar not stated (fiscal year end / 52-53 week convention) | report |  | report text (ClarityAgent rules) | +0.6 |
| 2 grammar/spelling issue(s) | report | repeated word 'the the'; 'it's services' should be 'its' | report text (WritingClarityAgent rules) | +0.4 |
| Number '134,661' for ebitda has no unit/currency or period | p1 | EBITDA of 134,661 underscores the cash generation of the franchise. | report text (ClarityAgent rules) | +0.4 |
| Inconsistent decimals in rows: Diluted EPS | p1 |  | report text (ClarityAgent rules) | +0.4 |
| 2 number-formatting issue(s) (missing units, inconsistent decimals) | report | 134,661 | report text (WritingClarityAgent rules) | +0.3 |

### 5. Forecasts are not anchored to the company's history (about 5.6 points)

**Why it matters:** Forecasts that break from the track record need a quantified reason; otherwise the target inherits an unsupported step-change.

**How to fix it:**
1. Show the base rate (3-year growth and peak margins) next to each forecast.
2. Bridge every step-change: units x price by segment, mix and cost drivers for margins.
3. Add bull / base / bear cases and disclose the tax-rate and share-count assumptions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| FY2025E revenue growth 9.0% is +6.8% above the 3-yr CAGR 2.2% with no quantified revenue bridge | p1 | Revenue \| 426,228 | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +1.5 |
| Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1 | Gross margin \| 48.5% | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +1.2 |
| Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1 | Operating margin \| 33.0% | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +1.2 |
| Single-point forecasts only: no bull/base/bear range | report |  | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +1.0 |
| Key model assumptions (tax rate, share count / buybacks) not disclosed | report | no forecast tax-rate and/or share-count assumption found | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.8 |

### 6. The earnings story ignores a one-off item (about 4.2 points)

**Why it matters:** Reported EPS was moved by a non-recurring item. Explaining the move with an operating cause, or growing forecasts off the depressed base, misleads the reader about the underlying trend.

**How to fix it:**
1. Name the one-off item and its size, citing the filing note.
2. Show EPS excluding the item next to reported EPS.
3. Re-attribute the EPS change to the item, and base forecast growth on the adjusted figure.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 | p1 | EPS declined to $6.08 in FY24 due to weaker demand in Greater China. | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | +2.1 |
| QoE flag not addressed: One-time tax item of $10,200m disclosed - reported EPS is depressed by a non-recurring charge (FY2024 effective tax rate 24.1% vs prior  | report | The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | +1.1 |
| FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth | p1 | Diluted EPS \| 7.8 | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | +1.0 |

### 7. Opinions are asserted without evidence (about 2.5 points)

**Why it matters:** Claims without a number, source or data point are opinions; the reader has to take them on trust.

**How to fix it:**
1. Attach a number, source or data point to each opinion, or cut it.
2. Cite a source for every statistic and superlative.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 0 unsourced statistic(s) and 2 unsupported superlative(s) | p1 | We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12. | report text (ArgumentLogicAgent rules) | +1.1 |
| 1 of 5 opinion statements have no supporting evidence nearby | p1 | Apple's services franchise is unstoppable and we believe margins will keep expanding. | report text (ArgumentLogicAgent rules) | +0.9 |
| Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 | EBITDA of 134,661 underscores the cash generation of the franchise. | report text (ToneObjectivityAgent rules) | +0.5 |

### 8. The cash-return claim is not backed by cash flow (about 2.1 points)

**Why it matters:** Saying free cash flow funds dividends and buybacks implies the payout is sustainable. If returns exceed FCF, part is paid from the balance sheet.

**How to fix it:**
1. State dividends + buybacks as a multiple of FCF for the latest year.
2. Say how the excess is funded (net cash, debt) and for how long that can continue.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 | p1 | Free cash flow of $118.3bn in FY24 funds buybacks and dividends. | SEC 10-K accession 0000320193-24-000123, cash flow statement | +1.1 |
| QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) | report |  | SEC 10-K accession 0000320193-24-000123, cash flow statement | +1.1 |

### 9. Required disclosures are missing (about 2.0 points)

**Why it matters:** Without the standard disclosures the report cannot be distributed.

**How to fix it:**
1. Add the missing disclosure sections from the compliance checklist.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Missing: analyst certification | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.6 |
| Missing: conflicts of interest / holdings | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.4 |
| Missing: named analyst / contact | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.3 |
| Missing: investment-banking / compensation disclosure | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.3 |
| Missing: distribution of ratings | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: price / rating history | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: valuation-method and risks-to-target statement | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |

### 10. Promotional tone (about 1.4 points)

**Why it matters:** Absolute or promotional language signals advocacy rather than analysis and undermines credibility.

**How to fix it:**
1. Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...').

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Promotional/absolute language: no-brainer, unstoppable | p1 | In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25. | report text (ToneObjectivityAgent rules) | +0.9 |
| Headline states a forecast/opinion as fact | title | Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting | report text (ToneObjectivityAgent rules) | +0.3 |
| 1 forecast statement(s) written as certainty ('will ...') | p1 | In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25. | report text (ToneObjectivityAgent rules) | +0.2 |

### 11. Structure and flow (about 0.5 points)

**Why it matters:** The reader should get the conclusion first and see each point built up in order.

**How to fix it:**
1. Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures.
2. Develop each key takeaway in the body and link paragraphs with transitions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Choppy narrative: paragraphs read as disconnected one-liners | p1 | 11 paragraphs, 23 words on average | report text (WritingClarityAgent rules) | +0.3 |
| 1 sentence(s) jump back to an earlier year mid-paragraph | p1 | Revenue was $385.3bn in FY23 before returning to growth. | report text (WritingClarityAgent rules) | +0.2 |
| Paragraphs do not connect: few transitions between ideas | body | 0 of 11 paragraphs open with a link to the previous idea | report text (StructureFlowAgent rules) | +0.0 |
| 1 key takeaway(s) are never developed in the body | key takeaways | EPS declined to $6.08 in FY24 due to weaker demand in Greater China. | report text (StructureFlowAgent rules) | +0.0 |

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
- Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 (p1). Quote: "EPS declined to $6.08 in FY24 due to weaker demand in Greater China.". Fix: Attribute the decline to the one-off charge and show EPS ex-charge.
- 5 narrative argument(s) rest on misstated figures (p1). Quote: "4%; $118.3bn; 32.9%; $385.3bn". Fix: Re-derive every narrative figure from the model before drawing conclusions from it.
- Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 (p1). Quote: "Free cash flow of $118.3bn in FY24 funds buybacks and dividends.". Fix: Say returns exceeded FCF and were partly funded from the balance sheet; discuss sustainability.

**5. Numbers -> forecast: BREAKS** (Do the forecasts follow from the history?)
- FY2025E revenue growth 9.0% is +6.8% above the 3-yr CAGR 2.2% with no quantified revenue bridge (p1). Quote: "Revenue | 426,228". Fix: Add a revenue bridge (units x ASP by product, services growth) for the forecast year.
- Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1). Quote: "Gross margin | 48.5%". Fix: Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak.
- Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% (p1). Quote: "Operating margin | 33.0%". Fix: Justify the margin step-up with a mix/cost bridge or show a scenario where operating margin stays at peak.

**6. Forecast -> valuation: BREAKS** (Does the valuation follow from the forecasts and sound assumptions?)
- DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 (p2). Quote: "EV 2,910 + net cash 50 (bn) / 15,116m shares". Fix: Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target.
- Terminal growth 4.0% above long-run nominal GDP (~3%) (p2). Quote: "terminal growth rate of 4.0%". Fix: Use 2-3% terminal growth or justify a higher perpetual rate.
- Terminal value is 78% of EV - target is mostly a perpetuity assumption (p2). Quote: "Terminal value accounts for 78%". Fix: Extend the explicit forecast period or cross-check with multiples.

**7. Valuation -> target, upside, rating: BREAKS** (Do target, price, upside and rating agree?)
- implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) (p1). Quote: "Implied upside: 18%". Fix: Recompute upside from the stated target and price; make rating consistent with the corrected upside.
- Critical data error (implied_upside): grade capped at C (). Fix: 
- operating_margin FY2024: report says 32.9%, benchmark 31.5% (material; off by 1.4pp) (p1). Quote: "32.9%". Fix: Recompute the derived ratio from reported figures and state the formula.

**8. Counter-case: BREAKS** (Does the report say what would make it wrong?)
- Risk section lists only 1 risk(s) in 5 words (risk section). Quote: "Risks include competition and regulation.". Fix: List 3-5 specific risks with their EPS/price-target impact.
- One-sided: almost no counter-arguments or conditions that would invalidate the thesis (report). Quote: "1 of 22 narrative sentences carry a counterpoint". Fix: Pair each thesis point with what would prove it wrong.
- No bear/downside case (report). Fix: Add a bear case with its price target and probability.

