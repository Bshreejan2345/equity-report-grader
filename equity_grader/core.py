"""Core framework: data contract, findings, audit log, blackboard, broker (source isolation), LLM wrapper.

Every agent in the system subclasses `Agent` and declares a SPEC (mission, inputs, outputs,
built-in cross-checks, and which data sources it is allowed to touch). The Broker enforces
those source permissions in code - an agent cannot read a source it is not entitled to.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

# --------------------------------------------------------------------------------------
# Canonical data contract
# --------------------------------------------------------------------------------------
# Canonical units: money -> USD millions, per-share -> USD, share counts -> millions,
# ratios -> decimal (0.462 = 46.2%).

STATUS_MATCH = "MATCH"
STATUS_MATCH_NORM = "MATCH_AFTER_NORMALIZATION"
STATUS_EXPLAINED = "EXPLAINED_VARIANCE"
STATUS_UNRESOLVED = "UNRESOLVED"
STATUS_SINGLE = "SINGLE_SOURCE"


@dataclass
class DataPoint:
    metric: str
    fiscal_year: int
    value: float | None
    source: str
    period_type: str = "FY"            # FY, Q, TTM, YTD, INSTANT
    period_end: str | None = None
    basis: str = "as_reported"         # as_reported, standardized, derived, mock
    currency: str = "USD"
    unit: str = "USD_m"                # USD_m, USD, shares_m, ratio
    sign_convention: str = "natural"   # natural = outflows positive for capex/dividends
    accounting_std: str = "US GAAP"
    source_ref: str = ""               # accession + tag, or vendor field code
    filed: str | None = None
    knowledge_date: str | None = None
    confidence: float = 1.0
    self_check: str = "not_run"
    notes: list[str] = field(default_factory=list)

    def key(self) -> tuple:
        return (self.metric, self.fiscal_year, self.period_type)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Finding:
    agent: str
    dimension: str            # e.g. accuracy, clarity, forecast, valuation, logic, tone ...
    severity: str             # info | minor | major | critical
    message: str
    evidence: str = ""
    location: str = ""
    deduction: float = 0.0    # points lost inside its dimension (0-100 scale)
    fix: str = ""             # concrete improvement suggestion

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------------------
# Audit log + blackboard
# --------------------------------------------------------------------------------------
class AuditLog:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def log(self, agent: str, event: str, data: dict | None = None) -> None:
        self.events.append({"t": round(time.time(), 3), "agent": agent, "event": event, "data": data or {}})

    def dump(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            for e in self.events:
                f.write(json.dumps(e, default=str) + "\n")


class Blackboard(dict):
    """Shared, structured store. Agents post typed artifacts; orchestrator routes them."""


class AccessDenied(Exception):
    pass


class Broker:
    """Routes every data request and enforces source isolation.

    `acl` maps agent name -> set of source names it may read. Sources register a callable.
    Analysis agents (A4) never get direct source access: they call `request_history`, which
    is answered from the reconciled golden record (and logged).
    """

    def __init__(self, audit: AuditLog) -> None:
        self.audit = audit
        self.sources: dict[str, Any] = {}
        self.acl: dict[str, set[str]] = {}

    def register_source(self, name: str, adapter: Any) -> None:
        self.sources[name] = adapter

    def grant(self, agent: str, source: str) -> None:
        self.acl.setdefault(agent, set()).add(source)

    def get_source(self, agent: str, source: str) -> Any:
        if source not in self.acl.get(agent, set()):
            self.audit.log("broker", "ACCESS_DENIED", {"agent": agent, "source": source})
            raise AccessDenied(f"{agent} is not permitted to read {source}")
        self.audit.log("broker", "source_access", {"agent": agent, "source": source})
        return self.sources[source]

    def request_history(self, agent: str, bb: Blackboard, metric: str) -> dict[int, float]:
        gr = bb.get("golden_record", {})
        out = {fy: rec["value"] for (m, fy), rec in gr.items() if m == metric and rec.get("value") is not None}
        self.audit.log("broker", "history_request", {"agent": agent, "metric": metric, "years": sorted(out)})
        return dict(sorted(out.items()))


# --------------------------------------------------------------------------------------
# Optional LLM layer (Claude). Heuristic agents always run; LLM graders are additive.
# --------------------------------------------------------------------------------------
class LLM:
    """backend 'api'    : Anthropic SDK (needs ANTHROPIC_API_KEY or `ant auth login`; billed per token)
       backend 'cli'    : Claude Code CLI in print mode (uses your Claude subscription after `claude /login`)
       backend 'ollama' : local models through Ollama's REST API (default http://localhost:11434)
       backend 'openai' : any OpenAI-compatible chat-completions server (OpenAI, Azure, Gemini's OpenAI endpoint,
                          Groq, Together, OpenRouter, LM Studio, vLLM ...): --llm-base-url + LLM_API_KEY env var
       panel_file       : import grader outputs produced elsewhere (e.g. Claude Code subagents) - no calls made
    """
    DEFAULT_URLS = {"ollama": "http://localhost:11434", "openai": "https://api.openai.com/v1"}

    def __init__(self, enabled: bool, backend: str = "api", model: str | None = None, effort: str = "medium",
                 panel_file: str | None = None, base_url: str | None = None) -> None:
        if model is None:
            model = (os.environ.get("ANTHROPIC_MODEL") or "claude-opus-5-5") if backend in ("api", "cli") else None
        self.enabled, self.backend, self.MODEL, self.effort = enabled, backend, model, effort
        self.panel_file = panel_file
        self.base_url = (base_url or os.environ.get("LLM_BASE_URL") or self.DEFAULT_URLS.get(backend, "")).rstrip("/")
        self.client = None
        self.error: str | None = None
        if enabled and backend in ("ollama", "openai") and not model:
            self.enabled, self.error = False, f"--llm-model is required for backend '{backend}' (e.g. qwen3:14b, gpt-4.1)"
        if enabled and backend == "api":
            try:
                import anthropic  # noqa: F401
                self.client = anthropic.Anthropic()
            except Exception as e:  # pragma: no cover - env dependent
                self.enabled, self.error = False, f"LLM disabled: {e}"
        elif enabled and backend == "cli":
            self.cli = os.environ.get("CLAUDE_CLI") or self._find_cli()
            if not self.cli:
                self.enabled, self.error = False, "Claude Code CLI not found (set CLAUDE_CLI to claude.exe)"

    @staticmethod
    def _find_cli() -> str | None:
        import glob
        import shutil
        hit = shutil.which("claude")
        if hit:
            return hit
        pats = [os.path.expandvars(r"%LOCALAPPDATA%\Claude-Data\*\claude-code\*\*\claude.exe")]
        found = sorted((p for pat in pats for p in glob.glob(pat)), key=os.path.getmtime)
        return found[-1] if found else None

    def _cli_call(self, system: str, prompt: str, schema: dict) -> dict | None:
        import subprocess
        r = subprocess.run([self.cli, "-p", "--model", self.MODEL, "--effort", self.effort, "--output-format", "json",
                            "--json-schema", json.dumps(schema), "--tools", "", "--system-prompt", system],
                           input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=900)
        try:
            out = json.loads(r.stdout)
        except json.JSONDecodeError:
            self.error, self.enabled = f"CLI returned no JSON (rc {r.returncode}): {r.stderr[:200]}", False
            return None
        if out.get("is_error"):
            self.error, self.enabled = f"CLI error: {out.get('result')}", False
            return None
        so = out.get("structured_output")
        return so if so is not None else json.loads(out.get("result", "null"))

    def _http_call(self, system: str, prompt: str, schema: dict) -> dict | None:
        """Provider-neutral JSON call over plain HTTP (no vendor SDK needed)."""
        import requests
        msgs = [{"role": "system", "content": system},
                {"role": "user", "content": prompt + "\n\nReturn ONLY a JSON object matching this JSON schema:\n" + json.dumps(schema)}]
        try:
            if self.backend == "ollama":
                r = requests.post(f"{self.base_url}/api/chat", timeout=1800, json={
                    "model": self.MODEL, "messages": msgs, "stream": False, "format": schema,
                    "options": {"temperature": 0, "num_ctx": 16384}})
                r.raise_for_status()
                text = r.json()["message"]["content"]
            else:
                key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or ""
                headers = {"Authorization": f"Bearer {key}"} if key else {}
                body = {"model": self.MODEL, "messages": msgs, "temperature": 0,
                        "response_format": {"type": "json_schema", "json_schema": {"name": "grades", "schema": schema, "strict": True}}}
                r = requests.post(f"{self.base_url}/chat/completions", headers=headers, json=body, timeout=900)
                if r.status_code == 400:  # server without json_schema support: fall back to plain JSON mode
                    body["response_format"] = {"type": "json_object"}
                    r = requests.post(f"{self.base_url}/chat/completions", headers=headers, json=body, timeout=900)
                r.raise_for_status()
                text = r.json()["choices"][0]["message"]["content"]
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip())
            return json.loads(text)
        except requests.RequestException as e:
            self.error = f"{self.backend} request failed: {e}"
        except (KeyError, ValueError) as e:
            self.error = f"{self.backend} returned unparseable output: {e}"
        self.enabled = False
        return None

    def json_call(self, system: str, prompt: str, schema: dict, effort: str | None = None) -> dict | None:
        """One structured call. Returns parsed JSON or None (and records the error)."""
        if not self.enabled:
            return None
        if self.backend == "cli":
            return self._cli_call(system, prompt, schema)
        if self.backend in ("ollama", "openai"):
            return self._http_call(system, prompt, schema)
        if self.client is None:
            return None
        effort = effort or self.effort
        import anthropic
        kwargs = dict(model=self.MODEL, max_tokens=16000, system=system, messages=[{"role": "user", "content": prompt}],
                      output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}})
        try:
            if os.environ.get("ANTHROPIC_SERVER_FALLBACK", "").lower() in ("1", "true", "yes"):  # opt-in beta
                resp = self.client.beta.messages.create(**kwargs, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            else:
                resp = self.client.messages.create(**kwargs)
            if resp.stop_reason == "refusal":
                self.error = "model refused"
                return None
            text = "".join(b.text for b in resp.content if b.type == "text")
            return json.loads(text)
        except anthropic.RateLimitError as e:
            self.error = f"rate limited: {e}"
        except anthropic.APIStatusError as e:
            self.error = f"API error {e.status_code}: {e.message}"
        except anthropic.APIConnectionError as e:
            self.error = f"connection error: {e}"
        except Exception as e:  # auth missing etc.
            self.error = f"LLM call failed: {e}"
        self.enabled = False
        return None


# --------------------------------------------------------------------------------------
# Agent base + run context
# --------------------------------------------------------------------------------------
@dataclass
class RunContext:
    ticker: str
    knowledge_date: str
    report_path: str
    out_dir: str
    audit: AuditLog
    broker: Broker
    bb: Blackboard
    llm: LLM
    config: dict = field(default_factory=dict)


class Agent:
    NAME = "Agent"
    LAYER = ""
    MISSION = ""
    INPUTS: list[str] = []
    OUTPUTS: list[str] = []
    CROSS_CHECKS: list[str] = []
    SOURCE_ACCESS: list[str] = []

    def __init__(self, ctx: RunContext) -> None:
        self.ctx = ctx
        for s in self.SOURCE_ACCESS:
            ctx.broker.grant(self.NAME, s)

    def log(self, event: str, **data: Any) -> None:
        self.ctx.audit.log(self.NAME, event, data)

    def finding(self, **kw: Any) -> Finding:
        return Finding(agent=self.NAME, **kw)

    @classmethod
    def spec(cls) -> dict:
        return {
            "name": cls.NAME, "layer": cls.LAYER, "mission": cls.MISSION, "inputs": cls.INPUTS,
            "outputs": cls.OUTPUTS, "cross_checks": cls.CROSS_CHECKS, "source_access": cls.SOURCE_ACCESS,
        }

    def run(self) -> Any:  # pragma: no cover - abstract
        raise NotImplementedError


def pct(x: float | None, d: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:.{d}f}%"


def rel_diff(a: float, b: float) -> float:
    if a == b:
        return 0.0
    base = max(abs(a), abs(b), 1e-12)
    return abs(a - b) / base


def env_flag(name: str) -> bool:
    return os.environ.get(name, "").lower() in {"1", "true", "yes"}
