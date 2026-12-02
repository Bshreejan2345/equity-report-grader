# Agent roster

Generated from each agent's SPEC in code (`python -m equity_grader.pipeline --agents-doc`).


## L0 Setup

### EntityResolutionAgent
Resolve the ticker to legal entity ids (CIK, vendor ids), fiscal-year-end and share class before any pull.

- **Inputs:** ticker, knowledge_date
- **Outputs:** entity record: CIK, name, fiscal year end, filer type
- **Source access:** edgar
- **Built-in cross-checks:**
  - Name from EDGAR == name from vendor (fuzzy)
  - Fiscal year end consistent across last 3 10-Ks
  - Non-US filer detected -> route to local-regulator adapter


## L1 Sourcing

### EdgarFilingAgent
Primary-filing agent. Pull as-reported XBRL facts point-in-time (latest 10-K/10-K/A filed on or before the report date), normalize to the data contract, derive standard metrics, self-check, submit blind.

- **Inputs:** entity record, knowledge_date, metric dictionary
- **Outputs:** submission: {metric, FY} -> DataPoint with accession + tag provenance
- **Source access:** edgar
- **Built-in cross-checks:**
  - All SelfCheckAgent identities
  - Duplicate facts across filings -> latest filed <= knowledge date
  - Company-specific extension tags flagged low confidence
  - Q4 derived = FY - 9M YTD marked 'derived'

### FactSetAgent
Vendor agent. Pull standardized fundamentals from FactSet only, record vendor definitions, normalize, self-check and self-repair using the vendor data dictionary, submit blind.

- **Inputs:** entity record, knowledge_date, vendor field map
- **Outputs:** submission with vendor field codes + definitions, vendor-vs-as-reported notes
- **Source access:** factset
- **Built-in cross-checks:**
  - All SelfCheckAgent identities
  - Data-dictionary scale/sign check on any failed identity
  - Period-end of each value must match its fiscal-year label
  - Definitions of derived fields recorded

### BloombergAgent
Plug-in vendor agent (Bloomberg BQL/Data License). Same contract as FactSetAgent; joins reconciliation when registered.

- **Inputs:** entity record, knowledge_date, vendor field map
- **Outputs:** submission with vendor field codes + definitions, vendor-vs-as-reported notes
- **Source access:** bloomberg
- **Built-in cross-checks:**
  - All SelfCheckAgent identities
  - Data-dictionary scale/sign check on any failed identity
  - Period-end of each value must match its fiscal-year label
  - Definitions of derived fields recorded

### CapIQAgent
Plug-in vendor agent (S&P Capital IQ). Same contract as FactSetAgent; joins reconciliation when registered.

- **Inputs:** entity record, knowledge_date, vendor field map
- **Outputs:** submission with vendor field codes + definitions, vendor-vs-as-reported notes
- **Source access:** capiq
- **Built-in cross-checks:**
  - All SelfCheckAgent identities
  - Data-dictionary scale/sign check on any failed identity
  - Period-end of each value must match its fiscal-year label
  - Definitions of derived fields recorded

### SelfCheckAgent
Run accounting-identity checks on a source submission; nothing is submitted until it passes or is flagged.

- **Inputs:** one source agent's normalized submission
- **Outputs:** per-check pass/fail with residuals, fields marked self_check_failed
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Gross profit = revenue - COGS (0.5%)
  - Pretax - tax = net income (0.5%)
  - Diluted EPS x diluted shares ~= net income (2%)
  - Assets = liabilities + equity (0.5%)
  - Sign rules: revenue>0, shares>0, capex/dividends reported as positive outflows
  - Year-on-year jump > 3x or < 1/3 flagged as possible scale/mapping error

### MarketDataAgent
Provide share price, shares outstanding and consensus as of the report date (vendor-only data; EDGAR has no prices).

- **Inputs:** knowledge_date
- **Outputs:** price on report date, shares outstanding (cover page), consensus estimates
- **Source access:** factset, edgar
- **Built-in cross-checks:**
  - Price date <= report date
  - Shares outstanding from 10-K cover vs vendor within 1%
  - Consensus snapshot dated before report date


## L2 Reconciliation

### ReconciliationAgent
Make all source agents agree before a benchmark exists. Diff blind submissions, generate error fingerprints, have each agent test hypotheses against its own source only, iterate up to 3 rounds, then escalate residual breaks with a structured memo (never without hypotheses tested).

- **Inputs:** blind submissions from every registered source agent
- **Outputs:** field status (MATCH / MATCH_AFTER_NORMALIZATION / EXPLAINED_VARIANCE / UNRESOLVED), reconciliation log, escalation memos for the user
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Fingerprints: scale, sign, period shift, split/ADR ratio, definition, restatement, mapping
  - Derived fields inherit the status of their inputs
  - Vendors can never outvote the primary filing
  - Escalation rejected unless >=2 hypotheses were tested

### GoldenRecordAgent
Publish the benchmark (golden record) with value, status, agreeing sources and a confidence score per field.

- **Inputs:** submissions, reconciliation status
- **Outputs:** benchmark.json
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Primary filing value is the anchor
  - Confidence = agree_share x (1 if filing agrees else 0.7) x (1 - 0.1 x rounds)
  - Single-source fields capped at 0.85 confidence

### QualityOfEarningsAgent
Flag earnings-quality issues using reconciled numbers plus the notes/MD&A/auditor sections of the primary filing: accruals, cash conversion, working capital, one-offs, tax, capital returns, auditor and governance red flags.

- **Inputs:** golden record, latest 10-K text (EDGAR only)
- **Outputs:** QoE flags (info/watch/red) with note evidence, adjusted figures (e.g. EPS ex one-offs)
- **Source access:** edgar
- **Built-in cross-checks:**
  - Ratio flags must be confirmed by >=2 years of data
  - Text flags must quote the filing sentence
  - Negation check: 'no material weakness' is not a flag
  - Vendor ratios cross-checked vs filing ratios


## L3 Report verification

### IngestionAgent
Convert any report format (PDF, DOCX, HTML, XML, JSON, TXT/MD) into ordered text/table blocks with locations.

- **Inputs:** report file
- **Outputs:** document: blocks[{type, text|rows, loc}], raw_text, page count
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Numeric-token coverage: numbers in raw text vs numbers captured downstream (target >=90%)
  - Scanned PDF detection (no text layer) -> OCR route
  - Table count sanity vs text 'Table'/'Figure' mentions

### TableExtractorAgent
Rebuild financial tables into labeled claims: row label -> metric, column header -> fiscal period (A/E), caption -> units.

- **Inputs:** document blocks
- **Outputs:** table claims with loc + precision
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Header must contain >=2 period labels
  - Unit hint required (caption or header) else claim flagged unlabeled
  - Row arithmetic re-checked by InternalConsistencyAgent

### ReportBaselineAgent
Presentation-only mode: treat the report's own historical table figures as the data, so every analysis agent judges the report against itself rather than against filings or vendors.

- **Inputs:** table claims
- **Outputs:** as-presented record (status AS_PRESENTED), last actual fiscal year
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Only columns marked A (or before the first E column) are treated as history
  - Derived ratios recomputed from the report's own rows
  - No external source is read

### ClaimExtractorAgent
Extract numeric claims from prose (value, growth, margin), direction statements (X rose/fell in FY) and valuation parameters (price, target, upside, rating, WACC, terminal growth, TV share).

- **Inputs:** document text blocks
- **Outputs:** text claims, direction statements, valuation parameters
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Each % growth claim recomputed from its implied base
  - Numbers without a metric alias recorded as unlabeled
  - Second pass with LLM extractor when enabled; disagreements re-read

### LabelerAgent
Classify every claim (historical / estimate / market / guidance / consensus) and score label completeness.

- **Inputs:** claims, last actual fiscal year from golden record
- **Outputs:** claims with claim_type, label-completeness stats
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - 'E' columns or FY > last reported FY are estimates (never 'verified')
  - A claim labeled 'A' for a year not yet reported is itself an error
  - Ambiguous period -> unlabeled (no guessing)

### VerifierAgent
Check every historical claim against the golden record (never the report's own math), recompute derived figures, verify market/valuation arithmetic, and produce the Data Accuracy score weighted by materiality.

- **Inputs:** labeled claims, golden record, market data, valuation parameters
- **Outputs:** claim-by-claim verification table, accuracy findings, Data Accuracy score (0-100)
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Tolerance = max(metric tolerance, displayed precision)
  - Label-error test: value equals another metric/year in the golden record
  - Upside = target / price - 1 recomputed
  - Price checked vs vendor close on/before report date
  - Unverifiable share >20% caps score at 70; headline/valuation material error caps at 50

### InternalConsistencyAgent
Check the report against itself: same metric/period quoted differently, table arithmetic (incl. forecasts), text vs table.

- **Inputs:** claims
- **Outputs:** consistency findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Same (metric, FY) must agree within displayed precision
  - Gross profit = revenue - COGS in every column
  - Margins/growth in tables = computed from the table's own rows
  - EBITDA >= EBIT; FCF <= CFO

### ClarityAgent
Score how clearly the report presents data (labels, GAAP vs non-GAAP, sources, conflicts, tables, definitions, fiscal calendar).

- **Inputs:** document, claims, consistency findings
- **Outputs:** Data Clarity score (0-100), clarity findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Every rubric item is a measured count, not an opinion
  - Conflicts come from InternalConsistencyAgent only


## L4 Analysis & communication

### ForecastReasonablenessAgent
Test the analyst's forecasts against the company's own history and consensus; demand a reason for every outlier.

- **Inputs:** estimate claims, history via Broker (golden record), consensus via MarketDataAgent
- **Outputs:** forecast score, findings (growth / margin / consensus divergence / scenarios)
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Year-1 growth vs recent max and 3-yr CAGR
  - Named drivers must sum to total growth (pp contributions)
  - EPS growth shown on the adjusted base when the base year had a one-off
  - Tax rate and share-count assumptions disclosed
  - Consensus divergence backed by evidence, not circular
  - Margins vs historical peak (+1pp band)
  - EPS vs consensus (>10% gap needs a variant-perception explanation)
  - Bull/base/bear range present
  - Forecast base year uses the reported actual, not the report's own (possibly wrong) actual

### ValuationIntegrityAgent
Check that the price target follows from a sound, internally consistent valuation and matches the rating.

- **Inputs:** valuation parameters, estimates, market data
- **Outputs:** valuation score, findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Rating consistent with implied upside under the firm's own rating bands
  - Terminal growth <= long-run nominal GDP (3%) and < WACC
  - Terminal value share of EV <= 75%
  - WACC within 6-12%
  - Target P/E vs current P/E re-rating needs justification
  - Price dated within 5 days of publication
  - Sensitivity table present
  - DCF tie-out: PV(FCF) + PV(TV) = EV and (EV + net cash) / diluted shares = target

### ArgumentLogicAgent
Map the argument: thesis -> claims -> evidence. Find unsupported opinions, statements that contradict reported direction (said 'rose', actually fell), and causes misattributed (ignoring QoE one-offs).

- **Inputs:** narrative sentences, direction statements, golden record via Broker, QoE flags
- **Outputs:** logic score, claim-evidence coverage, contradiction findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Narrative arguments built on misstated figures (from VerifierAgent)
  - 'FCF funds returns' tested against the QoE capital-return ratio
  - Unsourced statistics and superlatives
  - Every opinion sentence needs evidence in itself or an adjacent sentence
  - Direction statements re-tested against the golden record
  - Causal statements about a metric hit by a one-off must mention the one-off
  - Thesis stated up front

### RiskBalanceAgent
Check balance: specific, quantified risks, a bear case, and whether the report addresses the QoE flags.

- **Inputs:** document sections, QoE flags
- **Outputs:** risk & QoE-coverage score, findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Risk section >= 3 distinct risks
  - Risks quantified or linked to sensitivity
  - Standard categories covered (regulation, competition, demand, supply chain, valuation)
  - Risks linked to the price target
  - Failure of the core thesis driver listed as a risk
  - Bear/downside case present
  - Every watch/red QoE flag addressed in the text
  - Share of cautionary sentences >= 10%

### ToneObjectivityAgent
Measure objectivity: promotional/absolute language, tone vs rating, tone vs the reported numbers.

- **Inputs:** narrative sentences, rating, golden record
- **Outputs:** tone score, net-tone metric, findings
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Promotional/absolute lexicon hits (10 pts each)
  - Rhetoric without analysis ('underscores', 'deserves a premium')
  - Headline states a forecast as fact
  - Forecasts stated with certainty ('will drive') instead of 'we expect'
  - Counter-arguments present (however/but/bear case); skipped when RiskBalanceAgent already charged one-sidedness
  - Net tone sign consistent with rating
  - Upbeat tone while headline EPS fell must acknowledge the decline

### WritingClarityAgent
Score readability, grammar/spelling, structure (key points first, rating/target on page 1) and jargon.

- **Inputs:** document
- **Outputs:** writing score, findings with exact locations
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Flesch reading ease and sentence length
  - Repeated words / its-it's / common misspellings (6 pts each)
  - Narrative vs table drift: info cross-reference only (deducted once, under clarity)
  - Paragraph fragmentation
  - Chronological order of periods
  - Prose arithmetic foots
  - Table captions sit above their tables
  - Rating, target and price on page 1
  - Undefined acronyms

### ComplianceAgent
Check required research disclosures are present (certification, rating definitions, conflicts, price date, distribution, disclaimer).

- **Inputs:** document
- **Outputs:** compliance score, missing items
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Checklist driven (FINRA 2241 / MiFID II style items); presence only, not legal sign-off
  - A missing pricing date is charged once, by ClarityAgent
  - 10 items: certification, rating definitions, conflicts, price date, distribution, disclaimer, named analyst, IB/compensation, price/rating history, risks-to-target statement

### StructureFlowAgent
Grade organisation and logical flow: does the report lead with its conclusion, follow a sensible order and build its argument?

- **Inputs:** document sections, valuation parameters
- **Outputs:** structure score, findings with locations
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Core sections present: summary, thesis, valuation, risks
  - Canonical order: summary > thesis > financials > valuation > risks > disclosures
  - Rating and target within the first 15% of the text
  - Each key takeaway is developed later in the body
  - Paragraph transitions (connectives) between ideas
  - No section is a 450+ word wall of text
  - One consistent rating throughout

### LLMGraderPanelAgent
Two independent Claude graders (buy-side PM persona, editor/compliance persona) score the A4 rubric with verbatim evidence quotes; an adjudicator resolves gaps >15 pts; blended 50/50 with the rule-based score.

- **Inputs:** report text, golden-record summary, QoE flags, rule-based A4 scores
- **Outputs:** LLM scores per dimension, verified evidence quotes, extra improvement ideas
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Quotes must appear verbatim in the report or the score is discarded
  - Grader disagreement >15 -> adjudicator call
  - Runs only when an API credential is available


## L5 Assurance

### RedTeamAgent
Challenge the graders before the scorecard: remove unevidenced deductions, catch untested or gamed scores, discount findings built on unresolved benchmarks.

- **Inputs:** all findings and dimension scores, reconciliation status
- **Outputs:** adjusted findings, red-team notes
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Deduction without evidence or location -> removed
  - Accuracy finding on an UNRESOLVED benchmark -> halved and marked provisional
  - High risk score with a thin risk section (<60 words) -> capped at 70 (keyword-stuffing guard)
  - Dimension with zero checks run -> marked untested

### RunHealthAgent
Decide whether the run is reliable: extraction coverage, source agreement, unresolved breaks, LLM availability.

- **Inputs:** document, claims, reconciliation, LLM panel status
- **Outputs:** health metrics, provisional flag + reasons
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Numeric coverage >= 50% of numeric tokens mapped to claims
  - Source agreement >= 90% of compared fields
  - No UNRESOLVED benchmark used by a report claim
  - LLM panel ran (else rule-based only, flagged)

### ScorecardAgent
Combine dimension scores with fixed weights, apply gates, and grade the report.

- **Inputs:** accuracy, clarity, A4 dimension scores, LLM panel, QoE coverage, run health
- **Outputs:** overall score + grade, component table, gates applied
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Weights sum to 100
  - Gate: critical EPS/valuation error -> grade capped at C
  - Gate: red QoE flag unaddressed -> -5
  - LLM blend only where the panel produced a verified score

### ImprovementAgent
Turn every deduction into an actionable fix with location, estimated overall-score uplift, priority and effort; list quick wins, strengths, and the data-pipeline questions that need the user.

- **Inputs:** all findings, dimension scores, weights, escalations, LLM panel ideas
- **Outputs:** prioritized improvement plan, score if P1 fixes are made
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Uplift per finding = its share of the dimension's lost points x dimension weight
  - Sum of uplifts <= points lost
  - Every item has a location and a concrete fix

### DiagnosisAgent
Write the conclusion: group every deduction into a few root causes ranked by points lost, give each its evidence, the source it was checked against and a step-by-step fix, and trace the argument chain to show where the logic first breaks down.

- **Inputs:** all findings, improvement plan (uplift per finding), verification rows, golden record + provenance, QoE flags + 10-K accession, valuation parameters, document
- **Outputs:** verdict paragraph, root causes with evidence, sources and fixes, argument chain with first break point, diagnosis.md
- **Source access:** none (Broker / blackboard only)
- **Built-in cross-checks:**
  - Every finding is assigned to exactly one root cause (none dropped)
  - Points per cause = sum of ImprovementAgent uplifts, so causes add up to the points lost
  - Every source cited is a filing accession/XBRL tag, a 10-K note, a vendor field or a report location - never a guess
  - A chain link BREAKS on a critical or major finding; minor findings only make it WEAK
  - The most serious single error (critical first) is named in the verdict even if its cause ranks lower
  - Specific corrections quote the report's wording and the value it should be
