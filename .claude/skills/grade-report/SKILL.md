---
name: grade-report
description: Grade an equity research report with the multi-agent grader in this repo, including the two-persona Claude panel run as subagents on the user's Claude plan. Use when the user asks to grade, score or review an equity/broker research report file.
---

# Grade an equity research report

Arguments (ask only for what is missing; the user may give them inline):
- report path (PDF, DOCX, HTML, XML, JSON or TXT)
- **mode**: ask the user to choose if they haven't said:
  - `full` (data-verified): every figure is checked against SEC filings and vendor data, then the analysis is judged. Needs a US SEC filer.
  - `semantic` (presentation-only exam): the report's numbers are taken as given, and the report is marked like an exam script on structure, logic flow, readability, argument and data presentation. Works for any company or market, and no external data is read.
- ticker and report publication date YYYY-MM-DD: **full mode only**

Add `--mode <mode>` to every pipeline command below. In semantic mode, leave out `--ticker` and `--knowledge-date`.

Python (call it `$py`): use `python` if it is on PATH; otherwise `"$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"` on Windows, or `python3` on macOS/Linux. Run every command from the repo root.
Output folder: `output/<file-stem>` (call it `<out>`).

## Steps

1. **Rule-based run** (this also writes `<out>/panel_brief.json`):
   `& $py -m equity_grader.pipeline --report <report> --ticker <ticker> --knowledge-date <date> --out <out>`
   If it fails, show the error and stop.

2. **Panel graders.** Spawn two subagents in parallel (general-purpose, model `opus`, effort `medium`): one with the `pm` persona and one with the `editor` persona. Give each one this brief:
   - Read ONLY `<out>/panel_brief.json`. Open no other file in the repo (no scorecard, code or answer key), so the grade stays independent.
   - Grade `report_text` against `rubric` in the given persona, using `context` (filing facts and quality-of-earnings flags) to judge correctness.
   - Output JSON that exactly matches `schema`: one entry for each of forecast, valuation, logic, risk, tone, writing and compliance. Each `evidence_quote` must be copied word for word from `report_text`.
   - Write only the JSON to `<out>/panel_pm.json` or `<out>/panel_editor.json`, then reply with the seven scores.

3. **Adjudicate** only if the two graders differ by more than 15 points on any dimension. Spawn one more subagent with the same brief and the "adjudicator" role, telling it which dimensions to re-grade. It writes `<out>/panel_adjudicator.json`.

4. **Final run with the panel:**
   `& $py -m equity_grader.pipeline --report <report> --ticker <ticker> --knowledge-date <date> --out <out> --panel-file <out>`

5. **Report back** from `<out>/scorecard.md` and `<out>/diagnosis.md`, briefly:
   - The overall score, the grade, and whether it is provisional (and why). In semantic mode, give the exam mark, the band (Distinction/Merit/Pass/Fail) and the marks-by-question table.
   - **The conclusion:** the verdict paragraph; the top 3 root causes, each with the source it was checked against and how to fix it; and where the argument first breaks, with its quote. Use the exact corrections from `diagnosis.md`.
   - A table of dimension scores: rules vs PM vs editor.
   - The top 5 items from section 7, "What could be improved", each with its estimated uplift and location.
   - Any "Data questions for you" (reconciliation escalations): ask the user these, do not answer them yourself.
   - A link to `<out>/scorecard.md`.

## Notes
- FactSet data is a MOCK fixture (see README). Say so if the user treats vendor values as real.
- Non-US companies are not on EDGAR: entity resolution will fail. Say that a local-regulator adapter is needed.
- Never send the report or its contents to any service other than the subagents above.
