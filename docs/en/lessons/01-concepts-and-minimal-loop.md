# Lesson 01 · Agent Concepts & Minimal Closed Loop

> **Lab**: `labs/stage01_concepts.py` · **Code**: `agent_forge/app.py`, `agent_forge/types.py`, `agent_forge/loop.py`

## Guiding Questions

1. What distinguishes a bare LLM wrapper from an engineered **Agent Harness**?
2. What are the nine architectural pillars required before putting an agent into production?
3. Why should a minimal closed loop be verifiable completely offline before adding live APIs?

## The Agent Harness Model

An LLM alone is a stateless next-token generator. An **Agent** emerges only when external code wraps the model in a bounded control harness:

```mermaid
flowchart LR
    Task["User Task"] --> Ctx["1. Context Assembly"]
    Ctx --> LLM["2. LLM Inference"]
    LLM -->|tool_calls| Guard["3. Policy & Approval Gate"]
    Guard --> Exec["4. Tool Execution"]
    Exec -->|observation| Ctx
    LLM -->|final_answer| Out["5. Output Contract + Trace"]
```

## Nine Production Harness Elements

| # | Element | Responsibility | Agent Forge Module |
|---|---|---|---|
| 1 | **Model Abstraction** | Provider-agnostic calls, streaming, retries, fallback | `llm.py`, `gateway.py` |
| 2 | **Context Budget** | Token accounting, truncation, compaction | `context.py`, `compress.py` |
| 3 | **Tool Contract (ACI)** | Typed schemas, bounded outputs, risk tiers | `tools.py`, `structured.py` |
| 4 | **Control Loop / DAG** | Bounded turns, loop guards, topological parallelism | `loop.py`, `orchestrator.py` |
| 5 | **Knowledge & Memory** | Grounded retrieval, session checkpoints, long-term memory | `rag.py`, `memory.py` |
| 6 | **Skills & Protocols** | Progressive SOP loading, MCP/A2A/ACP interoperability | `skills.py`, `mcp/`, `a2a.py` |
| 7 | **Guardrails & HITL** | Input/output compliance, sandbox, human approval gates | `guardrails.py`, `hitl.py` |
| 8 | **Cost & Rate Limits** | Per-actor attribution, tenant quotas, hard budget stops | `costing.py`, `gateway.py` |
| 9 | **Evals & Tracing** | Golden regression gates, span trees, OTLP/Langfuse export | `evals.py`, `tracing.py` |

## Engineering Takeaway

Build the minimal end-to-end skeleton first—with deterministic offline mocks (`MockLLM`), structured traces, and assertions—so every subsequent layer (RAG, DAG, MCP, HITL) is validated against a working baseline.
