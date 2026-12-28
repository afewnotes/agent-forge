# Advanced V2 · Agentic RAG, Evolving Memory & Incremental Indexing

> **Lab**: `labs/v3_02_agentic_rag_memory.py` · **Code**: `agent_forge/rag.py`, `agent_forge/vectorstore.py`, `agent_forge/memory.py`, `agent_forge/services/vector_sync_service.py`

## Guiding Questions

1. How does **Agentic RAG** upgrade static retrieve-then-generate into a self-correcting loop (query rewrite, reranking, and calibrated abstention)?
2. How does **content-fingerprint incremental indexing** keep Qdrant in sync without re-embedding unchanged documents?
3. How do **conflict chains** and **TTL decay** prevent long-term memory from accumulating contradictory or obsolete facts?

## Agentic RAG Self-Correction Loop

```mermaid
flowchart LR
    Q["Query"] --> R["Hybrid Retrieve (BM25 + Vector RRF)"]
    R --> RR["Cross-Encoder / Heuristic Rerank"]
    RR --> Judge{"Evidence Sufficient?"}
    Judge -->|Yes| Gen["Generate with Citations"]
    Judge -->|No & retries < 2| RW["Rewrite / Decompose Query"]
    RW --> R
    Judge -->|Exhausted| Abstain["Calibrated Abstention"]
```

## Incremental Fingerprint Sync & Evolving Memory

- **Fingerprint Incremental Sync**: Compute a SHA-256 hash per document/chunk (`vector_sync_service.py`). On sync, upsert only new or modified fingerprints and delete orphaned IDs—cutting embedding cost and sync latency by an order of magnitude.
- **Conflict Chains**: When a new fact contradicts an existing memory (e.g., a user changes role or a policy rate updates), do not silently overwrite or keep both active; mark the old record `superseded_by = new_id` to preserve audit history while serving only the latest truth.
- **TTL & Reflexion**: Attach expiration TTLs to transient operational facts and distill recurring failure lessons into durable memory entries.

---

## Engineering Deep Dive: Long Context (1M+) vs. Classic RAG vs. Agentic RAG

| Approach | Decision Boundary | Strengths | Limits |
|---|---|---|---|
| **Long Context + Prompt Cache** | Corpus `< 300K–500K` tokens, low update churn, high reuse (contracts, handbooks, single repo) | Zero chunking loss, full tables & cross-references, 75–90% cached input discount | Cost/TTFT blow up at scale; weak row-level RBAC |
| **Classic Hybrid RAG** | Millions of dynamic docs, strict tenant/row ACLs, tight latency SLAs | Predictable cost & latency, exact ACL filtering | Fixed single-shot Top-K can miss multi-hop synthesis |
| **Agentic RAG** | Multi-hop research, codebase exploration, abstention on out-of-scope queries | Self-correcting retrieval & strong evidence chains | Extra steps add latency/tokens; requires budget guards |
