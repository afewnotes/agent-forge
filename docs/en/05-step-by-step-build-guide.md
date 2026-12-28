# Step-by-Step Build Guide (Step 00 → Step 11)

This guide outlines the incremental construction path of an enterprise agent platform from a bare Python package to a full multi-agent system with governance, protocols, and an operations console.

## Build Progression

| Step | Layer | Engineering Milestone | Core Modules Built | Verification Lab |
|---|---|---|---|---|
| **00** | L1 | Configuration, typed contracts, dual-protocol LLM (OpenAI/Anthropic/Mock), secret masking | `config.py`, `types.py`, `llm.py` | `labs/stage01_concepts.py` |
| **01** | L1 | Context budgeting, 3-tier caching, 5-level compression, compliance guardrails | `context.py`, `caching.py`, `compress.py`, `guardrails.py` | `labs/topic_cache_tokens.py` |
| **02** | L2 | RSS/Atom/REST ingestion, DOM cleaning, tool contracts (ACI), prompt regression gate, schema repair | `sources.py`, `cleaner.py`, `tools.py`, `prompting.py`, `structured.py` | `labs/stage05_prompt_quality.py`, `labs/stage06_tool_use.py` |
| **03** | L2 | Enterprise knowledge base, hybrid BM25 + vector RRF, Qdrant/Chroma, GraphRAG, evolving memory | `kb_service.py`, `rag.py`, `vectorstore.py`, `kg.py`, `memory.py` | `labs/stage07_rag_knowledge.py`, `labs/stage09_memory.py` |
| **04** | L3 | Hand-rolled ReAct `AgentLoop`, SQLite HITL approval gates, 3-level `SKILL.md` registry | `loop.py`, `hitl.py`, `skills.py` | `labs/stage02_skills.py`, `labs/stage08_agent_loop.py` |
| **05** | L3 | Workflow patterns, Plan DAG `Orchestrator`, `SpecialistAgent`, strongly typed `AgentPacket` | `workflows.py`, `planner.py`, `orchestrator.py`, `agents.py` | `labs/stage03a_subagents.py`, `labs/stage03b_planning_orchestration.py` |
| **06** | L3/L4 | MCP stdio + Streamable HTTP + OAuth 2.1, A2A Agent Card delegation, security hardening | `mcp/`, `a2a.py`, `security.py` | `labs/stage10_mcp_basics.py`, `labs/stage11_security_mcp_advanced.py` |
| **07** | L1/L4 | AI Gateway (rate limit/quotas/routing), AG-UI SSE streaming, AST + `python -I` sandbox | `gateway.py`, `streaming.py`, `sandbox.py` | `labs/v3_01_gateway_streaming_sandbox.py` |
| **08** | L4 | OpenTelemetry/Langfuse tracing, Ragas + Judge evaluation, OWASP ASI01–10 red-team | `tracing.py`, `observability.py`, `evals.py`, `redteam.py` | `labs/stage14_evals_observability.py`, `labs/v3_04_redteam_eval_frameworks.py` |
| **09** | L5 | Application assembly, cost ledger, CLI orchestration, single-vs-multi comparison | `app.py`, `costing.py`, `__main__.py` | `labs/stage04_cost_control.py`, `labs/stage16_enterprise.py` |
| **10** | L5 | DDD domain services, operations console (Web + SSE), FastAPI gateway, Streamlit dashboard | `admin.py`, `services/*`, `api/`, `web.py`, `ui/streamlit_app.py` | `python3 -m findesk --serve` |
| **11** | L5 | 12 runtime capabilities, RBAC user/resource isolation, interactive `tutorial.html` workbench | `auth.py`, `services/capabilities_service.py`, `tutorial.html` | `tests/test_tutorial_html.py` |

## Running Verification Labs

```bash
# Link the FinDesk runtime (sibling directory auto-detected by labs/_bootstrap.py)
pip install -e ../findesk

# Run an individual stage lab
python3 labs/stage08_agent_loop.py

# Or run the incremental step-by-step verifier
python3 labs/build_step_by_step.py --step 05
```
