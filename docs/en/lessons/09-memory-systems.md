# Lesson 09 · Memory Systems: Session, State & Long-Term

> **Lab**: `labs/stage09_memory.py` · **Code**: `agent_forge/memory.py`, `agent_forge/auth.py`, `agent_forge/db.py`

## Guiding Questions

1. How do **Session History**, **Execution State (Checkpoints)**, and **Long-Term Memory** differ in lifecycle, storage, and retrieval?
2. Why does appending raw chat history forever degrade both latency and accuracy?
3. How do you enforce user-scoped memory isolation in a multi-user platform?

## Three-Tier Memory Architecture

| Tier | Scope | Persistence | Retrieval Mechanism | Agent Forge Backing |
|---|---|---|---|---|
| **Working Context** | Single LLM call | In-memory | Assembled per turn within token budget | `context.py` |
| **Session & Checkpoints** | Single thread / workflow run | SQLite / PostgreSQL | Loaded by `thread_id` for resume & time-travel | `db.py`, `timetravel.py` |
| **Long-Term & User Memory** | Cross-session per user/org | SQLite / PostgreSQL + Vector | Hybrid recall + explicit profile CRUD injected into system prompt | `memory.py`, `auth.py` (`/personalization`) |

## Key Engineering Controls

- **Rolling Summaries**: Compress older turns into a structured rolling summary while keeping recent turns verbatim.
- **Explicit Ownership (`owner_id`)**: User preferences and long-term memories are strictly scoped by `user_id` so one user's private preferences never leak into another user's prompt.
- **Checkpoint Durability**: Persist workflow state before every external side effect and HITL pause so runs survive process restarts and support deterministic fork/replay (`--timetravel`).

---

## Engineering Deep Dive: Memory Storage Trade-offs

| Storage Tier | Examples | Strengths | Limits | Best Fit |
|---|---|---|---|---|
| **File-based** | `MEMORY.md` / `CLAUDE.md` | Zero infra, Git-diffable, directly user-editable | No concurrent write locks or multi-tenant isolation; < tens of KB | Personal & single-repo coding agents |
| **Relational + Vector** | Postgres + `pgvector` | ACID, row-level tenant RBAC, TTL expiry, SQL+vector filters in one DB | Weaker multi-hop entity traversal | Default choice for multi-tenant enterprise SaaS |
| **Temporal Knowledge Graph** | Mem0 / Zep / Graphiti | Multi-hop entity relations and time-versioned fact invalidation | Higher extraction cost and ops complexity | Long-horizon CRM / research systems with evolving entity graphs |
