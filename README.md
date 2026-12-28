# Agent Forge

English | [简体中文](README_CN.md)

Agent Forge is a hands-on AI Agent engineering curriculum organized across five progressive layers: **L1 LLM Fundamentals → L2 AI Application Development → L3 Agent Engineering → L4 Production Engineering → L5 System Design & Interviews**.

It includes 27 self-contained technical lessons (available in both **English** under `docs/en/` and **Chinese** under `docs/`), 24 runnable Python verification labs (covering ReAct, Skills, Plan DAG, Agentic RAG, MCP/A2A, HITL, cost guardrails, OWASP red-teaming, and Ragas evaluation), and a single-file offline bilingual interactive workbench (`tutorial.html`, defaulting to English with an instant `EN / 中文` toggle).

Companion runtime platform: [FinDesk](https://github.com/afewnotes/findesk).

`Python 3.11+` · `MIT License` · `Bilingual Offline Workbench (EN / 中文)`

## Project Layout

- `tutorial.html` — Single-file, zero-dependency offline bilingual workbench (defaults to English, embeds all 35 EN + 35 ZH Markdown docs and 48 bilingual interview flashcards)
- `docs/en/` — English engineering editions of the 6 architecture guides (`00-syllabus.md` – `05-step-by-step-build-guide.md`) and 27 lessons (`docs/en/lessons/`)
- `docs/` — Chinese editions of the 6 architecture guides (`00-教程总纲.md` – `05-实战项目一步步构建指南.md`) and 27 lessons (`docs/lessons/`)
- `labs/` — Runnable verification lab scripts mapped to each stage and topic
- `scripts/build_tutorial.py` — Embeds both English and Chinese Markdown docs into `tutorial.html` and validates integrity
- `tests/test_tutorial_html.py` — Verifies bilingual embedded doc sync, JS syntax, and all 48 bilingual flashcards

## Quick Start

### 1. Open the Interactive Workbench (Zero Dependencies)

Open `tutorial.html` directly in a browser (works offline without running a server; switch between **EN** and **中文** in the top bar).

### 2. Run Verification Labs (Requires `findesk`)

The scripts in `labs/*.py` import the `findesk` runtime from [FinDesk](https://github.com/afewnotes/findesk). Link it using either option:

```bash
# Option A: Editable install from a sibling directory (recommended)
pip install -e ../findesk

# Option B: Point to the runtime repo via environment variable
FINDESK_ROOT=/path/to/findesk python3 labs/stage04_cost_control.py
```

If `agent-forge` and `findesk` share the same parent directory (e.g., `workspace/agent-forge` and `workspace/findesk`), `labs/_bootstrap.py` automatically detects `../findesk`.

### 3. Rebuild and Verify `tutorial.html`

After editing any English or Chinese Markdown document:

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v
```

## License

MIT License
