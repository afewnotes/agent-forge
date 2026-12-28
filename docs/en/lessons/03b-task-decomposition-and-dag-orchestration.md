# Lesson 03b · Task Decomposition & Plan DAG Orchestration

> **Lab**: `labs/stage03b_planning_orchestration.py` · **Code**: `agent_forge/planner.py`, `agent_forge/orchestrator.py`, `agent_forge/engines/`

## Guiding Questions

1. How does topological layering turn a task plan into concurrent execution without race conditions?
2. How do **circuit breakers**, **replanning**, and **Saga compensation** keep multi-step DAGs resilient?
3. How do you preserve trace context and state isolation across parallel Python threads?

## Plan DAG Execution Lifecycle

```mermaid
flowchart TB
    P["Planner (DAG Generation)"] --> V["Cycle & Schema Validation"]
    V --> L1["Layer 1 (Parallel: Collector A, Collector B)"]
    L1 --> L2["Layer 2 (Analyst Synthesis)"]
    L2 -->|failure / low confidence| RP["Bounded Replan or Circuit Breaker"]
    L2 --> L3["Layer 3 (Writer -> Reviewer -> HITL Gate)"]
    L3 -->|write failure| SAGA["Saga Compensation Rollback"]
```

## Production Orchestration Invariants

- **Topological Parallelism**: Nodes with satisfied dependencies execute concurrently via `ThreadPoolExecutor`, reducing end-to-end wall-clock latency to the critical path.
- **Explicit Context Propagation**: Parallel DAG nodes never mutate shared dicts. LLM observers and tracing spans are stored in `contextvars.ContextVar` and copied explicitly (`copy_context().run(...)`) into worker threads.
- **Bounded Replanning & Circuit Breaker**: Cap replan attempts and consecutive node failures; trip the circuit breaker cleanly rather than burning budget in retry storms.
- **Saga Compensation**: When a side-effecting downstream step fails after an earlier write succeeded, run registered compensating actions in reverse order to restore consistency.
- **Engine Parity**: Agent Forge implements both a zero-dependency `Orchestrator` and a `LangGraph StateGraph` adapter (`agent_forge/engines/langgraph_engine.py`), benchmarkable via `/api/v1/engines/compare`.
