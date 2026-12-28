"""专题实验（不计入 17 个 Stage）：大模型微调 + Few-shot / CoT 推理策略。

运行：python labs/topic_model_adaptation.py
讲义：docs/lessons/S2-大模型微调与数据飞轮.md、S3-FewShot与CoT推理策略.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.finetune import (build_dataset, validate_dataset, split_dataset,
                              estimate_lora_params, estimate_vram,
                              estimate_training_cost, ab_eval, decision_matrix,
                              LoRAConfig, fine_tune_report, TRAINING_SCRIPT)
from findesk.reasoning import (build_prompt, evaluate_strategies,
                               estimate_strategy_tokens, self_consistency_vote,
                               cache_link, reasoning_report, STRATEGY_DEFS)

PASS = 0
FAIL = 0


def check(name: str, cond: bool) -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name}")


print("=" * 84)
print("专题 S2/S3 · 大模型微调实例 + Few-shot / CoT 策略实例")
print("官方依据：PEFT/LoRA 参数高效微调范式；Anthropic prompting / effort 课程")
print("社区依据：TRL / HF PEFT；12-Factor #2 Own your prompts")
print("=" * 84)

# ---------- ① 微调数据集工程 ----------
print("\n① SFT 数据集：构建 / 质量门禁 / 无泄漏切分")
rows = build_dataset([{"input": "演示失败案例", "expected": "【快讯】已重写\n"
                       "事实依据：人工标注；数据虚构。\n风险标记：RISK:LOW | 命中:无 | 处置:提交编辑终审"}])
q = validate_dataset(rows)
s = split_dataset(rows)
print(f"   样本 {len(rows)} 条 | 门禁 passed={q['passed']} issues={q['issues']}")
print(f"   train={s['train_count']} val={s['val_count']} 泄漏={s['leakage']}")
check("数据集含评估失败案例", any(r["tag"] == "from_eval_failure" for r in rows))
check("质量门禁通过", q["passed"] is True)
check("train/val 无输入重叠", s["passed"] is True and not s["leakage"])
check("标签分布可查", "compliance" in q["tag_distribution"])

bad = [dict(rows[0]), {"instruction": "x", "input": "y", "output": "缺少结构"}]
check("坏样本能被门禁拦下", validate_dataset(bad)["passed"] is False)

# ---------- ② LoRA 与成本估算 ----------
print("\n② LoRA 参数量 / 显存 / 训练成本（全部系数可复算）")
cfg = LoRAConfig(examples=len(rows))
p = estimate_lora_params(cfg)
v = estimate_vram(cfg, p["total_trainable_params"])
c = estimate_training_cost(cfg, s["train_count"], p["total_trainable_params"])
print(f"   可训练参数={p['total_trainable_params']:,} ({p['trainable_ratio']:.4%}) "
      f"| 显存≈{v['total_gb']} GB")
print(f"   {c['total_tokens']:,} token / {c['optimizer_steps']} steps / "
      f"{c['estimated_hours']}h / 估算 ${c['estimated_cost_usd']}")
check("可训练参数远小于基座", p["trainable_ratio"] < 0.01)
check("显存分项完整", all(k in v for k in
      ("base_weights_gb", "lora_weights_gb", "optimizer_states_gb", "activations_gb")))
check("成本口径写明吞吐与单价", c["throughput_tokens_per_second"] > 0
      and c["gpu_hour_usd"] > 0 and "note" in c)

# ---------- ③ 微调前后 A/B 门禁 ----------
print("\n③ 微调前后 A/B 回归门禁")
ab = ab_eval()
print(f"   {ab['before']['average']} → {ab['after']['average']} "
      f"gain={ab['gain']} verdict={ab['verdict']}")
check("微调后分数提升且门禁通过", ab["gate_passed"] is True)
check("不引入新的禁词命中", ab["new_violations"] <= 0)
check("决策矩阵覆盖 RAG / 缓存 / 微调", len(decision_matrix()) >= 6
      and any("RAG" in x["option"] for x in decision_matrix()))
check("生产训练骨架含 LoRA 关键步骤",
      all(k in TRAINING_SCRIPT for k in ("LoraConfig", "SFTTrainer", "print_trainable_parameters")))
rep = fine_tune_report()
check("数据集真实落盘", Path(rep["dataset"]["path"]).exists())

# ---------- ④ Few-shot / CoT 五策略对照 ----------
print("\n④ Few-shot / CoT：五种策略的质量与完整 token 成本")
rows2 = evaluate_strategies()
print(f"   {'策略':<20}{'质量':<8}{'输入':<9}{'输出':<8}{'总':<9}{'成本':<11}")
for x in rows2:
    print(f"   {x['strategy']:<20}{x['quality_score']:<8}{x['input_tokens']:<9}"
          f"{x['output_tokens']:<8}{x['total_tokens']:<9}${x['estimated_cost_usd']:<10}")
check("五种策略齐全", len(rows2) == len(STRATEGY_DEFS) == 5)
check("zero-shot 因缺风险标记扣分", rows2[0]["quality_score"] < 1.0
      and "风险标记" in rows2[0]["missing_required"])
check("few-shot 修复格式", next(x for x in rows2
                               if x["strategy"] == "few_shot")["quality_score"] == 1.0)
check("self-consistency 成本按采样倍增",
      next(x for x in rows2 if x["strategy"] == "self_consistency")["samples"] == 3
      and next(x for x in rows2 if x["strategy"] == "self_consistency")["total_tokens"]
      > next(x for x in rows2 if x["strategy"] == "few_shot_cot")["total_tokens"])

tok = estimate_strategy_tokens("few_shot_cot")
check("完整口径计入示例/清单/输出", tok["parts"]["history"] > 0
      and tok["parts"]["summary"] > 0 and tok["parts"]["output"] > 0)
check("动态 task 放在末尾", build_prompt("few_shot_cot")["messages"][-1]["role"] == "user")

vote = self_consistency_vote()
check("多数投票产出一致度", vote["winner"] == "RISK:LOW" and vote["agreement"] >= 0.6)
cl = cache_link()
check("稳定示例前缀可持续命中缓存", cl["hit_rate"] > 0)
rr = reasoning_report()
check("给出最省且达标策略", rr["cheapest_passing"] is not None)
check("安全提示明确不输出隐藏思维链", any("思维链" in x for x in rr["safety_notes"]))

print(f"\n结果：PASS={PASS} FAIL={FAIL}")
sys.exit(1 if FAIL else 0)
