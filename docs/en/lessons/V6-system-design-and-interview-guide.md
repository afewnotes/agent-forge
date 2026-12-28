# Advanced V6 · Enterprise System Design & AI Agent Interviews

> **Interactive Drill**: Open `tutorial.html` → **48 Structured Interview Flashcards**

## Guiding Questions

1. How do you structure a 45-minute **AI Agent System Design** interview so you cover control flow, retrieval, safety, cost, and observability without hand-waving?
2. What distinguishes a senior/staff-level answer from a surface-level "use RAG + LangChain" response?
3. How do you quantify latency (`TTFT` / `TPOT` / `p95`), token budgets, and failure recovery on a whiteboard?

## Four Canonical Whiteboard Architectures

1. **Enterprise Research & Multi-Channel Publishing Platform (Agent Forge Blueprint)**:
   - Ingestion (RSS/REST + DOM cleaner) → Hybrid RAG (BM25 + Qdrant RRF) → Plan DAG (`Collector → Analyst → Writer → Reviewer`) with typed `AgentPacket` → Two-stage persistent HITL `ApprovalGate` → Idempotent REST publisher with backoff retry.
2. **Multi-Tenant AI Gateway & Cost Governance Plane**:
   - Token-bucket rate limiter → Per-tenant USD/RPM quotas → Effort-based routing (`strong`/`balanced`/`fast`) → Prefix/exact/semantic cache → Primary/fallback failover → OTLP/Langfuse span attribution.
3. **Secure Tool & Code Execution Platform (MCP + Sandbox)**:
   - Streamable HTTP MCP with OAuth 2.1 & SSRF allowlists → BM25 deferred tool discovery → RBAC `owner_id` isolation → AST + microVM/`python -I` sandbox → Hash-chained audit log.
4. **High-Reliability Agentic RAG with Continuous Evals**:
   - Fingerprint incremental indexing → Hybrid RRF + Cross-Encoder rerank → Self-correcting query rewrite & abstention → Offline golden gate + Ragas 4-metric CI + Canary judge calibration.

## Staff-Level Interview Differentiators

- **Name concrete failure modes first**: Context rot, duplicate tool loops, mid-stream SSE errors after `200 OK`, prompt-injection exfiltration, prefix cache invalidation, and `503` duplicate publishes.
- **State explicit invariants**: Code owns control flow; secrets never hit traces; write tools hard-bind `ApprovalGate`; downgrading model tiers requires a passing golden gate.
- **Separate estimation from telemetry**: Clearly distinguish heuristic token estimation from provider-reported billing usage.
