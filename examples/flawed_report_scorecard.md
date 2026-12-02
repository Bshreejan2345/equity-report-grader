# Equity report scorecard: Apple Inc. (AAPL)

- **Report:** `dummy_AAPL_initiation.pdf`  
- **Mode:** data-verified (SEC filings + vendor data + analysis)  
- **Knowledge date (point-in-time):** 2024-11-18  
- **Overall: 37.8 / 100, grade F**  (PROVISIONAL)
- **Gates applied:** Critical data error (implied_upside): grade capped at C
- **Why provisional:** report claims rely on unresolved benchmark(s): eps_diluted FY2022
- Graders: rule-based + LLM panel (panel file dummy_AAPL_initiation_pdf)

## Conclusion: what went wrong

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

Full diagnosis with every issue, quote and source: `diagnosis.md`.

## 1. Score breakdown

| Component | Score | Max |
|---|---:|---:|
| Data accuracy | 17.5 | 35 |
| Data clarity | 6.4 | 15 |
| Analysis (forecast, valuation, logic, risk/QoE) | 10.1 | 40 |
| Communication (tone, writing, compliance) | 3.8 | 10 |

| Dimension | Score (0-100) | Weight |
|---|---:|---:|
| accuracy | 50 | 35 |
| clarity | 42.6 | 15 |
| forecast | 34.0 | 10 |
| valuation | 34.8 | 10 |
| logic | 27.2 | 10 |
| risk | 5.0 | 10 |
| tone | 35.0 | 4 |
| writing | 49.0 | 3 |
| compliance | 32.5 | 3 |
| structure (info only in this mode) | 87 | 0 |

## 2. Data reconciliation (EDGAR vs FactSet-MOCK)

Field status: EXPLAINED_VARIANCE 10, MATCH 124, MATCH_AFTER_NORMALIZATION 11, UNRESOLVED 3; rounds run: 2

| Field | EDGAR | FactSet | Status | How it was resolved |
|---|---:|---:|---|---|
| capex FY2020 | 7,309 | 7,309 | MATCH_AFTER_NORMALIZATION | self-repair: FF_CAPEX reports outflows as negative; sign flipped |
| capex FY2021 | 11,085 | 11,085 | MATCH_AFTER_NORMALIZATION | self-repair: FF_CAPEX reports outflows as negative; sign flipped |
| capex FY2022 | 10,708 | 10,708 | MATCH_AFTER_NORMALIZATION | self-repair: FF_CAPEX reports outflows as negative; sign flipped |
| capex FY2023 | 10,959 | 10,959 | MATCH_AFTER_NORMALIZATION | self-repair: FF_CAPEX reports outflows as negative; sign flipped |
| capex FY2024 | 9,447 | 9,447 | MATCH_AFTER_NORMALIZATION | self-repair: FF_CAPEX reports outflows as negative; sign flipped |
| dividends FY2023 | 15,025 | 15,025 | MATCH_AFTER_NORMALIZATION | corrected in round 1: FF_DIV_PAID FY2023 record carried period_end 2022-09-24 (expected 2023-09-30); re-pulled by period end |
| eps_diluted FY2022 | 6.11 | 6.15 | UNRESOLVED | tested: definition_difference, mapping_error, restatement - none explained it; escalated |
| eps_growth FY2022 | 8.9% | 9.6% | UNRESOLVED | inherits UNRESOLVED from eps_diluted FY2022 |
| eps_growth FY2023 | 0.3% | -0.3% | UNRESOLVED | inherits UNRESOLVED from eps_diluted FY2022 |
| net_cash FY2020 | 79,394 | 70,213 | EXPLAINED_VARIANCE | definition_difference: difference 9,181 equals filed item(s): ['OperatingLeaseLiability=9,181 (accn 0000320193-20-000096)'] | vendor definition of FF_ |
| net_cash FY2021 | 65,797 | 54,842 | EXPLAINED_VARIANCE | definition_difference: difference 10,955 equals filed item(s): ['OperatingLeaseLiability=10,955 (accn 0000320193-21-000105)'] | vendor definition of F |
| net_cash FY2022 | 49,040 | 37,570 | EXPLAINED_VARIANCE | definition_difference: difference 11,470 equals filed item(s): ['OperatingLeaseLiability=11,470 (accn 0000320193-22-000108)'] | vendor definition of F |
| net_cash FY2023 | 51,011 | 39,193 | EXPLAINED_VARIANCE | definition_difference: difference 11,818 equals filed item(s): ['OperatingLeaseLiability=11,818 (accn 0000320193-23-000106)'] | vendor definition of F |
| net_cash FY2024 | 50,021 | 38,487 | EXPLAINED_VARIANCE | definition_difference: difference 11,534 equals filed item(s): ['OperatingLeaseLiability=11,534 (accn 0000320193-24-000123)'] | vendor definition of F |
| shares_diluted FY2020 | 17,528.2 | 17,528.2 | MATCH_AFTER_NORMALIZATION | self-repair: data dictionary says FF_SHS_DIL delivered in thousands; rescaled /1000 |
| shares_diluted FY2021 | 16,864.9 | 16,864.9 | MATCH_AFTER_NORMALIZATION | self-repair: data dictionary says FF_SHS_DIL delivered in thousands; rescaled /1000 |
| shares_diluted FY2022 | 16,325.8 | 16,325.8 | MATCH_AFTER_NORMALIZATION | self-repair: data dictionary says FF_SHS_DIL delivered in thousands; rescaled /1000 |
| shares_diluted FY2023 | 15,812.5 | 15,812.5 | MATCH_AFTER_NORMALIZATION | self-repair: data dictionary says FF_SHS_DIL delivered in thousands; rescaled /1000 |
| shares_diluted FY2024 | 15,408.1 | 15,408.1 | MATCH_AFTER_NORMALIZATION | self-repair: data dictionary says FF_SHS_DIL delivered in thousands; rescaled /1000 |
| total_debt FY2020 | 112,436 | 121,617 | EXPLAINED_VARIANCE | definition_difference: difference 9,181 equals filed item(s): ['OperatingLeaseLiability=9,181 (accn 0000320193-20-000096)'] | vendor definition of FF_ |
| total_debt FY2021 | 124,719 | 135,674 | EXPLAINED_VARIANCE | definition_difference: difference 10,955 equals filed item(s): ['OperatingLeaseLiability=10,955 (accn 0000320193-21-000105)'] | vendor definition of F |
| total_debt FY2022 | 120,069 | 131,539 | EXPLAINED_VARIANCE | definition_difference: difference 11,470 equals filed item(s): ['OperatingLeaseLiability=11,470 (accn 0000320193-22-000108)'] | vendor definition of F |
| total_debt FY2023 | 111,088 | 122,906 | EXPLAINED_VARIANCE | definition_difference: difference 11,818 equals filed item(s): ['OperatingLeaseLiability=11,818 (accn 0000320193-23-000106)'] | vendor definition of F |
| total_debt FY2024 | 106,629 | 118,163 | EXPLAINED_VARIANCE | definition_difference: difference 11,534 equals filed item(s): ['OperatingLeaseLiability=11,534 (accn 0000320193-24-000123)'] | vendor definition of F |

**Escalated to you (agents could not resolve):**

- **eps_diluted FY2022**: values EdgarFilingAgent=6.11, FactSetAgent=6.15. Tested: definition_difference, mapping_error, restatement. Dependents: eps_growth FY2022, eps_growth FY2023. Do you accept the filing value 6.11 for eps_diluted FY2022 as the benchmark, or do you have a source explaining the vendor's 6.15?

## 3. Quality of earnings (from the 10-K)

- [INFO] CFO/NI FY2024 = 1.26x (healthy if >1) (cash flow statement).
- [WATCH] DSO up 26 -> 31 days (receivables).
- [WATCH] Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) (cash flow statement).
- [WATCH] One-time tax item of $10,200m disclosed - reported EPS is depressed by a non-recurring charge (FY2024 effective tax rate 24.1% vs prior avg 14.7%) (income tax note / MD&A). Evidence: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, related to the State Aid Decision, a higher effective tax rat"
- Adjusted: one-off $10,200m; diluted EPS ex one-off $6.75

## 4. Claim verification (historical and market figures in the report)

| Where | Metric | FY | Report | Benchmark | Grade | Note |
|---|---|---|---:|---:|---|---|
| p1 (table) | revenue | 2022 | 394,328 | 394,328 | correct |  |
| p1 (table) | revenue | 2023 | 383,285 | 383,285 | correct |  |
| p1 (table) | revenue | 2024 | 391,035 | 391,035 | correct |  |
| p1 (table) | revenue_growth | 2022 | 7.8% | 7.8% | correct |  |
| p1 (table) | revenue_growth | 2023 | -2.8% | -2.8% | correct |  |
| p1 (table) | revenue_growth | 2024 | 2.0% | 2.0% | correct |  |
| p1 (table) | gross_profit | 2022 | 170,782 | 170,782 | correct |  |
| p1 (table) | gross_profit | 2023 | 169,148 | 169,148 | correct |  |
| p1 (table) | gross_profit | 2024 | 180,683 | 180,683 | correct |  |
| p1 (table) | gross_margin | 2022 | 43.3% | 43.3% | correct |  |
| p1 (table) | gross_margin | 2023 | 44.1% | 44.1% | correct |  |
| p1 (table) | gross_margin | 2024 | 46.2% | 46.2% | correct |  |
| p1 (table) | operating_income | 2022 | 119,437 | 119,437 | correct |  |
| p1 (table) | operating_income | 2023 | 114,301 | 114,301 | correct |  |
| p1 (table) | operating_income | 2024 | 123,216 | 123,216 | correct |  |
| p1 (table) | operating_margin | 2022 | 30.3% | 30.3% | correct |  |
| p1 (table) | operating_margin | 2023 | 29.8% | 29.8% | correct |  |
| p1 (table) | operating_margin | 2024 | 31.5% | 31.5% | correct |  |
| p1 (table) | net_income | 2022 | 99,803 | 99,803 | correct |  |
| p1 (table) | net_income | 2023 | 96,995 | 96,995 | correct |  |
| p1 (table) | net_income | 2024 | 93,736 | 93,736 | correct |  |
| p1 (table) | eps_diluted | 2022 | 6.11 | 6.11 | correct |  |
| p1 (table) | eps_diluted | 2023 | 6.13 | 6.13 | correct |  |
| p1 (table) | eps_diluted | 2024 | 6.08 | 6.08 | correct |  |
| p1 (table) | fcf | 2022 | 111,443 | 111,443 | correct |  |
| p1 (table) | fcf | 2023 | 99,584 | 99,584 | correct |  |
| p1 (table) | fcf | 2024 | 108,807 | 108,807 | correct |  |
| p1 (table) | net_cash | 2022 | 49,040 | 49,040 | correct |  |
| p1 (table) | net_cash | 2023 | 51,011 | 51,011 | correct |  |
| p1 (table) | net_cash | 2024 | 50,021 | 50,021 | correct |  |
| p1 (text) | revenue_growth | 2024 | 4.0% | 2.0% | material | off by 2.0pp |
| p1 (text) | gross_margin | 2024 | 46.2% | 46.2% | correct |  |
| p1 (text) | eps_diluted | 2024 | 6.08 | 6.08 | correct |  |
| p1 (text) | fcf | 2024 | 118,300 | 108,807 | label_error | value equals cfo FY2024 |
| p1 (text) | operating_margin | 2024 | 32.9% | 31.5% | material | off by 1.4pp |
| p1 (text) | revenue | 2023 | 385,300 | 383,285 | minor | off by 0.5% |
| p1 (text) | net_cash | 2024 | 50,000 | 50,021 | correct |  |
| p1 (text) | share_price |  | 225.00 | 225.00 | correct | vendor close 2024-11-15 (MOCK) |
| p1 (text) | implied_upside |  | 18.0% | 15.6% | material | target 260.0 / price 225.0 - 1 = 15.6% |

Accuracy caps: material error in EPS / valuation input: cap 50

## 5. Findings by dimension

**accuracy** (50)
- [major] revenue_growth FY2024: report says 4.0%, benchmark 2.0% (material; off by 2.0pp) (p1). _Evidence:_ "4%"
- [major] fcf FY2024: report says $118,300m, benchmark $108,807m (label_error; value equals cfo FY2024) (p1). _Evidence:_ "$118.3bn"
- [major] operating_margin FY2024: report says 32.9%, benchmark 31.5% (material; off by 1.4pp) (p1). _Evidence:_ "32.9%"
- [minor] revenue FY2023: report says $385,300m, benchmark $383,285m (minor; off by 0.5%) (p1). _Evidence:_ "$385.3bn"
- [critical] implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) (p1). _Evidence:_ "Implied upside: 18%"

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

**forecast** (34.0)
- [major] FY2025E revenue growth 9.0% is +6.8% above the 3-yr CAGR 2.2% with no quantified revenue bridge (p1). _Evidence:_ "Revenue | 426,228"
- [major] FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth (p1). _Evidence:_ "Diluted EPS | 7.8"
- [minor] Key model assumptions (tax rate, share count / buybacks) not disclosed (report). _Evidence:_ "no forecast tax-rate and/or share-count assumption found"
- [major] Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1). _Evidence:_ "Gross margin | 48.5%"
- [major] Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% (p1). _Evidence:_ "Operating margin | 33.0%"
- [major] Single-point forecasts only: no bull/base/bear range (report).

**valuation** (34.8)
- [major] Terminal growth 4.0% above long-run nominal GDP (~3%) (p2). _Evidence:_ "terminal growth rate of 4.0%"
- [major] Terminal value is 78% of EV - target is mostly a perpetuity assumption (p2). _Evidence:_ "Terminal value accounts for 78%"
- [critical] DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 (p2). _Evidence:_ "EV 2,910 + net cash 50 (bn) / 15,116m shares"
- [minor] No valuation sensitivity (WACC x terminal growth) (valuation).

**logic** (27.2)
- [minor] 1 of 5 opinion statements have no supporting evidence nearby (p1). _Evidence:_ "Apple's services franchise is unstoppable and we believe margins will keep expanding."
- [critical] Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS was $6.75 (p1). _Evidence:_ "EPS declined to $6.08 in FY24 due to weaker demand in Greater China."
- [major] 5 narrative argument(s) rest on misstated figures (p1). _Evidence:_ "4%; $118.3bn; 32.9%; $385.3bn"
- [major] Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 (p1). _Evidence:_ "Free cash flow of $118.3bn in FY24 funds buybacks and dividends."
- [minor] 0 unsourced statistic(s) and 2 unsupported superlative(s) (p1). _Evidence:_ "We believe Apple Intelligence will trigger the largest upgrade cycle since the iPhone 12."

**risk** (5.0)
- [major] Risk section lists only 1 risk(s) in 5 words (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Risks are not quantified (risk section). _Evidence:_ "Risks include competition and regulation."
- [major] No bear/downside case (report).
- [major] QoE flag not addressed: DSO up 26 -> 31 days (report).
- [major] QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) (report).
- [major] QoE flag not addressed: One-time tax item of $10,200m disclosed - reported EPS is depressed by a non-recurring charge (FY2024 effective tax rate 24.1% vs prior avg 14.7%) (report). _Evidence:_ "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, related to the State "
- [minor] Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Risks are not linked to the price target (risk section). _Evidence:_ "Risks include competition and regulation."
- [minor] Failure of the core thesis driver is not listed as a risk (risk section). _Evidence:_ "thesis drivers: ai, upgrade cycle"
- [minor] Only 2/22 sentences acknowledge risks or negatives (one-sided) (report).

**tone** (35.0)
- [major] Promotional/absolute language: no-brainer, unstoppable (p1). _Evidence:_ "In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25."
- [minor] Rhetoric in place of analysis: underscores, deserves a premium, franchise (p1). _Evidence:_ "EBITDA of 134,661 underscores the cash generation of the franchise."
- [minor] Headline states a forecast/opinion as fact (title). _Evidence:_ "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting"
- [minor] 1 forecast statement(s) written as certainty ('will ...') (p1). _Evidence:_ "In our view the AI-driven iPhone upgrade cycle is a no-brainer and will drive revenue growth of 9% in FY25."
- [major] One-sided: almost no counter-arguments or conditions that would invalidate the thesis (report). _Evidence:_ "1 of 22 narrative sentences carry a counterpoint"

**writing** (49.0)
- [major] 2 grammar/spelling issue(s) (report). _Evidence:_ "repeated word 'the the'; 'it's services' should be 'its'"
- [major] 4 figure(s) differ between narrative and tables (p1 vs p1). _Evidence:_ "revenue FY2023 quoted as Revenue | 383,285 and $385.3bn"
- [minor] 2 number-formatting issue(s) (missing units, inconsistent decimals) (report). _Evidence:_ "134,661"
- [minor] Choppy narrative: paragraphs read as disconnected one-liners (p1). _Evidence:_ "11 paragraphs, 23 words on average"
- [minor] 1 sentence(s) jump back to an earlier year mid-paragraph (p1). _Evidence:_ "Revenue was $385.3bn in FY23 before returning to growth."

**compliance** (32.5)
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

**LLM panel** (panel file dummy_AAPL_initiation_pdf; quotes rejected: 0)

| Dimension | Rule-based | PM grader | Editor grader | Blended |
|---|---:|---:|---:|---:|
| forecast | 33 | 35 | 35 | 34.0 |
| valuation | 42 | 25 | 30 | 34.8 |
| logic | 32.0 | 20 | 25 | 27.2 |
| risk | 0.0 | 10 | 10 | 5.0 |
| tone | 40 | 30 | 30 | 35.0 |
| writing | 53 | 45 | 45 | 49.0 |
| compliance | 30 | 35 | 35 | 32.5 |

## 6. Assurance

- Red team: no adjustments
- Run health: numeric coverage 76%, source agreement 98%, unresolved fields 3, LLM panel on
- Source isolation: verified at run end (report agents denied direct source access; see audit_log.jsonl)

## 7. What could be improved

Fixing the P1 items is worth about **+23.7 points** (about 61.5 / grade D, once any grade cap is lifted).

| # | Priority | Dimension | Est. uplift | Effort | Issue | Where | Fix |
|---|---|---|---:|---|---|---|---|
| 1 | P1 | accuracy | +14.9 | medium | implied_upside: report says 18.0%, benchmark 15.6% (material; target 260.0 / price 225.0 - 1 = 15.6%) | p1 | Recompute upside from the stated target and price; make rating consistent with the corrected upside. |
| 2 | P1 | valuation | +2.8 | medium | DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 | p2 | Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target. |
| 3 | P1 | logic | +2.1 | medium | Attributes the FY2024 eps_diluted decline to 'weaker demand in Greater China.', but the filing shows a one-time tax charge of $10,200m; ex-charge EPS  | p1 | Attribute the decline to the one-off charge and show EPS ex-charge. |
| 4 | P1 | logic | +2.1 | medium | 5 narrative argument(s) rest on misstated figures | p1 | Re-derive every narrative figure from the model before drawing conclusions from it. |
| 5 | P1 | valuation | +1.7 | medium | Terminal growth 4.0% above long-run nominal GDP (~3%) | p2 | Use 2-3% terminal growth or justify a higher perpetual rate. |
| 6 | P1 | gate | cap | medium | Critical data error (implied_upside): grade capped at C | scorecard | Fix the critical data/valuation error to lift the grade cap. |
| 7 | P2 | forecast | +1.5 | high | FY2025E revenue growth 9.0% is +6.8% above the 3-yr CAGR 2.2% with no quantified revenue bridge | p1 | Add a revenue bridge (units x ASP by product, services growth) for the forecast year. |
| 8 | P2 | risk | +1.3 | medium | Risk section lists only 1 risk(s) in 5 words | risk section | List 3-5 specific risks with their EPS/price-target impact. |
| 9 | P2 | clarity | +1.2 | low | Uses EBITDA/adjusted metrics without a GAAP reconciliation | report | Add a GAAP-to-adjusted reconciliation table. |
| 10 | P2 | clarity | +1.2 | low | EBITDA / FCF used without definitions | report | Define EBITDA and FCF (e.g. FCF = CFO - capex). |
| 11 | P2 | forecast | +1.2 | high | Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1 | Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak. |
| 12 | P2 | forecast | +1.2 | high | Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1 | Justify the margin step-up with a mix/cost bridge or show a scenario where operating margin stays at peak. |
| 13 | P2 | valuation | +1.1 | medium | Terminal value is 78% of EV - target is mostly a perpetuity assumption | p2 | Extend the explicit forecast period or cross-check with multiples. |
| 14 | P2 | logic | +1.1 | medium | Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 | p1 | Say returns exceeded FCF and were partly funded from the balance sheet; discuss sustainability. |
| 15 | P2 | logic | +1.1 | medium | 0 unsourced statistic(s) and 2 unsupported superlative(s) | p1 | Cite a source (filing page, survey, data provider) for every statistic and comparative claim. |
| 16 | P2 | risk | +1.1 | medium | No bear/downside case | report | Add a bear case with its price target and probability. |
| 17 | P2 | risk | +1.1 | medium | QoE flag not addressed: DSO up 26 -> 31 days | report | Discuss the receivables build (receivables) and its effect on earnings/valuation. |
| 18 | P2 | risk | +1.1 | medium | QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) | report | Discuss the capital return (cash flow statement) and its effect on earnings/valuation. |
| 19 | P2 | risk | +1.1 | medium | QoE flag not addressed: One-time tax item of $10,200m disclosed - reported EPS is depressed by a non-recurring charge (FY2024 effective tax rate 24.1% | report | Discuss the one off tax charge (income tax note / MD&A) and its effect on earnings/valuation. |
| 20 | P2 | risk | +1.1 | medium | Risk categories not covered: demand / macro, supply chain / operations, valuation / multiple | risk section | Cover each standard risk category or say why it does not apply. |
| 21 | P2 | clarity | +1.0 | low | 1 table(s) without a 'Source:' line | p2 | Add a source line (company filings / estimates) under every table and chart. |
| 22 | P2 | forecast | +1.0 | high | FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth | p1 | Show EPS growth on the adjusted base and split it into one-off reversal vs operating growth. |
| 23 | P2 | forecast | +1.0 | high | Single-point forecasts only: no bull/base/bear range | report | Add bull/base/bear cases with probabilities and the price target under each. |
| 24 | P2 | valuation | +0.9 | medium | No valuation sensitivity (WACC x terminal growth) | valuation | Add a WACC/terminal-growth sensitivity grid. |
| 25 | P2 | risk | +0.9 | medium | Risks are not quantified | risk section | Quantify each risk (e.g. '-10% China units = -$0.25 EPS'). |
| 26 | P2 | tone | +0.9 | low | Promotional/absolute language: no-brainer, unstoppable | p1 | Replace absolutes with probabilistic, evidence-backed wording. |
| 27 | P2 | logic | +0.9 | medium | 1 of 5 opinion statements have no supporting evidence nearby | p1 | Attach a number, source or data point to each opinion, or cut it. |
| 28 | P2 | forecast | +0.8 | high | Key model assumptions (tax rate, share count / buybacks) not disclosed | report | List the forecast tax rate, share count and buyback assumptions behind EPS. |
| 29 | P2 | clarity | +0.8 | low | Accounting basis (GAAP/IFRS, reported vs adjusted) is never stated | report | State that EPS is GAAP diluted (or define the adjustment). |
| 30 | P2 | clarity | +0.8 | low | revenue FY2023 quoted as Revenue | 383,285 and $385.3bn | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 31 | P2 | clarity | +0.8 | low | revenue_growth FY2024 quoted as Revenue growth | 2.0% and 4% | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 32 | P2 | clarity | +0.8 | low | operating_margin FY2024 quoted as Operating margin | 31.5% and 32.9% | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 33 | P2 | clarity | +0.8 | low | fcf FY2024 quoted as Free cash flow | 108,807 and $118.3bn | p1 vs p1 | Use one number per metric/period throughout; tie text to the summary table. |
| 34 | P2 | accuracy | +0.7 | medium | revenue_growth FY2024: report says 4.0%, benchmark 2.0% (material; off by 2.0pp) | p1 | Recompute the derived ratio from reported figures and state the formula. |
| 35 | P2 | accuracy | +0.7 | medium | operating_margin FY2024: report says 32.9%, benchmark 31.5% (material; off by 1.4pp) | p1 | Recompute the derived ratio from reported figures and state the formula. |
| 36 | P2 | risk | +0.7 | medium | Risks are not linked to the price target | risk section | State each risk's impact on the $ target (or the bear-case value). |
| 37 | P2 | risk | +0.7 | medium | Failure of the core thesis driver is not listed as a risk | risk section | Add a risk for the thesis not playing out (ai): impact and early warning signs. |
| 38 | P2 | risk | +0.7 | medium | Only 2/22 sentences acknowledge risks or negatives (one-sided) | report | Balance the narrative: give the counter-argument for each thesis point. |
| 39 | P2 | tone | +0.7 | low | One-sided: almost no counter-arguments or conditions that would invalidate the thesis | report | Pair each thesis point with what would prove it wrong. |
| 40 | P2 | accuracy | +0.6 | medium | revenue FY2023: report says $385,300m, benchmark $383,285m (minor; off by 0.5%) | p1 | Tie the figure to the 10-K and cite the source/page. |
| 41 | P2 | clarity | +0.6 | low | Fiscal calendar not stated (fiscal year end / 52-53 week convention) | report | State the fiscal year end (e.g. 'FY ends last Saturday of September'). |
| 42 | P2 | compliance | +0.6 | low | Missing: analyst certification | disclosures | Add the analyst certification section. |
| 43 | P2 | accuracy | +0.5 | medium | fcf FY2024: report says $118,300m, benchmark $108,807m (label_error; value equals cfo FY2024) | p1 | Relabel or replace the figure: it is cfo FY2024, not fcf. |
| 44 | P2 | tone | +0.5 | low | Rhetoric in place of analysis: underscores, deserves a premium, franchise | p1 | Replace adjectives with the number that supports them. |
| 45 | P3 | compliance | +0.4 | low | Missing: conflicts of interest / holdings | disclosures | Add the conflicts of interest / holdings section. |
| 46 | P3 | writing | +0.4 | low | 2 grammar/spelling issue(s) | report | Run a copy-edit pass before publishing. |
| 47 | P3 | writing | +0.4 | low | 4 figure(s) differ between narrative and tables | p1 vs p1 | Generate narrative numbers from the model/table so they cannot drift. |
| 48 | P3 | clarity | +0.4 | low | Number '134,661' for ebitda has no unit/currency or period | p1 | State unit, currency and fiscal period, e.g. '$134.7bn (FY24A)'. |
| 49 | P3 | clarity | +0.4 | low | Inconsistent decimals in rows: Diluted EPS | p1 | Use consistent decimals per row. |
| 50 | P3 | tone | +0.3 | low | Headline states a forecast/opinion as fact | title | Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle'). |
| 51 | P3 | writing | +0.3 | low | Choppy narrative: paragraphs read as disconnected one-liners | p1 | Build each paragraph around one argument: claim, evidence, implication. |
| 52 | P3 | compliance | +0.3 | low | Missing: named analyst / contact | disclosures | Add the named analyst / contact section. |
| 53 | P3 | compliance | +0.3 | low | Missing: investment-banking / compensation disclosure | disclosures | Add the investment-banking / compensation disclosure section. |
| 54 | P3 | writing | +0.3 | low | 2 number-formatting issue(s) (missing units, inconsistent decimals) | report | One number style throughout: units, currency and decimals on every figure. |
| 55 | P3 | tone | +0.2 | low | 1 forecast statement(s) written as certainty ('will ...') | p1 | Frame forecasts as expectations with conditions ('we expect ... if ...'). |
| 56 | P3 | writing | +0.2 | low | 1 sentence(s) jump back to an earlier year mid-paragraph | p1 | Discuss periods in order (prior year, then current year, then forecasts). |
| 57 | P3 | compliance | +0.1 | low | Missing: distribution of ratings | disclosures | Add the distribution of ratings section. |
| 58 | P3 | compliance | +0.1 | low | Missing: price / rating history | disclosures | Add the price / rating history section. |
| 59 | P3 | compliance | +0.1 | low | Missing: valuation-method and risks-to-target statement | disclosures | Add the valuation-method and risks-to-target statement section. |
| 60 | P3 | structure | +0.0 | medium | Paragraphs do not connect: few transitions between ideas | body | Open paragraphs with a link ('As a result…', 'However…', 'This matters because…'). |
| 61 | P3 | structure | +0.0 | medium | 1 key takeaway(s) are never developed in the body | key takeaways | Give every summary point its own supporting paragraph later in the report. |

**Quick wins (low effort):** Add a GAAP-to-adjusted reconciliation table. (+1.2); Define EBITDA and FCF (e.g. FCF = CFO - capex). (+1.2); Add a source line (company filings / estimates) under every table and chart. (+1.0); Replace absolutes with probabilistic, evidence-backed wording. (+0.9); State that EPS is GAAP diluted (or define the adjustment). (+0.8); Use one number per metric/period throughout; tie text to the summary table. (+0.8)

**What is already working:** no dimension scored 85 or more

**Data questions for you (from the source agents):**
- eps_diluted FY2022: Do you accept the filing value 6.11 for eps_diluted FY2022 as the benchmark, or do you have a source explaining the vendor's 6.15?

**Additional ideas from the LLM panel:**
- (forecast) Provide a segment build (iPhone units/ASP, Services, Mac, iPad, Wearables) and bridge FY24A to FY25E revenue.
- (forecast) Show an EPS bridge from FY24 reported $6.08 to an adjusted ~$6.7-6.8 excluding the $10.2bn tax item, then to FY25E, separating tax normalization, margin, growth and buyback effects.
- (forecast) Build revenue by segment (iPhone units x ASP, Services, Mac, iPad, Wearables) and explain why growth goes from 2% to 9%.
- (forecast) Show a bridge from FY24 reported EPS to FY24 EPS adjusted for the one-off tax item, then to FY25E. Spell out the assumed tax rate (FY24 24.1% vs a prior average of about 14.7%).
- (valuation) Disclose the share count and fix the DCF arithmetic so that EV, equity value and per-share value tie out.
- (valuation) Correct the upside to ~16% and the multiple comparison (forward vs forward), and reassess whether Buy is warranted.
- (valuation) Disclose the diluted share count and reconcile EV to equity value per share.
- (valuation) Add a WACC/terminal-growth sensitivity grid and use a more defensible terminal growth rate of about 2.5-3%.
- (logic) Attribute the FY24 EPS decline to the non-recurring tax charge and present adjusted EPS.
- (logic) Reconcile every narrative figure to Table 1 and the 10-K (revenue growth 2.0%, FCF $108.8bn, operating margin 31.5%, FY23 revenue $383.3bn).
