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

---

## Engineering Deep Dive: Post-Training Trade-offs (SFT / DPO / PPO / GRPO) & Multi-LoRA

### 1. Post-Training Comparison

| Method | Resident Models | Mechanism | Best Fit | Main Limitation |
|---|---|---|---|---|
| **SFT** | 1 (Policy) | Imitate expert trajectories | Cold start: format, style, tool schemas | Memorizes happy paths; brittle on unexpected tool errors |
| **DPO** | 2 (Policy + Ref) | Offline pairwise preference | Subjective tone & safety refusal without a reward model | Off-policy distribution drift on multi-turn agents |
| **PPO** | 4 (Policy + Ref + Reward + Critic) | Online RL with critic | General online exploration | Very high VRAM/tuning cost; reward hacking risk |
| **RLVR / GRPO** | 2 (Policy + Ref) + Verifier | Group-relative rewards across G rollouts (no Critic) | Saves ~25–40% VRAM; teaches real self-correction via unit tests / SQL / sandbox verifiers | Requires an automated, objective verifier |

### 2. Full FT vs. LoRA vs. QLoRA & Multi-LoRA Serving

For a 7B model (BF16 + AdamW): **Full FT** takes ~`16–18 bytes/param` (~112 GB+); **LoRA** (~1% trainable params) drops to ~24–32 GB; **QLoRA** (4-bit NF4 frozen base) fits on a single 24 GB GPU. In multi-tenant SaaS, deploy **vLLM / SGLang Multi-LoRA**—one shared base model dynamically swapping tens-of-MB tenant adapters to avoid catastrophic forgetting and save 10×+ GPU spend.

### 3. Fine-Tuning Acceptance Gates: Decontamination, Blind Holdout & Dataset Versioning

Before shipping any fine-tuned checkpoint or LoRA adapter, enforce four release gates on top of your data flywheel:
1. **Baseline first**: Measure the base model + best prompt/RAG on a frozen golden set before training so fine-tuning gains are proven, not assumed.
2. **Strict split isolation & decontamination**: Physically separate training, regression golden, and blind holdout sets; run automated deduplication and overlap/similarity checks before training so models cannot memorize eval items.
3. **Dual-track non-regression**: Require both target-task improvement (**Capability Evals**) and zero backsliding on core workflows, safety refusals, and instruction following (**Regression Golden Set** ~100% floor) to catch catastrophic forgetting early.
4. **Mutually exclusive flywheel routing**: When production traces surface a bad case and experts verify it, route it to **either** the training corpus (SFT/DPO) **or** the golden regression set—never both—and pin `dataset_version` in every training and eval run for reproducible rollbacks.
