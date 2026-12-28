# Topic S2 · LLM Fine-Tuning & Data Flywheel

> **Lab**: `labs/topic_model_adaptation.py` · **Code**: `agent_forge/evals.py`, `agent_forge/observability.py`

## Guiding Questions

1. When is **SFT / LoRA** genuinely justified over RAG + prompt engineering + model tiering?
2. How do you estimate GPU VRAM requirements for LoRA / QLoRA training before provisioning hardware?
3. What automated gates make a production **Data Flywheel** safe against model collapse and quality regression?

## Adaptation Decision Ladder

Always climb in order of increasing operational cost:

1. **Prompt & Context Engineering + Few-Shot**: Fastest iteration, zero hosting overhead.
2. **RAG & Tooling**: Fixes missing or fast-changing factual knowledge (fine-tuning is a poor database).
3. **SFT / LoRA**: Justified when you need **consistent domain style, ultra-low latency/cost at high volume, or strict proprietary schema adherence** on a smaller model (e.g., distilling strong-model traces into a 7B/8B model).

## LoRA VRAM Budgeting & Data Flywheel

- **VRAM Components**: `Model Weights (FP16/4-bit) + LoRA Adapters + Optimizer States (AdamW ~2× trainable params) + Activations / KV Cache`. Quantizing base weights to 4-bit (QLoRA) cuts weight memory by ~4× while keeping LoRA adapters in BF16.
- **Data Flywheel Pipeline**:
  1. Capture high-scoring production traces and human-edited HITL approvals (`approve` / `save` diffs).
  2. Filter out PII/secrets via `SecretScanner` and deduplicate near-identical samples.
  3. Train candidate LoRA adapter and evaluate against the frozen **Golden Regression Suite** + A/B canary before promoting.
