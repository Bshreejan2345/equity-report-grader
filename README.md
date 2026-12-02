# Equity report grader (multi-agent prototype)

> **Also in this repo: [Portfolio Lab](PORTFOLIO_LAB.md)**, which gives risk and performance analytics (CAPM, Sharpe, Sortino, M², Black-Litterman, portfolio risk and attribution) as a Windows app, a browser page or a CLI.

Scores a sell-side equity research report (PDF, DOCX, HTML, XML, JSON, TXT), then lists what to improve, ranked by score impact. There are two ways to judge a report:

- `--mode full` (data-verified): checks every figure against SEC filings and vendor data, then judges the analysis.
- `--mode semantic` (presentation-only exam): takes the numbers as given and marks the report like an exam script for structure, logic flow, readability, argument and data presentation. It returns marks per question and a Distinction/Merit/Pass/Fail band.

- **Desktop app (Windows):** double-click `EquityGrader.pyw`, or build `EquityGrader.exe` with `python build_app.py --shortcut`. Pick a report, choose the mode, press Grade, and watch the 32 agents work; the results open in tabs (conclusion, scores, fix list, full report). See [RUNNING.md](RUNNING.md#0-desktop-app-windows).
- **[RUNNING.md](RUNNING.md)**: how to run it with no LLM, with Claude (VS Code or CLI), with Ollama, or with any OpenAI-compatible LLM.
Every run opens with a **conclusion**: what went wrong, the root causes ranked by points lost, the source each one was checked against, how to fix it, and the point where the report's argument first breaks down.

- **[AGENTS.md](AGENTS.md)**: all 32 agents, with their inputs, outputs and built-in cross-checks.
- `examples/`: scorecards and diagnoses for a flawed dummy report and a corrected control version, in both modes.
- `python build_bundle.py` builds `dist/equity_grader_bundle.zip` plus `dist/ALL_SOURCE.md` (every source line in one file).

## Run it

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $py make_dummy_report.py                                   # builds the dummy reports in reports/
& $py -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --ticker AAPL --knowledge-date 2024-11-18 --out output/run1
& $py -m equity_grader.pipeline --agents-doc                 # regenerates AGENTS.md from the code
& $py -m pytest -v                                           # tests: scoring invariants, extraction, AAPL regression
```

The tests in `tests/` check that score caps and red-team rescoring hold, that fix-list uplifts never add up to more than the points lost, that each defect is deducted by one agent only, and that the corrected dummy report beats the flawed one. Full-mode tests use the SEC cache in `cache/` and are skipped when it is missing.

### Claude grader panel (optional)

There are three ways to add the two Claude graders (portfolio manager and editor). Default model `claude-opus-5-5`, effort `medium`:

| Option | Command flags | Billing |
|---|---|---|
| API | `--llm` | Anthropic API key (`ANTHROPIC_API_KEY`), billed per token |
| Claude subscription via the CLI | `--llm --llm-backend cli` | Your Claude plan. Run `claude /login` once in a terminal first; set `CLAUDE_CLI` if `claude` is not on PATH |
| Import grades made elsewhere | `--panel-file <folder>` | No model calls. The folder holds `panel_pm.json` / `panel_editor.json`, produced from the run's `panel_brief.json` (e.g. by Claude Code subagents) |

Every run writes `panel_brief.json`, which holds the inputs the graders receive. Any grader score whose evidence quote is not found in the report (ignoring spacing, curly quotes, dashes and punctuation; at least 85% overlap) is discarded. If one grader fails, the other still counts. If no panel runs, the scorecard says so and uses rule-based scores only.

## Outputs (per run)

| File | What it holds |
|---|---|
| `scorecard.md` | Opens with **"Conclusion: what went wrong"**, then the score, grade, breakdown, reconciliation, QoE flags, claim-by-claim checks, findings, and **"What could be improved"** |
| `diagnosis.md` | The full conclusion: each root cause with every issue, the quote from the report, the source it was checked against (SEC accession and XBRL tag, 10-K note, or the report's own table), and step-by-step fixes; plus the argument chain link by link |
| `scorecard.json` | The same content, machine-readable |
| `benchmark.json` | Golden record: agreed value, status, agreeing sources and confidence for each field |
| `reconciliation_log.json` | Every break between sources, the hypotheses tested, and escalations to you |
| `audit_log.jsonl` | Every agent action and source access, including denied ones |

## What is real and what is mocked

- **Real:** SEC EDGAR XBRL facts and 10-K text (point-in-time as of `--knowledge-date`), all agent logic and all checks.
- **Mocked:** FactSet. The fixture in `cache/factset_mock_*.json` is built from the filings, then given realistic vendor quirks: shares delivered in thousands, capex with a negative sign, dividends shifted one year, debt that includes leases, and one unexplained EPS difference. The share price and consensus figures are illustrative.
- To go live, implement `FactSetLiveAdapter` in `equity_grader/agents/sources.py` with the same interface as the mock. Bloomberg and Capital IQ plug in the same way: `BloombergAgent` / `CapIQAgent` stubs.

## Layout

```
equity_grader/
  core.py          data contract, Finding, Broker (source isolation), audit log, LLM wrapper
  metrics.py       metric dictionary: XBRL tags, aliases, units, materiality, tolerances
  agents/sources.py    L0-L1: entity resolution, EDGAR, FactSet, plug-ins, self-checks, market data
  agents/reconcile.py  L2: reconciliation (fingerprints, rounds, escalation) + golden record
  agents/qoe.py        L2: quality of earnings from the 10-K
  agents/report.py     L3: ingestion, table/claim extraction, labeling, verification, consistency, clarity
  agents/semantics.py  L4: forecast, valuation, logic, risk/QoE, tone, writing, compliance, LLM panel, red team
  agents/presentation.py  presentation-only mode: report-as-data baseline, structure and flow
  agents/scoring.py    L5: run health, scorecard, improvement plan
  agents/diagnosis.py  L5: the conclusion - root causes, sources, fixes, where the logic breaks
  pipeline.py      orchestrator + report writer
  app.py           Windows desktop app (tkinter): set up a run, live agent status, results in tabs
EquityGrader.pyw       double-click launcher for the desktop app
build_app.py           builds dist/EquityGrader/EquityGrader.exe (PyInstaller) + a zip to share
make_dummy_report.py   dummy report (with planted errors) + corrected control version
```
