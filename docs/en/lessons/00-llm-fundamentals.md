# Lesson 00 · LLM Fundamentals & Dual-Protocol Integration

> **Lab**: `labs/stage01_concepts.py` · **Code**: `agent_forge/config.py`, `agent_forge/llm.py`, `agent_forge/types.py`

## Guiding Questions

1. Why is token generation split into compute-bound **prefill** and memory-bandwidth-bound **decode**, and how does that explain the 3–5× input/output price gap?
2. Why does filling a 200K context window degrade instruction adherence (**context rot**)?
3. Which training stage (Pretraining, SFT, RLHF/DPO) actually teaches tool calling and JSON adherence?
4. What wire-level differences separate OpenAI Chat Completions from Anthropic Messages API for `system` prompts and `tool_result` blocks?
5. How do you guarantee zero secret leakage across CLI output, traces, and reports while supporting offline fallback?

## Core Concepts

| Term | Engineering Definition | Common Misconception | Agent Forge Entry Point |
|---|---|---|---|
| **Token** | Subword unit produced by a BPE tokenizer (~4 English chars or ~1 CJK char per token) | Treating `estimate_tokens()` as exact billing usage instead of reading provider `usage` | `llm.py::estimate_tokens` |
| **Prefill / Decode** | Prefill processes the entire prompt in parallel; decode generates one token per step sequentially | Assuming KV Cache eliminates decode cost (it avoids recomputing past K/V, but decode remains bandwidth-bound) | `caching.py` |
| **Context Window** | Shared upper bound for `input_tokens + output_tokens` in a single request | Treating the window as persistent memory rather than a stateless per-call buffer | `config.py::CFG` |
| **Tool Call** | Structured intent emitted by the model (`name` + JSON `arguments`) | Thinking the LLM executes the tool; execution authority always lives in application code | `types.py::ToolCall` |
| **Primary / Fallback** | Automatic routing to a secondary provider or offline `MockLLM` on missing keys or upstream errors | Confusing fallback (switching implementation) with retry (repeating the same endpoint) | `llm.py::RoutedLLM` |

## Wire-Level Protocol Adapter (OpenAI vs. Anthropic)

Application code should speak a single internal contract (`Message` → `LLMResponse(content, tool_calls, tokens_in, tokens_out)`). Protocol differences are isolated at the adapter boundary:

| Aspect | OpenAI Chat Completions | Anthropic Messages API |
|---|---|---|
| **Auth Headers** | `Authorization: Bearer <key>` | `x-api-key: <key>` + `anthropic-version` |
| **System Prompt** | First item in `messages[]` (`role: "system"`) | Top-level `system` field (not inside `messages`) |
| **`max_tokens`** | Optional | Required on every request |
| **Tool Schema** | `tools[].function.parameters` | `tools[].input_schema` |
| **Tool Results** | Separate `role: "tool"` messages with `tool_call_id` | Merged into `role: "user"` message as `tool_result` content blocks |
| **Embeddings** | Supported (`/v1/embeddings`) | Not served by Messages API (route separately) |

```mermaid
flowchart LR
    App["Internal Message[] + ToolSpec[]"] --> Router["RoutedLLM"]
    Router --> OAI["OpenAI Adapter<br/>Bearer + role=tool"]
    Router --> ANT["Anthropic Adapter<br/>x-api-key + top-level system"]
    Router -.->|fallback| MOCK["MockLLM (Offline)"]
    OAI & ANT & MOCK --> Resp["Unified LLMResponse"]
```

## Security Invariants

- **Zero Secret Persistence**: API keys stay in process memory and outbound HTTP headers only. Never write raw keys to `trace.jsonl`, SQLite, reports, or UI responses.
- **Short-Secret Redaction**: `mask_secret()` fully masks credentials of length `<= 8` to prevent prefix brute-forcing; `SecretScanner` matches `sk-ant-` before generic `sk-` patterns.

## Verification

```bash
python3 -m agent_forge --config
python3 labs/stage01_concepts.py
```
