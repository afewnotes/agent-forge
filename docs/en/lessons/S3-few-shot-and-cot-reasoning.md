# Topic S3 · Few-Shot & Chain-of-Thought Reasoning

> **Lab**: `labs/topic_model_adaptation.py`

## Guiding Questions

1. How do **Zero-Shot**, **Few-Shot**, **Explicit CoT**, **Structured Self-Critique**, and **Reasoning Models** trade off accuracy against decode token cost?
2. Why can verbose Chain-of-Thought hurt latency and cost on simple extraction tasks?
3. How do you pair Few-Shot examples with **Prefix Caching** so example tokens are paid once rather than per request?

## Five Prompting & Reasoning Strategies

| Strategy | Decode Overhead | Best Use Case | Primary Risk |
|---|---|---|---|
| **Zero-Shot** | Minimal | Simple classification, formatting, well-known tasks | Underspecified edge cases |
| **Few-Shot (2–5 examples)** | Low (input-heavy; prefix-cacheable) | Strict output style, domain edge-case boundaries | Example bias if examples are unbalanced |
| **Explicit CoT** | Medium–High | Multi-step arithmetic, attribution, policy reasoning | Verbose filler tokens; higher decode latency |
| **Actor-Critic / Reflection** | 2× calls (bounded) | Compliance review, citation verification (`--reflection`) | Diminishing returns beyond 2–3 iterations |
| **Dedicated Reasoning Models** | High (hidden/visible thinking tokens) | Complex planning, ambiguous synthesis, hard debugging | Overkill and slow for routine routing/extraction |

## Cost & Cache Synergy

Place stable Few-Shot examples **inside the static system prefix** (before any per-request user input) so provider prefix caching amortizes their input token cost across hundreds of calls.
