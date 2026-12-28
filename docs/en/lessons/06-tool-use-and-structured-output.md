# Lesson 06 · Tool Use (ACI) & Structured Output

> **Lab**: `labs/stage06_tool_use.py` · **Code**: `agent_forge/tools.py`, `agent_forge/structured.py`

## Guiding Questions

1. What is **ACI (Agent-Computer Interface)**, and why does tool design impact accuracy as much as prompt engineering?
2. How should tool outputs be bounded so a single verbose API response doesn't blow up the context window?
3. How does a bounded **Schema Repair Loop** recover from malformed JSON without entering an infinite retry cycle?

## Designing High-Signal Tool Contracts (ACI)

Following Anthropic's ACI principles, design tools for an LLM with the same rigor as public developer APIs:

- **Unambiguous Names & Docstrings**: State *when* to use the tool, *what* units/formats parameters expect (e.g., ISO-8601 dates, explicit enums), and *what* it does not do.
- **Strict JSON Schema**: Auto-generate schemas from typed Python signatures (`tools.py`) to eliminate drift between docs and validation.
- **Output Budgeting**: Cap raw tool responses (e.g., `<= 800` chars in `CFG.tool_result_max_chars`); return a compact summary plus an artifact ID for JIT follow-up reads when payloads are large.
- **Risk Tiering**: Tag every tool as `read_only`, `state_mutating`, or `external_publish`. Any high-risk tool requires an explicit `ApprovalGate` check before execution.

## Bounded Schema Repair Loop

When structured output fails Pydantic/JSON Schema validation:
1. Extract the exact validation error path and message (e.g., `field 'risk_level' must be one of ['low','medium','high']`).
2. Feed only the concise validation diff back to the model for repair.
3. Cap repair attempts at `max_retries = 2`; on exhaustion, fail closed with a typed error rather than passing corrupt data downstream.

---

## Engineering Deep Dive: Constrained Decoding vs. Tool Calling vs. Repair Loop

| Approach | Mechanism | Syntax Compliance | Trade-offs | Best Fit |
|---|---|---|---|---|
| **Constrained Decoding (CFG / XGrammar)** | Masks invalid tokens directly at logits sampling | 100% | Rigid field ordering before reasoning can hurt accuracy (put a `reasoning` field first or split thinking from formatting) | Self-hosted vLLM/SGLang needing zero syntax errors or custom regex/CFG |
| **Native Tool Calling / Structured Outputs** | Provider-managed schema constraints | Very high | Minor cross-vendor protocol differences | Default choice across hosted APIs |
| **Prompt + Pydantic Repair Loop** | Feeds validation errors back to the model | Bounded by retries | Adds extra round-trip latency/tokens | Enforcing **cross-field business semantics** (sums, DB-dependent enums) |

Separate **syntactic validity** (Constrained Decoding) from **business semantic correctness** (validators + Repair Loop).
