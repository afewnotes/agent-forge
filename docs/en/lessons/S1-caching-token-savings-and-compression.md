# Topic S1 · Caching, Token Economics & Context Compression

> **Lab**: `labs/topic_cache_tokens.py` · **Code**: `agent_forge/caching.py`, `agent_forge/compress.py`

## Guiding Questions

1. How do **Prefix Caching**, **Exact Caching**, **Semantic Caching**, and **Tool-Result Caching** differ in hit rate, invalidation risk, and latency savings?
2. Why does putting dynamic timestamps or per-request UUIDs at the top of a system prompt silently destroy provider prefix cache hit rates?
3. How do the five levels of context compression escalate as token usage crosses watermarks?

## Multi-Tier Caching Architecture

| Cache Tier | Match Condition | Savings Target | Key Invalidation Pitfall |
|---|---|---|---|
| **L1 Exact Cache** | Identical normalized `(model, system, messages, tools)` hash | 100% LLM cost & latency | Non-deterministic timestamps in prompt break exact hits |
| **L2 Semantic Cache** | Embedding cosine similarity `>= threshold` (e.g., `0.94`) | Repeated intent with varied phrasing | False positives on subtle numeric/date differences; never enable for transactional writes |
| **Provider Prefix Cache** | Stable static prefix (system prompt + tool schemas + few-shot) | Up to 50–90% prefill cost & TTFT | Inserting dynamic text before static blocks invalidates the entire prefix |
| **Tool-Result Cache** | Identical read-only `(tool, args)` within TTL | External API latency & quota | Stale market/news data if TTL is too long |

## Five-Level Watermark Compression

1. **Level 0 (Pass-through)**: Usage below watermark (`< 65%`); no mutation.
2. **Level 1 (Tool Output Trimming)**: Truncate verbose older tool observations to summaries + artifact IDs.
3. **Level 2 (Turn Sliding Window)**: Keep recent `N` turns verbatim, fold older turns into a rolling summary.
4. **Level 3 (Extractive Distillation)**: Extract structured facts, entities, dates, and URLs into a compact scratchpad.
5. **Level 4 (Hard Reset + Grounding Check)**: Rebuild context from verified scratchpad + task goal and verify zero dropped critical facts (`--auto-compress`).

## Verification

```bash
python3 -m agent_forge --semantic-cache
python3 -m agent_forge --auto-compress
python3 labs/topic_cache_tokens.py
```

---

## Engineering Deep Dive: 100K-DAU Token, Cost & Peak TPM Capacity Math

Capacity math must include **multi-turn context accumulation**, **Prompt Cache hit rate**, and **diurnal peak multipliers (3–5×)**:

- **Volume**: `100K DAU × 5 sessions/day × 4 turns = 2M calls/day` → at 4,000 input + 400 output tokens/turn, daily volume is **8B input + 0.8B output tokens**.
- **Spend**: At 70% Prompt Cache hit rate (0.1–0.25× cached input price), billable input drops to ~3.0–3.8B/day (~$16K–$18K/day on a $2.5/$10 flagship model; routing 80% of traffic to a fast tier cuts cost ~5×).
- **Peak TPM**: Average QPS ≈ `23.1 RPS` → 4× peak ≈ **93 RPS** → ~**22M input TPM**, exceeding single-key quotas and requiring multi-region quota pooling plus backpressure queues.
