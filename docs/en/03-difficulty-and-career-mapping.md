# Learning Paths & Engineering Competency Mapping

## 1. Role-Based Learning Paths

| Target Role | Core Focus | Recommended Sequence | Key Deliverables to Master |
|---|---|---|---|
| **Backend / Platform Engineer** | Reliable orchestration, gateway governance, protocols, storage | `00` → `04` → `06` → `08` → `03b` → `10` → `11` → `14` → `15` → `V1` → `V3` | Plan DAG with Saga rollback, AI Gateway rate/quota pipeline, MCP + A2A adapters, OTLP tracing |
| **AI Application Engineer** | Retrieval quality, context engineering, prompt gates, memory | `00` → `01` → `02` → `05` → `07` → `09` → `12` → `13` → `S1` → `S3` → `V2` | Hybrid BM25+Vector RRF + GraphRAG, 5-level context compaction, golden prompt regression CI |
| **Tech Lead / Architect** | Build-vs-buy, security compliance, evaluation, system design | `01` → `03a` → `03b` → `11` → `12` → `14` → `15` → `16` → `V4` → `V5` → `V6` | OWASP ASI01–10 threat model, Ragas + Canary release gate, framework decision matrix |

## 2. 25-Question Engineering Self-Check

Use these checkpoints to verify production readiness before system design interviews or production launches:

1. **L1 (LLM & Cost)**: Why is decode memory-bandwidth bound while prefill is compute bound? How does that shape prompt caching and pricing?
2. **L1**: What are the wire-level differences between OpenAI Chat Completions and Anthropic Messages API for `system` prompts and `tool_result` blocks?
3. **L1**: How do token-bucket rate limits, per-tenant budgets, effort-based routing, and provider fallback compose inside an AI gateway?
4. **L1**: Once an SSE stream returns HTTP `200 OK`, how do you signal mid-stream upstream failures and resume cleanly?
5. **L1**: When is SFT/LoRA justified over RAG + prompt engineering, and what data-flywheel gates prevent regression?
6. **L2 (RAG & Memory)**: Why does Reciprocal Rank Fusion (RRF) outperform naive linear score blending between BM25 and cosine similarity?
7. **L2**: How do you prevent stale vectors during incremental document updates without re-embedding the entire corpus?
8. **L2**: When does GraphRAG add measurable recall over standard chunk retrieval, and what is its indexing/query cost trade-off?
9. **L2**: How do you model conflicting facts over time in long-term memory (conflict chains, superseding timestamps, TTL decay)?
10. **L2**: How does an Agentic RAG loop decide to rewrite a query, fetch additional context, or abstain?
11. **L3 (Orchestration)**: What is the exact boundary between a Workflow and an Agent, and why do production systems prefer outer DAGs with bounded inner agents?
12. **L3**: What five invariants must a hand-rolled ReAct loop enforce (`max_turns`, duplicate-call circuit breaker, compact error feedback, approval gate, typed termination)?
13. **L3**: Why do multi-agent pipelines need strongly typed `AgentPacket` contracts separating `facts` from `inferences`?
14. **L3**: How does 3-level progressive disclosure in `SKILL.md` keep system prompts lean while maintaining auditability?
15. **L3**: How do MCP, A2A, ACP, and AG-UI divide responsibilities across tool integration, agent delegation, client sessions, and UI streaming?
16. **L3**: How do you execute parallel DAG nodes safely in Python without leaking trace spans or mutable state across threads?
17. **L3**: What triggers each of the five levels of context compaction, and how do you verify critical facts survive compression?
18. **L4 (Governance & Evals)**: Why is a prompt regression gate (lint + golden set + drift check) required before lowering a node's model tier?
19. **L4**: How do you defend against indirect prompt injection embedded inside fetched web pages or RAG chunks?
20. **L4**: Why is AST whitelisting alone insufficient for executing untrusted model-generated Python, and what does `python -I` + subprocess isolation add?
21. **L4**: How do you persist HITL approval checkpoints across process restarts and guarantee write/publish tools cannot bypass `ApprovalGate`?
22. **L4**: How do you calibrate LLM-as-a-Judge against position bias and verbosity bias, and pair it with Ragas metrics?
23. **L4**: How do you structure OpenTelemetry spans so token usage, latency (`p95`), and USD cost roll up cleanly per tenant and workflow stage?
24. **L5 (Operations & Design)**: How do you make multi-channel REST publishing idempotent under `503` retries and partial downstream failures?
25. **L5**: How do you enforce multi-tenant RBAC isolation across knowledge bases, skills, MCP servers, and chat sessions?
