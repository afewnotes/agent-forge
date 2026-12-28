# Stage 03a · Subagents：角色分工与上下文隔离

> **实验**：`labs/stage03a_subagents.py` ｜ **代码**：`agent_forge/agents.py`、`context.py`、`skills.py`、`tracing.py`
> **难度**：★★★★☆ ｜ **前置**：`02` ｜ **后续**：`03b` 任务拆解与 DAG 编排

---

## 0. 思考题

1. 拆子 Agent 到底买到了什么、代价是什么？
2. 「独立上下文」具体独立了哪些东西？
3. 为什么子 Agent 只能回传蒸馏摘要？
4. 什么情况下坚决不拆？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 拆分的收益：上下文隔离、并行、角色专精、最小权限 | §3.1 |
| K2 | 首要失败模式：上下文碎片化 | §3.2 |
| K3 | 官方两种多 Agent 形态：管理者 `as_tool` / 去中心化 `handoff` | §3.3 |
| K4 | 独立 `ContextBuilder` 与上游蒸馏摘要 | §3.4 |
| K5 | `max_output_chars` 与只回传必要信息 | §3.5 |
| K6 | Skills 按角色命中、工具白名单按角色收敛 | §3.6 |
| K7 | 何时不该拆（单 Agent 优先） | §3.7 |
| K8 | 与确定性编排的分工：`03b` 的 Plan DAG | §3.8 |
| K9 | 并行执行下的线程安全 | §3.9 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| Subagent | 有自己的上下文窗口、角色、工具集，只回传结果的子任务执行者 | 不是「另一个进程」，是**独立的上下文与职责边界** | `agents.py::SpecialistAgent` |
| 上下文隔离 | 子 Agent 看不到主 Agent 的完整历史，只看目标 + 上游摘要 + 自己命中 Skill | 不是「多进程内存隔离」 | `ContextBuilder()` 每次新建 |
| 蒸馏摘要 | 子 Agent 输出被截断/压缩后回传的必要信息 | 不是完整推理链；chain-of-thought 不回传 | `StepSpec.max_output_chars=1500` |
| 管理者模式 | 中心 Agent 通过 `as_tool()` 调用其他 Agent，结果汇总回中心 | 与「去中心化 handoff」不同，控制权不转移 | `Orchestrator` |
| 去中心化 handoff | 一个 Agent 把控制权直接交给另一个 | 本项目**不采用**（合规链路要可审计的中心汇总） | — |
| 角色契约 | `ROLE_DEFS` 定义职责，`ROLE_TOOLS` 定义可用工具 | 不是提示词里写「你是分析师」就完事 | `agents.py` |
| 最小权限 | 每个角色只拿到完成本职所需的工具 | 见 `11` 的 `SecurityPolicy.ROLE_TOOLS` | `agents.py` / `security.py` |
| 上游摘要 | 父节点把已完成节点的输出压缩成一段注入子 Agent 系统提示 | 不是把全部历史 messages 传下去 | `## 上游摘要` |

---

## 3. 原理

### 3.1 拆分买到什么、付出什么

| 收益 | 机制 |
|---|---|
| 上下文隔离 | 每个子 Agent 只装自己的 system + 上游摘要 + 少量历史，互不污染 |
| 并行 | 无依赖的子任务可同层并发（`03b`） |
| 角色专精 | 只注入该角色命中的 Skill 与工具 schema，减少干扰 |
| 最小权限 | 采集员拿不到 `publish_article`，合规员拿不到行情写权限 |

| 代价 | 缓解 |
|---|---|
| 协调开销（额外 LLM 调用、汇总） | 只在确实需要时用；`12` 的判据 |
| 上下文碎片化导致信息丢失 | 蒸馏摘要 + 显式输出契约 `acceptance` |
| 可预测性下降 | 主流程用确定性 DAG，只在节点内放小循环 |

> **【R-1｜Anthropic《Introduction to subagents》】** 课程描述为「Decompose complex tasks across parallel Claude subagents and orchestrate them deterministically」：子 Agent 各自拥有独立上下文，**只回传必要信息**，由外层做确定性编排。官方《Writing tools for agents / 多 Agent 研究系统》进一步给出量级：主 Agent 做高层计划，子 Agent 用干净上下文，只回传约 **1k–2k** 的蒸馏摘要。本项目 `StepSpec.max_output_chars = 1500` 即按该量级设定。

### 3.2 首要失败模式：上下文碎片化

> **【R-2｜Cognition《Don't Build Multi-Agents》】** 该文的核心论点是：**上下文碎片化是多 Agent 系统的首要失败模式**——子 Agent 各自做出隐含假设，彼此看不到对方的推理，汇总时冲突无法被发现；因此默认应优先单 Agent + 清晰上下文，而非一上来就拆角色。

本项目的对策不是「不拆」，而是把可共享的事实显式化：
- 上游输出以 `## 上游摘要` 注入下游系统提示；
- 每个节点有 `acceptance` 输出契约，缺项即判失败（`03b`）；
- 所有节点输出进 `trace` 与 `dashboard`，冲突可回查（`14`）。

### 3.3 官方两种形态与本项目选择

| 形态 | 控制权 | 适用 |
|---|---|---|
| 管理者（manager / `as_tool`） | 中心始终持有，子 Agent 像工具一样被调 | 需要统一汇总、审计、审批门 → **本项目采用** |
| 去中心化（handoff） | 交给另一个 Agent，可能不返回 | 客服转接等对话式场景 |

> **【R-3｜OpenAI《A practical guide to building agents》】** 指南给出管理者模式（中心 Agent 通过 `as_tool()` 调用专门 Agent）与去中心化模式（Agent 间 `handoff` 转移控制权），并建议**单 Agent 优先**：只有当条件逻辑复杂、工具域重叠过多或确实需要并行时再拆。

### 3.4 独立上下文是怎么实现的

`SpecialistAgent.run(state, task, upstream)` 里每次新建 `ContextBuilder()`：

```
system = SECTION_SYSTEM
       + "## 当前角色" + role
       + "## 可用技能（仅元数据）" + skills_hint 命中的 Skill digest
       + "## 上游摘要" + upstream           ← 只有必要事实，不是全量历史
       + "## 本轮补充" + 任务
```

因此子 Agent **看不到**：主 Agent 的完整 messages、其他子 Agent 的工具结果原文、被裁剪的中间推理。这正是「干净上下文」。

### 3.5 为什么只回传蒸馏摘要

`AgentOutput(role, content, skills_loaded)` 与 `StepSpec.max_output_chars=1500` 共同约束回传量。三条理由：① 下游上下文是共享预算（`00` §3.3）；② 完整推理链常含未验证假设，回传会污染下游；③ 审计需要的是**结论 + 依据 + 证据指针**，这些信息已在 trace 里，不必靠文本回传。

### 3.6 Skills 按角色命中、工具按角色收敛

`ROLE_DEFS` 给每个角色配 `skills_hint`（如 `writer → "快讯 草稿 撰写"`），`SkillRegistry.match()` 据此只加载相关 Skill 全文；`ROLE_TOOLS` 限定工具集合：

| 角色 | 职责 | 可用工具 |
|---|---|---|
| `collector` | 采集素材、去重、抽取待核事实 | `fetch_raw_news`, `glossary_lookup` |
| `analyst` | 核对行情与日历，只做已发生事实归因 | `market_snapshot`, `calendar_events`, `glossary_lookup` |
| `writer` | 按四段式产出带两栏附注的草稿 | 无（纯写作） |
| `reviewer` | 合规复核并附风险标记 | `fact_check` |

这同时是 `11` 讲「最小权限」的前置：角色边界先在这里定义，安全策略再系统化。

### 3.7 何时不该拆（决策清单）

- 任务步骤能枚举、单 Agent 一轮就能完成 → 不拆（`12` 的 Workflow 判据）；
- 子任务之间需要共享大量隐含上下文 → 不拆，用 `13` 的上下文工程解决；
- 工具少于 ~20 个、条件分支不复杂 → 不拆（OpenAI 指南）；
- 没有输出契约与 trace → **先补齐再拆**，否则冲突不可诊断；
- 只为了「看起来像多 Agent」 → 不拆。

> **【R-4｜12-Factor Agents「Micro Agents」】** 社区结论是：主流程用**确定性 DAG**，只在 DAG 节点内部放 3–10 步的小循环；不要把一个大自主 Agent 拆成一堆互相聊天的大 Agent。本项目 `03b` 的 `DAGExecutor` + `08` 的 `AgentLoop` 正是这个结构。

### 3.8 与 `03b` 的分工

v2 之前项目用硬编码 `Orchestrator.ROLES` 顺序 for 循环——那是 Workflow，不是动态编排。v2 之后：

```
Planner.decompose(goal) → Plan(DAG) → DAGExecutor 分层并行调度 → replanner 重规划
                                      ↑ 每个 agent 节点内部才是一个 SpecialistAgent 小循环
```

本讲只负责「节点里这个子 Agent 怎么隔离上下文」；「节点从哪来、谁先谁后、失败怎么重排」全在 `03b`。

### 3.9 线程安全

同层节点并行时，`SkillRegistry` 的 `loaded_full / loaded_refs` 与 `Tracer.emit()` 都是共享状态：前者加 `threading.Lock()`（`02` §3.9），后者在 `emit()` 内加锁保护事件追加与文件写入。**并行不是免费**：任何可写的全局状态都要审视。

---

## 4. 流程

### 4.1 子 Agent 执行流程

```mermaid
flowchart TD
    A["DAGExecutor 调度到某 agent 节点"] --> B["取 StepSpec：role / tools / skills_hint / depends_on"]
    B --> C["组装 feed：只含 depends_on 的上游输出 + _goal + _step"]
    C --> D["新建独立 ContextBuilder"]
    D --> E["注入 SECTION_SYSTEM + 角色 + Skill L1/L2 + 上游摘要"]
    E --> F["SpecialistAgent.run → AgentLoop 小循环"]
    F --> G["按角色工具白名单执行 tool_calls"]
    G --> H["输出截断到 max_output_chars 形成蒸馏摘要"]
    H --> I["写 trace：llm_call / tool_result / skill / agent 事件"]
    I --> J["回传父节点，不回传完整 messages"]
```

| 步 | 输入 | 输出 | 失败处理 |
|---|---|---|---|
| 2 | `StepSpec` | 角色配置 | 未知角色 → 计划校验阶段就拒绝（`03b`） |
| 3 | 依赖节点输出 | `feed` | 缺上游 → 空串，不阻塞其他分支 |
| 5 | 系统提示片段 | 预算内 messages | 超预算裁剪 |
| 7 | `ToolCall` | `ToolResult` | 重试 / 错误压缩（`08`） |
| 8 | 文本 | ≤1500 字符摘要 | `acceptance` 缺项触发重试 |

### 4.2 隔离示意（谁看得见什么）

```mermaid
flowchart LR
    subgraph MAIN["主流程 / DAGExecutor"]
        M1["完整 trace + 全局 RunState"]
        M2["上游摘要（压缩后）"]
    end
    subgraph S1["collector 独立上下文"]
        A1["system + 采集 Skill + 摘要 + 任务"]
    end
    subgraph S2["analyst 独立上下文"]
        A2["system + 归因 Skill + 摘要 + 任务"]
    end
    subgraph S3["writer 独立上下文"]
        A3["system + 写作 Skill + 两路摘要 + 任务"]
    end
    M2 --> A1; M2 --> A2
    A1 -. "蒸馏摘要" .-> M1
    A2 -. "蒸馏摘要" .-> M1
    M1 --> A3
    A1 -.- A2
```

> 虚线 `A1 -.- A2` 表示两者**互不可见**；所有跨角色信息必须经过主流程的显式摘要。

---

## 5. 框架图

```mermaid
flowchart TD
    subgraph PLAN["编排层（03b）"]
        P1["Planner → Plan(DAG)"]
        P2["DAGExecutor 分层并行"]
    end
    subgraph NODE["节点层（本讲）"]
        N1["SpecialistAgent(collector)"]
        N2["SpecialistAgent(analyst)"]
        N3["SpecialistAgent(writer)"]
        N4["SpecialistAgent(reviewer)"]
    end
    subgraph CAP["每个节点独占"]
        C1["独立 ContextBuilder"]
        C2["角色命中 Skills"]
        C3["角色工具白名单"]
        C4["AgentLoop 小循环"]
    end
    subgraph GOV["全局共享（加锁）"]
        G1["Tracer / trace.jsonl"]
        G2["SkillRegistry 加载状态"]
        G3["Notes.md 结构化笔记"]
    end
    P1 --> P2 --> N1 & N2 & N3 & N4
    N1 --> C1 --> C2 --> C3 --> C4
    C4 -. "事件" .-> G1
    C2 -. "状态" .-> G2
    C4 -. "笔记" .-> G3
```

| 边界 | 共享？ | 理由 |
|---|---|---|
| 上下文窗口 | ❌ 每节点独立 | 防碎片化污染、控制 token |
| Skills 加载状态 | ✅ 加锁 | 命中证据要全局汇总 |
| trace / 成本账 | ✅ 加锁 | 评估与审计需要完整轨迹 |
| 检查点 RunState | ✅ 主流程持有 | 中断恢复需要统一状态 |

---

## 6. 代码落点

| 符号 | 签名 / 字段 | 作用 |
|---|---|---|
| `agents.py::ROLE_DEFS` | `dict[str, tuple[str,str]]` | 角色职责 + `skills_hint` |
| `agents.py::ROLE_TOOLS` | `dict[str, list[str]]` | 角色工具白名单 |
| `agents.py::AgentOutput` | `role, content, skills_loaded, packet` | 蒸馏结果 + 强类型数据包 |
| `agents.py::AgentPacket` | `packet_id, source_role, target_role, payload_type, payload, citations` | 显式跨角色交接契约（`ResearchBundle`/`AnalysisBrief`/`FactCheckReport`） |
| `agents.py::ResearchReport` | `title, summary, facts, inferences, risk_mark, packets` | 显式分离已核事实 `facts` 与客观推论 `inferences` |
| `agents.py::SpecialistAgent.__init__` | `(role, role_desc, want_tool, tools, skills_hint, tracer, registry)` | 构造 |
| `agents.py::SpecialistAgent.run` | `(state, task, upstream="", upstream_packets=None) -> AgentOutput` | 独立上下文执行并产出强类型包 |
| `agents.py::compare_single_vs_multi` | `(task=None) -> dict` | 同一任务真跑 `AgentLoop` vs `Orchestrator` 演进对照（`--single-vs-multi`） |
| `planner.py::StepSpec.max_output_chars` | `1500` | 回传长度上限 |
| `context.py::ContextBuilder.system_message` | `(role, want_tool, skill_digest, extra)` | 组装角色系统提示 |
| `skills.py::SKILLS` | 全局单例 + `Lock` | 并行安全 |

---

## 7. 动手实验

```bash
python3 labs/stage03a_subagents.py
python3 -m agent_forge --json      # 看 trace 中多个 actor 与 plan.layers
```

| 观察点 | 预期 |
|---|---|
| 三个 Specialist 的 role 集合 | 3 个不同角色 |
| 每个 `AgentOutput.content` 长度 | ≤ 1500 |
| `skills_loaded` | 至少一个角色命中 Skill |
| trace 中的多 Agent 事件 | ≥ 3 条 |

## 8. 验收标准

| `[PASS]` 项 | 判据 | 知识点 |
|---|---|---|
| 三个 Specialist 各自独立运行 | `len({o.role ...}) == 3` | K1, K4 |
| 子 Agent 只回传摘要 | `all(len(o.content) <= 1500)` | K5 |
| Skills 按角色命中 | `any(o.skills_loaded ...)` | K6 |
| 多 Agent 事件进入 trace | `len(events) >= 3` | K9 |

补充自检：能说出至少 3 条「不该拆」的条件（K7），能解释为什么本项目选管理者模式而非 handoff（K3）。

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「多 Agent = 更聪明」 | 官方与社区都强调单 Agent 优先；拆是为隔离与并行，不是为提升智力 |
| 「子 Agent 共享消息历史更方便」 | 那就不叫隔离，且会带回 context rot |
| 「回传越详细越好」 | 完整推理链会污染下游并挤占预算 |
| 「并行只要开线程池就行」 | 共享状态（Skill 加载、trace、Notes）都要加锁 |
| 「角色分工等于编排」 | 分工是节点内部设计；编排是 `03b` 的 Plan DAG |

**教学边界**：`ROLE_TOOLS` 是演示级白名单，生产需 `11` 的 `SecurityPolicy` + 真实鉴权；`upstream` 摘要用字符串拼接，生产可用结构化对象 + schema 校验。

---

## 10. 动手验证题
1. 若 `writer` 需要 `analyst` 的完整工具结果原文（而不只是摘要），上下文隔离还成立吗？你会改哪一层？（提示：`13` 的 JIT 按需读取，而不是把原文塞进摘要）
2. 把四个角色合并成一个 Agent，用提示词写「先采集再分析再写作再复核」，与现在相比丢了什么？（提示：输出契约、并行、最小权限、可回放轨迹）

## 10.5 工程扩展：动态 Handoff 移交、Actor-Critic 反思闭环与多角色辩论投票

除“管理者 + Plan DAG”编排模式外，Agent Forge 在多 Agent 协作层补齐了三种常见生产模式：

| 协作模式 | 代码落点 | 机制与适用场景 | CLI / API |
|---|---|---|---|
| **动态控制权移交（Handoff）** | `agent_forge/handoff.py::HandoffRuntime` | 沿 `triage -> researcher -> compliance -> editor` 动态移交控制权，支持 `input_filter` 上下文裁剪、钩子拦截与 `cycle_guard` 防环保护 | `python3 -m agent_forge --handoff`<br/>`POST /api/v1/capabilities/handoff/run` |
| **Actor-Critic 反思修正闭环** | `agent_forge/reflection.py::ReflectionLoop`, `FinancialNewsCritic` | `生成 -> 合规/质量审校 -> 自动改写` 多轮收敛：自动拦截违禁荐股/保本表述、补齐事实/推论隔离与「非投资建议」声明，达标提前终止 | `python3 -m agent_forge --reflection`<br/>`POST /api/v1/capabilities/reflection/run` |
| **多角色辩论与加权投票共识** | `agent_forge/reflection.py::MultiAgentDebate` | 机会派/风险派/宏观派/合规审查官 4 视角多轮立论反驳，输出加权计票、共识度、少数派异议留存，并赋予合规审查官 **Compliance Veto 一票否决权** | `python3 -m agent_forge --debate`<br/>`POST /api/v1/capabilities/debate/run` |

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Claude Academy · Introduction to subagents | https://anthropic.com/learn/build-with-claude | §3.1, §3.8 |
| [R-2] | Cognition《Don't Build Multi-Agents》 | https://cognition.ai/blog/dont-build-multi-agents | §3.2 |
| [R-3] | OpenAI《A practical guide to building agents》 | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf | §3.3, §3.7 |
| [R-4] | 12-Factor Agents · Micro Agents | https://github.com/humanlayer/12-factor-agents | §3.7 |
| [R-5] | Anthropic 多 Agent 研究系统工程博客 | https://www.anthropic.com/engineering | §3.1 蒸馏量级 |
| [R-6] | TradingAgents（角色形态对照） | https://github.com/TauricResearch/TradingAgents | §3.6 |

---

> 上一讲：[02 Skills](02-Skills原理及设计.md) ｜ 下一讲：[03b 任务拆解与 DAG 编排](03b-任务拆解与DAG编排.md) ｜ [索引](README.md)

---

## 工程深化：Multi-Agent 拓扑选型（Supervisor vs Swarm / Handoff vs Subagents）

| 拓扑模式 | 控制与状态流向 | 优势 | 典型陷阱 | 适用场景 |
|---|---|---|---|---|
| **Supervisor（中心编排）** | 中心调度器统一拆解、派发与汇总 | 审计、预算熔断与全局状态可控 | 每步多一跳中心路由，延迟与 Token 翻倍 | 强合规、固定多阶段审批流水线 |
| **Swarm / Handoff（去中心接力）** | Agent 间按角色直接移交会话控制权 | 跳数低、对话自然 | 缺乏全局收敛条件时易出现节点间乒乓互推 | 客服分流（接待 → 账单 → 技术支持） |
| **单 Agent + Subagents** | 主 Agent 掌握全局，只把高噪声子任务外包给独立上下文子 Agent 并回收摘要 | 防 Context Rot、无多头决策内耗 | 子 Agent 摘要过度压缩可能丢失细节 | 研发 Coding、深度调研与复杂检索（2025–2026 主流） |

**决策原则**：先确认是否真的需要「独立上下文窗口、不同工具权限或不同模型档位」；不要为了架构图美观强行拆分 Multi-Agent。
