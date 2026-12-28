# Lesson 16 · Enterprise Integration & Production Readiness

> **Lab**: `labs/stage16_enterprise.py` · **Code**: `agent_forge/app.py`, `agent_forge/admin.py`, `agent_forge/services/*`, `agent_forge/publisher.py`

## Guiding Questions

1. How do you assemble 30+ agent modules into a maintainable service without turning the application layer into a monolith?
2. How do you make multi-channel REST publishing resilient to `503` failures and duplicate delivery?
3. What operational controls separate a local demo from a multi-user enterprise deployment?

## Layered Service Architecture

Agent Forge organizes its application plane into an `AdminService` facade backed by **8 cohesive domain services** (`agent_forge/services/`):

1. `sources_service.py` — RSS/Atom/REST source registry & raw material curation
2. `workflows_service.py` — Run orchestration, concurrency queue, HITL approvals
3. `ai_governance_service.py` — Model routing, prompt version gates, search config
4. `vector_sync_service.py` — Qdrant/Chroma incremental fingerprint synchronization
5. `publishing_service.py` — Multi-channel REST delivery & retry queue
6. `observability_service.py` — KPI overview, Langfuse export, health matrix
7. `scheduler_service.py` — Periodic ingestion scheduling & run history
8. `capabilities_service.py` — 12 runtime capabilities exposed consistently across `web.py` and FastAPI (`agent_forge/api/app.py`)

## Idempotent Multi-Channel Publishing

- **Idempotency Keys**: Every outbound REST publish carries a deterministic `Idempotency-Key` header derived from `(article_id, channel_id, revision)` so retries never create duplicate posts.
- **Exponential Backoff & Dead-Letter Queue**: Transient `5xx` / timeout errors retry with jittered backoff; exhausted items land in the retry queue for operator inspection.
- **Production Checklist**: Enable `AGENT_FORGE_AUTH_REQUIRED=1`, switch to PostgreSQL + Redis Streams + Qdrant (`deploy/docker-compose.prod.yml`), connect Langfuse v4, and enforce CI gates (`unittest -W error::ResourceWarning`).
