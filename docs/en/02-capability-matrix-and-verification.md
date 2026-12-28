# Capability Matrix & Verification Standards

Every module in the curriculum is paired with an automated verification gate rather than prose-only claims.

## 1. Layer-by-Layer Verification Matrix

| Layer | Capability | Verification Lab / Command | Pass Criteria |
|---|---|---|---|
| **L1** | Dual-protocol LLM & Secret Masking | `labs/stage01_concepts.py` | OpenAI + Anthropic payload mapping passes; `mask_secret()` redacts keys; zero raw keys in logs |
| **L1** | Cost Attribution & Model Tiering | `labs/stage04_cost_control.py` | Effort routing (`strong`/`balanced`/`fast`), per-actor ledger, `BudgetGuard` step/cost/wall-clock halt |
| **L1** | 4-Tier Caching & 5-Level Compression | `labs/topic_cache_tokens.py` | Prefix/exact/semantic cache hits; watermark-triggered compaction preserves grounded facts |
| **L1** | AI Gateway, AG-UI SSE & AST Sandbox | `labs/v3_01_gateway_streaming_sandbox.py` | Token-bucket 429, tenant quota block, SSE error frame, AST + `python -I` escape rejection |
| **L2** | Tool Contracts (ACI) & Schema Repair | `labs/stage06_tool_use.py` | JSON Schema generation, 800-char output truncation, bounded schema repair loop |
| **L2** | Hybrid RAG, Vector Store & GraphRAG | `labs/stage07_rag_knowledge.py` | BM25 + vector RRF fusion, grounding check with citations, entity-relation retrieval |
| **L2** | Agentic RAG & Evolving Memory | `labs/v3_02_agentic_rag_memory.py` | Fingerprint incremental indexing, reranking, abstention on low relevance, conflict chain + TTL |
| **L3** | Skills 3-Level Progressive Disclosure | `labs/stage02_skills.py` | L1 metadata index → L2 on-demand load → L3 references/scripts with audit trail |
| **L3** | Subagents & Context Isolation | `labs/stage03a_subagents.py` | Role-scoped contexts, distilled summaries, zero cross-role leakage |
| **L3** | Plan DAG, Parallelism & Saga | `labs/stage03b_planning_orchestration.py` | Topological parallel layers, circuit breaker, replanning, Saga rollback on failure |
| **L3** | Hand-Rolled ReAct Loop | `labs/stage08_agent_loop.py` | `max_turns` bound, duplicate `(tool, args)` loop guard, compact error feedback |
| **L3** | MCP stdio / Streamable HTTP & A2A | `labs/stage10_mcp_basics.py`, `labs/v3_03_mcp_http_a2a.py` | JSON-RPC handshake, session IDs, OAuth 2.1 checks, A2A Agent Card delegation |
| **L4** | Prompt Lint & Golden Regression Gate | `labs/stage05_prompt_quality.py` | Checksum tracking, static lint rules, golden pass-rate threshold |
| **L4** | OWASP ASI01–10 Red-Team & Ragas | `labs/v3_04_redteam_eval_frameworks.py` | Injection/exfiltration blocked, Ragas 4-metric scoring, Judge calibration |
| **L4** | Cross-Process HITL Approval Gates | `labs/stage15_hitl.py` | Interrupt persists checkpoint to SQLite; write/publish blocked until explicit `approve` |
| **L5** | End-to-End Integration & Workbench | `labs/stage16_enterprise.py`, `tests/test_tutorial_html.py` | Full pipeline green; `tutorial.html` balanced HTML, `node --check` exit 0, 48 flashcards valid |

## 2. Repository-Wide Quality Gates

```bash
# Strict zero resource-leak test run
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v

# Tutorial HTML rebuild & disk-sync check
python3 scripts/build_tutorial.py --check

# Bytecode syntax validation
python3 -m compileall -q labs scripts tests
```
