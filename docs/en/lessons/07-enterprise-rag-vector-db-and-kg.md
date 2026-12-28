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
