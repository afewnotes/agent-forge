# Stage 12 · Workflow 五模式与 Agent 判据（含可运行对照实例）

> **实验**：`labs/stage12_workflow_patterns.py` ｜ **代码**：`agent_forge/workflows.py`、`loop.py`、`planner.py`
> **难度**：★★★☆☆ ｜ **前置**：`11` ｜ **后续**：`13` 上下文工程

---

## 0. 思考题

1. Workflow 与 Agent 的分界线到底是什么？
2. 为什么官方说「先找最简单方案」？
3. 同一任务两种实现在步数、工具调用、终止条件、可审计性上差多少？
4. 五种 Workflow 模式各自适用什么？
5. Agent Forge 为什么选「DAG + 节点内小循环」？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 官方定义：控制流归属 | §3.1 |
| K2 | 八维判据表 | §3.2 |
| K3 | **同任务对照实例**（真实跑两遍 + 实测数据） | §3.3 |
| K4 | 决策树与「何时不该上 Agent」 | §3.4 |
| K5 | 常见反模式 | §3.5 |
| K6 | Agent Forge 的混合选择 | §3.6 |
| K7 | 五种 Workflow 模式与 LLM 调用数 | §3.7 |
| K8 | 控制流归属与成本/可预测性 | §3.8 |
| K9 | `--compare` 与 `--workflow-vs-agent` 的输出契约 | §6–§7 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| Workflow | LLM 与工具按**预定义代码路径**编排 | 不是「低级 Agent」；很多生产场景更合适 | `workflows.py` |
| Agent | LLM **动态指导自身流程与工具使用** | 不是「多轮对话」；关键是控制流归模型 | `loop.py` |
| 控制流归属 | 下一步由代码 if/for 还是模型输出决定 | 这是唯一硬判据，不是「有没有工具」 | `12` §3.1 |
| prompt chaining | 顺序串联，每步输出是下步输入 | 不是并行 | `Workflows.prompt_chaining` |
| routing | 分类后分派到不同专门流程 | 分类器是单点故障 | `routing` |
| parallelization | sectioning（拆分并行）/ voting（多次采样） | 省墙钟时间，**不省 token** | `parallelization` |
| orchestrator-workers | 中心动态拆解、worker 执行、中心汇总 | 子任务不可预知时才用 | `orchestrator_workers` |
| evaluator-optimizer | 生成 → 评估 → 改写迭代环 | 需要清晰评估标准 | `evaluator_optimizer` |
| `steps_known_before_run` | 运行前能否枚举步数 | 实例里 Workflow=True / Agent=False | `workflow_vs_agent()` |
| `stopped_by` | 终止原因 | Workflow 是「代码走完」，Agent 是三种之一 | `LoopResult` |

---

## 3. 原理（本讲核心）

### 3.1 官方定义：唯一硬判据是「控制流归谁」

> **【R-1｜Anthropic《Building effective agents》】** 原文区分：
> **「Workflows are systems where LLMs and tools are orchestrated through predefined code paths.」**
> **「Agents, in contrast, are systems where LLMs dynamically direct their own process and tool usage, maintaining control over how they accomplish tasks.」**
> 官方同时给出三条原则：① **简单优先**——「When building applications with LLMs, we recommend finding the simplest solution possible, and only increasing complexity when needed」；② **透明**——显式展示 Agent 的计划步骤；③ 精心设计 **ACI**（工具契约与文档）。并指出自主 Agent 需要 **sandbox + 停止条件 + checkpoint 等待人**。

推论：**有没有工具、有没有多轮、用不用框架，都不是判据**。一个固定三步的流水线即使每步都调 LLM，仍是 Workflow；一个只调一次 LLM 但由模型自己决定「接下来要不要查工具」的循环，就是 Agent。

### 3.2 八维判据表

| 维度 | Workflow | Agent |
|---|---|---|
| 控制流 | 代码 if/for/图 | 模型每轮输出 |
| 运行前步数 | 已知、可枚举 | 未知，取决于中间结果 |
| 工具调用 | 步骤里声明什么就调什么 | 模型自己决定调不调、调几次 |
| 终止条件 | 代码走完最后一步 | `final_answer` / `max_turns` / `loop_guard` |
| 失败处理 | 定点 try/except + 重试 | 错误压缩回灌，模型决定下一步 |
| 可预测性 / 审计 | 一张静态流程图 | 必须 trace 回放 |
| 成本上界 | 固定，可上线前测算 | 不固定，需预算护栏 |
| 适用 | 步骤明确、合规可枚举、要求可复现 | 开放问题、路径/工具/分支不可预知 |

> **【R-2｜OpenAI《A practical guide to building agents》】** 指南先问「何时该用 Agent」，并建议**单 Agent 优先、只在必要时增加编排复杂度**；`examples/agent_patterns` 给出确定性流程与迭代循环的可运行样例。社区 `all-agentic-architectures` 的对照手法是「同一任务对比多种架构」，本讲 §3.3 即采用该手法。

### 3.3 可运行实例：同一任务真跑两遍（用户要求的实例）

命令：

```bash
python3 -m agent_forge --workflow-vs-agent          # 表格 + 实测 + 结论
python3 -m agent_forge --workflow-vs-agent --json   # 结构化证据
```

任务（两边完全相同）：`生成一条贵金属快讯草稿，附事实依据与风险标记`。

**A. Workflow 路径**（`Workflows.prompt_chaining`）：代码写死 `collector → writer → reviewer` 三步。

```python
out3 = review(write(collect(task)))   # 代码写死顺序，运行前就知道 3 次 LLM
```

**B. Agent 路径**（`AgentLoop.run`）：把「要不要调工具、调几次、何时给最终答案」交给模型。

```python
while True:
    r = llm.complete(messages, tools)      # 模型决定
    if not r.tool_calls: break             # 模型自己说停 → final_answer
    messages += execute(r.tool_calls)      # 结果回灌
# 另有 max_turns / loop_guard 两个安全出口
```

**实测数据（2026-11-20，v2.2，离线 Mock）**：

| 指标 | Workflow | Agent |
|---|---|---|
| LLM 调用 | **3** 次（固定） | **2** 次（实测，取决于模型何时停） |
| 轮次 | 3 步 | **2 轮** |
| 工具调用 | **0** 次 | **1** 次 `market_snapshot` |
| 步数运行前可知 | ✅ `True` | ❌ `False` |
| 终止条件 | `code_exhausted_steps` | `final_answer` |
| 输出长度 | 222 字符 | 234 字符 |
| 控制流 | 代码固定顺序 | 模型自主（代码只给工具与停止条件） |

> 注意：本例里 **Agent 的 LLM 调用数更少**，但这**不是**「Agent 更省」的结论——因为两条路径做的事并不等价（Workflow 走了三步包含合规复核，Agent 只做到事实核对就停了）。这个实例要证明的是**控制流归属与可预测性差异**，不是性能优劣。真要比较成本，必须先统一 success criteria（见 `16`）。

`workflow_vs_agent()` 返回的证据还包含：
- `dimensions`：8 行逐维度对照；
- `agent.trace_digest`：Agent 每轮事件摘要（用于讲义画时序图、也说明「为什么 Agent 必须靠 trace 回放」）；
- `decision_guide()`：选择清单与反模式；
- `verdict` 与 `official_basis`：结论与官方依据原文（内容已在本讲 §3.1 内嵌）。

### 3.4 决策树

```mermaid
flowchart TD
    A["新任务"] --> B{"步骤、顺序、分支能预先枚举 ?"}
    B -- "是" --> C{"要求可复现轨迹 / 合规可审计 ?"}
    C -- "是" --> W["Workflow（chaining / routing / parallel）"]
    B -- "否" --> D{"中间结果会改变下一步该做什么 ?"}
    D -- "否" --> W
    D -- "是" --> E{"已配齐 max_turns / 预算护栏 / 死循环检测 / 人工门 / trace ?"}
    E -- "否" --> F["先补治理，再考虑 Agent"]
    E -- "是" --> G["Agent（或 DAG 节点内小循环）"]
    C -- "否" --> D
```

**「何时不该上 Agent」清单**（`decision_guide()` 内容已内嵌）：
1. 步骤能枚举、单 Agent 一轮可完成；
2. 同样输入必须得到同样执行轨迹；
3. 成本/延迟需上线前测算；
4. 失败点明确，能确定性重试/补偿；
5. 子任务间需要共享大量隐含上下文（`03a` 的上下文碎片化）。

### 3.5 反模式

- 把固定三步流水线包进 Agent，只多了不确定性，没有收益；
- 没有停止条件的自主循环 = OWASP LLM10 无界消耗（`04`/`08`）；
- 用 Agent 做合规判定却无法回放轨迹 = 审计缺口；
- 把「模型决定分几个子任务」当成默认选项，违背简单优先。

### 3.6 Agent Forge 的混合选择

官方并不要求二选一。本项目的主链路是 **Workflow 化的 Plan DAG**（步骤可枚举、可审批、可并行、可快照），只在**节点内部**允许 3–8 步的自主小循环（局部事实不足时自行补查工具）。这正是 12-Factor「Micro Agents = 确定性 DAG + 局部小循环」的形态：

```
Planner.decompose → Plan(DAG) → DAGExecutor 分层并行（代码控制流）
                                  └─ 每个 agent 节点 = SpecialistAgent 小循环（模型控制流）
```

> **【R-3｜12-Factor Agents #8 / Micro Agents】** 「Own your control flow」：主流程确定性、只在局部放小循环；不要把一个大自主 Agent 拆成一堆互相聊天的大 Agent。

### 3.7 五种 Workflow 模式（`--compare`）

| 模式 | 实现要点 | LLM 调用（实测型） | 控制流归属 | 适用 / 注意 |
|---|---|---|---|---|
| `prompt_chaining` | collector → writer → reviewer 顺序 | 3 | 代码固定顺序 | 每步可插确定性 gate；延迟换准确率 |
| `routing` | 代码按关键词分类到 compliance / writing 分支 | 1 | 代码分支 | 分类边界清晰时最省；分类器是单点故障 |
| `parallelization(sectioning)` | 两视角并行 + reviewer 汇总 | 3 | 代码聚合 | **省墙钟时间不省 token**；voting 变体可多次采样 |
| `orchestrator-workers` | 中心先出计划，再分派 3 个 worker，中心汇总 | 5 | 模型决定子任务集合（雏形用固定角色模拟） | 子任务不可预知时才用；协调成本高 |
| `evaluator-optimizer` | 生成 → 评审 → 改写迭代环 | 3+ | 代码控制迭代环 | 评估标准清晰时收益最大 |

`Workflows.compare(task)` 返回 `PatternResult(pattern, output, llm_calls, control_flow, note)`；实验断言五种模式全部可执行、成本差异可观测（LLM 调用数至少 3 种取值）、每种都标注了控制流归属。

### 3.8 控制流与治理成本

| 控制流归属 | 必备治理 |
|---|---|
| 代码 | 输出契约、重试/补偿、幂等、快照（`03b`） |
| 模型 | `max_turns`、`loop_guard`、预算护栏、trace、人工门（`04`/`08`/`15`） |

把控制流交给模型，等于把「可预测性」换成「适应性」，因此必须用治理组件把可预测性补回来。

---

## 4. 流程

### 4.1 两条路径对照（同任务）

```mermaid
flowchart TD
    T["同一任务：生成贵金属快讯草稿"] --> W["Workflow 路径"]
    T --> A["Agent 路径"]
    subgraph WF["代码拥有控制流"]
        W --> W1["step1 collector"] --> W2["step2 writer"] --> W3["step3 reviewer"] --> W4["结束：代码走完"]
    end
    subgraph AG["模型拥有控制流"]
        A --> A1["turn1: LLM 返回 tool_call"] --> A2["代码执行 market_snapshot"] --> A3["结果回灌 role=tool"]
        A3 --> A4["turn2: LLM 不再返回 tool_calls"] --> A5["结束：final_answer"]
    end
    W4 -. "3 次 LLM / 0 工具 / 步数预知" .-> R["对照报告"]
    A5 -. "2 轮 / 2 次 LLM / 1 工具 / trace 回放" .-> R
```

| 步 | Workflow | Agent |
|---|---|---|
| 1 | 代码决定调 collector | 模型决定要不要查工具 |
| 2 | 代码把结果交给 writer | 代码执行并回灌观察 |
| 3 | 代码交给 reviewer | 模型依据观察再决策 |
| 4 | 走完即停 | 模型自己说停（或护栏强制停） |

### 4.2 五模式拓扑

```mermaid
flowchart LR
    subgraph CH["chaining"]
        C1["A"] --> C2["B"] --> C3["C"]
    end
    subgraph RT["routing"]
        R0["分类器"] --> R1["分支A"]
        R0 --> R2["分支B"]
    end
    subgraph PL["parallelization"]
        P0["拆分"] --> P1["视角1"]
        P0 --> P2["视角2"]
        P1 --> P3["聚合"]
        P2 --> P3
    end
    subgraph OW["orchestrator-workers"]
        O0["中心拆解"] --> O1["W1"]
        O0 --> O2["W2"]
        O0 --> O3["W3"]
        O1 --> O4["中心汇总"]
        O2 --> O4
        O3 --> O4
    end
    subgraph EO["evaluator-optimizer"]
        E1["生成"] --> E2["评估"] --> E3{"达标 ?"}
        E3 -- "否" --> E1
        E3 -- "是" --> E4["输出"]
    end
```

---

## 5. 框架图：控制流归属

```mermaid
flowchart TD
    subgraph CODE["代码拥有控制流（确定、可枚举）"]
        K1["workflows.py 五模式"]
        K2["planner.py Plan DAG"]
        K3["orchestrator.py 分层并行 / 重试 / 补偿"]
        K4["静态流程图即可审计"]
    end
    subgraph MODEL["模型拥有控制流（自适应、不可枚举）"]
        M1["loop.py AgentLoop"]
        M2["tool_calls 决定下一步"]
        M3["stopped_by 三种出口"]
        M4["trace 回放才可审计"]
    end
    subgraph GOV["治理护栏（把可预测性补回来）"]
        G1["max_turns / loop_guard"]
        G2["BudgetGuard / CostPolicy"]
        G3["ApprovalGate / 审计链"]
    end
    K1 --> K2 --> K3 --> K4
    M1 --> M2 --> M3 --> M4
    M2 --> G1 & G2 & G3
    K3 --> G2 & G3
    G1 -. "约束" .-> M1
```

| 区域 | 关键不变量 |
|---|---|
| 代码侧 | 步数运行前可知、失败可定点补偿 |
| 模型侧 | 必须有停止条件、每步可观测 |
| 治理 | 成本上界、人工门、证据链 |

---

## 6. 代码落点

| 符号 | 签名 | 作用 |
|---|---|---|
| `workflows.py::Workflows.compare` | `(task) -> list[PatternResult]` | 五模式对照 |
| `workflows.py::workflow_vs_agent` | `(task=DEFAULT_CF_TASK) -> dict` | **同任务两遍真跑 + 8 维证据** |
| `workflows.py::decision_guide` | `() -> dict` | 选择清单 / 反模式 / Agent Forge 结论 |
| `loop.py::AgentLoop.run` | 见 `08` | Agent 侧实现 |
| `__main__.py --compare` | 输出五模式表 | CLI |
| `__main__.py --workflow-vs-agent` | 输出对照表 + 实测 + 结论 | CLI（新增） |
| `--json` | 结构化 `dimensions / workflow / agent / verdict` | 可机读 |

`workflow_vs_agent()` 的关键实现：分别用 `Tracer("cf-workflow")` 与 `Tracer("cf-agent")` 收集两条路径的事件，从 `llm_call` / `tool_result` 事件反推次数，避免「嘴上写死数字」。

---

## 7. 动手实验与实测

```bash
python3 -m agent_forge --workflow-vs-agent
python3 -m agent_forge --workflow-vs-agent --json
python3 -m agent_forge --compare
python3 labs/stage12_workflow_patterns.py
```

**对照实例实测输出摘要**：

```
实测 Workflow : LLM=3 次, 工具=0 次, 步数预知=True, 输出 222 字符
实测 Agent    : 轮次=2, LLM=2 次, 工具=1 次 ['market_snapshot'],
                stopped_by=final_answer, 输出 234 字符
```

`labs/stage12` 的 3 项 `[PASS]`：五种模式全部可执行、成本差异可观测、每种模式标注了控制流归属。新增单测 `tests/test_model_and_controlflow.py` 断言对照证据的真实性（`workflow.llm_calls==3`、`agent.turns>=2`、`tools_used` 含 `market_snapshot`、8 维对照、官方依据含「先找最简单」）。

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 五模式可执行 | `len(rows) == 5` | K7 |
| 成本差异可观测 | `len({r.llm_calls}) >= 3` | K7, K8 |
| 控制流标注 | `all(r.control_flow ...)` | K1 |
| 对照实例 | `workflow.steps_known_before_run=True`，`agent=False` | K3 |
| 工具差异 | `workflow.tool_calls=0`，`agent.tools_used` 含工具名 | K3 |
| 终止条件 | `agent.stopped_by == "final_answer"` | K2, K3 |

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「Agent 更高级，Workflow 是退化的」 | 官方明确简单优先；可复现场景 Workflow 更合适 |
| 「有工具调用就是 Agent」 | 判据是控制流归属，不是有没有工具 |
| 「本例 Agent 调用更少所以更省」 | 两条路径 success criteria 不同，不可比成本 |
| 「五模式要背下来」 | 重点是「控制流归谁 + 何时升级复杂度」 |
| 「用了 DAG 就不算 Workflow」 | 恰恰是 Workflow 化的编排；节点内才放小循环 |

**教学边界**：`parallelization` 雏形用顺序模拟并行并明确标注；`orchestrator_workers` 用固定角色模拟动态分派。**真实动态并行**在 `03b` 的 `DAGExecutor` 里实现，本讲的模式对照只用于讲清形态差异。

---

## 10. 动手验证题
1. 让两条路径做**完全相同的事**（都含合规复核）后再比成本，你会怎么改 `workflow_vs_agent()`？（提示：给 Agent 加输出契约与 reviewer 轮次，或给 Workflow 去掉一步）
2. 若把 `max_turns` 去掉，本例 Agent 的 `stopped_by` 还可能是什么？审计上会缺什么？（提示：`04` 预算、`14` trace）

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Anthropic《Building effective agents》 | https://www.anthropic.com/research/building-effective-agents | §3.1, §3.7 |
| [R-2] | OpenAI《A practical guide to building agents》/ agent_patterns | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf | §3.2, §3.4 |
| [R-3] | 12-Factor Agents #8 / Micro Agents | https://github.com/humanlayer/12-factor-agents | §3.6 |
| [R-4] | all-agentic-architectures（同任务多架构对照） | https://github.com/FareedKhan-dev/all-agentic-architectures | §3.3 教学手法 |
| [R-5] | Hello-Agents 第 4/6 章 | https://github.com/datawhalechina/Hello-Agents | §3.7 |

---

> 上一讲：[11 MCP 进阶与安全治理](11-MCP进阶与安全治理.md) ｜ 下一讲：[13 上下文工程](13-上下文工程.md) ｜ [索引](README.md)
