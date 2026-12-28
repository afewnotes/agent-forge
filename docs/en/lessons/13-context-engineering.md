# Lesson 13 · Context Engineering

> **Lab**: `labs/stage13_context_engineering.py` · **Code**: `agent_forge/context.py`, `agent_forge/compress.py`

## Guiding Questions

1. Why is **Context Engineering** replacing narrow "prompt engineering" in production agent systems?
2. How do **token budgets**, **JIT retrieval**, **structured notes**, and **watermark-driven compaction** combat context rot?
3. How do you verify that critical facts and citations survive context compression?

## Context Assembly Pipeline

```mermaid
flowchart LR
    Sys["System Prompt + Active Skills (L2)"] --> Budget["Context Budget Allocator"]
    Mem["User Personalization + Long-Term Memory"] --> Budget
    Hist["Recent Turns + Rolling Summary"] --> Budget
    JIT["JIT Retrieved Chunks / Tool Summaries"] --> Budget
    Budget -->|"> watermark (e.g. 75%)"| Comp["Auto-Compaction + Grounding Check"]
    Budget -->|"<= watermark"| Call["LLM Request"]
    Comp --> Call
```

## Four Production Context Tactics

1. **Explicit Token Budgeting**: Reserve fixed slices for system instructions, retrieved evidence, recent turns, and decode headroom (`CFG.context_budget_tokens`).
2. **Just-in-Time (JIT) Loading**: Store bulky payloads externally (SQLite/files/KB) and pass lightweight handles; fetch full content only when the model explicitly requests it.
3. **Structured Scratchpads / Notes**: Persist verified facts, decisions, and open questions outside the raw transcript so compaction does not erase working state.
4. **Grounded Compaction**: When context crosses the high-water mark (`--auto-compress`), summarize older tool outputs and verify via a grounding check that key numeric figures, dates, and URLs remain intact.
