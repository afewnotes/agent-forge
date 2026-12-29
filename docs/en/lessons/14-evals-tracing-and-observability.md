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

---

## Engineering Deep Dive: Golden Datasets & Four-Tier Evaluation Governance

A **Golden Dataset** is an expert-verified, immutably versioned ground-truth benchmark used to gate prompt updates, model swaps, and fine-tuned releases. For agents, each golden record captures more than final text: `Input`, pinned `Context` (and `reference_date` for time-sensitive facts), `Expected Tool Calls` (names/argument constraints/end-state assertions), scoring `Rubric`, `Severity`, and `Provenance`.

| Tier | Purpose | Target & Composition | Trigger |
|---|---|---|---|
| **L1 Smoke / Unit** | Catch deterministic regressions (schema, PII redaction, tool args) | 10–30 fast checks; **100%** pass | Local dev / every commit |
| **L2 Regression Golden Set** | Guard core workflows and past production failures against backsliding | Start with **20–50** real failures (or **30–100** cases); maintain **~100%** pass floor | Every prompt, tool, or model PR |
| **L3 Capability Evals** | Push hard frontier tasks (multi-hop planning, error recovery); **graduate** mastered tasks into L2 | Starts low and climbs during iteration | Feature R&D & model comparisons |
| **L4 Blind Holdout Set** | Prevent Goodhart's Law (overfitting prompts/weights to the dev eval set) | Strictly isolated from day-to-day tuning | Fine-tuning sign-off & major releases |

**Production governance rules**:
- **Balanced mix & bidirectionality**: Aim for ~**60%** core high-frequency paths, **25%** ambiguous/edge cases, and **15%** safety/refusal/adversarial prompts. Test **both** when a behavior *should* trigger and when it *should not* (one-sided evals produce one-sided optimization).
- **Synthetic ≠ Golden**: LLM-generated cases are candidate drafts only; never admit them to the golden set without domain-expert verification of inputs, answers, and supporting evidence.
- **Dataset-as-Code**: Version golden sets immutably (e.g., `golden-v1.3.0`), review answer edits via PRs, track inter-annotator agreement (IAA), and log `dataset_version` on every eval run so every score delta is reproducible.
