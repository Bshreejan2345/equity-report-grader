# Diagnosis: what went wrong, where, and how to fix it

- **Report:** `dummy_AAPL_initiation_corrected.pdf`  
- **Mode:** data-verified

Score 82.8 / 100 (grade B). The report's call is Buy with a $260 target. The main problem: the cash-return claim is not backed by cash flow (2 issue(s), about 4.1 points). Next: the valuation does not support the price target (4.1); forecasts are not anchored to the company's history (3.9). Most serious single error: DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 (p3). The argument first breaks at link 4, Evidence -> numbers: Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 (p1). Everything after it inherits the problem, and 3 later link(s) are also weak or broken. Fixing the top 3 cause(s) is worth about +12.1, taking the report to about 95.

**Thesis as written:** "We initiate coverage of Apple with a Buy rating and a price target of $260, based on a DCF cross-checked with a 33x FY25E P/E."

### Root causes (ranked by points lost)

| # | Root cause | Points lost | Issues | Where | Checked against | How to fix |
|---|---|---:|---:|---|---|---|
| 1 | The cash-return claim is not backed by cash flow | 4.1 | 2 | p1, report | SEC 10-K accession 0000320193-24-000123, cash flow statement | State dividends + buybacks as a multiple of FCF for the latest year. Say how the excess is funded (net cash, debt) and for how long that can continue. |
| 2 | The valuation does not support the price target | 4.1 | 1 | p3 | the report's own valuation inputs, recomputed | Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target. Recompute the upside as target / price - 1 and check the rating against your own rating bands. |
| 3 | Forecasts are not anchored to the company's history | 3.9 | 5 | forecast, p1-p2, report | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | Show the base rate (3-year growth and peak margins) next to each forecast. Bridge every step-change: units x price by segment, mix and cost drivers for margins. |
| 4 | One-sided: risks and the bear case are missing | 1.6 | 2 | risk section | report text (RiskBalanceAgent rules) | List 3-5 specific risks, each with its EPS or price-target impact. Add a bear case with its value and probability, including failure of the core thesis driver. |
| 5 | The earnings story ignores a one-off item | 0.9 | 1 | p1-p2 | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | Name the one-off item and its size, citing the filing note. Show EPS excluding the item next to reported EPS. |
| 6 | Required disclosures are missing | 0.9 | 4 | disclosures | report text (ComplianceAgent rules) | Add the missing disclosure sections from the compliance checklist. |
| 7 | Opinions are asserted without evidence | 0.4 | 1 | p1 | report text (ToneObjectivityAgent rules) | Attach a number, source or data point to each opinion, or cut it. Cite a source for every statistic and superlative. |
| 8 | Promotional tone | 0.4 | 1 | title | report text (ToneObjectivityAgent rules) | Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...'). |
| 9 | Structure and flow | 0.4 | 2 | body, p1 | report text (WritingClarityAgent rules); report text (StructureFlowAgent rules) | Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures. Develop each key takeaway in the body and link paragraphs with transitions. |
| 10 | Narrative figures do not match the numbers | 0.2 | 1 | p1 | report text (WritingClarityAgent rules) | Generate every narrative number from the model or the summary table (one source of truth). Before publishing, tie each number in the text to a table row or filing line. |
| 11 | Data presentation and copy-editing | 0.2 | 1 | p3 | report text (WritingClarityAgent rules) | Define every non-GAAP metric and reconcile it to GAAP. Give every figure a unit, currency and period, and every table a source line. |

### Where the logic breaks down (argument chain)

| # | Link | Status | Why | Where |
|---|---|---|---|---|
| 1 | Headline and thesis | WEAK | Headline states a forecast/opinion as fact | title |
| 2 | Thesis -> supporting points | WEAK | Paragraphs do not connect: few transitions between ideas | body |
| 3 | Points -> evidence | WEAK | Rhetoric in place of analysis: underscores, franchise | p1 |
| 4 | Evidence -> numbers | **BREAKS** | Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 | p1 |
| 5 | Numbers -> forecast | **BREAKS** | FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth | p1-p2 |
| 6 | Forecast -> valuation | **BREAKS** | DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 | p3 |
| 7 | Valuation -> target, upside, rating | holds | no issues found |  |
| 8 | Counter-case | **BREAKS** | QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) | report |

**First break: link 4 (Evidence -> numbers).** Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 _Quote:_ "Free cash flow of $108.8bn in FY24 (operating cash flow of $118.3bn less capex of $9.4bn) funds buybacks and dividends." **Fix:** Say returns exceeded FCF and were partly funded from the balance sheet; discuss sustainability.

## Root causes in detail

### 1. The cash-return claim is not backed by cash flow (about 4.1 points)

**Why it matters:** Saying free cash flow funds dividends and buybacks implies the payout is sustainable. If returns exceed FCF, part is paid from the balance sheet.

**How to fix it:**
1. State dividends + buybacks as a multiple of FCF for the latest year.
2. Say how the excess is funded (net cash, debt) and for how long that can continue.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 | p1 | Free cash flow of $108.8bn in FY24 (operating cash flow of $118.3bn less capex of $9.4bn) funds buybacks and dividends. | SEC 10-K accession 0000320193-24-000123, cash flow statement | +2.5 |
| QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) | report |  | SEC 10-K accession 0000320193-24-000123, cash flow statement | +1.6 |

### 2. The valuation does not support the price target (about 4.1 points)

**Why it matters:** The price target is the report's conclusion. If it cannot be rebuilt from the report's own inputs, the rating rests on an unchecked number.

**How to fix it:**
1. Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target.
2. Recompute the upside as target / price - 1 and check the rating against your own rating bands.
3. Keep terminal growth at or below long-run nominal GDP (about 3%) and below WACC; add a WACC x growth sensitivity grid.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 | p3 | EV 2,910 + net cash 50 (bn) / 15,116m shares | the report's own valuation inputs, recomputed | +4.1 |

### 3. Forecasts are not anchored to the company's history (about 3.9 points)

**Why it matters:** Forecasts that break from the track record need a quantified reason; otherwise the target inherits an unsupported step-change.

**How to fix it:**
1. Show the base rate (3-year growth and peak margins) next to each forecast.
2. Bridge every step-change: units x price by segment, mix and cost drivers for margins.
3. Add bull / base / bear cases and disclose the tax-rate and share-count assumptions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| FY2025E growth drivers are stated but not shown to sum to the 9.0% total (no segment weights or point contributions) | p1-p2 | units up 6% and services up 13 | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.9 |
| Key model assumptions (tax rate, share count / buybacks) not disclosed | report | no forecast tax-rate and/or share-count assumption found | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.8 |
| Divergence from consensus is explained circularly (no evidence behind the 'because') | forecast | Our FY25E EPS of $7.80 is 5% above consensus of $7.40 because we expect a stronger upgrade cycle than consensus. | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.8 |
| Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1-p2 | Gross margin \| 48.5% | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.8 |
| Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1-p2 | Operating margin \| 33.0% | company history from the golden record (SEC 10-K XBRL, reconciled with FactSet) | +0.8 |

### 4. One-sided: risks and the bear case are missing (about 1.6 points)

**Why it matters:** A reader cannot judge the call without knowing what would make it wrong and what that would cost.

**How to fix it:**
1. List 3-5 specific risks, each with its EPS or price-target impact.
2. Add a bear case with its value and probability, including failure of the core thesis driver.
3. Address every earnings-quality flag in the text.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Risks are not linked to the price target | risk section | China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in | report text (RiskBalanceAgent rules) | +1.1 |
| Risk categories not covered: valuation / multiple | risk section | China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in | report text (RiskBalanceAgent rules) | +0.5 |

### 5. The earnings story ignores a one-off item (about 0.9 points)

**Why it matters:** Reported EPS was moved by a non-recurring item. Explaining the move with an operating cause, or growing forecasts off the depressed base, misleads the reader about the underlying trend.

**How to fix it:**
1. Name the one-off item and its size, citing the filing note.
2. Show EPS excluding the item next to reported EPS.
3. Re-attribute the EPS change to the item, and base forecast growth on the adjusted figure.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth | p1-p2 | Diluted EPS \| 7.80 | SEC 10-K accession 0000320193-24-000123, income tax note / MD&A: "The Company's effective tax rate for 2024 was higher compared to 2023 due primarily to a one-time income tax charge of $10.2 billion, net, r" | +0.9 |

### 6. Required disclosures are missing (about 0.9 points)

**Why it matters:** Without the standard disclosures the report cannot be distributed.

**How to fix it:**
1. Add the missing disclosure sections from the compliance checklist.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Missing: named analyst / contact | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.3 |
| Missing: investment-banking / compensation disclosure | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.3 |
| Missing: price / rating history | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: valuation-method and risks-to-target statement | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |

### 7. Opinions are asserted without evidence (about 0.4 points)

**Why it matters:** Claims without a number, source or data point are opinions; the reader has to take them on trust.

**How to fix it:**
1. Attach a number, source or data point to each opinion, or cut it.
2. Cite a source for every statistic and superlative.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Rhetoric in place of analysis: underscores, franchise | p1 | EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise. | report text (ToneObjectivityAgent rules) | +0.4 |

### 8. Promotional tone (about 0.4 points)

**Why it matters:** Absolute or promotional language signals advocacy rather than analysis and undermines credibility.

**How to fix it:**
1. Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...').

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Headline states a forecast/opinion as fact | title | Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting | report text (ToneObjectivityAgent rules) | +0.4 |

### 9. Structure and flow (about 0.4 points)

**Why it matters:** The reader should get the conclusion first and see each point built up in order.

**How to fix it:**
1. Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures.
2. Develop each key takeaway in the body and link paragraphs with transitions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| 2 sentence(s) jump back to an earlier year mid-paragraph | p1 | Revenue was $383.3bn in FY23 before returning to growth. | report text (WritingClarityAgent rules) | +0.4 |
| Paragraphs do not connect: few transitions between ideas | body | 0 of 17 paragraphs open with a link to the previous idea | report text (StructureFlowAgent rules) | +0.0 |

### 10. Narrative figures do not match the numbers (about 0.2 points)

**Why it matters:** The text quotes figures that differ from the tables or the filings, so arguments built on them are wrong even where the model is right.

**How to fix it:**
1. Generate every narrative number from the model or the summary table (one source of truth).
2. Before publishing, tie each number in the text to a table row or filing line.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Arithmetic does not foot: 6.08 + 0.66 = 6.74, not 6.75 | p1 | GAAP-to-adjusted EPS reconciliation for FY24: GAAP diluted EPS $6.08 plus the one-time tax charge of $0.66 per share equals adjusted EPS of  | report text (WritingClarityAgent rules) | +0.2 |

### 11. Data presentation and copy-editing (about 0.2 points)

**Why it matters:** Undefined metrics, missing units and sources, and typos make figures hard to trust or reuse.

**How to fix it:**
1. Define every non-GAAP metric and reconcile it to GAAP.
2. Give every figure a unit, currency and period, and every table a source line.
3. Run a copy-edit pass.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Table captions stacked: a caption is not directly above its table | p3 | Table 2: DCF summary (USD bn) \| Table 3: Price target sensitivity to WACC and terminal growt | report text (WritingClarityAgent rules) | +0.2 |

## Argument chain in detail

**1. Headline and thesis: WEAK** (Is the call stated up front, as a view?)
- Thesis: "We initiate coverage of Apple with a Buy rating and a price target of $260, based on a DCF cross-checked with a 33x FY25E P/E."
- Headline states a forecast/opinion as fact (title). Quote: "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting". Fix: Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle').

**2. Thesis -> supporting points: WEAK** (Is each thesis point developed, in a sensible order?)
- Paragraphs do not connect: few transitions between ideas (body). Quote: "0 of 17 paragraphs open with a link to the previous idea". Fix: Open paragraphs with a link ('As a result…', 'However…', 'This matters because…').

**3. Points -> evidence: WEAK** (Is each point backed by a number, source or data point?)
- Rhetoric in place of analysis: underscores, franchise (p1). Quote: "EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise.". Fix: Replace adjectives with the number that supports them.

**4. Evidence -> numbers: BREAKS** (Are the figures the argument uses correct and consistent?)
- Claims FCF funds shareholder returns, but dividends + buybacks were 1.01x FCF in FY2024 (p1). Quote: "Free cash flow of $108.8bn in FY24 (operating cash flow of $118.3bn less capex of $9.4bn) funds buybacks and dividends.". Fix: Say returns exceeded FCF and were partly funded from the balance sheet; discuss sustainability.

**5. Numbers -> forecast: BREAKS** (Do the forecasts follow from the history?)
- FY2025E EPS growth is +28% on GAAP FY2024 but +16% on the adjusted base ($6.75); the report never separates normalisation from operating growth (p1-p2). Quote: "Diluted EPS | 7.80". Fix: Show EPS growth on the adjusted base and split it into one-off reversal vs operating growth.
- FY2025E growth drivers are stated but not shown to sum to the 9.0% total (no segment weights or point contributions) (p1-p2). Quote: "units up 6% and services up 13". Fix: Show each driver's contribution in percentage points (weight x growth) and the residual.
- Key model assumptions (tax rate, share count / buybacks) not disclosed (report). Quote: "no forecast tax-rate and/or share-count assumption found". Fix: List the forecast tax rate, share count and buyback assumptions behind EPS.

**6. Forecast -> valuation: BREAKS** (Does the valuation follow from the forecasts and sound assumptions?)
- DCF does not tie: (EV + net cash) / diluted shares = $196 per share, but the report states $260 (p3). Quote: "EV 2,910 + net cash 50 (bn) / 15,116m shares". Fix: Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target.

**7. Valuation -> target, upside, rating: HOLDS** (Do target, price, upside and rating agree?)

**8. Counter-case: BREAKS** (Does the report say what would make it wrong?)
- QoE flag not addressed: Dividends + buybacks = 1.01x FCF (funded partly from balance sheet) (report). Fix: Discuss the capital return (cash flow statement) and its effect on earnings/valuation.
- Risks are not linked to the price target (risk section). Quote: "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in". Fix: State each risk's impact on the $ target (or the bear-case value).
- Risk categories not covered: valuation / multiple (risk section). Quote: "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in". Fix: Cover each standard risk category or say why it does not apply.

