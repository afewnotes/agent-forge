# Lesson 03a · Subagents & Context Isolation

> **Lab**: `labs/stage03a_subagents.py` · **Code**: `agent_forge/agents.py`, `agent_forge/types.py`

## Guiding Questions

1. When does a single agent's context window become a liability rather than an asset?
2. How do role-scoped subagents prevent raw retrieval noise from polluting downstream synthesis?
3. Why must inter-agent handoffs use strongly typed `AgentPacket` contracts that separate `facts` from `inferences`?

## Context Isolation Pattern

In a monolithic single-agent run, raw RSS HTML, search snippets, intermediate tool errors, and draft revisions accumulate in one shared message history. Splitting work across **Specialist Agents** (`collector`, `analyst`, `writer`, `reviewer`) isolates noisy intermediate steps inside each subagent's private context and passes only a **distilled, typed artifact** downstream:

```mermaid
flowchart LR
    C["Collector<br/>(raw feeds, DOM noise)"] -->|ResearchBundle| A["Analyst<br/>(cross-check, metrics)"]
    A -->|AnalysisBrief| W["Writer<br/>(style, citations)"]
    W -->|ResearchReport| R["Reviewer<br/>(compliance, grounding)"]
```

## Typed `AgentPacket` Contract

Passing free-form prose between agents causes compounding hallucinations ("telephone game" drift). Agent Forge enforces typed packets:

- **`ResearchBundle`**: Normalized source items, URLs, timestamps, verbatim excerpts (`facts` only).
- **`AnalysisBrief`**: Explicitly partitioned into `facts[]` (with source citations) and `inferences[]` (analytical judgments).
- **`FactCheckReport`**: Verification verdicts, unsupported claims flagged for revision.
- **`ResearchReport`**: Final structured draft with risk disclosures and citation links.

## When NOT to Split into Subagents

Avoid multi-agent overhead when the task is a single-step lookup, requires tight shared scratchpad state across turns, or when latency budgets cannot absorb multiple sequential LLM handoffs. Run `python3 -m agent_forge --single-vs-multi` to benchmark the exact turn, token, and parallelism trade-off.

---

## Engineering Deep Dive: Multi-Agent Topology Trade-offs

| Topology | Control Flow | Strengths | Common Pitfalls | Best Fit |
|---|---|---|---|---|
| **Supervisor** | Central orchestrator plans, delegates, and merges | Centralized audit, budget caps, and global state | Extra orchestration hop per step doubles latency/tokens | Strict compliance and fixed multi-stage approval pipelines |
| **Swarm / Handoff** | Agents transfer conversation ownership peer-to-peer | Low hop latency, natural conversational handoff | Ping-pong loops without strict termination rules | Support triage (front-desk → billing → tech support) |
| **Single Agent + Subagents** | Main agent holds global goal; isolated subagents return distilled summaries | Prevents Context Rot without multi-agent coordination drag | Over-compressed summaries may drop edge details | Coding, deep research, and noisy retrieval (2025–2026 default) |

**Rule of thumb**: Only split into multiple agents when you genuinely need isolated context windows, distinct tool permissions, or different model tiers.
