# Enterprise Agent Capability Landscape (10 Domains)

Moving an AI Agent from a local prototype to an enterprise service requires coverage across ten engineering domains. This reference maps each domain to its production failure mode, engineering countermeasure, and Agent Forge implementation.

| # | Domain | Primary Failure Mode in Production | Engineering Countermeasure | Agent Forge Reference |
|---|---|---|---|---|
| **1** | **Model & Gateway** | Upstream 429s, runaway spend, vendor lock-in, secret leakage | Dual-protocol adapter, token-bucket limiter, tenant quotas, effort tiering, `mask_secret()` | `llm.py`, `gateway.py`, `config.py`, `costing.py` |
| **2** | **Context & Caching** | Context rot, latency spikes, redundant prompt billing | Watermark-driven 5-level compression, prefix/exact/semantic caching, JIT retrieval | `context.py`, `caching.py`, `compress.py` |
| **3** | **Knowledge & RAG** | Hallucinated citations, stale indexes, multi-hop blind spots | Hybrid BM25 + vector RRF, fingerprint incremental sync, GraphRAG, grounding check | `kb_service.py`, `rag.py`, `kg.py`, `vectorstore.py` |
| **4** | **Memory Systems** | Cross-session amnesia, stale/contradictory user preferences | Session state vs. long-term memory, conflict chains, TTL decay, user-scoped personalization | `memory.py`, `auth.py`, `db.py` |
| **5** | **Orchestration** | Infinite loops, cascading failures, uncontrolled autonomy | Plan DAG topological parallelism, circuit breaker, Saga rollback, typed `AgentPacket`, LangGraph parity | `loop.py`, `planner.py`, `orchestrator.py`, `engines/` |
| **6** | **Skills & Tooling** | Bloated system prompts, malformed tool arguments, high token overhead | `SKILL.md` 3-level disclosure, BM25 deferred tool discovery, strict JSON Schema + repair loop | `skills.py`, `tools.py`, `tool_discovery.py`, `structured.py` |
| **7** | **Open Protocols** | Bespoke glue code per tool, vendor-locked agent handoffs | MCP (stdio + Streamable HTTP + OAuth 2.1), A2A Agent Cards, ACP sessions, AG-UI SSE | `mcp/`, `a2a.py`, `acp.py`, `streaming.py` |
| **8** | **Security & HITL** | Prompt injection, sandbox escape, unauthorized writes/publishes | AST + `python -I` sandbox, OWASP ASI01–10 red-team, two-stage persistent `ApprovalGate`, RBAC | `sandbox.py`, `guardrails.py`, `security.py`, `redteam.py`, `hitl.py` |
| **9** | **Evals & Observability** | Silent quality regressions after prompt/model changes, blind debugging | Prompt golden gates, Ragas 4-metric suite, LLM-as-a-Judge calibration, OTLP/Langfuse spans | `prompting.py`, `evals.py`, `tracing.py`, `observability.py` |
| **10** | **Operations & Delivery** | Duplicate downstream publishes, brittle monoliths, poor operator UX | Idempotent REST publishing with backoff, 8 DDD domain services, 13-panel console + `/demo` | `admin.py`, `services/*`, `publisher.py`, `api/`, `web.py` |
