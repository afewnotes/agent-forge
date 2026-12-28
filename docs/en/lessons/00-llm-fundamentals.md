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

---

## Engineering Deep Dive: GPU VRAM Capacity Math & Cross-Provider Circuit Breakers

### 1. Back-of-the-Envelope GPU VRAM & Concurrency Estimation

Serving VRAM equals `model weights + KV Cache + activations/framework overhead (~10–15% headroom)`. Under high concurrency and long contexts, linearly growing KV Cache saturates VRAM long before compute does.

- **Weights**: A 70B model requires ~`140 GB` in FP16 (`~70 GB` in FP8, `~38 GB` in INT4).
- **Per-request KV Cache**: `2 × layers(L) × KV_heads(H_kv) × head_dim(D) × seq_len × bytes`. For a 70B GQA model (80 layers, 8 KV heads, 128 dim, FP16), each token uses ~`320 KB`, so an 8K sequence needs ~`2.5 GB`.
- **Single-node concurrency**: On an 8×80GB H100 node (640 GB total), subtracting 140 GB FP16 weights and ~15% overhead leaves ~400 GB for KV Cache → ~`160` peak concurrent 8K requests. Production stacks combine **vLLM PagedAttention**, **FP8 KV Cache**, and **Prefill/Decode (PD) disaggregation** so long prefills do not stall active decodes.

### 2. Three-State Circuit Breakers & Cross-Provider Fallback Chains

Models from the same provider typically share organization rate-limit pools and serving clusters. Downgrading to a smaller model on the same vendor during an outage or 429 spike often fails simultaneously.

| Mechanism | Production Design |
|---|---|
| **Three-state Circuit Breaker** | `Closed` → trips `Open` on hard errors (5xx/timeouts) or **gray failures** (schema-error spikes, TTFT surges) → probes with one `Half-Open` request after cooldown |
| **Cross-provider Fallback Chain** | Span independent failure domains (e.g., OpenAI → Anthropic → Google Gemini) matched to minimum task capability |
| **Staging Fallback Drills** | Periodically rehearse fallbacks to verify prompt/tool compatibility and alert on elevated fallback activation rates |
