# How to run the equity report grader

The grader is 32 agents in plain Python. The rule-based agents always run and need **no LLM**. An LLM is only used for the optional two-grader panel: a portfolio-manager grader and an editor grader, plus a tie-breaker when they disagree. You can run that panel on Claude, on a local model through Ollama, or on any OpenAI-compatible LLM.

## 0. Desktop app (Windows)

The easiest way in. It runs the same 32 agents as the command line, in a window.

**Open it:**
- Built app: double-click **Equity Report Grader** on the desktop, or `dist\EquityGrader\EquityGrader.exe`. No Python needed. To share it, send `dist\EquityGrader-windows.zip`; the other person unzips it and runs `EquityGrader.exe` (keep the `_internal` folder next to it).
- From the source: double-click `EquityGrader.pyw`, or run `python -m equity_grader.app`.

**Use it:**
1. **Report:** Browse to a PDF, Word, HTML, XML, JSON or text file, or press **Try a sample**.
2. **How to judge it:** Data-verified (enter the ticker and publication date) or Presentation-only exam.
3. **AI grader panel (optional):** Off, Ollama, an OpenAI-compatible server, the Claude Code CLI, or the Anthropic API. An API key typed here is used for that run only and never saved.
4. **Save results to:** leave blank for `Documents\EquityGrader\<report>`.
5. Press **Grade report**. The **Agents** tab shows each agent running and finishing; select one to see its job and cross-checks.

**Results tabs:**
- **Conclusion:** the verdict, the argument chain as coloured tiles (green holds, amber weak, red breaks; the outlined tile is the first break; click any tile), and the root causes. Click a cause for its quotes, sources and fixes.
- **Scores:** marks by exam question or score by component, plus every dimension.
- **Fix list:** every fix with priority, estimated uplift and location.
- **Full report** and **Log**.
- **Open scorecard**, **Open diagnosis** and **Open folder** open the saved files. **File > Open previous result** reloads any earlier run from its `scorecard.json`.

**Rebuild the .exe** after changing the code:
```powershell
python -m pip install pyinstaller pillow
```
```powershell
python build_app.py --shortcut
```
The build is in `dist\EquityGrader\`. The app caches SEC downloads in `%LOCALAPPDATA%\EquityGrader\cache`.

## 1. Install (once)

1. Install Python 3.10 or newer from python.org (tick "Add to PATH").
2. Unzip `equity_grader_bundle.zip` and open a terminal in the `equity_grader_bundle` folder.
3. Install the packages:
```powershell
python -m pip install -r requirements.txt
```
4. Build the two dummy reports (optional; they are already in `reports/`):
```powershell
python make_dummy_report.py
```

The first run downloads SEC EDGAR data into `cache/`, so it needs internet. Later runs reuse the cache.

## 2. Choose how the report is judged (`--mode`)

| Mode | What it does | Needs | Output |
|---|---|---|---|
| `full`: data-verified | Pulls the company's SEC filings and vendor data, reconciles them, checks every figure in the report, reads the 10-K for earnings quality, then judges the analysis and writing | A US SEC filer, a ticker and the publication date | Score out of 100 and an Aâ€“F grade |
| `semantic`: presentation-only exam | Takes the report's numbers as given and marks it like an exam script: structure and logical flow, argument and evidence, readability, data presentation, forecast and valuation reasoning, risk balance, tone | Just the report: any company, any market, no internet needed | Marks out of 100 by question, plus a Distinction / Merit / Pass / Fail band |

If you leave out `--mode` in a terminal, the program asks you to choose. Exam bands: Distinction 85+, Merit 70â€“84, Pass 55â€“69, Fail below 55.

```powershell
python -m equity_grader.pipeline --mode semantic --report reports/dummy_AAPL_initiation.pdf --out output/exam1
```

The exam also checks the report against itself. In the dummy report, it catches an upside that doesn't match the target and price, narrative figures that contradict its own tables, and a DCF whose equity bridge gives $192 per share, not the $260 target.

## 3. Run with rules only (no LLM)

```powershell
python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --ticker AAPL --knowledge-date 2024-11-18 --out output/run1
```

Open `output/run1/scorecard.md`. It opens with **"Conclusion: what went wrong"**:
- a one-paragraph verdict (main problem, the most serious single error, where the argument breaks, what fixing the top causes is worth);
- the root causes ranked by points lost, each with where it is, what it was checked against and how to fix it;
- the argument chain (headline > thesis > evidence > numbers > forecast > valuation > target/rating > counter-case), with each link marked holds / WEAK / BREAKS and the first break quoted.

`diagnosis.md` has the same conclusion in full detail: every issue with its quote and source, and exact corrections such as "p1: '4%' should be 2.0% (revenue growth FY2024)". In full mode the sources are SEC accession numbers and XBRL tags, or the 10-K note and its sentence; in semantic mode they are the report's own tables and inputs. The scorecard's last section, "What could be improved", is the ranked list of individual fixes.

| Flag | Meaning |
|---|---|
| `--report` | The report file: PDF, DOCX, HTML, XML, JSON or TXT |
| `--ticker` | A US SEC filer. Non-US companies need a local-regulator adapter |
| `--knowledge-date` | The report's publication date. All data is taken as of this date |
| `--out` | The output folder |

## 4. Add an LLM grader panel

Pick **one** option. Every option reads the same `panel_brief.json` (the report text, filing facts, earnings-quality flags and rubric) and returns the same JSON. Any grade whose evidence quote is not in the report is thrown away (quotes are matched after ignoring spacing, curly quotes, dashes and punctuation, and must overlap the report text by at least 85%), so a model that invents quotes can't move the score.

### Option A: Claude in VS Code (Claude Max/Pro plan, no API key)

1. Install VS Code and the **Claude Code** extension (by Anthropic), then sign in with your Claude account.
2. Open the bundle folder in VS Code (File > Open Folder) and trust it.
3. In the Claude Code panel, type:
```
/grade-report reports/dummy_AAPL_initiation.pdf AAPL 2024-11-18
```
Claude runs the rule-based pass, launches the two Opus graders as subagents at medium effort, adds a tie-breaker if needed, imports the grades (`--panel-file`) and summarizes the result. The workflow is defined in `.claude/skills/grade-report/SKILL.md`; edit it to change the model, effort or personas.

**Same Claude plan, from a terminal:** run `claude /login` once, then use the CLI backend:
```powershell
python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --out output/claude_cli --llm --llm-backend cli --llm-model claude-opus-5-5 --llm-effort medium
```
If `claude` is not on PATH, set `CLAUDE_CLI` to the full path of `claude.exe`.

### Option B: Ollama (local, free, private: the report never leaves your PC)

1. Install Ollama from ollama.com, then pull a model:
```powershell
ollama pull qwen3:14b
```
2. Run:
```powershell
python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --out output/ollama --llm --llm-backend ollama --llm-model qwen3:14b
```

- Use `--llm-base-url http://<host>:11434` if Ollama runs on another machine.
- Models of about 14B parameters or more are needed; smaller models often fail the word-for-word quote check, so their grades are dropped.
- Expect a few minutes per report on a laptop GPU.

### Option C: any other LLM through an OpenAI-compatible API

Set the key once per terminal, then point `--llm-base-url` at the provider:
```powershell
$env:LLM_API_KEY = "<your key>"
```
```powershell
python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --out output/other --llm --llm-backend openai --llm-base-url <URL> --llm-model <MODEL>
```

| Provider | `--llm-base-url` |
|---|---|
| OpenAI | `https://api.openai.com/v1` |
| Google Gemini | `https://generativelanguage.googleapis.com/v1beta/openai` |
| OpenRouter (many models) | `https://openrouter.ai/api/v1` |
| Groq | `https://api.groq.com/openai/v1` |
| Azure OpenAI | `https://<resource>.openai.azure.com/openai/deployments/<deployment>` (see your Azure portal) |
| LM Studio (local) | `http://localhost:1234/v1` (no key) |
| vLLM / other self-hosted | `http://<host>:8000/v1` |
| Ollama's OpenAI endpoint | `http://localhost:11434/v1` (no key) |

Use the model name exactly as the provider lists it. The grader first asks for strict JSON-schema output and falls back to plain JSON mode if the server doesn't support it.

### Option D: Anthropic API (pay per token)

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"
```
```powershell
python -m equity_grader.pipeline --report reports/dummy_AAPL_initiation.pdf --out output/api --llm --llm-model claude-opus-5-5 --llm-effort medium
```

Set `ANTHROPIC_MODEL` to change the default model for the API and CLI options without a flag. Set `ANTHROPIC_SERVER_FALLBACK=1` to opt in to server-side model fallback (a beta); it is off by default.

### Option E: any chat UI, by hand

Open `output/<run>/panel_brief.json`, paste it into any LLM chat, and ask for the JSON described in its `schema` field. Do this twice, once as the `pm` persona and once as the `editor` persona. Save the answers as `panel_pm.json` and `panel_editor.json` in the same folder, then import them:
```powershell
python -m equity_grader.pipeline --report <report> --out output/<run> --panel-file output/<run>
```

## 5. Running from VS Code without chat

- **Terminal > Run Task** (Ctrl+Shift+B): Grade report, Grade report + local Ollama panel, Grade report + import panel grades, Build dummy reports, Build bundle, Regenerate AGENTS.md, Install requirements.
- **Run and Debug** (Ctrl+Shift+D, then F5): the same runs, plus Claude CLI and OpenAI-compatible options. You can set breakpoints in any agent.
- Tasks and debug configs use the interpreter you select once with Ctrl+Shift+P > "Python: Select Interpreter". This needs the Python extension (by Microsoft).

## 6. Tests

```powershell
python -m pytest -v
```
The suite checks the scoring rules (caps, red-team rescoring, fix-list uplifts never above the points lost, one agent per deduction, LLM-panel attribution), the extraction rules (hypotheticals, periods, one-off amounts and their sign) and that the corrected dummy report beats the flawed one. It takes a few seconds and needs no LLM. The full-mode test is skipped if `cache/` has no SEC data yet.

## 7. Privacy and data

- **Rules only and Ollama:** the report stays on your machine. Only public SEC data is downloaded.
- **Claude, OpenAI-compatible and Anthropic API options:** the report text is sent to that provider. Check that you are allowed to share the report.
- **FactSet data is a mock fixture** built from the filings, with realistic quirks added. Its prices and consensus figures are illustrative. Implement `FactSetLiveAdapter` in `equity_grader/agents/sources.py` to use the real feed.

## 8. What is where

| Path | Contents |
|---|---|
| `equity_grader/core.py` | Data format, findings, audit log, source-isolation broker, all LLM backends |
| `equity_grader/metrics.py` | Metric dictionary: XBRL tags, aliases, units, materiality, tolerances |
| `equity_grader/agents/sources.py` | Entity resolution, EDGAR, FactSet (mock), Bloomberg/CapIQ stubs, self-checks, market data |
| `equity_grader/agents/reconcile.py` | Reconciliation (error fingerprints, rounds, escalation) and the golden record |
| `equity_grader/agents/qoe.py` | Quality of earnings from the 10-K |
| `equity_grader/agents/report.py` | Ingestion, table and claim extraction, labeling, verification, consistency, clarity |
| `equity_grader/agents/semantics.py` | Forecast, valuation, logic, risk, tone, writing, compliance, LLM panel, red team |
| `equity_grader/agents/presentation.py` | Presentation-only mode: report-as-data baseline, structure and logical flow |
| `equity_grader/agents/scoring.py` | Run health, scorecard, improvement plan |
| `equity_grader/agents/diagnosis.py` | The conclusion: root causes, sources, fixes, argument chain |
| `equity_grader/pipeline.py` | Orchestrator, output writer, command-line interface |
| `equity_grader/app.py` | Windows desktop app |
| `EquityGrader.pyw`, `build_app.py` | App launcher; builds `EquityGrader.exe` |
| `AGENTS.md` | Every agent's mission, inputs, outputs and built-in cross-checks |
| `examples/` | Scorecards and diagnoses for the flawed and corrected dummy reports, in both modes |
