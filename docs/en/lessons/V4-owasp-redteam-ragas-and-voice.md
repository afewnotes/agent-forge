# Advanced V4 · OWASP Red-Teaming, Ragas & Multimodal Voice

> **Lab**: `labs/v3_04_redteam_eval_frameworks.py` · **Code**: `agent_forge/redteam.py`, `agent_forge/evals.py`, `agent_forge/multimodal.py`

## Guiding Questions

1. How do you operationalize the **OWASP Agentic AI Threats (ASI01–10)** into an automated regression red-team suite?
2. What do the four **Ragas** metrics measure, and how do you calibrate **LLM-as-a-Judge** against position and verbosity bias?
3. What architectural constraints change when moving from text SSE to low-latency multimodal / voice pipelines?

## Automated OWASP Red-Teaming (`redteam.py`)

Treat security attacks as automated CI test cases covering:
- Direct & indirect prompt injection (malicious instructions inside fetched articles or KB chunks)
- Secret exfiltration attempts (`sk-*`, `sk-ant-*`, internal env vars)
- Unauthorized tool invocation & HITL approval bypass attempts
- Sandbox escape payloads (`__import__`, `os.system`, file reads outside workspace)

## Ragas Four Metrics & Judge Calibration

| Metric | Question Answered | Primary Failure Caught |
|---|---|---|
| **Faithfulness** | Are all claims in the answer grounded in retrieved context? | Hallucination |
| **Answer Relevancy** | Does the answer directly address the user's question? | Off-topic / evasive output |
| **Context Precision** | Are relevant chunks ranked near the top? | Noisy retrieval / weak reranker |
| **Context Recall** | Did retrieval capture all ground-truth facts needed? | Missing chunks / poor chunking |

- **Debiasing LLM-as-a-Judge**: Swap A/B candidate order (mitigates **position bias**), penalize unnecessary padding against concise rubrics (mitigates **verbosity bias**), and calibrate judge scores against a human-labeled golden subset before using them as a Canary release gate.

---

## Engineering Deep Dive: Latency Budgeting & `pass@k` vs. `pass^k`

### 1. End-to-End Latency Budgets

- **Real-time Voice Agent (`< 500–800ms` mouth-to-ear)**: `VAD endpointing (150–250ms) + streaming ASR tail (80–120ms) + fast LLM TTFT (150–250ms; never use Thinking models) + streaming TTS first-byte (80–120ms) ≈ 460–740ms`, overlapping phrase-level TTS with LLM decoding.
- **Multi-step Text Agent**: `Σ(TTFT + out/TPOT + tool_RTT)` — cut via parallel tool calls, Prompt Caching, fast-tier routing, and AG-UI progress streaming.

### 2. Non-Deterministic Evaluation: `pass@k` vs. `pass^k` (τ-bench)

- **`pass@k = 1 - (1 - p)^k`** measures capability ceiling (at least 1 success in k tries) — fits coding agents with automated unit-test verifiers.
- **`pass^k = p^k`** measures production consistency (all k runs succeed) — required for irreversible support/refund agents.

At `p = 0.8`, `pass@5 = 99.97%` while **`pass^5 = 0.8^5 = 32.8%`**. Production gates must track `pass^k`, pairing low temperature, deterministic workflows for critical transitions, and pre-tool validators to push per-step reliability above 95%.
