# Lesson 08 · Hand-Rolled ReAct Agent Loop

> **Lab**: `labs/stage08_agent_loop.py` · **Code**: `agent_forge/loop.py`

## Guiding Questions

1. What five production failure modes are hidden when you rely on a two-line framework wrapper instead of writing a ReAct loop yourself?
2. How does a duplicate `(tool_name, canonical_args)` circuit breaker stop infinite retry loops?
3. Why should tool exceptions be compressed into a concise observation rather than injecting raw Python stack traces?

## ReAct Execution Loop

```mermaid
flowchart LR
    M["Messages[]"] --> LLM["LLM Call"]
    LLM -->|no tool_calls| Done["Stop: final_answer"]
    LLM -->|tool_calls| Guard{"Turn < max_turns?<br/>Not duplicate?<br/>Gate approved?"}
    Guard -->|No| Abort["Stop: max_turns / loop_guard / gate_denied"]
    Guard -->|Yes| Exec["Execute Tool (bounded output)"]
    Exec -->|compact error or result| M
```

## Five Non-Negotiable Loop Invariants

1. **Code Owns Tool Execution**: The LLM emits `tool_calls`; application code validates arguments, checks permissions, and runs the function.
2. **Hard Turn Cap (`max_turns`)**: Every loop terminates deterministically even if the model never emits a final answer.
3. **Duplicate-Call Loop Guard**: Hash `(tool_name, json.dumps(args, sort_keys=True))`. If the model repeats the exact same call consecutively, trip `loop_guard` immediately.
4. **Compact Error Feedback (12-Factor #9)**: Catch tool exceptions and feed back a 1–2 line actionable error message so the model can self-correct—never dump 200-line Python tracebacks into the context window.
5. **Non-Bypassable Approval Gate**: High-risk tools check `ApprovalGate` inside the loop executor; without an active `gate`, execution is denied by default.

---

## Engineering Deep Dive: Failure Classification Matrix & Tool Self-Healing

Never wrap tool calls in a blind `try/except` that quietly returns an empty list `[]` on a backend outage—the LLM will confidently tell users that no orders or balances exist.

| Failure Class | Examples | Action |
|---|---|---|
| **Transient** | 429 rate limits, 503, brief network blips | Bounded exponential backoff + jitter in the lowest-level client, then failover |
| **Permanent** | 400 malformed args, 404 missing record, schema error, hard spend cap | **Never retry blindly**; return a structured, actionable error (field name, valid enum, fix hint) so the LLM self-corrects, or fall back to a simpler tool/cache |
| **Critical** | Auth violation, irreversible financial risk, hard budget breach | Halt immediately, snapshot state, and escalate to HITL |

Guiding rule: **heal locally, signal globally**—never disguise a failure as an empty success.
