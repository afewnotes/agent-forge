# Stage 08 · 手写 Agent Loop

> **实验**：`labs/stage08_agent_loop.py` ｜ **代码**：`agent_forge/loop.py`、`types.py`、`context.py`、`tracing.py`
> **难度**：★★☆☆☆（概念简单，但**最需精读**）｜ **前置**：`07` ｜ **后续**：`09`

---

## 0. 思考题

1. 一个最小 Agent loop 必须有哪几块？
2. 为什么 `max_turns` 是安全要求不是可选项？
3. 工具失败时应该把什么回灌给模型？
4. 死循环怎么检测？
5. 为什么每轮都要重新 `ContextBuilder.build()`？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | Agent = LLM 在循环中自主使用工具 | §3.1 |
| K2 | `for turn in range(1, max_turns+1)` 骨架与每步动作 | §3.2 |
| K3 | 三种 `stopped_by`：`final_answer` / `loop_guard` / `max_turns` | §3.3 |
| K4 | 死循环签名检测 | §3.4 |
| K5 | 高风险工具审批门与 `Interrupted` | §3.5 |
| K6 | 故意注入一次失败 + 错误压缩回灌 | §3.6 |
| K7 | 每轮重建上下文、`role=tool` 回灌 | §3.7 |
| K8 | trace 事件与可回放性 | §3.8 |
| K9 | 框架包掉了什么（对照 LangGraph / Agents SDK） | §3.9 |
| K10 | 与 `12` 的 Workflow vs Agent 判据、`--workflow-vs-agent` 实例 | §3.10 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| loop / Runner | 驱动「模型 → 工具 → 观察 → 再决策」的确定性循环 | 不是模型内部能力；是 harness | `AgentLoop.run` |
| turn | 一次 `LLM.complete` + 其后所有工具执行 | 不是「一次对话」 | `state.turn` |
| `stopped_by` | 循环为什么结束 | 不能只记答案；审计要知道终止原因 | `LoopResult` |
| loop_guard | 同一批 `(工具名, 参数)` 重复出现即中止 | 不是 `max_turns`；防的是原地打转 | `seen_signatures` |
| 错误压缩 | 把失败压成一句短文本回灌 | 不是吞掉错误，也不是塞堆栈 | `loop.py` |
| `max_turns` | 轮次硬上限（默认 8） | 不是「建议值」；是 OWASP LLM10 护栏 | `CFG.max_turns` |
| `Interrupted` | 控制流异常，表示运行已挂起等待人工 | 不是错误；要持久化状态 | `hitl.py`（`15`） |
| 每轮重建上下文 | 用 `ContextBuilder.build` 重新拼 messages | 不是「模型记住了历史」 | `00` §3.3 |

---

## 3. 原理

### 3.1 最小骨架

```python
for turn in range(1, CFG.max_turns + 1):
    messages = builder.build(system, state.messages, user)      # ① 重建上下文
    resp = LLM.complete(messages, specs, role)                   # ② 模型决策
    state.messages.append(Message("assistant", resp.content, tool_calls=resp.tool_calls))
    if not resp.tool_calls:                                      # ③ 退出：最终答案
        return LoopResult(resp.content, turn, stopped_by="final_answer")
    for tc in resp.tool_calls:                                   # ④ 代码执行
        r = registry.get(tc.name).run(**tc.arguments)
        state.messages.append(Message("tool", r.as_content(), name=tc.name,
                                      tool_call_id=tc.id))        # ⑤ 观察回灌
return LoopResult("[安全中止] 达到 max_turns", ..., stopped_by="max_turns")
```

> **【R-1｜Anthropic《Building effective agents》】** 官方定义「Agents are systems where LLMs dynamically direct their own process and tool usage」；并要求自主 Agent 具备 **sandbox + 停止条件 + checkpoint 等待人**。本讲实现停止条件与死循环检测，`15` 实现 checkpoint。

> **【R-2｜OpenAI Agents SDK · Running agents】** SDK 的 runner 反复执行：调用模型 → 若产出工具调用则执行并回灌 → 若产出最终输出则结束；用 `max_turns` 防止无限循环，用 tracing 记录每个 RunItem。本讲用纯标准库把同样机制摊开，不引入依赖。

### 3.2 每轮动作清单

| 步 | 动作 | trace 事件 |
|---|---|---|
| 1 | `ContextBuilder.build()`（预算/裁剪/压缩） | `context.assemble` |
| 2 | `LLM.complete(messages, specs, role)` | `llm_call.complete`（含 tool_calls 预览、tokens、cost） |
| 3 | 写 assistant 消息 | — |
| 4 | 死循环签名检测 | `guardrail.loop_guard`（命中时） |
| 5 | 逐工具：权限 → 执行 → 重试 → 压缩 | `tool_result.ok/failed/retry` |
| 6 | 写 tool 消息（带 `tool_call_id`） | — |

### 3.3 三种终止条件缺一不可

| `stopped_by` | 触发 | 语义 |
|---|---|---|
| `final_answer` | 模型不再返回 tool_calls | 正常完成 |
| `loop_guard` | 同一批调用签名重复 | 疑似原地打转，安全中止 |
| `max_turns` | 达到 8 轮 | 硬上限，防无界消耗 |

`LoopResult` 还带 `turns / tool_calls / errors`，`state.phase` 同步写成 `done` / `aborted:loop_guard` / `aborted:max_turns`。**只记答案不记终止原因，出事时无法复盘**。

### 3.4 死循环检测

```python
sig = "|".join(f"{t.name}:{sorted(t.arguments.items())}" for t in resp.tool_calls)
if sig in seen_signatures: → loop_guard
seen_signatures.add(sig)
```

签名只用工具名与参数，不含文本，避免「措辞略有变化就检测不到」。真实系统还应叠加预算护栏（`03b`/`04`）与墙钟超时。

### 3.5 高风险工具与人工门

`risk == "high" and gate` 时先 `gate.require(state, "approve", payload)`；非交互模式下抛 `Interrupted`，由 `app.py` 写检查点后返回 `paused`。**关键**：审批前工具绝不执行，且挂起状态可跨进程恢复（`15`）。

### 3.6 故意注入一次失败

`fail_once=True` 会把第一次成功的结果替换成 `ToolResult(False, ..., "模拟的工具瞬时失败（教学注入）")`，随后触发重试。目的：让学习者从 trace 里真实看到「失败 → 错误压缩 → 重试 → 恢复」四步，而不是只看文档描述。

> **【R-3｜12-Factor Agents #9「Compact errors into context」/ `ai-agents-from-scratch`】** 社区手法是「自己加一个工具、故意制造一次失败、记录每轮消息」；错误应以**短、可行动**的形式回灌，而不是把整个堆栈塞进上下文。本项目回灌文本：`[工具错误压缩] {error}；可换工具或向人求助。`

### 3.7 每轮重建上下文

`ContextBuilder.build(system, state.messages, user)` 每轮都会：按 `keep_recent_messages=6` 保留近期、把旧历史压成「历史压缩摘要」、把工具结果截到 800 字符、注入 NOTES.md、解析 JIT 引用（`13` 详述）。这印证 `00` §3.3：**模型没有记忆，历史是应用层每轮重新拼进去的**。

### 3.8 可回放性

每个关键动作都 `tracer.emit(...)`，且事件带 token/成本。`14` 讲会用这些事件算 trajectory 评分与 span 树；没有 trace，Agent 的「自主决策」就无法审计。

### 3.9 框架到底包掉了什么

| 被框架封装的环节 | 本讲手写对应 |
|---|---|
| tool dispatch / schema | `REGISTRY.get(name).run(**args)` |
| 状态回灌 | `state.messages.append(Message("tool", ...))` |
| 终止条件 | 三种 `stopped_by` |
| `max_turns` | `range(1, CFG.max_turns+1)` |
| guardrails / HITL | `check_tool_permission` + `ApprovalGate` |
| sessions / tracing | `RunState` + `Tracer.emit` |

**先手写后框架**：`12` 才对照官方模式，`16` 才谈生产托管。这样选型时知道自己在买什么。

### 3.10 与 Workflow 的分界

本讲是「模型拥有控制流」；`workflows.py` 是「代码拥有控制流」。`python3 -m agent_forge --workflow-vs-agent` 会把同一任务真跑两遍，实测 Workflow 3 次 LLM / 0 次工具，Agent 2 轮 / 2 次 LLM / 1 次工具 / `final_answer` 终止。完整对照表与决策树在 `12` 讲 §3。

---

## 4. 流程

```mermaid
flowchart TD
    A["run(state, task, role, want_tool, tool_names, fail_once)"] --> B["specs = REGISTRY.specs(tool_names)"]
    B --> C["system = ContextBuilder.system_message(...)"]
    C --> D["turn = 1..max_turns"]
    D --> E["messages = build(system, state.messages, user)<br/>emit context.assemble"]
    E --> F["resp = LLM.complete(messages, specs, role)<br/>emit llm_call"]
    F --> G["append assistant 消息"]
    G --> H{"tool_calls 为空 ?"}
    H -- "是" --> I["final_answer → phase=done → 返回"]
    H -- "否" --> J["签名重复 ?"]
    J -- "是" --> K["loop_guard → 安全中止"]
    J -- "否" --> L["逐工具：权限 / 审批 / 执行"]
    L --> M{"ok 且 fail_once 首次 ?"}
    M -- "是" --> N["注入模拟失败"]
    M -- "否" --> O["结果"]
    N --> P["重试 ≤2 次"]
    P --> Q["失败 → 错误压缩短句"]
    O --> R["截断 / as_content"]
    Q --> S["append tool 消息（tool_call_id）"]
    R --> S
    S --> D
    D -- "轮次用尽" --> T["max_turns → 安全中止"]
```

| 失败点 | 处理 | 不变量 |
|---|---|---|
| 未知工具 | `ToolResult(False)` 回灌 | 不抛穿循环 |
| 工具失败 | 重试 2 次 → 压缩 | 模型看到可行动信息 |
| 高风险未审批 | `Interrupted` 挂起 | 未放行不执行 |
| 重复调用 | `loop_guard` | 不无限打转 |
| 轮次耗尽 | `max_turns` | 有硬上界 |

---

## 5. 框架图

```mermaid
flowchart LR
    subgraph M["模型"]
        M1["LLM.complete"]
    end
    subgraph L["AgentLoop（代码拥有循环骨架）"]
        L1["ContextBuilder.build"]
        L2["分发 tool_calls"]
        L3["权限 + 审批"]
        L4["重试 / 错误压缩"]
        L5["终止判定"]
    end
    subgraph S["状态与证据"]
        S1["RunState.messages / phase / turn"]
        S2["Tracer 事件"]
        S3["MemoryStore 检查点（09/15）"]
    end
    M1 --> L1 & L5
    L1 --> M1
    L5 --> L2 --> L3 --> L4 --> S1
    S1 --> L1
    L2 --> S2; L4 --> S2
    L3 -. "挂起" .-> S3
```

---

## 6. 代码落点

| 符号 | 签名 / 字段 | 作用 |
|---|---|---|
| `LoopResult` | `answer, turns, tool_calls, stopped_by, errors` | 结果与终止原因 |
| `AgentLoop.__init__` | `(registry, tracer, gate, builder)` | 依赖注入，便于实验替换 |
| `AgentLoop.run` | `(state, task, *, role, want_tool, tool_names, extra_system, fail_once) -> LoopResult` | 主循环 |
| `CFG.max_turns / max_tool_retries` | `8 / 2` | 停止与重试上限 |
| `ContextBuilder.build` | 每轮重建 messages | 预算控制 |
| `hitl.Interrupted` | 控制流异常 | 挂起恢复 |
| `tracing.Tracer.emit` | 结构化事件 | 可回放 |

---

## 7. 动手实验

```bash
python3 labs/stage08_agent_loop.py
python3 -m agent_forge --workflow-vs-agent     # 与 12 讲联动
python -c "import json;print(json.load(open('.runtime/trace.jsonl',encoding='utf-8').readline()))"
```

`labs/stage08` 的 4 项 `[PASS]`：发生真实多轮循环（`turns>=2`）、工具失败被注入并恢复、最终产出答案、有终止条件而非无限循环（`stopped_by` 属于三种之一）。

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 多轮 | `r.turns >= 2` | K2, K7 |
| 失败恢复 | trace 含「模拟/错误」或 messages ≥4 | K6 |
| 产出答案 | `bool(r.answer)` | K3 |
| 终止条件 | `stopped_by in (final_answer, loop_guard, max_turns)` | K3, K4 |

补充自检：能不看代码说出循环里 6 个动作（K2），能解释为什么错误要压缩而不是完整回灌（K6）。

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「Agent 就是 while True 调 GPT」 | 缺工具回灌、终止条件、护栏、trace 就是玩具 |
| 「max_turns 设大点更聪明」 | 是安全上界；过大会放大成本与失控风险 |
| 「把异常堆栈给模型，它会自己修」 | 高噪声低信号；压缩成可行动短句 |
| 「历史是模型记住的」 | 每轮应用层重建，窗口是共享预算 |
| 「Mock 循环是假的」 | 只换模型；分发、回灌、重试、终止全真 |

**到生产的差距**：真并发工具执行、结构化输出强校验、会话级持久化、长时任务恢复（Temporal）、多 Agent 交接、内容捕获开关。

---

## 10. 动手验证题
1. 若把 `ContextBuilder.build()` 换成「直接把所有历史拼上」，第一轮之后会发生什么？（提示：工具结果 800 字符 × 多轮 → 超预算）
2. `loop_guard` 用「工具名+参数」做签名，什么情况下会误杀正常行为？（提示：合法的重复查询，需叠加时间/次数窗口）

## 10.5 工程扩展：生命周期钩子中间件与动态工具延迟发现

在最小 `AgentLoop` 骨架上，Agent Forge 新增两项生产级横切能力：

1. **生命周期钩子与可插拔中间件（`agent_forge/hooks.py`）**：
   - 提供 `HookManager` 与 `before_model` / `after_model` / `before_tool` / `after_tool` 四类切面；
   - 内置 **PII/密钥脱敏**、**低风险只读工具缓存短路**、**调用限流** 与 **全链路审计** 4 个中间件；
   - **安全红线**：`ToolCacheMiddleware` 与钩子短路严格跳过高风险写/发布工具，绝不绕过 `ApprovalGate`。
   - 演练：`python3 -m agent_forge --hooks` / `POST /api/v1/capabilities/hooks/run`。
2. **动态工具发现与延迟加载（`agent_forge/tool_discovery.py`）**：
   - `DeferredToolCatalog` 仅常驻核心工具 Schema，其余工具通过 BM25 按任务语义检索（`search(query, top_k, max_risk)`）后按需挂载（`activate()`），显著降低工具数量膨胀导致的 Schema Token 消耗。
   - 演练：`python3 -m agent_forge --tool-discovery` / `POST /api/v1/capabilities/tools/search`。

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Anthropic《Building effective agents》 | https://www.anthropic.com/research/building-effective-agents | §3.1 |
| [R-2] | OpenAI Agents SDK · Running agents | https://openai.github.io/openai-agents-python/ | §3.1, §3.9 |
| [R-3] | 12-Factor Agents #8/#9 | https://github.com/humanlayer/12-factor-agents | §3.6, §3.9 |
| [R-4] | pguso/ai-agents-from-scratch | https://github.com/pguso/ai-agents-from-scratch | §3.6 |
| [R-5] | Anthropic《Build a tool-using agent》 | https://anthropic.com/learn/build-with-claude | 课程顺序 |

---

> 上一讲：[07 企业知识层](07-企业知识库RAG向量库与知识图谱.md) ｜ 下一讲：[09 记忆系统](09-记忆系统.md) ｜ [索引](README.md)

---

## 工程深化：三级错误分类矩阵与工具自愈原则

生产环境中的 Agent Loop 绝不能把所有异常笼统 `try/except`，更不能在工具报错时**静默返回空列表 `[]` 或伪造成功**（这会导致模型自信地向用户编造“查无此单 / 余额为零”）。

| 错误类别 | 典型示例 | 正确处置策略 |
|---|---|---|
| **Transient（瞬时可重试）** | 429 限流、503、短暂网络抖动 | 由底层 Client 执行带抖动（Jitter）的有界指数退避重试，达到上限后切换备路 |
| **Permanent（永久不可重试）** | 400 参数非法、404 资源不存在、Schema 校验错、硬预算耗尽 | **绝不盲目重试**；向模型返回结构化可操作错误（字段名、合法枚举与修正提示）触发自修参数，或降级到简单工具/缓存 |
| **Critical（关键高危）** | 越权写入、资金风控触发、预算硬上限击穿 | 立即停机、持久化状态快照并升级人工审批（HITL），绝不静默降级继续执行 |

核心原则：**局部自愈，全局显式告警（heal locally, signal globally）**。
