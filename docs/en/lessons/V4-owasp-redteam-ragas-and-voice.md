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
