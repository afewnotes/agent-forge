# Lesson 12 · Five Workflow Patterns & Agent Criteria

> **Lab**: `labs/stage12_workflow_patterns.py` · **Code**: `agent_forge/workflows.py`

## Guiding Questions

1. What is the single crisp criterion that separates a **Workflow** from an **Agent**?
2. What are Anthropic's five composable workflow patterns, and when does each one beat an autonomous agent?
3. Why do production systems favor an **outer deterministic DAG** with **bounded inner micro-agents**?

## Workflow vs. Agent: Control-Flow Ownership

- **Workflow**: Code owns the control flow. LLM calls and tool invocations follow predefined paths; step count and latency are predictable before execution.
- **Agent**: The model owns the control flow inside a loop, dynamically choosing which tools to call and when to stop.

Run `python3 -m agent_forge --workflow-vs-agent` to see the same task executed both ways side by side.

## Five Composable Workflow Patterns

| Pattern | Topology | Best Fit |
|---|---|---|
| **Prompt Chaining** | `Step 1 → Gate → Step 2 → Step 3` | Fixed multi-stage pipelines (extract → analyze → format) |
| **Routing** | `Classifier → Specialized Handler` | Intent triage (Q&A vs. deep research vs. ingestion) |
| **Parallelization** | `Fan-out (Sectioning / Voting) → Aggregate` | Independent data fetches, multi-role critique/debate |
| **Orchestrator–Workers** | `Dynamic Planner → Parallel Workers → Synthesizer` | Open-ended research where subtasks depend on input |
| **Evaluator–Optimizer** | `Generator ↔ Critic (bounded iterations)` | Compliance polishing, schema/citation refinement (`--reflection`) |

## Decision Rule

Start with the simplest deterministic workflow that meets accuracy targets. Escalate to an autonomous agent only when the required tool sequence genuinely cannot be predicted ahead of time—and even then, bound it inside a DAG node with `max_turns` and `BudgetGuard`.
