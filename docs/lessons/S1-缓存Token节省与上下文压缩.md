# 专题 S1 · 大模型缓存、Token 节省与上下文压缩

> **实验**：`labs/topic_cache_tokens.py` ｜ **代码**：`agent_forge/caching.py`、`compress.py`、`llm.py`、`app.py`、`__main__.py`
> **难度**：★★★★☆ ｜ **前置**：`00`（token / 成本）、`04`（成本归属）、`13`（上下文工程） ｜ **后续**：`S2` 微调、`S3` 提示策略

---

## 0. 思考题

1. KV cache / prompt caching 到底省的是哪一段 token？
2. 为什么把时间戳写进 system 会让缓存白做？
3. 一次 LLM 调用的 token 到底由哪几部分组成，怎么保证口径不漏？
4. 上下文压缩五级各损失什么，怎么证明关键数字没丢？
5. 为什么命中率低时「开缓存反而更贵」？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | prefill / decode 与 KV cache 复用条件 | §3.1 |
| K2 | prompt caching 的读折扣 / 写溢价 / TTL / 最小前缀 | §3.1 |
| K3 | 四层缓存：精确响应 / 前缀 / 幂等 / 检索 | §3.2 |
| K4 | 前缀逐段失效与「缓存友好的上下文排布」 | §3.3 |
| K5 | 完整 token 口径（7 个输入部分 + 输出单独计价） | §3.4 |
| K6 | 八条节省策略与它们分别省什么 | §3.5 |
| K7 | 五级上下文压缩流水线与单调保护 | §3.6 |
| K8 | 关键事实抽取与接地检查（防止压完数字错了） | §3.7 |
| K9 | 缓存净收益可能为负的条件 | §3.8 |
| K10 | 主链路接入方式与实测报告 | §6–§7 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| KV cache | 推理时缓存每层注意力的 Key/Value 张量，避免对已算过的前缀重复 prefill | 不是「缓存答案」；只省输入侧计算 | `PromptCache`（教学模拟） |
| prompt caching | 服务端显式把某段前缀标记为可缓存断点，后续请求复用其 KV 状态 | 不是自动永久生效；有 TTL、最小长度、精确前缀要求 | `PromptCache.register` |
| 最长公共前缀 | 两次请求从头开始逐字节一致的那一段 | 中间任何一段变化，其后全部失效 | `prefix_sequence` / `lookup` |
| 缓存读 / 写系数 | 命中输入 token 按折扣计价，写入缓存的前缀按溢价计价 | 输出 token **不打折** | `CACHE_READ_RATIO=0.10`, `CACHE_WRITE_RATIO=1.25` |
| 精确响应缓存 | 完整 prompt 一致时直接复用响应 | 与前缀缓存不同：命中即 0 次模型调用 | `ExactResponseCache` |
| 幂等缓存 | DAG 节点按 step_id + 输入 hash 复用执行结果 | 常被误当成「大模型缓存」，其实在编排层 | `03b` 的 `IdempotencyCache` |
| 稳定前缀 | 每次请求逐字不变的前置内容（system / 工具 schema / 示例 / 静态知识） | 反例：system 里塞 `ts=...`、`#ROLE=...` | `cache_friendly_layout` |
| 完整 token 口径 | system + NOTES + 摘要 + 历史 + 工具结果 + user + tools_schema → 输入；output 单独计价 | 反例：只统计 user 文本 | `estimate_full_call_tokens` |
| 抽取式摘要 | 从原文抽取片段与关键事实拼成摘要，不调用模型 | 不会幻觉，但不含推理结论 | `l2_extractive_summary` |
| 接地检查 | 压缩前后逐一比对关键事实集合 | 不是「压缩比达标」就万事大吉 | `grounding` |
| 单调保护 | 每一级若反而增大上下文就回滚 | 反例：为加摘要反而把窗口撑大 | `stage()` |

---

## 3. 原理

### 3.1 KV cache 与 prompt caching：省的是 prefill，不是 decode

> **【R-1｜Anthropic / OpenAI prompt caching 文档要点】** 内嵌：厂商允许把请求里的**稳定前缀**（系统提示、工具定义、长文档、少样本示例）标记为可缓存断点；后续请求若前缀**逐字节一致**，服务端复用已算好的注意力 K/V 状态，跳过这部分 prefill。命中输入 token 通常按输入单价的一个折扣计费，而首次写入缓存的前缀通常有溢价；缓存有 TTL（分钟级）、最小 token 门槛与前缀长度限制。**输出 token 不参与缓存折扣**。本仓库用「读 0.10×、写 1.25×」作演示系数，**不是任何厂商报价**。

为什么只省输入侧：模型生成每个输出 token 时都要逐字做一次 decode 推理，这一步没法跳过；缓存真正复用的，是把前面那一大段不变的提示词「读进去算一遍」的 prefill 计算结果。

计费规律非常简单：
- **首次写入有溢价**：第一次把稳定前缀存入缓存时，写入部分按原价的 `1.25×` 计费（多付 25% 写入费）；
- **后续命中打骨折**：只要前缀逐字节没变，后续请求命中部分按输入单价的 `0.10×`（1 折）计费；
- **输出全程不打折**：生成的输出 token 永远按原价计费。

```mermaid
flowchart LR
    P["稳定前缀 (system + tools_schema + 示例)"] --> H{"命中前缀缓存 ?"}
    H -- "否 (首次)" --> W["按 1.25× 写入缓存"]
    H -- "是 (续写/同任务)" --> R["直接复用计算结果 (按 0.10× 计费)"]
    U["动态尾部 (新问题/新工具结果)"] --> N["正常现算 prefill (1.0×)"]
    W & R & N --> D["逐字生成输出 Decode (全价，不打折)"]
```

**关键推论**：如果命中次数太少（比如只聊 1 轮就结束），首次写入多付的 `25%` 溢价还没靠后续打折省回来，开缓存反而比不开更贵（§3.8 实测）。

> **【R-2｜Anthropic《Effective context engineering》】** 上下文是有限注意力预算；长程任务三策略为 compaction / structured note-taking / sub-agent，并明确列出 tool result clearing 与 just-in-time。本讲把「压缩」做成可逐级观察的流水线，是对 `13` 讲的工程化补齐。

### 3.2 四层缓存（不要把幂等缓存当成大模型缓存）

| 层 | 复用对象 | 省什么 | 风险 | 代码 |
|---|---|---|---|---|
| L1 精确响应缓存 | 完整 prompt + model + tools | **整次调用**（in + out 全免） | 时效性 / 随机任务会返回陈旧答案 | `ExactResponseCache` |
| L2 prompt 前缀缓存 | 最长公共前缀 | **prefill 输入 token** | 前缀漂移即失效 | `PromptCache` |
| L3 编排结果幂等缓存 | step_id + 输入 hash | 整个 DAG 节点（工具 + 检索 + 模型） | 副作用节点必须可重放 | `03b` |
| L4 检索 / embedding 缓存 | query / chunk 的向量与检索结果 | embedding 调用 + 向量库查询 | 索引更新后必须失效 | `07` 生产方案 |

`CostLedger.cache_savings()` 此前统计的是 **L3**；本讲补的是 **L1/L2**，并把两者写进同一份 `cost` 报告，口径不再混淆。

### 3.3 前缀逐段失效与缓存友好排布

`prefix_sequence()` 把 `model + tools_schema` 作为第一段虚拟前缀，之后逐条累积 messages 的规范化哈希；`lookup()` 在已登记断点中找**最长**命中。

```python
head = canon({"model": model, "tools_schema": tools})
seq  = [sha(head + msg_1), sha(head + msg_1 + msg_2), ...]
# system 改一个字节 → 从该段起所有 hash 变化 → 只剩 head 段可能命中
```

**可运行 A/B 实例**（`layout_comparison()`，同一信息、两种排布、真跑两遍）：

| 排布 | 命中率 | 复用输入 token | 说明 |
|---|---|---|---|
| 朴素（system 里带 `#ROLE` + `ts`，tools 顺序交替） | 0.8 | **114** | 头部与 system 段反复失效，只剩短前缀 |
| 缓存友好（动态字段移到末尾 user、tools 排序稳定） | 0.8 | **292** | 最长公共前缀更长，复用量提升 |

> 命中率不一定变（只要 head 段稳定就算命中），但**复用长度与净收益**会变。判断缓存效果要看 `cached_input_tokens`，不能只看 `hit_rate`。
> `cache_friendly_layout()` 不改信息量，只做两件事：把 `#ROLE` / `ts` / `run_id` 等动态行移出 system、把工具 schema 按 name 排序。这也解释了主链路为什么首轮命中率只有 0.4286：角色化 system 与按角色裁剪的 tools 让前缀不稳。

### 3.4 完整 token 口径（所有 prompt 组成部分都计入）

`estimate_full_call_tokens()` 的输入侧固定七项：

| 部分 | 内容 | 实测示例 token |
|---|---|---|
| `system` | 稳定约束 + 角色 + L1 技能元数据 | 81 |
| `notes` | NOTES.md 回灌的末尾片段 | 8 |
| `summary` | 历史压缩摘要 / CoT 清单 | 7 |
| `history` | 最近 N 条消息 / few-shot 示例 | 91 |
| `tool_results` | 工具结果（截断后） | 256 |
| `user` | 本轮任务 | 7 |
| `tools_schema` | 工具 JSON Schema | 8 |
| **输入合计** | 前七项之和 | **458** |
| `output` | 生成文本，**单独计价** | 5 |

`total_tokens = 463`。**为什么强调**：估算成本时若只算 user，会把 system / 摘要 / 工具 schema / 示例全部漏掉；提示词越长、few-shot 越多，漏算越严重。讲义里所有成本数字都基于这个完整口径，`estimate_tokens` 为字符近似（中文 1 字≈1 token，ASCII 4 字符≈1 token），非真 tokenizer。

### 3.5 八条节省策略（分别省什么）

| 策略 | 省的对象 | 机制 | 代价 / 风险 |
|---|---|---|---|
| 稳定前缀 + prompt caching | 重复 prefill 输入 | 静态内容前置且逐字不变 | 前缀漂移失效 |
| 上下文裁剪与压缩 | 历史与工具结果 | 五级流水线（§3.6） | 有损，需接地检查 |
| 工具结果截断 + 错误压缩 | 长输出 / 堆栈 | ≤800 字符、错误短句回灌 | 可能丢字段 |
| 模型分层 / effort | **单价**（不是 token 数） | planner/reviewer 强档，collector 快档 | 需 eval 证明准确率不降 |
| 精确响应 / 幂等缓存 | 整次调用 / 整个节点 | prompt hash 或 step_id | 陈旧结果、副作用重放 |
| 输出长度约束 | 输出 token（单价常为输入数倍） | max_tokens、结构化输出 | 过短会丢「事实依据 / 风险标记」 |
| 减少无效循环 | 整轮 in + out | max_turns / loop_guard / 预算护栏 | 过早终止漏工具 |
| 提示词回归门禁 | 反复试错的多轮调用 | 改模板先跑 lint + golden | golden 覆盖不足 |

### 3.6 五级上下文压缩流水线

```mermaid
flowchart TD
    A["原始上下文（system + 12 条长历史 + user）"] --> L0["L0 截断：单条 >800 字符留头尾"]
    L0 --> L1["L1 清理：陈旧 tool/assistant → 短标记"]
    L1 --> L2["L2 抽取式摘要：折叠旧消息 + 附关键事实 + 留下消息二次截断"]
    L2 --> L3{"仍超预算且允许外置 ?"}
    L3 -- "是" --> L3a["L3 笔记外置：关键事实写 NOTES，窗口留 JIT 引用"]
    L3 -- "否" --> L4{"仍超预算 ?"}
    L3a --> L4
    L4 -- "是" --> L4a["L4 层次化合并：多组摘要并成一条"]
    L4 -- "否" --> R["压缩报告"]
    L4a --> R
    R --> G["接地检查：压缩前后关键事实逐一比对"]
```

**单调保护**：每一级应用后比较 token 数，若反而变大就回滚并记录 `skipped`。这解决了一个真实缺陷：早期实现里 L2 把 8 行原文片段附回窗口，token 从 1443 涨到 1961，越压越大。

**实测（2026-11-20，v2.3，`budget=900`）**：

```
2883 → 603 token，压缩比 0.2092，达标 True
  L0_截断          → 2883（该样本每条恰好不超阈值，无变化）
  L1_清理陈旧结果   → 1443（累计省 1440）
  L2_抽取式摘要     →  603（累计省 2280）
消息数 13 → 8；关键事实全部保留
```

### 3.7 关键事实与接地检查

`key_facts()` 抽取百分比、ISO 日期、风险标记 `RISK:*`、`[JIT:...]`、工具标识，以及屏蔽日期/百分比后的 3 位以上数值。去噪很重要：否则 `2026-11-20` 会被拆出 `11`、`20`，`0.49%` 会拆出 `49`，制造假事实。

```
before = ['0.49%', '2026-11-20', 'RISK:LOW', 'XAUUSD', '2681.4']
after  = 同上 → grounding.preserved = True, lost_facts = []
```

若故意 `drop_facts=True`（摘要不带事实、不保留原文片段），且事实只存在于被折叠的旧消息里，则 `preserved=False` 并列出 `lost_facts` —— 这是把 `07` 讲 citation / grounding check 的思想用到压缩上：**预算达标不等于信息无损**。

### 3.8 反直觉：命中率低时开缓存反而更贵

`PromptCache.charge()` 把写入溢价计入成本。主链路首轮实测（离线 Mock）：

```
cache_calls=7  hits=3  hit_rate=0.4286  saved=$0.00139
```

若第一次调用后没有任何后续命中，`saved_cost_usd_est` 会是**负数**（写入 1.25× 溢价没有折扣可抵消）。`report()` 因此返回 `net_benefit` 字段，明确写「缓存净收益为负：写入溢价未被命中折扣收回」。生产结论：**缓存不是开关，是命中率工程**——先测前缀稳定性，再决定加不加缓存断点。

---

## 4. 流程：一次调用从构造到计费复盘

```mermaid
sequenceDiagram
    participant O as "Orchestrator / AgentLoop"
    participant B as "ContextBuilder"
    participant C as "PromptCache（observer）"
    participant L as "LLM（Mock/真实）"
    participant T as "Tracer / CostLedger"
    O->>B: build(system, history, user, notes)
    B-->>O: messages（稳定前缀 + 动态尾部）
    O->>L: LLM.complete(messages, tools)
    L->>C: _observe(messages, tools, tokens_in, model)
    C->>C: 逐段 hash → 找最长命中 → 登记断点
    C->>C: charge(in, cached, out, wrote) 累加节省
    L-->>O: LLMResponse(content, tool_calls, tokens)
    O->>T: emit("llm_call", tokens_in/out, cost)
    Note over C,T: with cache_tracking(...) 退出时把复盘写入 cost.prompt_cache
```

| 步 | 输入 | 动作 | 输出 | 失败处理 |
|---|---|---|---|---|
| 1 | 状态 + 预算 | 构造上下文 | messages | 超预算触发清理 / 压缩 |
| 2 | messages | observer 只取规范化哈希 | 命中前缀 | 不保存任何 prompt 正文 |
| 3 | 命中长度 | 计算折扣与写溢价 | 单次账单 | 观测异常不影响主链路 |
| 4 | 作用域结束 | 卸载 observer | `cost["prompt_cache"]` | 异常路径 `finally` 也执行 |

---

## 5. 框架图：成本优化的分层

```mermaid
flowchart TB
    subgraph LAYER1["输入构造层（决定 token 数）"]
        A1["系统提示分层 / Skills L1"]
        A2["工具结果截断 / 错误压缩"]
        A3["ContextCompressor 五级压缩"]
        A4["Few-shot / CoT 清单（S3）"]
    end
    subgraph LAYER2["缓存层（决定这些 token 付多少）"]
        B1["L1 精确响应缓存"]
        B2["L2 prompt 前缀缓存"]
        B3["L3 幂等缓存（03b）"]
        B4["L4 检索/embedding 缓存"]
    end
    subgraph LAYER3["调度层（决定单价与次数）"]
        C1["模型分层 / effort（04）"]
        C2["max_turns / 预算护栏"]
        C3["提示词回归门禁（05）"]
    end
    subgraph LAYER4["度量层（决定能不能证明）"]
        D1["estimate_full_call_tokens 完整口径"]
        D2["Tracer / CostLedger 归属"]
        D3["Evaluator 双轨 + ab 门禁"]
    end
    A1 & A2 & A3 & A4 --> B1 & B2
    B3 --> C2
    B1 & B2 & B4 --> C1
    C1 & C2 & C3 --> D1 & D2 & D3
```

| 层 | 不变式 |
|---|---|
| 输入构造 | 每一部分都计入口径，裁剪/压缩需可验证 |
| 缓存 | 只省重复部分；写入有成本；命中率可测 |
| 调度 | 单价与次数分开看 |
| 度量 | 任何「省了」的结论都要能回算 |

---

## 6. 代码落点

| 符号 | 签名 | 作用 |
|---|---|---|
| `caching.py::PromptCache.lookup` | `(messages, model, tools) -> CacheLookup` | 最长公共前缀命中 |
| `PromptCache.register / observe / charge / report` | — | 断点登记、真实调用复盘、计费、净收益 |
| `caching.py::ExactResponseCache` | `get/put/report` | 完整 prompt 精确命中 |
| `caching.py::cache_friendly_layout` | `(messages, tools) -> (messages, tools)` | 稳定前缀排布 |
| `caching.py::layout_comparison` | `(calls=5) -> dict` | 同信息两种排布的 A/B 实例 |
| `caching.py::estimate_full_call_tokens` | 关键字 8 部分 `-> dict` | 完整 token 口径 |
| `caching.py::cache_tracking` | `contextmanager(report)` | 向 `llm.LLM` 安装 / 卸载 observer |
| `caching.py::cache_layers / token_saving_plan` | `() -> list[dict]` | 四层缓存 / 八条策略 |
| `compress.py::ContextCompressor.compress` | `(messages, budget, *, notes_path, preserve_facts, drop_facts) -> dict` | 五级压缩 + 报告 |
| `compress.py::key_facts / levels` | — | 关键事实抽取、五级说明 |
| `llm.py::set_cache_observer / _observe` | — | 零侵入观测钩子 |
| `app.py::AgentApp.cache_report` | `RunReport.cache`, `cost["prompt_cache"]` | 主链路接入 |
| `__main__.py --cache / --compress` | — | CLI 两个演示入口 |

---

## 7. 动手实验与实测

```bash
python3 labs/topic_cache_tokens.py          # 23 项 [PASS]
python3 -m agent_forge --cache                  # 逐次命中 / 四层缓存 / 节省策略
python3 -m agent_forge --cache --json           # 结构化报告（含排布 A/B）
python3 -m agent_forge --compress               # 压缩比 / 逐级 token / 接地检查
python3 -m agent_forge --json                   # 主链路报告里的 cache 字段
python3 -m unittest tests.test_cache_and_compression -v    # 17 项 OK
```

| 实测项 | 结果 |
|---|---|
| 前缀缓存演示 | 5 次调用命中 `[False, True, True, True, True]`，命中率 0.8，复用 252 token，估算节省 $0.000313 |
| 前缀逐段失效 | 改 system 后复用长度 76 → 24 token；回到稳定前缀恢复 76 |
| 排布 A/B | 朴素复用 114 token → 缓存友好 **292 token**，`cached_token_gain > 0` |
| 完整口径 | 输入 458（7 部分）+ 输出 5 = 463 token |
| 压缩 | 2883 → 603 token，压缩比 **0.2092**，预算 900 达标，5 个关键事实全保留 |
| 接地检查 | `drop_facts=True` 且事实只在被折叠消息里 → `preserved=False` 并列出丢失项 |
| 主链路 | `status=paused`，`cache_calls=7 / hits=3 / hit_rate=0.4286 / saved=$0.00139` |

---

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 前缀命中 | 相同 messages 第二次 `hit=True` | K1, K2 |
| 前缀失效 | 改 system 后 `cached_input_tokens` 明显下降 | K4 |
| 完整口径 | `input_tokens == 七部分之和`，改任一部分总额变化 | K5 |
| 输出单独计价 | `output_tokens == parts["output"]` | K5 |
| 四层缓存齐全 | `len(cache_layers()) == 4` | K3 |
| 排布 A/B | `cached_token_gain > 0` | K4 |
| 压缩单调 | 各级 token 非递增，压缩比 < 0.6 且 `within_budget=True` | K7 |
| 接地检查 | 正常 `preserved=True`；故意丢事实 `preserved=False` | K8 |
| 净收益如实 | `net_benefit` 字段存在且区分正负 | K9 |
| 主链路接入 | `RunReport.cache.calls > 0`，`cost.prompt_cache` 可回放 | K10 |
| 不泄漏正文 | observer 事件里不含 prompt 文本 | 安全 |

---

## 9. 常见误区 / 诚实边界 / 从雏形到生产

| 误区 | 正确理解 |
|---|---|
| 「有幂等缓存就等于做了大模型缓存」 | 幂等在编排层，prompt cache 在推理层，省的东西不同 |
| 「缓存命中率 = 省钱」 | 要看复用 token 长度；短前缀命中几乎不省钱 |
| 「开缓存一定省钱」 | 写入有溢价，命中率低时净收益为负 |
| 「输出 token 也能缓存打折」 | decode 不复用，输出按全价 |
| 「压缩比越小越好」 | 关键数字丢了就是事故；必须做接地检查 |
| 「摘要用模型生成更准」 | 生成式摘要会引入幻觉并额外消耗 token；抽取式更可控 |

**教学边界**：
1. 缓存系数（读 0.10× / 写 1.25×）、吞吐、GPU 单价都是**演示值，非报价**；真实计费随厂商 / 模型 / 缓存类型 / TTL 变化。
2. `PromptCache` 是**按真实调用序列做的离线复盘**，不是 provider 返回的 usage 明细；离线 Mock 不发外网请求。
3. `estimate_tokens` 是字符近似，生产需换真 tokenizer 并按 in/out/cached/write 四类分别核对账单。
4. `ContextCompressor` 的 L2 会折叠旧消息槽位；若消息含 `tool_call_id`，生产必须**成对折叠** assistant tool_calls 与 tool 结果，否则协议不合法。
5. 未实现：真 prefix cache 断点控制（`cache_control` 字段）、缓存感知的上下文排布自动化、KV cache 量化、语义级摘要、重要性打分、多模态 token、跨请求缓存命中率监控告警。
6. 生产建议：把 `cached_input_tokens / total_input_tokens` 做成指标通过 `14` 的 Langfuse OTLP 链路观测追踪，前缀漂移时告警。

---

## 10. 动手验证题
1. 主链路首轮 `hit_rate=0.4286`，按 §3.3 你会改哪两处代码把复用长度提上来？（提示：`system_message()` 的动态字段、`registry.specs()` 的工具集顺序）
2. 为什么「把 few-shot 示例放稳定前缀」能同时提升质量与降低边际成本？这与 `S3` 的哪条策略直接相关？
3. 若 `grounding.preserved=False` 但 `within_budget=True`，应该继续出稿吗？（提示：`07` 引用接地、`15` 升级人工）
4. 如果缓存写入溢价为 1.25×、读取折扣为 0.10×，算一算同一段前缀至少被复用几次才能把写入溢价赚回来？为什么 1 轮就结束的短会话不适合加缓存断点？

## 10.5 工程扩展：L1/L2 语义响应缓存与水位驱动自动压缩

在既有前缀缓存（`PromptCache`）与五级压缩（`ContextCompressor`）之上，Agent Forge 补齐了两项生产高频能力：

| 能力模块 | 核心符号 | 机制与工程要点 | CLI / API |
|---|---|---|---|
| **L1/L2 语义响应缓存** | `agent_forge/caching.py::SemanticResponseCache` | 先查 L1 精确规范化哈希，未命中再算 L2 余弦相似度（默认零依赖字符 n-gram，可注入 Dense Embedding）；强制 `scope`（租户/角色）隔离与 TTL 过期，避免跨权限串话 | `python3 -m agent_forge --semantic-cache`<br/>`POST /api/v1/capabilities/semantic_cache/run` |
| **水位驱动自动压缩** | `agent_forge/compress.py::AutoContextCompressor`, `build_auto_compress_middleware` | 监控对话 token 占用比，超过 `high_watermark` 自动触发 L0–L4 压缩至目标预算，并校验关键事实接地（`facts_grounded`）；可直接作为 `before_model` 中间件挂载到 `AgentLoop` | `python3 -m agent_forge --auto-compress`<br/>`POST /api/v1/capabilities/auto_compress/run` |

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Anthropic Prompt caching 文档 / OpenAI Prompt caching guide | https://platform.claude.com/docs/en/build-with-claude/prompt-caching ｜ https://platform.openai.com/docs/guides/prompt-caching | §3.1 |
| [R-2] | Anthropic《Effective context engineering for AI agents》 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | §3.1, §3.6 |
| [R-3] | OpenTelemetry GenAI 语义约定（usage 口径） | https://opentelemetry.io/docs/specs/semconv/gen-ai/ | §3.4, §9 |
| [R-4] | OWASP LLM10:2025 Unbounded Consumption | https://genai.owasp.org | §3.5 |
| [R-5] | 12-Factor Agents #3 Own your context window / #9 错误压缩 | https://github.com/humanlayer/12-factor-agents | §3.5, §3.6 |
| [R-6] | HuggingFace《Efficient NLP / KV cache 说明》 | https://huggingface.co/docs/transformers | §3.1 |

---

> 主线终点：[16 企业级整合](16-企业级整合.md) ｜ 下一讲：[专题 S2 大模型微调与数据飞轮](S2-大模型微调与数据飞轮.md) ｜ [索引](README.md)

---

## 工程深化：10 万 DAU 企业 Agent 用量、账单与峰值 TPM 笔算模板

容量评估不能按单轮静态估算，必须计入**多轮上下文滚动累加**、**Prompt Cache 命中率**与**昼夜峰谷系数（通常 3–5×）**：

- **假设口径**：10 万 DAU × 人均 5 次会话/天 × 每次 4 轮 = **200 万次 LLM 调用/天**；平均每轮 4,000 输入 + 400 输出 Token → 日消耗 **80 亿输入 + 8 亿输出 Token**。
- **账单折算**：若 70% 输入命中 Prompt Cache（按 0.1–0.25× 计费），有效计费输入降至约 30–38 亿/天；主力模型（输入 $2.5/M、输出 $10/M）下日费约 $1.6–1.8 万，若将 80% 简单流量分层路由至轻量模型可再压缩约 5 倍。
- **峰值吞吐与限流规划**：均值 QPS ≈ `2,000,000 / 86,400 ≈ 23.1 RPS`，按 4× 昼夜峰值算得 **~93 RPS**，对应峰值输入 TPM ≈ `93 × 4,000 × 60 ≈ 22M TPM`。单账号配额必然打满，必须配套多区域 / 多 Key 配额池化与背压队列。
