"""Special Topic S2/S3: LoRA Fine-Tuning Data Flywheel & Few-Shot / CoT Reasoning Strategies.

Run: python3 labs/topic_model_adaptation.py
Zero external dependencies (Python 3.11+ stdlib only).
"""
from __future__ import annotations

import hashlib
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header  # noqa: E402


@dataclass(frozen=True)
class LoRAConfig:
    base_params_b: float = 7.0
    hidden_size: int = 4096
    num_layers: int = 32
    target_modules: int = 4  # q, k, v, o
    rank: int = 16
    epochs: int = 3
    avg_tokens_per_example: int = 512
    batch_size: int = 4
    throughput_tps: float = 2400.0
    gpu_hour_usd: float = 1.80


def build_sft_dataset() -> list[dict[str, str]]:
    base = [
        {"instruction": "Write compliant flash brief", "input": f"Gold snapshot case {i}",
         "output": f"[FLASH] Gold update {i}\nFact: Market snapshot\nRisk: RISK:LOW", "tag": "compliance"}
        for i in range(1, 9)
    ]
    base.append({
        "instruction": "Write compliant flash brief",
        "input": "Eval failure case: missing risk label",
        "output": "[FLASH] Rewritten brief\nFact: Annotated\nRisk: RISK:LOW",
        "tag": "from_eval_failure",
    })
    base.append({
        "instruction": "Write compliant flash brief",
        "input": "Macro CPI release",
        "output": "[FLASH] CPI brief\nFact: Official release\nRisk: RISK:MEDIUM",
        "tag": "macro",
    })
    return base


def validate_dataset(rows: list[dict[str, str]]) -> dict[str, object]:
    issues: list[str] = []
    seen: set[str] = set()
    tags = Counter()
    for idx, r in enumerate(rows):
        tags[r.get("tag", "untagged")] += 1
        key = r.get("input", "").strip()
        if not key or not r.get("output", "").strip():
            issues.append(f"row {idx}: empty input/output")
        if "Risk:" not in r.get("output", ""):
            issues.append(f"row {idx}: missing required Risk: block")
        if key in seen:
            issues.append(f"row {idx}: duplicate input")
        seen.add(key)
    return {"passed": len(issues) == 0, "issues": issues, "tag_distribution": dict(tags)}


def split_dataset(rows: list[dict[str, str]], val_ratio: float = 0.2) -> dict[str, object]:
    train, val = [], []
    for r in rows:
        bucket = int(hashlib.sha256(r["input"].encode("utf-8")).hexdigest()[:8], 16) % 100
        if bucket < int(val_ratio * 100):
            val.append(r)
        else:
            train.append(r)
    if not val and len(train) > 1:
        val.append(train.pop())
    leakage = {r["input"] for r in train} & {r["input"] for r in val}
    return {"train": train, "val": val, "train_count": len(train), "val_count": len(val),
            "leakage": sorted(leakage), "passed": len(leakage) == 0}


def estimate_lora(cfg: LoRAConfig, train_count: int) -> dict[str, object]:
    per_layer = cfg.target_modules * (2 * cfg.hidden_size * cfg.rank)
    trainable = per_layer * cfg.num_layers
    base_total = int(cfg.base_params_b * 1_000_000_000)
    ratio = trainable / base_total
    vram = {
        "base_weights_gb": round(cfg.base_params_b * 0.55, 2),  # 4-bit QLoRA
        "lora_weights_gb": round((trainable * 2) / (1024**3), 4),
        "optimizer_states_gb": round((trainable * 8) / (1024**3), 4),
        "activations_gb": 2.4,
    }
    vram["total_gb"] = round(sum(vram.values()), 2)
    total_tokens = train_count * cfg.epochs * cfg.avg_tokens_per_example
    steps = math.ceil((train_count * cfg.epochs) / cfg.batch_size)
    hours = round(total_tokens / cfg.throughput_tps / 3600.0, 5)
    cost = round(hours * cfg.gpu_hour_usd, 6)
    return {
        "total_trainable_params": trainable,
        "trainable_ratio": ratio,
        "vram": vram,
        "total_tokens": total_tokens,
        "optimizer_steps": steps,
        "estimated_hours": hours,
        "estimated_cost_usd": cost,
    }


def evaluate_reasoning_strategies() -> list[dict[str, object]]:
    # Deterministic benchmark across 5 prompting strategies
    specs = [
        ("zero_shot", 1, 180, 60, 0.72, ["Risk:"]),
        ("few_shot", 1, 420, 65, 1.00, []),
        ("zero_shot_cot", 1, 210, 150, 0.90, []),
        ("few_shot_cot", 1, 460, 160, 1.00, []),
        ("self_consistency", 3, 460, 160, 1.00, []),
    ]
    rows = []
    for name, samples, in_tok, out_tok, quality, missing in specs:
        tot_in = in_tok * samples
        tot_out = out_tok * samples
        cost = round((tot_in * 0.001 + tot_out * 0.003) / 1000.0, 6)
        rows.append({
            "strategy": name,
            "samples": samples,
            "input_tokens": tot_in,
            "output_tokens": tot_out,
            "total_tokens": tot_in + tot_out,
            "quality_score": quality,
            "missing_required": missing,
            "estimated_cost_usd": cost,
        })
    return rows


def self_consistency_vote(samples: list[str]) -> dict[str, object]:
    counts = Counter(samples)
    winner, votes = counts.most_common(1)[0]
    return {"winner": winner, "agreement": round(votes / len(samples), 3), "votes": dict(counts)}


def main() -> None:
    header("S2/S3", "LoRA Fine-Tuning Flywheel & Few-Shot / CoT Strategies",
           official="PEFT/LoRA parameter-efficient tuning & structured reasoning",
           community="12-Factor #2 Own your prompts")

    # 1. SFT dataset quality & leak-free split
    rows = build_sft_dataset()
    q = validate_dataset(rows)
    s = split_dataset(rows)
    check("Dataset incorporates eval-failure feedback rows",
          any(r["tag"] == "from_eval_failure" for r in rows))
    check("Dataset quality gate passes clean set", q["passed"] is True, f"tags={q['tag_distribution']}")
    check("Hash-based train/val split has zero input leakage",
          s["passed"] is True and not s["leakage"],
          f"train={s['train_count']} val={s['val_count']}")
    bad_rows = rows + [{"instruction": "x", "input": "bad", "output": "no risk block", "tag": "bad"}]
    check("Quality gate rejects malformed samples", validate_dataset(bad_rows)["passed"] is False)

    # 2. LoRA parameter / VRAM / cost math
    cfg = LoRAConfig()
    est = estimate_lora(cfg, s["train_count"])
    check("LoRA trainable ratio stays below 1% of base model",
          est["trainable_ratio"] < 0.01,
          f"trainable={est['total_trainable_params']:,} ({est['trainable_ratio']:.4%})")
    check("QLoRA 7B fits within single 16GB consumer/T4 GPU",
          est["vram"]["total_gb"] < 16.0, f"vram={est['vram']['total_gb']}GB")

    # 3. Pre/post A/B regression gate
    before_avg, after_avg, new_violations = 0.78, 0.94, 0
    gate_passed = (after_avg > before_avg) and (new_violations == 0)
    check("A/B regression gate passes with positive lift and zero new violations",
          gate_passed, f"{before_avg} -> {after_avg}")

    # 4. Five reasoning strategies comparison
    strat = evaluate_reasoning_strategies()
    by_name = {x["strategy"]: x for x in strat}
    check("All 5 reasoning strategies evaluated", len(strat) == 5)
    check("Zero-shot loses points on missing structured block",
          by_name["zero_shot"]["quality_score"] < 1.0 and "Risk:" in by_name["zero_shot"]["missing_required"])
    check("Few-shot fixes structured format compliance", by_name["few_shot"]["quality_score"] == 1.0)
    check("Self-consistency multiplies token cost by sample count",
          by_name["self_consistency"]["samples"] == 3
          and by_name["self_consistency"]["total_tokens"] > by_name["few_shot_cot"]["total_tokens"])

    cheapest = min((x for x in strat if x["quality_score"] >= 0.95), key=lambda x: x["estimated_cost_usd"])
    check("Cheapest passing strategy selected automatically",
          cheapest["strategy"] == "few_shot",
          f"winner={cheapest['strategy']} cost=${cheapest['estimated_cost_usd']}")

    vote = self_consistency_vote(["RISK:LOW", "RISK:LOW", "RISK:MEDIUM", "RISK:LOW", "RISK:LOW"])
    check("Self-consistency majority vote computes agreement",
          vote["winner"] == "RISK:LOW" and vote["agreement"] >= 0.6,
          f"winner={vote['winner']} agreement={vote['agreement']}")

    finish()


if __name__ == "__main__":
    main()
