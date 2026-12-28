# Lesson 14 · Evaluation, Tracing & Observability

> **Lab**: `labs/stage14_evals_observability.py` · **Code**: `agent_forge/tracing.py`, `agent_forge/observability.py`, `agent_forge/evals.py`

## Guiding Questions

1. Why are standard HTTP metrics (status code + latency) blind to agent failures?
2. How should a **Trace / Span tree** model a multi-agent DAG run so you can diagnose `p95` bottlenecks and cost spikes?
3. How do **deterministic rule evaluators** and **LLM-as-a-Judge** complement each other in a dual-track evaluation pipeline?

## Trace & Span Hierarchy

Every run emits a hierarchical span tree exported to `trace.jsonl` and optionally to **Langfuse v4 / Jaeger (OTLP)**:

- **Root Span (`run_id`)**: Scenario, tenant, user, total latency, total USD, final status (`done`/`paused`/`aborted`).
- **Stage Spans (`planner`, `collector`, `analyst`, `writer`, `reviewer`)**: Parallel layer timing, retry counts, fallback flags.
- **Leaf Spans (`llm_call`, `tool_call`, `retrieval`)**: Model tier, prompt checksum, `tokens_in`, `tokens_out`, cache hit tier, redacted arguments.

## Dual-Track Evaluation

| Track | Mechanism | Catches | Cost / Speed |
|---|---|---|---|
| **Deterministic Checks** | JSON schema, required sections, citation URL validity, secret scanner, latency/cost SLO | Structural regressions, broken links, leaks | Zero LLM cost, milliseconds |
| **Semantic Checks** | Grounding verification, Ragas metrics, calibrated LLM-as-a-Judge | Hallucinated claims, tone/policy drift, missed nuances | Higher cost; run in CI & Canary |

## Verification

```bash
python3 -m agent_forge --eval
python3 -m agent_forge --cost
python3 -m agent_forge --export-otel
```
