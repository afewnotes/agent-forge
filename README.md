# Agent Forge

English | [简体中文](README_CN.md)

Hands-on AI Agent engineering curriculum spanning L1 LLM fundamentals to L5 system design, backed by runnable Python 3.11+ standard-library labs and a bilingual interactive reader (`tutorial.html`).

## Structure

| Path | Description |
| --- | --- |
| `tutorial.html` | Offline bilingual reader (27 lessons, 6 guides, 16 labs, 48 flashcards) |
| `docs/en/` | English guides and lessons |
| `docs/` | Chinese guides and lessons |
| `labs/` | 24 standalone stdlib-only Python scripts |
| `scripts/build_tutorial.py` | Embeds `docs/` and `docs/en/` into `tutorial.html` |
| `tests/` | Sync, syntax, and flashcard integrity tests |

## Curriculum

| Layer | Topics | Labs |
| --- | --- | --- |
| L1 | LLM protocols, context budgets, caching, compression | `stage01`, `stage13`, `topic_cache_tokens` |
| L2 | Tool schemas, structured output, RAG, evolving memory | `stage06`, `stage07`, `v3_02` |
| L3 | ReAct loop, Skills, Plan DAG, MCP, A2A, HITL | `stage02`–`03b`, `stage08`–`12`, `stage15`, `v3_03` |
| L4 | AI gateway, SSE, sandbox, evals, OTel, red-teaming | `stage04`–`05`, `stage14`, `v3_01`, `v3_04` |
| L5 | Publishing integration, framework selection, interviews | `stage16`, `build_step_by_step.py` |

## Usage

Open `tutorial.html` in a browser, or run labs directly with Python 3.11+ (no packages or API keys required):

```bash
python3 labs/build_step_by_step.py --list
python3 labs/build_step_by_step.py --all
python3 labs/stage04_cost_control.py
```

## Development

Rebuild and validate after editing docs:

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest discover -s tests -v
```

## License

MIT
