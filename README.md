# Agent Forge

English | [简体中文](README_CN.md)

Agent Forge is a standalone, hands-on AI Agent engineering curriculum organized across five progressive layers: **L1 LLM Fundamentals → L2 AI Application Development → L3 Agent Engineering → L4 Production Engineering → L5 System Design & Interviews**.

It includes 27 technical lessons (available in both **English** under `docs/en/` and **Chinese** under `docs/`), 24 self-contained Python 3.11+ standard-library verification labs (covering ReAct, Skills, Plan DAG, Agentic RAG, MCP/A2A, HITL, cost guardrails, OWASP red-teaming, and Ragas evaluation), and a single-file offline bilingual interactive workbench (`tutorial.html`, auto-detecting browser language with an instant `EN / 中文` toggle).

Optional production reference platform: [FinDesk](https://github.com/afewnotes/findesk).

`Python 3.11+` · `Zero External Dependencies` · `MIT License` · `Bilingual Offline Workbench (EN / 中文)`

## Project Layout

- `tutorial.html` — Single-file, zero-dependency offline bilingual workbench (auto-detects browser language, embeds all 35 EN + 35 ZH Markdown docs and 48 bilingual interview flashcards)
- `docs/en/` — English engineering editions of the 6 architecture guides (`00-syllabus.md` – `05-step-by-step-build-guide.md`) and 27 lessons (`docs/en/lessons/`)
- `docs/` — Chinese editions of the 6 architecture guides (`00-教程总纲.md` – `05-实战项目一步步构建指南.md`) and 27 lessons (`docs/lessons/`)
- `labs/` — 24 self-contained Python 3.11+ stdlib verification labs (zero external packages or external repos required)
- `scripts/build_tutorial.py` — Embeds both English and Chinese Markdown docs into `tutorial.html` and validates integrity
- `tests/test_tutorial_html.py` — Verifies bilingual embedded doc sync, JS syntax, and all 48 bilingual flashcards

## Quick Start

### 1. Open the Interactive Workbench (Zero Dependencies)

Open `tutorial.html` directly in a browser (works offline without running a server; automatically uses Chinese for Chinese browsers and English for all other locales, with a manual **EN / 中文** toggle in the top bar).

### 2. Run Verification Labs (Python 3.11+ Stdlib Only)

Every lab in `labs/` runs directly with no `pip install`, no API keys, and no external repositories:

```bash
# Run any stage, topic, or v3 lab directly
python3 labs/stage04_cost_control.py
python3 labs/v3_03_mcp_http_a2a.py

# Or run the 12-step L1–L5 incremental build lab end-to-end
python3 labs/build_step_by_step.py --list
python3 labs/build_step_by_step.py --all
```

### 3. Rebuild and Verify `tutorial.html`

After editing any English or Chinese Markdown document:

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v
```

## License

MIT License
