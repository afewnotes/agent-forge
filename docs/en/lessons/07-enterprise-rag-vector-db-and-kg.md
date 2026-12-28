# Lesson 07 · Enterprise RAG, Vector Stores & Knowledge Graphs

> **Lab**: `labs/stage07_rag_knowledge.py` · **Code**: `agent_forge/kb_service.py`, `agent_forge/rag.py`, `agent_forge/vectorstore.py`, `agent_forge/kg.py`

## Guiding Questions

1. Why does pure dense vector search fail on exact tickers, error codes, and regulatory clauses—and how does **BM25 + Vector RRF** fix it?
2. Why does Reciprocal Rank Fusion (RRF) avoid brittle score normalization?
3. When does **GraphRAG** provide real value over chunk-level retrieval?

## Hybrid Retrieval Pipeline

```mermaid
flowchart LR
    Q["User Query"] --> BM25["Lexical Search (BM25)"]
    Q --> VEC["Dense Vector Search (Qdrant / Chroma)"]
    Q --> KG["Entity-Relation Lookup (GraphRAG)"]
    BM25 & VEC --> RRF["Reciprocal Rank Fusion<br/>score = Σ 1/(k + rank)"]
    RRF & KG --> Rerank["Rerank & Dedup"]
    Rerank --> Gen["Grounded Generation + Citations"]
    Gen --> Check["Grounding Check"]
```

## Core Engineering Decisions

- **Structure-Aware Chunking**: Split Markdown/HTML/DOCX/PDF along headings and semantic boundaries rather than blind fixed-character slicing, preserving parent heading metadata in each chunk.
- **Reciprocal Rank Fusion (RRF)**: Combines lexical and dense rankings using `score(d) = Σ 1 / (k + rank_i(d))` (typically `k = 60`). Because it operates on ranks rather than raw cosine/BM25 magnitudes, it requires no fragile weight calibration.
- **GraphRAG for Multi-Hop Queries**: Standard chunk retrieval struggles when answering "Which suppliers are exposed to Policy X?" across separate documents. Extracting `(Entity, Relation, Entity)` triples enables multi-hop traversal alongside chunk context.
- **Grounding Check**: Verify that factual claims in the generated answer map to retrieved chunk IDs; flag or abstain on unsupported assertions.

---

## Engineering Deep Dive: Vector Index Capacity Math, Knowledge Injection & Retrieval Funnel

### 1. 10M-Chunk (1536-dim) HNSW RAM & Quantization Math

- **Uncompressed RAM**: `10M × 1536 × 4B (FP32) ≈ 61.4 GB` raw vectors; with HNSW graph edges (~1.3–1.5×), expect **90–100 GB RAM**.
- **Fitting a 20 GB budget**: (1) **Scalar Quantization (INT8)** cuts 4× to ~`15.4 GB` (`<1%` recall drop); (2) **Binary Quantization** cuts 32× to ~`1.9 GB`, paired with Top-100 oversampling and disk-backed FP32/INT8 rescoring; (3) **Matryoshka truncation** (1536→512 dims, 3× smaller) plus `tenant_id` sharding to keep P99 `< 30ms`.

### 2. Knowledge Injection Trade-offs: RAG vs. CPT vs. SFT vs. RAFT

| Path | What Changes | Best Fit | Common Mistake |
|---|---|---|---|
| **RAG** | Runtime external facts | Fast-changing enterprise docs, per-tenant ACLs, citations | Noisy chunks distracting the model |
| **CPT (Continued Pre-Training)** | Base domain fluency & stable knowledge | Massive static medical/legal corpora | Cannot enforce real-time updates or tenant ACLs |
| **SFT** | Output format, tone, tool syntax | Templates, instruction following, cold-start imitation | Stuffing volatile facts into SFT amplifies hallucinations |
| **RAFT** | Retrieval noise-resistance in weights | When recall succeeds but distractors derail answers (train with golden + distractor chunks + CoT citations) | Higher training cost than plain RAG |

### 3. Retrieval Funnel Trade-offs

| Retriever | Offline Doc Precomputation | Strengths | Limits | Production Role |
|---|---|---|---|---|
| **BM25 (Sparse)** | Yes (inverted index) | Exact error codes, SKUs, acronyms in ms | No semantic synonym matching | Parallel recall branch 1 |
| **Dense (Bi-Encoder)** | Yes (single vector) | Strong semantic recall, mature vector DBs | Weak on exact IDs/codes | Parallel recall branch 2 |
| **ColBERT (Late Interaction)** | Yes (token-level vectors) | MaxSim scoring near reranker accuracy | 10–30× index footprint unless quantized | High-precision mid/large corpora |
| **Cross-Encoder Rerank** | No (joint query+doc attention) | Peak ranking precision | Too slow for full-corpus scan | Rescore Top-50~100 down to Top-5~8 |
