# Diagnosis: what went wrong, where, and how to fix it

- **Report:** `dummy_AAPL_initiation_corrected.pdf`  
- **Mode:** presentation-only exam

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

## Root causes in detail

### 1. Structure and flow (about 3.1 points)

**Why it matters:** The reader should get the conclusion first and see each point built up in order.

**How to fix it:**
1. Lead with rating, target and the one-line reason; then thesis, financials, valuation, risks, disclosures.
2. Develop each key takeaway in the body and link paragraphs with transitions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Paragraphs do not connect: few transitions between ideas | body | 0 of 17 paragraphs open with a link to the previous idea | report text (StructureFlowAgent rules) | +1.6 |
| 2 sentence(s) jump back to an earlier year mid-paragraph | p1 | Revenue was $383.3bn in FY23 before returning to growth. | report text (WritingClarityAgent rules) | +1.5 |

### 2. Forecasts are not anchored to the company's history (about 2.9 points)

**Why it matters:** Forecasts that break from the track record need a quantified reason; otherwise the target inherits an unsupported step-change.

**How to fix it:**
1. Show the base rate (3-year growth and peak margins) next to each forecast.
2. Bridge every step-change: units x price by segment, mix and cost drivers for margins.
3. Add bull / base / bear cases and disclose the tax-rate and share-count assumptions.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Key model assumptions (tax rate, share count / buybacks) not disclosed | report | no forecast tax-rate and/or share-count assumption found | the report's own historical (A) columns vs its estimate (E) columns | +0.6 |
| Divergence from consensus is explained circularly (no evidence behind the 'because') | forecast | Our FY25E EPS of $7.80 is 5% above consensus of $7.40 because we expect a stronger upgrade cycle than consensus. | the report's own historical (A) columns vs its estimate (E) columns | +0.6 |
| Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% | p1-p2 | Gross margin \| 48.5% | the report's own historical (A) columns vs its estimate (E) columns | +0.6 |
| Operating margin FY2025E 33.0% exceeds historical peak 31.5% by 1.5% | p1-p2 | Operating margin \| 33.0% | the report's own historical (A) columns vs its estimate (E) columns | +0.6 |
| FY2025E revenue growth 9.0% vs recent max 2.0% and 2-yr CAGR -0.4% (a driver is named, but not quantified) | p1-p2 | Revenue \| 426,228 | the report's own historical (A) columns vs its estimate (E) columns | +0.5 |

### 3. The valuation does not support the price target (about 1.9 points)

**Why it matters:** The price target is the report's conclusion. If it cannot be rebuilt from the report's own inputs, the rating rests on an unchecked number.

**How to fix it:**
1. Rebuild the equity bridge: PV(FCF) + PV(terminal value) = EV, then (EV + net cash) / diluted shares = target.
2. Recompute the upside as target / price - 1 and check the rating against your own rating bands.
3. Keep terminal growth at or below long-run nominal GDP (about 3%) and below WACC; add a WACC x growth sensitivity grid.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 | p3 | EV 2,910 + net cash 50 (bn) / 15,417m shares | the report's own valuation inputs, recomputed | +1.9 |

### 4. One-sided: risks and the bear case are missing (about 1.2 points)

**Why it matters:** A reader cannot judge the call without knowing what would make it wrong and what that would cost.

**How to fix it:**
1. List 3-5 specific risks, each with its EPS or price-target impact.
2. Add a bear case with its value and probability, including failure of the core thesis driver.
3. Address every earnings-quality flag in the text.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Risks are not linked to the price target | risk section | China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in | report text (RiskBalanceAgent rules) | +0.8 |
| Risk categories not covered: valuation / multiple | risk section | China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in | report text (RiskBalanceAgent rules) | +0.4 |

### 5. Narrative figures do not match the numbers (about 0.8 points)

**Why it matters:** The text quotes figures that differ from the tables or the filings, so arguments built on them are wrong even where the model is right.

**How to fix it:**
1. Generate every narrative number from the model or the summary table (one source of truth).
2. Before publishing, tie each number in the text to a table row or filing line.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Arithmetic does not foot: 6.08 + 0.66 = 6.74, not 6.75 | p1 | GAAP-to-adjusted EPS reconciliation for FY24: GAAP diluted EPS $6.08 plus the one-time tax charge of $0.66 per share equals adjusted EPS of  | report text (WritingClarityAgent rules) | +0.8 |

### 6. Data presentation and copy-editing (about 0.8 points)

**Why it matters:** Undefined metrics, missing units and sources, and typos make figures hard to trust or reuse.

**How to fix it:**
1. Define every non-GAAP metric and reconcile it to GAAP.
2. Give every figure a unit, currency and period, and every table a source line.
3. Run a copy-edit pass.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Table captions stacked: a caption is not directly above its table | p3 | Table 2: DCF summary (USD bn) \| Table 3: Price target sensitivity to WACC and terminal growt | report text (WritingClarityAgent rules) | +0.8 |

### 7. Required disclosures are missing (about 0.6 points)

**Why it matters:** Without the standard disclosures the report cannot be distributed.

**How to fix it:**
1. Add the missing disclosure sections from the compliance checklist.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Missing: named analyst / contact | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.2 |
| Missing: investment-banking / compensation disclosure | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.2 |
| Missing: price / rating history | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |
| Missing: valuation-method and risks-to-target statement | disclosures | not found in disclosures | report text (ComplianceAgent rules) | +0.1 |

### 8. Opinions are asserted without evidence (about 0.2 points)

**Why it matters:** Claims without a number, source or data point are opinions; the reader has to take them on trust.

**How to fix it:**
1. Attach a number, source or data point to each opinion, or cut it.
2. Cite a source for every statistic and superlative.

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Rhetoric in place of analysis: underscores, franchise | p1 | EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise. | report text (ToneObjectivityAgent rules) | +0.2 |

### 9. Promotional tone (about 0.2 points)

**Why it matters:** Absolute or promotional language signals advocacy rather than analysis and undermines credibility.

**How to fix it:**
1. Replace absolutes ('no-brainer', 'will') with conditional, evidence-backed wording ('we expect ... if ...').

**What went wrong, where, and the source:**

| Issue | Where | Quote from the report | Checked against | Uplift |
|---|---|---|---|---:|
| Headline states a forecast/opinion as fact | title | Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting | report text (ToneObjectivityAgent rules) | +0.2 |

## Argument chain in detail

**1. Headline and thesis: WEAK** (Is the call stated up front, as a view?)
- Thesis: "We initiate coverage of Apple with a Buy rating and a price target of $260, based on a DCF cross-checked with a 33x FY25E P/E."
- Headline states a forecast/opinion as fact (title). Quote: "Apple Inc. (AAPL): Initiating at Buy - The AI Upgrade Cycle Is Just Starting". Fix: Make the headline a view, not a certainty (e.g. 'We see an AI-led upgrade cycle').

**2. Thesis -> supporting points: WEAK** (Is each thesis point developed, in a sensible order?)
- Paragraphs do not connect: few transitions between ideas (body). Quote: "0 of 17 paragraphs open with a link to the previous idea". Fix: Open paragraphs with a link ('As a result…', 'However…', 'This matters because…').

**3. Points -> evidence: WEAK** (Is each point backed by a number, source or data point?)
- Rhetoric in place of analysis: underscores, franchise (p1). Quote: "EBITDA of $134.7bn in FY24 underscores the cash generation of the franchise.". Fix: Replace adjectives with the number that supports them.

**4. Evidence -> numbers: HOLDS** (Are the figures the argument uses correct and consistent?)

**5. Numbers -> forecast: WEAK** (Do the forecasts follow from the history?)
- Key model assumptions (tax rate, share count / buybacks) not disclosed (report). Quote: "no forecast tax-rate and/or share-count assumption found". Fix: List the forecast tax rate, share count and buyback assumptions behind EPS.
- Divergence from consensus is explained circularly (no evidence behind the 'because') (forecast). Quote: "Our FY25E EPS of $7.80 is 5% above consensus of $7.40 because we expect a stronger upgrade cycle than consensus.". Fix: Back the variant view with data: surveys, channel checks, sell-through, pricing.
- Gross margin FY2025E 48.5% exceeds historical peak 46.2% by 2.3% (p1-p2). Quote: "Gross margin | 48.5%". Fix: Justify the margin step-up with a mix/cost bridge or show a scenario where gross margin stays at peak.

**6. Forecast -> valuation: BREAKS** (Does the valuation follow from the forecasts and sound assumptions?)
- DCF does not tie: (EV + net cash) / diluted shares = $192 per share, but the report states $260 (p3). Quote: "EV 2,910 + net cash 50 (bn) / 15,417m shares". Fix: Rebuild the equity bridge (EV + net cash) / diluted shares and reconcile it to the price target.

**7. Valuation -> target, upside, rating: HOLDS** (Do target, price, upside and rating agree?)

**8. Counter-case: WEAK** (Does the report say what would make it wrong?)
- Risks are not linked to the price target (risk section). Quote: "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in". Fix: State each risk's impact on the $ target (or the bear-case value).
- Risk categories not covered: valuation / multiple (risk section). Quote: "China demand: a 10% fall in Greater China units would cut FY25E EPS by about $0.25. Regulation: App Store fee changes in". Fix: Cover each standard risk category or say why it does not apply.

