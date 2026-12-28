# Agent Forge

English | [简体中文](README_CN.md)

Agent Forge is a hands-on AI Agent engineering curriculum organized across five progressive layers: **L1 LLM Fundamentals → L2 AI Application Development → L3 Agent Engineering → L4 Production Engineering → L5 System Design & Interviews**.

It includes 27 self-contained technical lessons, 24 runnable Python verification labs (covering ReAct, Skills, Plan DAG, Agentic RAG, MCP/A2A, HITL, cost guardrails, OWASP red-teaming, and Ragas evaluation), and a single-file offline interactive workbench (`tutorial.html`).

Companion runtime platform: [FinDesk](https://github.com/afewnotes/findesk).

`Python 3.11+` · `MIT License` · `Offline HTML Workbench`

## Project Layout

- `tutorial.html` — Single-file, zero-dependency offline interactive workbench (all Markdown lessons embedded)
- `docs/00-教程总纲.md` – `docs/05-实战项目一步步构建指南.md` — Syllabus, source references, capability matrix, and step-by-step build guide
- `docs/lessons/` — 27 structured lessons (L1–L5, special topics S1–S3, advanced V1–V6)
- `labs/` — Runnable verification lab scripts mapped to each stage and topic
- `scripts/build_tutorial.py` — Embeds repository Markdown files into `tutorial.html` and validates integrity
- `tests/test_tutorial_html.py` — Verifies embedded document sync, JS syntax, and flashcard structure

## Quick Start

### 1. Open the Interactive Workbench (Zero Dependencies)

Open `tutorial.html` directly in a browser (works offline without running a server).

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

After editing any Markdown lesson or document:

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v
```

## License

MIT License
