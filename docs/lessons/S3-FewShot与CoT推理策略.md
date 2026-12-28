# 专题 S3 · Few-shot 与 CoT 推理策略（含五种策略对照实例）

> **实验**：`labs/topic_model_adaptation.py` ④ ｜ **代码**：`agent_forge/reasoning.py`
> **难度**：★★★☆☆ ｜ **前置**：`05`（提示词质量）、`S1`（完整 token 口径与缓存）、`14`（评估） ｜ **后续**：`S2` 微调
> **诚实声明**：输出由离线 Mock 按策略预设，用来讲清评估与成本口径，**不是真实模型质量对比**。

---

## 0. 思考题

1. Few-shot 示例为什么应该放在稳定前缀？
2. CoT 增加的 token 在哪一侧，为什么输出单价更贵？
3. 为什么不能把隐藏思维链输出给用户或写进遥测？
4. self-consistency 的成本怎么算，它解决什么、不解决什么？
5. 五策略里「最省且达标」的是哪个，为什么？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | Zero-shot / Few-shot / CoT / 组合 / self-consistency 五种策略 | §3.1 |
| K2 | Few-shot 示例选择：代表性、多样性、标签平衡、顺序固定 | §3.2 |
| K3 | 示例放稳定前缀与 prompt caching 的联动 | §3.3 |
| K4 | CoT 的成本侧：输入清单 + 输出推理 token + 延迟 | §3.4 |
| K5 | 隐藏思维链不输出、不进 trace / dashboard / 日志 | §3.5 |
| K6 | 完整 token 口径（7 输入部分 + 输出）在策略对比里的应用 | §3.6 |
| K7 | 多数投票与一致度 | §3.7 |
| K8 | 实测五策略质量-成本表与 `cheapest_passing` 选择 | §3.8 |
| K9 | 决策指南与何时升级到微调 | §3.9 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| Zero-shot | 只给指令与任务，无示例 | 不是「没有提示词」 | `zero_shot` |
| Few-shot | 在提示里给 2–5 条 (输入, 输出) 示例 | 示例不是训练数据；每次请求都要携带 | `FEWSHOT_BANK` |
| In-context learning | 模型从上下文示例里临时归纳格式/任务，不更新权重 | 与微调（改权重）不同 | §3.2 |
| CoT | 让模型按步骤推理；本项目用「结构化核对清单」 | 不是把隐藏思维链原文吐给用户 | `COT_CHECKLIST` |
| 自洽 / self-consistency | 多次采样，对判定结果做多数投票 | 不修复系统性偏差，成本约 N 倍 | `self_consistency_vote` |
| 稳定前缀 | 示例与核对清单固定在 system 段，动态 task 放末尾 | 反例：每请求重排示例顺序 | `build_prompt` |
| 完整 token 口径 | system / notes / summary / history / tool_results / user / tools_schema + output | 反例：只算 user 和输出 | `estimate_full_call_tokens` |
| `cost_per_quality` | 成本 ÷ 质量分，用于同分策略排序 | 分母为 0 时用 0.01 兜底 | `evaluate_strategies` |
| 示例注入 | 示例文本里夹带指令，被模型当作上位指令执行 | 示例必须当作不可信数据清洗 | §3.5 |

---

## 3. 原理（本讲核心）

### 3.1 五种策略与提示构造

> **【R-1｜Anthropic / OpenAI 提示工程文档要点】** 内嵌共识：给模型**明确的输出契约**与**少量高质量示例**，比反复用自然语言强调规则更有效；示例要覆盖正常与边界情形，并保持顺序与格式一致。推理模型/扩展思考会用更多 token 换取更可靠的判断，因此要与 effort / 预算一起选择（本项目 `04` 讲）。

`build_prompt(strategy, task)` 固定结构：

```
[system] 稳定约束（合规红线 + 输出契约 + 数据口径）       ← 永远不变
[system] few-shot 示例块（若策略启用）                   ← 稳定前缀
[system] 出稿前核对清单（若启用 CoT）                    ← 稳定前缀
[user]   本轮 task                                     ← 动态尾部
```

| 策略 | 示例数 | 核对清单 | 采样数 | 意图 |
|---|---|---|---|---|
| `zero_shot` | 0 | 否 | 1 | 最低成本基线 |
| `few_shot` | 2 | 否 | 1 | 用示例稳定格式 |
| `cot` | 0 | 是 | 1 | 多步合规核对 |
| `few_shot_cot` | 2 | 是 | 1 | 输入 token 最高 |
| `self_consistency` | 2 | 是 | 3 | 多次采样投票 |

### 3.2 Few-shot 示例选择四原则

`FEWSHOT_BANK` 内置 4 条虚构演示样本（2 正常、1 合规反例、1 单源边界）：

1. **代表性**：示例输入要与真实任务同分布（快照、日历、违规素材、单源信息）；
2. **多样性 / 标签平衡**：既有 `RISK:LOW` 也有 `RISK:HIGH`、`RISK:MEDIUM`，避免模型学会「一律放行」；
3. **顺序固定**：示例顺序逐字不变，否则前缀缓存失效（`S1` §3.3）；
4. **输出契约一致**：每条示例都含「事实依据」「风险标记」，与 `guardrails.check_output` 一致。

**示例本身占输入 token**（实测 few-shot 让输入从 127 → 250），但因为它位于稳定前缀，可被 prompt cache 复用，边际成本趋近缓存读价。这也是「示例不是免费的，但可以变便宜」的准确说法。

### 3.3 与 prompt caching 的联动（真跑）

`cache_link()` 用 `few_shot_cot` 构造三条不同 task，喂给 `PromptCache`：

```
task1「把黄金快照写成快讯」→ miss（首次写入）
task2「把白银快照写成快讯」→ hit
task3「把日历数据写成简报」→ hit
命中率 = 0.6667
```

结论：**示例与核对清单固定在前缀、只换末尾 task 时，前缀持续命中**；若按请求动态重排示例、或把 `ts/run_id` 写进示例块，命中率会掉到 0。这与 `S1` 的 `cache_friendly_layout()` 是同一条工程原则。

### 3.4 CoT 的成本在哪里

本项目的 CoT 是**结构化核对清单**（4 条可审计要点），不是自由发挥的思维链：

```
1. 事实是否都有来源字段？
2. 是否含预测、操作建议或收益承诺？
3. 风险等级（LOW / MEDIUM / HIGH）与处置是什么？
4. 输出是否同时含「事实依据」与「风险标记」？
```

成本分三处：
- **输入**：清单本身占 token（实测 `cot` 输入 218 vs zero-shot 127）；
- **输出**：更完整的核对结果让输出 token 增加（实测 57 vs 26）；
- **延迟 / 单价**：输出单价通常是输入的数倍（本项目演示单价为输入每千 token `$0.0015`、输出 `$0.006`），因此 CoT 的成本增幅主要由输出侧驱动。

> **【R-2｜OpenAI / Anthropic 关于扩展思考的口径】** 推理投入（effort / thinking budget）是可调资源：默认档通常正确，只在多步判断、合规核对等确有收益的任务上调，并用 eval 证明准确率提升能覆盖成本。对应本项目 `04` 的 `TIERS` 与 `CostPolicy` 预算护栏。

### 3.5 安全：不输出隐藏思维链、不写进遥测

| 约束 | 原因 | 落地 |
|---|---|---|
| 不把完整思维链输出给最终用户 | 可能含未验证推断、内部规则、系统提示片段 | 只输出结论 + 事实依据 + 风险标记 |
| 不写入 trace / dashboard / 日志 | OTel GenAI 约定要求内容捕获默认关闭（`14`）；链式推理常含敏感上下文 | `Tracer.emit` 只记结构化 detail |
| 示例当不可信数据清洗 | 示例里夹带的指令可能构成提示注入（`11`） | `FEWSHOT_BANK` 全为内部虚构、不含指令 |
| 不把客户数据 / 密钥放进示例 | 示例每次请求都发送，泄漏面大 | `SecretScanner` / 最小数据原则 |

`reasoning_report()["safety_notes"]` 把这四条作为可机读清单返回。

### 3.6 完整 token 口径在策略对比里的应用

`estimate_strategy_tokens()` 把策略各部分映射到 `S1` 的七项输入：

| 口径字段 | 本讲内容 |
|---|---|
| `system` | 稳定约束 |
| `summary` | CoT 核对清单 |
| `history` | Few-shot 示例块 |
| `user` | 本轮 task |
| `tools_schema` | `[]`（本任务不用工具） |
| `output` | 该策略的模拟输出 |
| `notes` / `tool_results` | 空 |

**任何一部分变化都会体现在总 token 里**；采样数 N 时输入与输出都乘以 N。这避免「只算示例、忘了清单」或「只算输入、忘了输出单价」的漏算。

### 3.7 多数投票

```
samples = [RISK:LOW, RISK:LOW, RISK:MEDIUM]
counts  = {RISK:LOW: 2, RISK:MEDIUM: 1}
winner  = RISK:LOW, agreement = 2/3 ≈ 0.6667
```

投票提升的是**判定稳定性**，不是正确性：若三次都受同一偏差影响，投票只会把错误放大三倍成本。它适合「风险等级 / 分类」这类可枚举判定，不适合开放式生成。

### 3.8 实测五策略对照（2026-11-20，v2.3，离线 Mock）

| 策略 | 质量分 | 输入 token | 输出 token | 总 token | 估算成本 |
|---|---|---|---|---|---|
| `zero_shot` | **0.2** | 127 | 26 | 153 | $0.000347 |
| `few_shot` | 1.0 | 250 | 46 | 296 | $0.000651 |
| `cot` | 1.0 | 218 | 57 | 275 | $0.000669 |
| `few_shot_cot` | 1.0 | 341 | 62 | 403 | $0.000883 |
| `self_consistency` | 1.0 | 1023 | 177 | **1200** | **$0.002596** |

> 表格口径：输入 / 输出两列都是**已按采样次数 N 计入后的总量**。`self_consistency` N=3，故 341×3 = 1023 输入、59×3 = 177 输出，合计 1200；其余策略 N=1。`python3 -m agent_forge --reasoning` 与 `--reasoning --json` 用同一口径（`total_input_tokens` / `total_output_tokens`），不会出现「列里是单次值、总计却是 N 倍」的漏算。

- `zero_shot` 因缺「风险标记」被扣分（分数组合见 `04` / `14` 的同一套断言）；
- 「最便宜」必须先说清口径：`few_shot` 用 2 条示例把格式修好，按**估算美元成本**是达标策略里最低的（$0.000651）；按**总 token** 则是 `cot` 最小（275 < 296）。差别来自输出单价高于输入单价 —— `cot` 输出 57 token、`few_shot` 只输出 46 token，所以 `cot` 总 token 更少但花钱略多（$0.000669）。**这两个口径不能混着说**；
- 报告里 `best_quality` 与 `cheapest_passing` 均为 `cot`：`cheapest_passing` 由 `evaluate_strategies` 按 `(quality, -total_tokens)` 选出，**是总 token 口径、不是美元口径**；若业务按预算金额选型，应改排序列并用自己的 golden 集重跑；
- `self_consistency` 质量没涨，成本约为 `few_shot_cot` 的 3 倍 —— 说明「不加判断地上投票」是纯浪费。

> 读表纪律：这些是**离线 Mock 的确定性输出**，用于讲清「质量分 + 完整 token + 成本」的评估口径与选型流程，**不代表真实模型上 few-shot / CoT 的效果排序**。真实选型必须用自己的 golden 集重跑。

### 3.9 决策指南

| 策略 | 何时用 | 成本 | 主要风险 |
|---|---|---|---|
| zero-shot | 任务简单、输出契约清晰、预算最紧 | 最低 | 格式易漏 |
| few-shot | 需要稳定格式/风格，有 2–5 条代表性样本 | 示例占输入，可进缓存前缀 | 顺序偏差、标签不平衡、示例注入 |
| CoT / 核对清单 | 多步判断、合规逐项核对 | 输出与延迟上升 | 隐藏推理外泄、预算超支 |
| few-shot + CoT | 高风险、要求可复现结构 | 输入最高 | 仍需 golden 证明收益 |
| self-consistency | 判定类任务、单次输出不稳 | 约 N 倍 | 不能修复系统性偏差 |
| 微调（`S2`） | 上述策略已达标，但要长期固化行为 / 降单请求成本 | 训练与标注高 | 不能替代 RAG 更新知识 |

---

## 4. 流程：一次策略评估

```mermaid
flowchart TD
    T["同一任务 TASK"] --> S["遍历 5 种策略"]
    S --> B["build_prompt：稳定前缀 + 动态尾部"]
    B --> E["estimate_full_call_tokens：7 输入部分 + 输出 × 采样数"]
    B --> O["simulate_output：离线 Mock 确定性输出"]
    E --> C["cost_usd(in, out) 完整口径"]
    O --> G["score_output：必含 / 禁词 / 内容护栏"]
    C --> R["策略行：质量 + token + 成本 + cost_per_quality"]
    G --> R
    R --> V{"质量达标 ?"}
    V -- "否" --> X["淘汰 / 补示例或清单"]
    V -- "是" --> M["按总 token 选 cheapest_passing"]
    M --> K["缓存联动验证：示例前缀是否持续命中"]
```

| 步 | 输入 | 动作 | 输出 | 失败处理 |
|---|---|---|---|---|
| 1 | 策略名 | 构造提示 | messages + 稳定前缀 | 未知策略 KeyError |
| 2 | 提示各部分 | 完整 token 估算 | in/out/合计 | 估算口径注明 |
| 3 | 模拟输出 | 同一断言打分 | quality_score | 缺必含项扣分 |
| 4 | 全部行 | 选最省且达标 | 策略名 | 无达标则 None |
| 5 | 三条不同 task | 缓存 observer | 命中率 | 前缀漂移告警 |

---

## 5. 框架图：策略与能力栈

```mermaid
flowchart TB
    subgraph PROMPT["提示层（本讲）"]
        A1["稳定 system（输出契约 / 合规）"]
        A2["few-shot 示例块"]
        A3["CoT 核对清单"]
        A4["动态 task（末尾）"]
    end
    subgraph CACHE["缓存层（S1）"]
        B1["稳定前缀 → prompt cache 命中"]
        B2["动态尾部 → fresh token 全价"]
    end
    subgraph EVAL["评估层（14/05）"]
        C1["score_output 同一断言"]
        C2["golden 回归 / 发布门禁"]
        C3["cost_per_quality 选型"]
    end
    subgraph GOV["治理层（04/11）"]
        D1["预算护栏 / effort"]
        D2["不输出隐藏思维链 / 不进遥测"]
        D3["示例注入与敏感数据清洗"]
    end
    A1 & A2 & A3 --> B1
    A4 --> B2
    A1 & A2 & A3 & A4 --> C1
    C1 --> C2 --> C3
    C1 --> D1
    A3 --> D2
    A2 --> D3
```

| 区域 | 不变式 |
|---|---|
| 提示层 | 稳定内容前置、动态内容尾部 |
| 缓存层 | 前缀逐字稳定才可复用 |
| 评估层 | 所有策略用同一把尺子 |
| 治理层 | 成本与泄露约束先于效果 |

---

## 6. 代码落点

| 符号 | 签名 | 作用 |
|---|---|---|
| `reasoning.py::FEWSHOT_BANK` | `list[dict]` | 4 条虚构示例（含合规反例） |
| `STRATEGY_DEFS / OUTPUTS` | `dict` | 五策略配置与离线确定性输出 |
| `build_prompt` | `(strategy, task=TASK) -> dict` | 稳定前缀 + 动态尾部 |
| `score_output` | `(text) -> dict` | 与 `S2` 相同的 gold 断言口径 |
| `estimate_strategy_tokens` | `(strategy, task) -> dict` | 完整 token 口径 + 采样倍数 |
| `evaluate_strategies` | `(task) -> list[dict]` | 五策略质量-成本对照 |
| `self_consistency_vote` | `(samples=None) -> dict` | 多数投票与一致度 |
| `cache_link` | `() -> dict` | 与 `PromptCache` 联动的真跑验证 |
| `decision_guide` | `() -> list[dict]` | 六项选型指南 |
| `reasoning_report` | `(task) -> dict` | 一键报告 |
| `__main__.py --reasoning` | — | CLI 表格 / JSON |

---

## 7. 动手实验与实测

```bash
python3 labs/topic_model_adaptation.py          # 后半部分（推理策略）11 项 [PASS]
python3 -m agent_forge --reasoning                  # 五策略表格 + 缓存联动 + 投票
python3 -m agent_forge --reasoning --json           # 结构化报告
python3 -m unittest tests.test_finetune_reasoning -v
```

| 实测项 | 结果 |
|---|---|
| 五策略 | 全部可跑；`zero_shot=0.2`，其余 1.0 |
| 完整口径 | `few_shot_cot`：system 127 + examples 123 + checklist 91 + user … = 输入 341，输出 62 |
| 最省且达标 | `cot`（同分下总 token 275 < few_shot 296） |
| 采样成本 | `self_consistency` 总 1200 token / $0.002596，约 `few_shot_cot` 的 3 倍 |
| 缓存联动 | 三条不同 task 命中率 **0.6667** |
| 多数投票 | `RISK:LOW`，一致度 0.6667 |
| 安全清单 | 明确「链式思考 / 隐藏思维链不输出、不写入 trace / dashboard / 日志」 |

---

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 五策略齐全 | `len(rows)==5` 且策略名集合一致 | K1 |
| zero-shot 缺陷 | 分数 < 1.0 且 `missing_required` 含风险标记 | K1 |
| few-shot 修复 | `few_shot.score == 1.0` | K2 |
| 完整口径 | 示例 / 清单 / 输出三处 token 均 > 0，总和可回算 | K6 |
| 动态尾部 | `messages[-1].role == "user"` | K3 |
| 缓存联动 | `cache_link()["hit_rate"] > 0` | K3 |
| 采样倍数 | `self_consistency.samples==3` 且总 token > 组合策略 | K7 |
| 投票 | winner `RISK:LOW`，agreement ≥ 0.6 | K7 |
| 安全 | `safety_notes` 含「思维链」约束 | K5 |
| 决策 | `cheapest_passing` 非空、`decision_guide ≥ 6` 项 | K9 |

---

## 9. 常见误区 / 诚实边界 / 从雏形到生产

| 误区 | 正确理解 |
|---|---|
| 「few-shot 示例越多越好」 | 示例占输入、可能互相干扰；2–5 条代表性样本通常够 |
| 「CoT 就是把思维链打印出来」 | 本项目只输出可审计的核对结论；隐藏推理不外泄、不进遥测 |
| 「self-consistency 能提高正确率」 | 只提高稳定性，系统性偏差会被复制 N 份 |
| 「示例是训练数据」 | 示例每次请求都携带、不更新权重；与 `S2` 微调不同 |
| 「本表证明 CoT 最好」 | 离线 Mock 的确定性对照，只证明口径与流程 |

**教学边界**：
1. 输出为预设文本，五策略质量差异是**演示构造**，不是真实模型结论；真实选型必须用自己的 golden 集与真模型重跑 `evaluate_strategies`。
2. `estimate_tokens` 是字符近似；真实计费要按 tokenizer 与 in/out/cached 四类核对（`S1`）。
3. 未实现：真实多次采样与温度控制、示例自动检索（动态 few-shot 会破坏前缀缓存）、LLM-as-judge、示例偏差 A/B、跨模型对照、扩展思考 / thinking budget 的真实接入。
4. 生产注意：示例库需要版本化与校验和（对齐 `05` 的 `PromptRegistry`）、顺序固定并纳入缓存命中率监控、示例里禁止真实客户数据与可执行指令。

---

## 10. 动手验证题
1. 若把 few-shot 示例改成「按语义相似度动态检索」，质量可能上升，但 `cache_link` 的命中率会怎样？如何在两者间取舍？
2. 本表里 `cot` 与 `few_shot` 同为 1.0 但成本接近，若真实模型上合规判断更依赖多步核对，你会如何用 `14` 的 golden 集证明该多花的钱？
3. 为什么「把 CoT 核对清单放在 system 段」既影响质量也影响缓存？如果清单里带当前日期会怎样？
4. `cost_per_quality` 在质量分为 0 时为什么用 0.01 兜底？这个指标有什么局限？

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Anthropic 提示工程 / OpenAI 指南（few-shot、输出契约） | https://platform.claude.com/docs ｜ https://platform.openai.com/docs/guides | §3.1, §3.2 |
| [R-2] | Anthropic《Choosing the right effort level》/《Building effective agents》 | https://www.anthropic.com/research/building-effective-agents | §3.4 |
| [R-3] | Chain-of-Thought 论文 / Self-Consistency 论文 | https://arxiv.org/abs/2201.11903 ｜ https://arxiv.org/abs/2203.11171 | §3.4, §3.7 |
| [R-4] | OpenTelemetry GenAI 语义约定（内容捕获默认关闭） | https://opentelemetry.io/docs/specs/semconv/gen-ai/ | §3.5 |
| [R-5] | OWASP LLM01 提示注入 / LLM02 敏感信息披露 | https://genai.owasp.org | §3.5 |
| [R-6] | 本项目 S1 / S2 / 05 / 14 讲义 | [S1-缓存Token节省与上下文压缩.md](S1-缓存Token节省与上下文压缩.md) ｜ [S2-大模型微调与数据飞轮.md](S2-大模型微调与数据飞轮.md) | §3.3, §3.6, §3.9 |

---

> 上一讲：[专题 S2 大模型微调与数据飞轮](S2-大模型微调与数据飞轮.md) ｜ **补充专题终点** ｜ [返回讲义索引](README.md) ｜ [HTML 互动教程](tutorial.html)
