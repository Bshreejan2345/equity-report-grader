"""Equity Report Grader - Windows desktop app (tkinter, no extra GUI dependencies).

Run:   python -m equity_grader.app        (or double-click EquityGrader.pyw / the built EquityGrader.exe)

Left : set up a run (report, mode, ticker/date, optional AI grader panel, output folder) and press Grade.
Right: tabs - Agents (live status of all 32), Conclusion (verdict, root causes, argument chain),
       Scores, Fix list, Full report, Log.
The grading itself is the same pipeline as the command line; this window only drives it and shows the results.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import queue
import sys
import threading
import time
import traceback
import webbrowser
from datetime import date

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import pipeline

APP_NAME = "Equity Report Grader"
FROZEN = getattr(sys, "frozen", False)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAMPLES = os.path.join(BASE, "reports")
OUT_ROOT = (os.path.join(os.path.expanduser("~"), "Documents", "EquityGrader") if FROZEN
            else os.path.join(BASE, "output"))

FONT = "Segoe UI"
C = {"bg": "#f6f7f9", "panel": "#ffffff", "ink": "#1f2328", "muted": "#59636e", "line": "#d0d7de",
     "accent": "#0b5cad", "good": "#1a7f37", "warn": "#9a6700", "bad": "#cf222e",
     "good_bg": "#dafbe1", "warn_bg": "#fff8c5", "bad_bg": "#ffebe9", "idle_bg": "#eaeef2"}

BACKENDS = [("Off: rules only (no AI)", None),
            ("Ollama: local model, free and private", "ollama"),
            ("OpenAI-compatible server (OpenAI, Gemini, Groq, LM Studio...)", "openai"),
            ("Claude Code CLI: your Claude plan", "cli"),
            ("Anthropic API: pay per token", "api")]
DEFAULT_URL = {"ollama": "http://localhost:11434", "openai": "https://api.openai.com/v1"}
DEFAULT_MODEL = {"ollama": "qwen3:14b", "cli": "claude-opus-5-5", "api": "claude-opus-5-5", "openai": ""}

SEMANTIC_RUNS = {"IngestionAgent", "TableExtractorAgent", "ReportBaselineAgent", "ClaimExtractorAgent", "LabelerAgent",
                 "InternalConsistencyAgent", "ClarityAgent"} | {a.NAME for a in pipeline.A4_AGENTS + pipeline.L5_AGENTS}
NOT_CONNECTED = {"BloombergAgent", "CapIQAgent"}


def score_color(s: float) -> str:
    return C["good"] if s >= 85 else C["warn"] if s >= 65 else C["bad"]


def open_path(p: str) -> None:
    if os.path.exists(p):
        os.startfile(p) if os.name == "nt" else webbrowser.open(f"file://{p}")


class ScrollText(ttk.Frame):
    """Read-only text with a scrollbar and a few tags."""

    def __init__(self, master, height=10, **kw):
        super().__init__(master)
        self.t = tk.Text(self, wrap="word", height=height, relief="flat", bg=C["panel"], fg=C["ink"], padx=10, pady=8,
                         font=(FONT, 10), borderwidth=0, highlightthickness=1, highlightbackground=C["line"], **kw)
        sb = ttk.Scrollbar(self, command=self.t.yview)
        self.t.configure(yscrollcommand=sb.set)
        self.t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.t.tag_configure("h", font=(FONT, 12, "bold"), spacing1=6, spacing3=4)
        self.t.tag_configure("b", font=(FONT, 10, "bold"))
        self.t.tag_configure("muted", foreground=C["muted"])
        self.t.tag_configure("quote", foreground="#3d4b5c", font=(FONT, 10, "italic"), lmargin1=18, lmargin2=18)
        self.t.tag_configure("bullet", lmargin1=12, lmargin2=26)
        self.t.tag_configure("bad", foreground=C["bad"], font=(FONT, 10, "bold"))
        self.t.tag_configure("warn", foreground=C["warn"], font=(FONT, 10, "bold"))
        self.t.tag_configure("good", foreground=C["good"], font=(FONT, 10, "bold"))
        self.t.tag_configure("mono", font=("Consolas", 10))
        self.t.configure(state="disabled")

    def set(self, parts: list[tuple[str, str]] | str) -> None:
        self.t.configure(state="normal")
        self.t.delete("1.0", "end")
        if isinstance(parts, str):
            parts = [(parts, "")]
        for text, tag in parts:
            self.t.insert("end", text, tag)
        self.t.configure(state="disabled")
        self.t.yview_moveto(0)

    def append(self, text: str, tag: str = "") -> None:
        self.t.configure(state="normal")
        self.t.insert("end", text, tag)
        self.t.configure(state="disabled")
        self.t.see("end")


class BarChart(tk.Canvas):
    """Horizontal bars: (label, value, max, note)."""

    def __init__(self, master, **kw):
        super().__init__(master, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"], **kw)
        self.rows: list[tuple[str, float, float, str]] = []
        self.bind("<Configure>", lambda e: self.draw())

    def set(self, rows):
        self.rows = rows
        self.configure(height=max(60, 30 * len(rows) + 20))
        self.draw()

    def draw(self):
        self.delete("all")
        w = max(self.winfo_width(), 400)
        import tkinter.font as tkfont
        f = tkfont.Font(family=FONT, size=10)
        lx = 14
        bx = lx + 20 + max([f.measure(r[0]) for r in self.rows] + [80])  # label column fits the longest label
        bw = max(120, w - bx - 150)
        for i, (lab, v, mx, note) in enumerate(self.rows):
            y = 14 + 30 * i
            pct = 100 * v / mx if mx else 0
            self.create_text(lx, y + 9, text=lab, anchor="w", font=(FONT, 10), fill=C["ink"])
            self.create_rectangle(bx, y, bx + bw, y + 18, fill=C["idle_bg"], outline="")
            self.create_rectangle(bx, y, bx + bw * min(pct, 100) / 100, y + 18, fill=score_color(pct), outline="")
            self.create_text(bx + bw + 10, y + 9, text=note, anchor="w", font=(FONT, 10, "bold"), fill=C["ink"])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = int(sw * 0.86), int(sh * 0.86)
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 3)}")
        self.minsize(min(w, 1100), min(h, 680))
        self.configure(bg=C["bg"])
        self.q: queue.Queue = queue.Queue()
        self.running = False
        self.result: dict | None = None
        self.out_dir: str | None = None
        self.t0: dict[str, float] = {}
        self._styles()
        self._menu()
        self._layout()
        self._fill_agents()
        self.on_mode()
        self.on_backend()
        self.after(100, self._poll)

    # ------------------------------------------------------------------ look
    def _styles(self):
        st = ttk.Style(self)
        if "vista" in st.theme_names():
            st.theme_use("vista")
        st.configure(".", font=(FONT, 10))
        st.configure("Side.TFrame", background=C["bg"])
        st.configure("Side.TLabel", background=C["bg"], foreground=C["ink"])
        st.configure("Muted.TLabel", background=C["bg"], foreground=C["muted"], font=(FONT, 9))
        st.configure("Head.TLabel", background=C["bg"], foreground=C["ink"], font=(FONT, 11, "bold"))
        st.configure("Title.TLabel", background=C["bg"], foreground=C["accent"], font=(FONT, 16, "bold"))
        st.configure("Side.TRadiobutton", background=C["bg"])
        st.configure("Side.TCheckbutton", background=C["bg"])
        st.configure("Big.TButton", font=(FONT, 12, "bold"), padding=(10, 8))
        st.configure("Treeview", rowheight=26, font=(FONT, 10))
        st.configure("Treeview.Heading", font=(FONT, 10, "bold"))
        st.configure("TNotebook.Tab", padding=(14, 6), font=(FONT, 10))

    def _menu(self):
        m = tk.Menu(self)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label="Open report...", command=self.browse_report, accelerator="Ctrl+O")
        f.add_command(label="Open previous result...", command=self.open_previous)
        f.add_command(label="Open output folder", command=lambda: open_path(self.out_dir or OUT_ROOT))
        f.add_separator()
        f.add_command(label="Exit", command=self.destroy)
        m.add_cascade(label="File", menu=f)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label="How it works", command=self.show_help)
        h.add_command(label="About", command=lambda: messagebox.showinfo(
            APP_NAME, f"{APP_NAME}\n32 agents that score sell-side equity research reports.\n\n"
                      "FactSet data in this build is a MOCK fixture; SEC EDGAR data is real."))
        m.add_cascade(label="Help", menu=h)
        self.config(menu=m)
        self.bind("<Control-o>", lambda e: self.browse_report())

    def _layout(self):
        side = ttk.Frame(self, style="Side.TFrame", padding=(16, 12))
        side.pack(side="left", fill="y")
        main = ttk.Frame(self, padding=(4, 10, 12, 10), style="Side.TFrame")
        main.pack(side="left", fill="both", expand=True)
        self._side(side)
        self._main(main)

    def _side(self, s):
        ttk.Label(s, text=APP_NAME, style="Title.TLabel").pack(anchor="w")
        ttk.Label(s, text="32 agents grade an equity research report", style="Muted.TLabel").pack(anchor="w", pady=(0, 10))

        ttk.Label(s, text="1. Report", style="Head.TLabel").pack(anchor="w", pady=(6, 2))
        self.v_report = tk.StringVar()
        r = ttk.Frame(s, style="Side.TFrame")
        r.pack(fill="x")
        ttk.Entry(r, textvariable=self.v_report, width=34).pack(side="left", fill="x", expand=True)
        ttk.Button(r, text="Browse...", command=self.browse_report).pack(side="left", padx=(6, 0))
        sr = ttk.Frame(s, style="Side.TFrame")
        sr.pack(fill="x", pady=(4, 0))
        ttk.Label(sr, text="PDF, Word, HTML, XML, JSON or text.", style="Muted.TLabel").pack(side="left")
        if os.path.isdir(SAMPLES):
            ttk.Button(sr, text="Try a sample", command=self.load_sample).pack(side="right")

        ttk.Label(s, text="2. How to judge it", style="Head.TLabel").pack(anchor="w", pady=(14, 2))
        self.v_mode = tk.StringVar(value="full")
        ttk.Radiobutton(s, text="Data-verified: check every figure against SEC\nfilings and vendor data, then judge the analysis",
                        variable=self.v_mode, value="full", command=self.on_mode, style="Side.TRadiobutton").pack(anchor="w")
        ttk.Radiobutton(s, text="Presentation-only exam: take the numbers as\ngiven; mark structure, logic, writing, argument",
                        variable=self.v_mode, value="semantic", command=self.on_mode, style="Side.TRadiobutton").pack(anchor="w", pady=(4, 0))

        self.f_data = ttk.Frame(s, style="Side.TFrame")
        self.f_data.pack(fill="x", pady=(8, 0))
        ttk.Label(self.f_data, text="Ticker (US SEC filer)", style="Side.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self.f_data, text="Publication date", style="Side.TLabel").grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.v_ticker = tk.StringVar(value="AAPL")
        self.v_date = tk.StringVar(value=date.today().isoformat())
        self.e_ticker = ttk.Entry(self.f_data, textvariable=self.v_ticker, width=12)
        self.e_ticker.grid(row=1, column=0, sticky="w")
        self.e_date = ttk.Entry(self.f_data, textvariable=self.v_date, width=14)
        self.e_date.grid(row=1, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.f_data, text="YYYY-MM-DD; data is taken as of this date", style="Muted.TLabel").grid(
            row=2, column=0, columnspan=2, sticky="w")

        ttk.Label(s, text="3. AI grader panel (optional)", style="Head.TLabel").pack(anchor="w", pady=(14, 2))
        self.v_backend = tk.StringVar(value=BACKENDS[0][0])
        cb = ttk.Combobox(s, textvariable=self.v_backend, values=[b[0] for b in BACKENDS], state="readonly", width=44)
        cb.pack(fill="x")
        cb.bind("<<ComboboxSelected>>", lambda e: self.on_backend())
        self.f_llm = ttk.Frame(s, style="Side.TFrame")
        self.f_llm.pack(fill="x", pady=(6, 0))
        self.v_model, self.v_url, self.v_key, self.v_effort = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar(value="medium")
        self.l_model = ttk.Label(self.f_llm, text="Model", style="Side.TLabel")
        self.e_model = ttk.Combobox(self.f_llm, textvariable=self.v_model, width=30)
        self.b_models = ttk.Button(self.f_llm, text="List", width=6, command=self.list_ollama_models)
        self.l_url = ttk.Label(self.f_llm, text="Server URL", style="Side.TLabel")
        self.e_url = ttk.Entry(self.f_llm, textvariable=self.v_url, width=38)
        self.l_key = ttk.Label(self.f_llm, text="API key (used for this run only, never saved)", style="Side.TLabel")
        self.e_key = ttk.Entry(self.f_llm, textvariable=self.v_key, show="•", width=38)
        self.l_effort = ttk.Label(self.f_llm, text="Effort", style="Side.TLabel")
        self.e_effort = ttk.Combobox(self.f_llm, textvariable=self.v_effort, values=["low", "medium", "high"], state="readonly", width=10)
        self.l_llmnote = ttk.Label(self.f_llm, text="", style="Muted.TLabel", wraplength=330, justify="left")

        ttk.Label(s, text="4. Save results to", style="Head.TLabel").pack(anchor="w", pady=(14, 2))
        self.v_out = tk.StringVar(value="")
        o = ttk.Frame(s, style="Side.TFrame")
        o.pack(fill="x")
        ttk.Entry(o, textvariable=self.v_out, width=34).pack(side="left", fill="x", expand=True)
        ttk.Button(o, text="Browse...", command=self.browse_out).pack(side="left", padx=(6, 0))
        ttk.Label(s, text="Leave blank to use a folder named after the report.", style="Muted.TLabel").pack(anchor="w")

        self.b_run = ttk.Button(s, text="Grade report", style="Big.TButton", command=self.start)
        self.b_run.pack(fill="x", pady=(18, 6))
        self.pb = ttk.Progressbar(s, mode="determinate")
        self.pb.pack(fill="x")
        self.v_status = tk.StringVar(value="Choose a report to begin.")
        ttk.Label(s, textvariable=self.v_status, style="Muted.TLabel", wraplength=340, justify="left").pack(anchor="w", pady=(4, 0))
        bf = ttk.Frame(s, style="Side.TFrame")
        bf.pack(fill="x", side="bottom")
        ttk.Button(bf, text="Open previous result...", command=self.open_previous).pack(fill="x")

    def _main(self, m):
        # score banner
        self.banner = tk.Frame(m, bg=C["panel"], highlightthickness=1, highlightbackground=C["line"])
        self.banner.pack(fill="x", pady=(0, 8))
        self.l_score = tk.Label(self.banner, text="-", font=(FONT, 28, "bold"), bg=C["panel"], fg=C["muted"], padx=16)
        self.l_score.pack(side="left")
        bt = tk.Frame(self.banner, bg=C["panel"])
        bt.pack(side="left", fill="x", expand=True, pady=8)
        self.l_grade = tk.Label(bt, text="No report graded yet", font=(FONT, 13, "bold"), bg=C["panel"], fg=C["ink"], anchor="w")
        self.l_grade.pack(fill="x")
        self.l_sub = tk.Label(bt, text="Pick a report on the left and press Grade report.", font=(FONT, 10),
                              bg=C["panel"], fg=C["muted"], anchor="w", justify="left", wraplength=760)
        self.l_sub.pack(fill="x")
        bb = tk.Frame(self.banner, bg=C["panel"])
        bb.pack(side="right", padx=10)
        self.b_open_sc = ttk.Button(bb, text="Open scorecard", command=lambda: self._open_out("scorecard.md"), state="disabled")
        self.b_open_dg = ttk.Button(bb, text="Open diagnosis", command=lambda: self._open_out("diagnosis.md"), state="disabled")
        self.b_open_dir = ttk.Button(bb, text="Open folder", command=lambda: open_path(self.out_dir or OUT_ROOT), state="disabled")
        for b in (self.b_open_sc, self.b_open_dg, self.b_open_dir):
            b.pack(fill="x", pady=1)

        self.nb = ttk.Notebook(m)
        self.nb.pack(fill="both", expand=True)
        self._tab_agents()
        self._tab_conclusion()
        self._tab_scores()
        self._tab_fixes()
        self._tab_report()
        self._tab_log()

    def _tab_agents(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Agents")
        pw = ttk.PanedWindow(f, orient="vertical")
        pw.pack(fill="both", expand=True)
        tf = ttk.Frame(pw)
        self.tv_agents = ttk.Treeview(tf, columns=("status", "time"), show="tree headings")
        self.tv_agents.heading("#0", text="Agent")
        self.tv_agents.heading("status", text="Status")
        self.tv_agents.heading("time", text="Time")
        self.tv_agents.column("#0", width=380)
        self.tv_agents.column("status", width=260)
        self.tv_agents.column("time", width=80, anchor="e")
        sb = ttk.Scrollbar(tf, command=self.tv_agents.yview)
        self.tv_agents.configure(yscrollcommand=sb.set)
        self.tv_agents.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        for tag, col in (("running", C["accent"]), ("done", C["good"]), ("failed", C["bad"]), ("skip", "#8c959f")):
            self.tv_agents.tag_configure(tag, foreground=col)
        self.tv_agents.tag_configure("layer", font=(FONT, 10, "bold"))
        self.tv_agents.bind("<<TreeviewSelect>>", lambda e: self.on_agent_select())
        pw.add(tf, weight=3)
        self.agent_info = ScrollText(pw, height=8)
        pw.add(self.agent_info, weight=1)
        self.agent_info.set([("Select an agent to see its job, inputs, outputs and built-in cross-checks.", "muted")])

    def _tab_conclusion(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Conclusion")
        self.verdict = ScrollText(f, height=7)
        self.verdict.pack(fill="x")
        self.verdict.set([("The conclusion appears here after a run: what went wrong, where, the source each problem "
                           "was checked against, how to fix it, and where the report's argument breaks down.", "muted")])
        ttk.Label(f, text="Where the logic breaks down (click a link)", font=(FONT, 11, "bold")).pack(anchor="w", pady=(10, 4))
        self.chain_f = tk.Frame(f, bg=C["bg"])
        self.chain_f.pack(fill="x")
        self.chain_tiles = []
        for i in range(8):  # two rows of four, read left to right
            t = tk.Label(self.chain_f, text="", font=(FONT, 9, "bold"), bg=C["idle_bg"], fg=C["ink"], width=1, height=2,
                         justify="center", relief="flat", cursor="hand2", padx=4, pady=4)
            t.grid(row=i // 4, column=i % 4, padx=2, pady=2, sticky="nsew")
            self.chain_f.grid_columnconfigure(i % 4, weight=1, uniform="chain")
            t.bind("<Button-1>", lambda e, k=i: self.show_link(k))
            self.chain_tiles.append(t)
        ttk.Label(f, text="Root causes, ranked by points lost (click one for evidence, sources and fixes)",
                  font=(FONT, 11, "bold")).pack(anchor="w", pady=(10, 4))
        pw = ttk.PanedWindow(f, orient="vertical")
        pw.pack(fill="both", expand=True)
        tf = ttk.Frame(pw)
        cols = ("points", "issues", "where", "source")
        self.tv_causes = ttk.Treeview(tf, columns=cols, show="tree headings", height=6)
        self.tv_causes.heading("#0", text="Root cause")
        for c, t, w in (("points", "Points lost", 90), ("issues", "Issues", 60), ("where", "Where", 140),
                        ("source", "Checked against", 420)):
            self.tv_causes.heading(c, text=t)
            self.tv_causes.column(c, width=w, anchor="e" if c in ("points", "issues") else "w")
        self.tv_causes.column("#0", width=340)
        sb = ttk.Scrollbar(tf, command=self.tv_causes.yview)
        self.tv_causes.configure(yscrollcommand=sb.set)
        self.tv_causes.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv_causes.bind("<<TreeviewSelect>>", lambda e: self.show_cause())
        pw.add(tf, weight=1)
        self.cause_detail = ScrollText(pw, height=10)
        pw.add(self.cause_detail, weight=2)

    def _tab_scores(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Scores")
        cv = tk.Canvas(f, bg=C["bg"], highlightthickness=0)
        sb = ttk.Scrollbar(f, command=cv.yview)
        self.scores_in = ttk.Frame(cv, padding=4)
        self.scores_in.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        win = cv.create_window((0, 0), window=self.scores_in, anchor="nw")
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.l_chart1 = ttk.Label(self.scores_in, text="", font=(FONT, 11, "bold"))
        self.l_chart1.pack(anchor="w")
        self.chart1 = BarChart(self.scores_in)
        self.chart1.pack(fill="x", pady=(4, 12))
        self.l_chart2 = ttk.Label(self.scores_in, text="", font=(FONT, 11, "bold"))
        self.l_chart2.pack(anchor="w")
        self.chart2 = BarChart(self.scores_in)
        self.chart2.pack(fill="x", pady=(4, 12))
        self.scores_note = ScrollText(self.scores_in, height=14)
        self.scores_note.pack(fill="x")

    def _tab_fixes(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Fix list")
        self.l_fix = ttk.Label(f, text="", font=(FONT, 11, "bold"))
        self.l_fix.pack(anchor="w", pady=(0, 6))
        pw = ttk.PanedWindow(f, orient="vertical")
        pw.pack(fill="both", expand=True)
        tf = ttk.Frame(pw)
        cols = ("prio", "dim", "uplift", "effort", "where", "issue")
        self.tv_fix = ttk.Treeview(tf, columns=cols, show="headings")
        for c, t, w in (("prio", "Priority", 70), ("dim", "Dimension", 100), ("uplift", "Est. uplift", 90),
                        ("effort", "Effort", 70), ("where", "Where", 110), ("issue", "Issue", 700)):
            self.tv_fix.heading(c, text=t)
            self.tv_fix.column(c, width=w, anchor="e" if c == "uplift" else "w")
        for tag, col in (("P1", C["bad"]), ("P2", C["warn"]), ("P3", C["muted"])):
            self.tv_fix.tag_configure(tag, foreground=col)
        sb = ttk.Scrollbar(tf, command=self.tv_fix.yview)
        self.tv_fix.configure(yscrollcommand=sb.set)
        self.tv_fix.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tv_fix.bind("<<TreeviewSelect>>", lambda e: self.show_fix())
        pw.add(tf, weight=3)
        self.fix_detail = ScrollText(pw, height=6)
        pw.add(self.fix_detail, weight=1)

    def _tab_report(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Full report")
        self.full = ScrollText(f)
        self.full.t.configure(font=("Consolas", 10), wrap="none")
        self.full.pack(fill="both", expand=True)

    def _tab_log(self):
        f = ttk.Frame(self.nb, padding=8)
        self.nb.add(f, text="Log")
        self.log = ScrollText(f)
        self.log.t.configure(font=("Consolas", 9))
        self.log.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ setup panel
    def _fill_agents(self):
        self.agent_iid: dict[str, str] = {}
        self.agent_spec: dict[str, dict] = {}
        layers: dict[str, str] = {}
        for cls in pipeline.ALL_AGENTS:
            s = cls.spec()
            if s["layer"] not in layers:
                layers[s["layer"]] = self.tv_agents.insert("", "end", text=s["layer"], open=True, tags=("layer",))
            n = len(self.agent_iid) + 1
            iid = self.tv_agents.insert(layers[s["layer"]], "end", text=f"{n:>2}. {s['name']}", values=("waiting", ""))
            self.agent_iid[s["name"]] = iid
            self.agent_spec[s["name"]] = s

    def _reset_agents(self, mode: str):
        for name, iid in self.agent_iid.items():
            if name in NOT_CONNECTED:
                st, tag = "idle: source not connected", "skip"
            elif mode == "semantic" and name not in SEMANTIC_RUNS:
                st, tag = "not used in exam mode", "skip"
            elif mode == "full" and name == "ReportBaselineAgent":
                st, tag = "exam mode only", "skip"
            else:
                st, tag = "waiting", ""
            self.tv_agents.item(iid, values=(st, ""), tags=(tag,) if tag else ())

    def on_mode(self):
        st = "normal" if self.v_mode.get() == "full" else "disabled"
        self.e_ticker.configure(state=st)
        self.e_date.configure(state=st)
        if not self.running:
            self._reset_agents(self.v_mode.get())

    def backend(self) -> str | None:
        return dict(BACKENDS).get(self.v_backend.get())

    def on_backend(self):
        b = self.backend()
        for w in self.f_llm.winfo_children():
            w.grid_forget()
        if b is None:
            self.l_llmnote.configure(text="Only the rule-based agents grade the report. Add an AI panel for a second opinion "
                                          "from two AI graders (a portfolio manager and an editor).")
            self.l_llmnote.grid(row=0, column=0, columnspan=2, sticky="w")
            return
        self.v_model.set(DEFAULT_MODEL.get(b, ""))
        self.v_url.set(DEFAULT_URL.get(b, ""))
        r = 0
        self.l_model.grid(row=r, column=0, columnspan=2, sticky="w")
        self.e_model.grid(row=r + 1, column=0, sticky="we")
        self.f_llm.grid_columnconfigure(0, weight=1)
        if b == "ollama":
            self.b_models.grid(row=r + 1, column=1, padx=(6, 0))
        r += 2
        if b in ("ollama", "openai"):
            self.l_url.grid(row=r, column=0, columnspan=2, sticky="w", pady=(4, 0))
            self.e_url.grid(row=r + 1, column=0, columnspan=2, sticky="we")
            r += 2
        if b in ("openai", "api"):
            self.l_key.grid(row=r, column=0, columnspan=2, sticky="w", pady=(4, 0))
            self.e_key.grid(row=r + 1, column=0, columnspan=2, sticky="we")
            r += 2
        if b in ("cli", "api"):
            self.l_effort.grid(row=r, column=0, sticky="w", pady=(4, 0))
            self.e_effort.grid(row=r + 1, column=0, sticky="w")
            r += 2
        note = {"ollama": "Runs on this PC; the report never leaves it. Needs Ollama running and a model of about 14B or larger.",
                "openai": "The report text is sent to that server. Leave the key blank for local servers (LM Studio, Ollama /v1).",
                "cli": "Uses your Claude subscription. Run 'claude /login' once in a terminal first.",
                "api": "The report text is sent to Anthropic and billed per token. Leave the key blank to use ANTHROPIC_API_KEY."}[b]
        self.l_llmnote.configure(text=note)
        self.l_llmnote.grid(row=r, column=0, columnspan=2, sticky="w", pady=(4, 0))
        if b == "ollama":
            self.list_ollama_models(quiet=True)

    def list_ollama_models(self, quiet: bool = False):
        try:
            import requests
            r = requests.get((self.v_url.get() or DEFAULT_URL["ollama"]).rstrip("/") + "/api/tags", timeout=2)
            names = [m["name"] for m in r.json().get("models", [])]
            self.e_model.configure(values=names)
            if names and self.v_model.get() not in names:
                self.v_model.set(names[0])
            if not quiet:
                self.v_status.set(f"Ollama has {len(names)} model(s).")
        except Exception:
            if not quiet:
                messagebox.showwarning(APP_NAME, "Could not reach Ollama. Is it installed and running?")

    def browse_report(self):
        p = filedialog.askopenfilename(title="Choose a research report", filetypes=[
            ("Reports", "*.pdf *.docx *.html *.htm *.xml *.json *.txt *.md"), ("All files", "*.*")])
        if p:
            self.v_report.set(p)
            self.v_status.set("Ready. Press Grade report.")

    def load_sample(self):
        p = os.path.join(SAMPLES, "dummy_AAPL_initiation.pdf")
        if os.path.exists(p):
            self.v_report.set(p)
            self.v_ticker.set("AAPL")
            self.v_date.set("2024-11-18")
            self.v_status.set("Sample loaded: a dummy Apple initiation report with planted errors.")

    def browse_out(self):
        p = filedialog.askdirectory(title="Save results to")
        if p:
            self.v_out.set(p)

    # ------------------------------------------------------------------ run
    def start(self):
        if self.running:
            return
        rep = self.v_report.get().strip().strip('"')
        if not rep or not os.path.isfile(rep):
            messagebox.showwarning(APP_NAME, "Choose a report file first.")
            return
        mode = self.v_mode.get()
        ticker, kd = self.v_ticker.get().strip().upper(), self.v_date.get().strip()
        if mode == "full":
            try:
                date.fromisoformat(kd)
            except ValueError:
                messagebox.showwarning(APP_NAME, "Publication date must be YYYY-MM-DD.")
                return
            if not ticker:
                messagebox.showwarning(APP_NAME, "Enter the company's ticker, or switch to the presentation-only exam.")
                return
        b = self.backend()
        if b in ("ollama", "openai") and not self.v_model.get().strip():
            messagebox.showwarning(APP_NAME, "Enter the model name for the AI panel.")
            return
        stem = os.path.splitext(os.path.basename(rep))[0]
        out = self.v_out.get().strip() or os.path.join(OUT_ROOT, f"{stem}_{'exam' if mode == 'semantic' else ticker}")
        self.out_dir = out
        self.running = True
        self.b_run.configure(state="disabled", text="Grading...")
        self._reset_agents(mode)
        expected = sum(1 for n in self.agent_iid if self.tv_agents.item(self.agent_iid[n], "values")[0] == "waiting")
        self.pb.configure(maximum=expected, value=0)
        self.log.set("")
        self.nb.select(0)
        self.v_status.set("Starting...")
        args = dict(report=rep, ticker=ticker, kd=kd, out_dir=out, use_llm=b is not None, backend=b or "api",
                    model=self.v_model.get().strip() or None, effort=self.v_effort.get(), base_url=self.v_url.get().strip() or None,
                    mode=mode)
        key = self.v_key.get().strip()
        threading.Thread(target=self._worker, args=(args, b, key), daemon=True).start()

    def _worker(self, args: dict, backend: str | None, key: str):
        env_name = {"openai": "LLM_API_KEY", "api": "ANTHROPIC_API_KEY"}.get(backend or "")
        old = os.environ.get(env_name) if env_name else None
        if env_name and key:
            os.environ[env_name] = key
        buf = _QueueWriter(self.q)
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                sc = pipeline.run(progress=lambda ev, name: self.q.put(("agent", ev, name)), **args)
            self.q.put(("finished", sc))
        except Exception as e:
            self.q.put(("error", f"{type(e).__name__}: {e}", traceback.format_exc()))
        finally:
            if env_name and key:  # the key lives only for this run
                if old is None:
                    os.environ.pop(env_name, None)
                else:
                    os.environ[env_name] = old

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "agent":
                    _, ev, name = msg
                    self._agent_event(ev, name)
                elif kind == "log":
                    self.log.append(msg[1])
                elif kind == "finished":
                    self._finished()
                elif kind == "error":
                    self._failed(msg[1], msg[2])
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _agent_event(self, ev: str, name: str):
        iid = self.agent_iid.get(name)
        if ev == "warning":
            self.log.append(f"WARNING: {name}\n")
            self.v_status.set(name)
            return
        if not iid:
            return
        if ev == "start":
            self.t0[name] = time.time()
            self.tv_agents.item(iid, values=("running...", ""), tags=("running",))
            self.tv_agents.see(iid)
            self.v_status.set(f"Running {name}...")
            self.log.append(f"start  {name}\n")
        elif ev == "done":
            dt = time.time() - self.t0.get(name, time.time())
            self.tv_agents.item(iid, values=("done", f"{dt:.2f}s" if name in self.t0 else ""), tags=("done",))
            self.pb.configure(value=min(self.pb["maximum"], float(self.pb["value"]) + 1))  # step() wraps to 0 when full
            self.log.append(f"done   {name}\n")

    def _failed(self, msg: str, tb: str):
        self.running = False
        self.b_run.configure(state="normal", text="Grade report")
        for name, iid in self.agent_iid.items():
            if self.tv_agents.item(iid, "values")[0] == "running...":
                self.tv_agents.item(iid, values=("failed", ""), tags=("failed",))
        self.log.append("\n" + tb, "mono")
        self.v_status.set("The run failed. See the Log tab.")
        hint = ""
        if "EDGAR" in msg or "CIK" in msg or "ticker" in msg.lower() or "HTTP" in msg or "Connection" in msg:
            hint = ("\n\nData-verified mode needs internet and a US SEC filer. "
                    "For other companies, use the presentation-only exam.")
        messagebox.showerror(APP_NAME, f"The run failed:\n{msg}{hint}")

    def _finished(self):
        self.running = False
        self.b_run.configure(state="normal", text="Grade report")
        self.v_status.set(f"Done. Results saved in {self.out_dir}")
        self.load_result(self.out_dir)
        self.nb.select(1)

    # ------------------------------------------------------------------ results
    def open_previous(self):
        p = filedialog.askopenfilename(title="Open a previous result (scorecard.json)", initialdir=OUT_ROOT,
                                       filetypes=[("Scorecard", "scorecard.json"), ("JSON", "*.json")])
        if p:
            self.out_dir = os.path.dirname(p)
            self.load_result(self.out_dir)
            self.nb.select(1)

    def _open_out(self, name: str):
        if self.out_dir:
            open_path(os.path.join(self.out_dir, name))

    def load_result(self, out: str):
        try:
            with open(os.path.join(out, "scorecard.json"), encoding="utf-8") as f:
                js = json.load(f)
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Could not read the result in {out}:\n{e}")
            return
        self.result = js
        sc, h, dg, imp = js["scorecard"], js["health"], js.get("diagnosis") or {}, js["improvements"]
        semantic = js.get("mode") == "semantic"
        for b in (self.b_open_sc, self.b_open_dg, self.b_open_dir):
            b.configure(state="normal")
        # banner
        self.l_score.configure(text=f"{sc['overall']:.1f}", fg=score_color(sc["overall"]))
        g = f"{sc['band']} (grade {sc['grade']})" if semantic else f"Grade {sc['grade']}"
        self.l_grade.configure(text=f"/ 100 · {g}" + ("  ·  PROVISIONAL" if sc.get("provisional") else "")
                               + ("  ·  presentation-only exam" if semantic else "  ·  data-verified"))
        sub = []
        if sc.get("gates"):
            sub.append("Gates: " + "; ".join(sc["gates"]))
        if h.get("reasons"):
            sub.append("Why provisional: " + "; ".join(h["reasons"]))
        sub.append("Graders: rule-based + AI panel" if h.get("llm_panel") else "Graders: rule-based only")
        self.l_sub.configure(text="\n".join(sub))
        # conclusion
        th = dg.get("thesis", {})
        parts = [("Verdict\n", "h"), (dg.get("verdict", "No diagnosis in this result (made before the conclusion agent existed).") + "\n", "")]
        if th.get("thesis") or th.get("headline"):
            parts += [("\nThesis as written: ", "b"), (f"\"{th.get('thesis') or th.get('headline')}\"\n", "quote")]
        self.verdict.set(parts)
        self.chain = dg.get("chain", [])
        for i, t in enumerate(self.chain_tiles):
            if i < len(self.chain):
                l = self.chain[i]
                bg, fg = {"HOLDS": (C["good_bg"], C["good"]), "WEAK": (C["warn_bg"], C["warn"]),
                          "BREAKS": (C["bad_bg"], C["bad"])}[l["status"]]
                first = dg.get("first_break") and dg["first_break"]["n"] == l["n"]
                t.configure(text=f"{l['n']}. {l['link'].replace('->', '→')}\n{l['status']}{'  ← first break' if first else ''}", bg=bg, fg=fg,
                            relief="solid" if first else "flat", borderwidth=2 if first else 0)
            else:
                t.configure(text="", bg=C["idle_bg"], relief="flat")
        self.tv_causes.delete(*self.tv_causes.get_children())
        self.causes = dg.get("root_causes", [])
        for i, c in enumerate(self.causes):
            self.tv_causes.insert("", "end", iid=str(i), text=f"{i + 1}. {c['title']}" + ("  [caps grade]" if c.get("caps_grade") else ""),
                                  values=(f"{c['points']:.1f}", len(c["symptoms"]), ", ".join(c.get("where", [])),
                                          "; ".join(c.get("sources", [])[:2])))
        if self.causes:
            self.tv_causes.selection_set("0")
        elif dg:
            self.cause_detail.set([("No deductions: nothing to fix.", "good")])
        fb = dg.get("first_break")
        if fb:
            self.show_link(fb["n"] - 1, focus=False)
        # scores
        dims = sc["dimensions"]
        if semantic:
            self.l_chart1.configure(text=f"Marks by question: {sc['overall']} / 100, {sc['band']}")
            self.chart1.set([(m["question"], m["awarded"], m["available"], f"{m['awarded']:.1f} / {m['available']:g}")
                             for m in sc["marks"]])
            self.scores_note.set([("Examiner's comments\n", "h")] +
                                 [x for m in sc["marks"] for x in ((m["question"] + ": ", "b"), (m["comment"] + "\n", ""))]
                                 + [("\nBands: Distinction 85+, Merit 70-84, Pass 55-69, Fail below 55.", "muted")])
        else:
            self.l_chart1.configure(text=f"Components: {sc['overall']} / 100, grade {sc['grade']}")
            self.chart1.set([(n, v, sc["component_max"][n], f"{v:.1f} / {sc['component_max'][n]}") for n, v in sc["components"].items()])
            ver = js.get("verification", [])
            bad = [r for r in ver if r.get("grade") not in ("correct", None)]
            parts = [("Claim checks\n", "h"), (f"{len(ver)} figures checked against the agreed benchmark; {len(bad)} wrong.\n", "")]
            for r in bad:
                parts += [(f"• {r['loc']} {r['metric']}{' FY' + str(r['fy']) if r.get('fy') else ''}: ", "b"),
                          (f"report '{r['raw']}', {r['grade']}" + (f" ({r['note']})" if r.get("note") else "") + "\n", "bullet")]
            self.scores_note.set(parts)
        self.l_chart2.configure(text="Dimension scores (0-100)")
        self.chart2.set([(d, float(v), 100, f"{float(v):.0f}") for d, v in dims.items()])
        # fixes
        self.tv_fix.delete(*self.tv_fix.get_children())
        self.fixes = imp["items"]
        unit = "marks" if semantic else "points"
        self.l_fix.configure(text=f"{len(self.fixes)} fixes. The P1 items are worth about +{imp['p1_uplift']} {unit} "
                                  f"(to about {imp['potential_after_p1']}).")
        for i, it in enumerate(self.fixes):
            up = f"+{it['uplift']:.1f}" if it.get("uplift") is not None else "cap"
            self.tv_fix.insert("", "end", iid=str(i), values=(it["priority"], it["dimension"], up, it["effort"], it["where"], it["issue"]),
                               tags=(it["priority"],))
        self.fix_detail.set([("Select a fix to see the full issue, evidence and what to do.", "muted")])
        # full report + log
        try:
            with open(os.path.join(out, "scorecard.md"), encoding="utf-8") as f:
                self.full.set(f.read())
        except OSError:
            self.full.set("scorecard.md not found")

    def show_cause(self):
        sel = self.tv_causes.selection()
        if not sel:
            return
        c = self.causes[int(sel[0])]
        p = [(f"{c['title']}", "h"), (f"   about {c['points']:.1f} points" + (", caps the grade" if c.get("caps_grade") else "") + "\n", "muted"),
             ("Why it matters: ", "b"), (c["why"] + "\n\n", ""), ("How to fix it\n", "b")]
        p += [(f"{k}. {s}\n", "bullet") for k, s in enumerate(c["steps"], 1)]
        p += [("\nWhat went wrong, where, and the source\n", "b")]
        for s in c["symptoms"]:
            sev = {"critical": "bad", "major": "warn"}.get(s["severity"], "muted")
            p += [(f"\n[{s['severity']}] ", sev), (s["issue"], "b"), (f"   ({s['where']}, +{s['uplift']:.1f})\n", "muted")]
            if s.get("quote"):
                p.append((f"\"{s['quote']}\"\n", "quote"))
            p += [("Checked against: ", "b"), (s["source"] + "\n", ""), ("Fix: ", "b"), (s["fix"] + "\n", "")]
        self.cause_detail.set(p)

    def show_link(self, k: int, focus: bool = True):
        if not getattr(self, "chain", None) or k >= len(self.chain):
            return
        l = self.chain[k]
        tag = {"HOLDS": "good", "WEAK": "warn", "BREAKS": "bad"}[l["status"]]
        p = [(f"Link {l['n']}: {l['link']}  ", "h"), (l["status"] + "\n", tag), (l["question"] + "\n", "muted")]
        if l.get("anchor"):
            p += [("Thesis: ", "b"), (f"\"{l['anchor']}\"\n", "quote")]
        if not l["issues"]:
            p.append(("\nNo issues found: this link holds.\n", "good"))
        for iss in l["issues"]:
            p += [("\n• " + iss["issue"], "b"), (f"  ({iss['where']})\n", "muted")]
            if iss.get("quote"):
                p.append((f"\"{iss['quote']}\"\n", "quote"))
            p += [("Fix: ", "b"), (iss["fix"] + "\n", "")]
        self.cause_detail.set(p)
        if focus:
            self.tv_causes.selection_remove(self.tv_causes.selection())

    def show_fix(self):
        sel = self.tv_fix.selection()
        if not sel:
            return
        it = self.fixes[int(sel[0])]
        p = [(f"{it['priority']} · {it['dimension']} · {it['severity']}\n", "muted"), (it["issue"] + "\n", "b"),
             ("Where: ", "b"), (f"{it['where']}\n", "")]
        if it.get("evidence"):
            p += [("Evidence: ", "b"), (f"\"{it['evidence']}\"\n", "quote")]
        p += [("Fix: ", "b"), (it["fix"] + "\n", "")]
        self.fix_detail.set(p)

    def on_agent_select(self):
        sel = self.tv_agents.selection()
        if not sel:
            return
        name = next((n for n, i in self.agent_iid.items() if i == sel[0]), None)
        if not name:
            return
        s = self.agent_spec[name]
        p = [(f"{s['name']}", "h"), (f"   {s['layer']}\n", "muted"), (s["mission"] + "\n\n", ""),
             ("Inputs: ", "b"), (", ".join(s["inputs"]) + "\n", ""), ("Outputs: ", "b"), (", ".join(s["outputs"]) + "\n", ""),
             ("Data sources it may read: ", "b"), ((", ".join(s["source_access"]) or "none (shared workspace only)") + "\n", ""),
             ("Built-in cross-checks\n", "b")]
        p += [(f"• {c}\n", "bullet") for c in s["cross_checks"]]
        self.agent_info.set(p)

    def show_help(self):
        w = tk.Toplevel(self)
        w.title("How it works")
        w.geometry("760x560")
        t = ScrollText(w)
        t.pack(fill="both", expand=True, padx=8, pady=8)
        t.set([
            ("How it works\n", "h"),
            ("Pick a report, choose how to judge it, and press Grade report. 32 agents work through it in stages, "
             "and you can watch each one on the Agents tab.\n\n", ""),
            ("Data-verified\n", "b"),
            ("Pulls the company's SEC filings (real, from EDGAR) and vendor data (FactSet: a mock fixture in this build), "
             "reconciles them, checks every figure in the report against the agreed numbers, reads the 10-K for earnings "
             "quality, then judges forecasts, valuation, logic, risk, tone, writing and disclosures. Needs internet, a US "
             "SEC-listed ticker and the report's publication date.\n\n", ""),
            ("Presentation-only exam\n", "b"),
            ("Takes the report's numbers as given and marks it like an exam script: structure and flow, argument and "
             "evidence, readability, data presentation, forecast and valuation reasoning, risk balance and tone. Works "
             "for any company and needs no internet.\n\n", ""),
            ("Reading the results\n", "b"),
            ("• Conclusion: the verdict, the root causes ranked by points lost (click one for quotes, sources and fixes) "
             "and the argument chain. Green holds, amber is weak, red breaks; the outlined tile is where it first breaks.\n"
             "• Scores: the score by component or exam question, and by dimension.\n"
             "• Fix list: every individual fix with its estimated score uplift.\n"
             "• Full report: the complete scorecard. Open scorecard / Open diagnosis open the files themselves.\n\n", "bullet"),
            ("AI grader panel\n", "b"),
            ("Optional. Two AI graders (a portfolio manager and an editor) score the analysis dimensions; any grade whose "
             "quote is not found word for word in the report is thrown away. Ollama keeps everything on this PC; the "
             "other options send the report text to that provider.\n", ""),
        ])


class _QueueWriter(io.TextIOBase):
    """Send the pipeline's print() output to the Log tab."""

    def __init__(self, q: queue.Queue):
        self.q = q

    def write(self, s: str) -> int:
        if s:
            self.q.put(("log", s))
        return len(s)


def main() -> None:
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # crisp text on high-DPI screens
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("EquityReportGrader")
        except Exception:
            pass
    os.makedirs(OUT_ROOT, exist_ok=True)
    if "--selftest" in sys.argv:  # build check: grade the sample in both modes through the real window, then exit
        sys.exit(_selftest(sys.argv[sys.argv.index("--selftest") + 1]))
    App().mainloop()


def _selftest(report_file: str) -> int:
    w = App()
    lines, ok = [], True
    for mode in ("semantic", "full"):
        w.v_mode.set(mode)
        w.on_mode()
        w.load_sample()
        w.v_out.set(os.path.join(OUT_ROOT, f"selftest_{mode}"))
        w.start()
        t = time.time()
        while w.running and time.time() - t < 600:
            w.update()
            time.sleep(0.05)
        if not w.result or w.running:
            ok = False
            lines.append(f"{mode}: FAILED")
            continue
        sc = w.result["scorecard"]
        lines.append(f"{mode}: {sc['overall']} {sc.get('band') or sc['grade']} causes={len(w.tv_causes.get_children())} "
                     f"fixes={len(w.tv_fix.get_children())} progress={w.pb['value']}/{w.pb['maximum']}")
        w.result = None
    w.destroy()
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\nOK\n" if ok else "\nFAILED\n"))
    return 0 if ok else 1


if __name__ == "__main__":
    main()
