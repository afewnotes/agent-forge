# Curriculum Syllabus (L1 → L5)

> **Reference Runtime**: [FinDesk](https://github.com/afewnotes/findesk) · **Curriculum**: 27 Lessons · 24 Runnable Verification Labs · Single-File Interactive Workbench (`tutorial.html`)

Agent Forge is a five-layer engineering curriculum designed to take backend and full-stack engineers from raw LLM API calls to production multi-agent orchestration, governance, and system design. Every lesson pairs formal architectural principles with a self-contained Python 3.11+ standard-library verification lab (no external packages or API keys required), alongside optional cross-references to the FinDesk production runtime.

## 1. Five-Layer Progression

| Layer | Focus | Lessons | FinDesk Modules |
|---|---|---|---|
| **L1 — LLM & Gateway** | Token economics, dual-protocol adapters (OpenAI/Anthropic), caching, compression, streaming, AI gateway | `00`, `01`, `04`, `S1`, `S2`, `S3`, `V1` | `config.py`, `llm.py`, `caching.py`, `compress.py`, `gateway.py`, `streaming.py`, `costing.py` |
| **L2 — Retrieval & Memory** | Structured outputs, tool contracts (ACI), hybrid BM25 + vector RRF, GraphRAG, Agentic RAG, evolving memory | `06`, `07`, `09`, `V2` | `tools.py`, `structured.py`, `sources.py`, `cleaner.py`, `kb_service.py`, `rag.py`, `kg.py`, `vectorstore.py`, `memory.py` |
| **L3 — Agent Orchestration & Protocols** | Hand-rolled ReAct loop, Skills progressive disclosure, Subagents, Plan DAG, typed `AgentPacket`, MCP, A2A, ACP | `02`, `03a`, `03b`, `08`, `10`, `12`, `13`, `V3` | `loop.py`, `skills.py`, `agents.py`, `planner.py`, `orchestrator.py`, `workflows.py`, `context.py`, `mcp/`, `a2a.py`, `acp.py` |
| **L4 — Security, Evals & Observability** | Prompt regression gates, AST + `python -I` sandboxing, OWASP ASI01–10 red-teaming, Ragas + Judge, OTLP/Langfuse, HITL | `05`, `11`, `14`, `15`, `V4` | `prompting.py`, `sandbox.py`, `guardrails.py`, `security.py`, `redteam.py`, `evals.py`, `tracing.py`, `observability.py`, `hitl.py` |
| **L5 — Production Operations & System Design** | End-to-end assembly, multi-channel REST publishing, RBAC console, framework selection, system design & interviews | `16`, `V5`, `V6` | `app.py`, `admin.py`, `services/*`, `api/`, `engines/`, `publisher.py`, `web.py` |

## 2. Core Design Principles

- **Code Owns Control Flow by Default**: Follow Anthropic's distinction between deterministic workflows and autonomous agents. Use outer deterministic DAGs with bounded micro-agents (3–8 turns) inside specific nodes rather than unconstrained end-to-end autonomy.
- **Zero-Key Offline Reproducibility**: All 24 labs run completely standalone and offline on Python 3.11+ standard library (`MockLLM`, SQLite, in-memory queue), while supporting drop-in switches to OpenAI, Anthropic, PostgreSQL, Qdrant, Redis Streams, and Langfuse.
- **Strict Fact / Inference Separation**: Multi-agent handoffs use strongly typed `AgentPacket` contracts (`ResearchBundle`, `AnalysisBrief`, `FactCheckReport`, `ResearchReport`) that isolate grounded facts from analytical inferences.
- **Non-Bypassable Safety Invariants**: Secrets are masked via `mask_secret()` and never written to traces or logs; high-risk write/publish tools are hard-bound to `ApprovalGate`; parallel DAG nodes isolate state via `contextvars.ContextVar`.

## 3. Recommended Study Tracks

1. **Fast Track (2 weeks — Production Essentials)**: `00` → `01` → `06` → `07` → `08` → `12` → `13` → `15` → `V1` → `V6`.
2. **Full Engineering Track (6–8 weeks — End-to-End Mastery)**: Complete `00` through `16` sequentially, run each corresponding `labs/stage*.py`, then finish special topics `S1`–`S3` and advanced modules `V1`–`V6`.
3. **Interview Prep Track (1 week)**: Review `V6`, drill the 48 structured flashcards in `tutorial.html`, and walk through `docs/en/03-difficulty-and-career-mapping.md`.
