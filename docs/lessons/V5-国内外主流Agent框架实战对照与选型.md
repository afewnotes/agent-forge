# V5 · 国内外主流 Agent 框架实战对照与选型（M5）

> **模块归属**：模块七（L22–L23） ｜ **核心代码**：`frameworks/compare.py`
> **实验脚本**：`labs/v3_04_redteam_eval_frameworks.py` ｜ **CLI**：`--frameworks` / `--frameworks --json`

---

## 0. 思考题

1. 同样一套采编任务，LangGraph、OpenAI Agents SDK、Claude Agent SDK、PydanticAI、CrewAI 各自把控制流交给了代码还是模型？
2. **LangGraph 底层的 Pregel BSP（Superstep）模型**如何执行并行节点、归并 Channel/Reducer、以及在 `interrupt()` 恢复时处理副作用幂等性？
3. **LangChain v1.0** 为什么废弃 `AgentExecutor`、推出基于 LangGraph 运行时的 `create_agent` + **Agent Middleware**？LCEL 在新架构中退回到什么定位？
4. 国内团队做选型时，什么时候该选 Dify（私有化低代码）、Coze（公有云快速验证）、Spring AI Alibaba（Java 微服务集成）或 Qwen-Agent？
5. 为什么说大模型基座趋同后，框架选型的胜负手在 Harness（状态持久化、权限隔离、可观测）和现有 IT 资产融合？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 国外 5 大框架：LangGraph / OpenAI Agents SDK / Claude Agent SDK / PydanticAI / CrewAI | `frameworks/compare.py` |
| K2 | 国内 4 大平台/框架：Dify / Coze / Spring AI Alibaba / Qwen-Agent | `frameworks/compare.py` |
| K3 | LangGraph Pregel BSP 执行循环：Superstep 三阶段、Channel/Reducer、`Send`/`Command` | 正文 §3.2 + `labs/v3_04_redteam_eval_frameworks.py` |
| K4 | LangGraph 持久化与 HITL：Checkpointer Durability（`sync`/`async`/`exit`）、`interrupt()` 铁律与 Time Travel | 正文 §3.2.3 + `labs/v3_04_redteam_eval_frameworks.py` |
| K5 | LangChain v1.0 执行架构：`create_agent` + Node/Wrap Middleware vs 旧版 `AgentExecutor` / LCEL | 正文 §3.3 + `labs/v3_04_redteam_eval_frameworks.py` |
| K6 | 企业级三层标准栈、Graph API vs Functional API 与混合双轨选型决策树 | 正文 §3.4 + `recommend_framework()` |

---

## 2. 核心概念术语表

| 框架 / 平台 | 核心控制流哲学 | 最大优势 | 常见踩坑 / 局限 |
|---|---|---|---|
| **LangGraph** | 有状态有向循环图（Pregel BSP + StateGraph/Functional API + Checkpointer） | 确定性编排 + 跨天 HITL `interrupt()` + Time Travel 最强 | 简单线性任务模板代码偏繁琐，需理解 Reducer 与重入幂等 |
| **LangChain v1.0 (`create_agent`)** | 基于 LangGraph 运行时的标准化 ReAct 循环 + 可插拔 Middleware | 原生继承持久化/流式/HITL，Middleware 解耦护栏/脱敏/摘要 | 旧版 `AgentExecutor` 已迁入 `langchain-classic`，需迁移 |
| **OpenAI Agents SDK** | 轻量 Agent Loop + Handoffs + Guardrails | 极简 DX、Tracing 开箱即用 | 生态深度绑定 OpenAI API 语义 |
| **Claude Agent SDK** | 工程化 Harness + Subagents + Skills + 文件沙箱 | 长程代码/工具任务执行极强，MCP 一等公民 | 强绑定 Anthropic 能力与工具模式 |
| **PydanticAI** | 类型安全 + 依赖注入 `RunContext` + 强校验 | Python 后端工程友好，Schema 修复丝滑 | 内置多 Agent 复杂拓扑较少 |
| **CrewAI** | 角色拟人团队（Role/Goal/Backstory） | 内容/调研协作原型搭建极快 | 黑盒感强，Agent 间容易无限扯皮 |
| **Dify** | 开源 LLMOps + 可视化 Workflow + 内置 RAG | 支持 Docker 私有化，产品与研发协同快 | 超复杂异步状态机维护难，需写 Plugin |
| **Coze（扣子）** | 零/低代码 Bot + 丰富插件 + 多端一键发布 | 运营/产品极速验证，微信/飞书接入零成本 | 公有云主导，金融内网私有化深度定制受限 |
| **Spring AI Alibaba** | Java 企业级生态（Graph + Advisor + Dubbo/Nacos/MQ） | 无缝复用大厂现有 Java ERP/CRM/权限/MQ | Python 算法生态需经 MCP/HTTP 桥接 |
| **Qwen-Agent** | Python 代码原生 + 深度适配 Qwen & Code Interpreter | 通义系长文档 RAG 与函数调用适配极佳 | 通用跨厂商抽象生态不如 LangGraph |

---

## 3. 深入原理与选型决策

### 3.1 同题代码实现对照（Agent Forge 采编任务）
> **【R-1｜2026 主流框架工程共识】** 所有框架底层本质都是 **Loop + State + Tool Dispatch + Persistence**，差异只在于把哪一层抽象掉、把控制流交给代码还是模型。

- **LangGraph**：用 `StateGraph(AgentState)` 显式定义节点与条件边，编译时挂载 `PostgresSaver` 与 `interrupt()`，最贴近 `Agent Forge` 的 Plan DAG + SQLite Checkpointer 思想；
- **LangChain v1.0**：用 `create_agent(model, tools, middleware=[PIIMiddleware(), HumanInTheLoopMiddleware()])` 在 LangGraph Pregel 运行时上声明式装配标准工具循环与企业护栏；
- **OpenAI Agents SDK**：用 `handoffs=[reviewer]` 表达角色切换，用 `output_guardrails` 拦截违规词；
- **Claude Agent SDK**：通过 `ClaudeAgentOptions(setting_sources=['project'])` 自动加载 `SKILL.md` 与 `mcp__*` 工具；
- **PydanticAI**：通过 `output_type=FlashNewsBrief` 强制每次响应落入强类型模型并自动触发校验重试；
- **Spring AI Alibaba**：通过 `ChatClient` + `SafeguardAdvisor` + `MessageChatMemoryAdvisor` 直接接入 Spring Boot / RocketMQ 微服务集群。

---

### 3.2 LangGraph 内部状态机与 Pregel 执行循环深度剖析

#### 3.2.1 Pregel BSP 模型与 Superstep（超步）三阶段
`StateGraph.compile()` 返回的 `CompiledGraph` 与 Functional API 的 `@entrypoint` 底层都运行在 **Pregel** 运行时之上（源自 Google Pregel / 批量同步并行 BSP 模型）。整个图以离散的 **Superstep（超步）** 推进，每个超步严格包含三个阶段：

```mermaid
flowchart LR
    subgraph Superstep["单个 Superstep（超步）"]
        direction LR
        P["1. Plan 阶段\n选出订阅了上一步已更新 Channel 的活跃节点"] --> E["2. Execution 阶段\n并行执行所有活跃节点\n（步内写入对同级节点不可见）"]
        E --> U["3. Update 阶段\n按 Reducer 原子归并写入到 Channel\n并按 Durability 落盘 Checkpoint"]
    end
    U -- "仍有活跃节点 / 在途消息\n且未超 recursion_limit" --> P
    U -- "无活跃节点且无在途消息" --> Done["图执行终止 (END)"]
    U -- "超过 recursion_limit" --> Err["GraphRecursionError"]
```

- **步内隔离（Snapshot Isolation）**：在 Execution 阶段并行运行的多个节点（例如并发检索新闻与行情的 Worker），彼此**看不到对方在本超步内的写入**，直到 Update 屏障统一归并后才在下一超步可见。
- **有界终止**：每轮超步消耗 1 次 `recursion_limit` 计数，避免死循环烧穿 Token 预算。

#### 3.2.2 Channel、纯函数 Reducer 与动态控制流（`Send` / `Command`）
LangGraph 的 State 本质是一组命名 **Channel（通道）**，节点输出的是对通道的增量写入：

| 原语 / 类型 | 作用与语义 | 生产注意事项 |
|---|---|---|
| **`LastValue`（默认 Channel）** | 单值覆盖（Last-Write-Wins） | 同一超步内若有两个并行节点同时写入无 Reducer 的 `LastValue` 字段，会直接抛 `InvalidUpdateError` |
| **`Topic` / `BinaryOperatorAggregate`** | Pub/Sub 发布订阅（可选去重/跨步累积）或二元聚合 | 适合事件广播、并行结果汇总 |
| **纯函数 Reducer（`Annotated[T, fn]`）** | 定义 `(current_state, new_writes) -> merged` 归并规则 | **必须无副作用且不原地修改**（禁 `uuid4()`/`datetime.now()`），因为 LangGraph 存储每步原始写入并在回放/读取时重算 |
| **`add_messages` vs `operator.add`** | `add_messages` 按消息 ID 做 Upsert/Replace/Delete；`operator.add` 仅追加 | 对话历史与 HITL 修改消息**必用 `add_messages`**；需清空或强制重置带 Reducer 字段时使用 `Overwrite(value)` |
| **`Send(node, partial_state)`** | 运行期动态扇出（Map-Reduce） | 在条件边中返回 `list[Send]`，为动态数量的子任务分别派发独立状态切片 |
| **`Command(update=..., goto=..., resume=...)`** | 原子化「更新状态 + 路由跳转」 | 支持多 Agent Handoff、子图向父图跳转（`graph=Command.PARENT`）以及恢复中断节点 |

#### 3.2.3 Checkpointer Durability 模式、`interrupt()` 铁律与 Time Travel
在企业生产环境中，状态持久化（`PostgresSaver` 管线程内 Checkpoint，`Store` 管跨线程长期记忆）与人工审批（`interrupt()`）是 LangGraph 最核心的壁垒，也是踩坑重灾区：

1. **Durability 三档持久化策略（`durability="sync" | "async" | "exit"`，默认 `"async"`）**：
   - **`"sync"`（推荐用于 HITL、交易与强一致链路）**：每个 Superstep 结束后**同步落盘**再推进下一步。实测在 Postgres/SQLite 上每步仅增加约 **1.5–1.8 ms** 开销，相比 LLM 秒级延迟几乎可忽略，却能保证任意时刻崩溃零丢步。
   - **`"async"`（默认）**：后台异步落盘同时启动下一步；若连续多个轻量纯代码节点快速执行期间进程被杀，可能丢失多步甚至初始状态。
   - **`"exit"`**：仅在图正常结束、抛异常或触发 `interrupt()` 时落盘。**致命坑**：若中途进程强杀（OOM / SIGKILL），数据库留下 **0 个 Checkpoint**，后续用 `invoke(None, config)` 续跑会直接抛 `EmptyInputError: Received no input for __start__`，调用方必须自行持久化原始输入。
2. **`interrupt()` 生产四铁律**：
   - **禁止 `try/except` 包裹 `interrupt()`**：其底层通过抛出专用控制异常挂起执行，被裸 `except Exception` 吞掉会导致审批门失效。
   - **禁止非确定性动态重排**：同一节点内多次 `interrupt()` 的调用顺序在恢复时按索引匹配，不可用随机或运行期变化条件跳过；多分支审批应拆分为条件边 + 独立节点。
   - **Payload 必须 JSON 可序列化**：审批上下文需落盘至 Checkpointer，严禁塞入数据库连接、协程或不可序列化对象。
   - **重入幂等铁律（最容易踩坑）**：Checkpoint 保存在 **Superstep 边界**，而非 `interrupt()` 那一行代码。当人工审批通过并执行 `Command(resume=...)` 时，LangGraph 会**从该节点函数第一行重新执行**直到命中 `interrupt()` 取回审批值。因此 `interrupt()` 之前绝不能直接放非幂等外部副作用（扣款、发邮件、写库），必须拆到前置节点或包裹进 `@task` 并带 `Idempotency-Key`。
3. **Time Travel（时间旅行）与部署命名**：
   - 线上排障或分叉试错：`get_state_history(config)` 枚举历史 Checkpoint → 选中目标 `checkpoint_id` → `update_state()` 修正状态 → `invoke(None, config)` 从该快照分叉重放。
   - 原 LangGraph Platform / LangGraph Cloud 已于 2025 年 10 月正式更名为 **LangSmith Deployment**。

#### 3.2.4 Graph API（`StateGraph`）vs Functional API（`@entrypoint` / `@task`）
两者共用同一套 Pregel 运行时与 Checkpointer，甚至可以在同一应用中混合调用：

| 维度 | Graph API (`StateGraph`) | Functional API (`@entrypoint` + `@task`) |
|---|---|---|
| **控制流写法** | 显式声明节点、边、条件边与共享 `TypedDict`/`Pydantic` State | 原生 Python 控制流（`if` / `for` / `while`）+ `previous` 参数与 `entrypoint.final()` |
| **持久化粒度** | 每个 Superstep 边界自动落盘 | 入口边界 + `@task` 结果缓存持久化 |
| **可视化与 Time Travel** | 原生支持完整拓扑可视化与细粒度逐超步分叉 | 样板代码极少，但无声明式图拓扑可视化 |
| **企业适用场景** | 多 Agent 协作、复杂审批流、需要审计状态迁移图的核心链路 | 已有成熟 Python 业务逻辑，希望最小改造成本接入 Durable Execution 与 HITL |

---

### 3.3 LangChain v1.0（2025.10 GA）执行循环演进：`create_agent` + Middleware

2025 年 10 月发布的 **LangChain v1.0** 彻底重构了旧版 Agent 执行层，解决了早期 `AgentExecutor` 黑盒难控与双轨分裂的问题：

- **旧版归档**：`AgentExecutor` 与 `langgraph.prebuilt.create_react_agent` 已从 `langchain.agents` 移除，归档至 `langchain-classic`（仅做兼容维护）。
- **新标准 `langchain.agents.create_agent`**：直接构建在 **LangGraph Pregel 运行时**之上，默认使用原生 Tool Calling、**主循环内嵌结构化输出**（无需在循环结束后再多花一次 LLM 调用做格式转换）与 **Standard Content Blocks**，开箱继承 Checkpointer 持久化、流式输出、HITL 与 Time Travel。
- **LCEL / `Runnable` 的新边界**：保留用于简单无环线性链与数据管道转换；一旦涉及循环、条件重试、持久化或人工审批，一律使用 `create_agent` 或底层 LangGraph。
- **Agent Middleware（可组合驾驭层）**：在不手写整张状态图的前提下，通过两类标准钩子精细接管执行循环：

```mermaid
flowchart LR
    In["用户输入"] --> BA["@before_agent\n(鉴权/初始化)"]
    BA --> BM["@before_model\n(PII脱敏/上下文摘要)"]
    BM --> WM["@wrap_model_call\n(重试/降级/缓存/动态裁剪工具)"]
    WM --> AM["@after_model\n(输出护栏/审计打标)"]
    AM -- "需要调工具" --> WT["@wrap_tool_call\n(权限拦截/HITL审批/超时重试)"]
    WT --> BM
    AM -- "最终回复" --> AA["@after_agent\n(账单落库/指标上报)"]
```

- **Node-style 钩子**（`@before_agent`、`@before_model`、`@after_model`、`@after_agent`）：返回状态增量字典，经 Reducer 合并进 State。
- **Wrap-style 钩子**（`@wrap_model_call`、`@wrap_tool_call`）：包裹实际调用并掌控控制流（短路缓存、模型 Fallback、动态修改工具列表），可返回 `ExtendedModelResponse` 或 `Command`。
- **官方内置企业中间件**：`PIIMiddleware`（敏感信息脱敏）、`SummarizationMiddleware`（长对话自动压缩）、`HumanInTheLoopMiddleware`（高危工具审批挂起）、`ShellToolMiddleware`（受控命令执行）。

---

### 3.4 企业级三层架构与主流场景选型落地

#### 3.4.1 企业级三层标准技术栈
1. **模型与能力编排层**：LangChain OSS（`create_agent` + Middleware + `langchain-mcp-adapters`）或 PydanticAI / OpenAI Agents SDK，负责统一模型抽象、工具契约与护栏。
2. **有状态运行时层**：LangGraph（Pregel + `PostgresSaver` 线程持久化 + `Store` 跨线程记忆），负责确定性状态机、并行扇出、崩溃恢复与跨天 HITL。
3. **可观测与交付层**：LangSmith（全链路 Tracing / 黄金集 Eval / LangSmith Deployment）或企业自建 OpenTelemetry + K8s 部署。

#### 3.4.2 主流业务场景落地对照

| 企业场景 | 推荐方案 | 关键工程配置 |
|---|---|---|
| **简单文档抽取 / 翻译 / 固定流水线** | 纯 Python / LCEL `Runnable` | 坚决不上多 Agent 框架，降低延迟与调试复杂度 |
| **标准客服 / 内部问答 / 带合规护栏的单 Agent** | LangChain v1.0 `create_agent` + Middleware | 装配 `PIIMiddleware` + `SummarizationMiddleware` + `HumanInTheLoopMiddleware` |
| **金融风控 / 采购审批 / 长周期多 Agent 编排** | LangGraph `StateGraph` + `PostgresSaver` | `durability="sync"` + `add_messages` + `interrupt()` 前置幂等拆分 + Time Travel |
| **存量 Python 业务系统加断点续传与审批** | LangGraph Functional API (`@entrypoint`/`@task`) | 保留原生 Python 逻辑，外部 API 副作用包进 `@task` 避免重放重复执行 |
| **Java 微服务体系 / 业务部门快速低代码孵化** | 混合双轨：Spring AI Alibaba / Dify + MCP / A2A | 业务原型用 Dify 孵化，核心交易与权限封装为 MCP Server 供 Python/Java 共享 |

#### 3.4.3 企业级选型决策树（`recommend_framework`）

```mermaid
flowchart TD
    Start["企业立项选型"] --> Q1{"主力后端是 Java 微服务体系?"}
    Q1 -- "是" --> SAA["Spring AI Alibaba (复用 Dubbo/Nacos/MQ)"]
    Q1 -- "否" --> Q2{"需要低代码可视化快速上线?"}
    Q2 -- "是" --> Q3{"需要内网私有化/数据不出域?"}
    Q3 -- "是" --> Dify["Dify (开源私有化 + Plugin 二开)"]
    Q3 -- "否" --> Coze["Coze (极速多端验证)"]
    Q2 -- "否 (纯代码)" --> Q4{"需要复杂状态机 / 跨天 HITL / 动态扇出?"}
    Q4 -- "是" --> LG["LangGraph (StateGraph / Functional API)"]
    Q4 -- "否" --> Q5{"核心诉求?"}
    Q5 -- "标准单Agent + 可插拔合规中间件" --> LC1["LangChain v1.0 create_agent + Middleware"]
    Q5 -- "强类型 API 集成" --> PAI["PydanticAI"]
    Q5 -- "轻量 Handoff/多角色" --> OAI["OpenAI Agents SDK / CrewAI"]
```

---

## 4. 真实代码落点

- `frameworks/compare.py`：`FRAMEWORKS`（10 套完整对比与代码片段）、`recommend_framework()`、`demo_frameworks_report()`
- `labs/v3_04_redteam_eval_frameworks.py`：`run_pregel_state_machine_lab()`（零依赖复现 Pregel Superstep 三阶段、`LastValue` 并行冲突 vs `add_messages`/`Overwrite`、`interrupt()` 重入幂等、`sync` vs `exit` 崩溃恢复、以及 `create_agent` Middleware 管线）

---

## 5. 动手实验与验收

```powershell
python3 -m agent_forge --frameworks --json
python3 labs/v3_04_redteam_eval_frameworks.py
```

---

## 6. 常见误区与生产边界

1. **误区一（过度编排）**：迷信单一框架“一把梭”，或为了炫技用多 Agent 框架写一个本来 3 步 `if/else` 就能跑完的表单流水线。
2. **误区二（把 `interrupt()` 当成普通阻塞 `input()`）**：在 `interrupt()` 前直接写扣款/发信逻辑，结果人工审批恢复时节点从头重跑导致双重扣款。
3. **误区三（非纯函数 Reducer 与默认 `async` 持久化盲信）**：在 Reducer 里调用 `datetime.now()`/`uuid4()` 破坏回放一致性，或在强一致金融审批中未显式切 `durability="sync"`。
4. **核心洞察**：大模型基座能力日益趋同，**真正决定企业落地成败的是 Harness（驾驭层）**——状态持久化、权限隔离、可观测性、评估门禁与既有 IT 资产融合能力。领域逻辑与工具契约应与编排引擎解耦，把框架限定在薄适配层。

---

## 7. 面试高频考点

1. **Q：LangGraph 的 Pregel Superstep 是怎么执行的？并行节点同时写同一个 State 字段会发生什么？**
   - **答题要点**：按 **Plan → Execution → Update** 三个阶段以超步推进；Execution 阶段并行节点互相隔离（看不到同超步写入），Update 阶段由纯函数 Reducer 归并。若字段是默认 `LastValue` 且无 Reducer，并行同时写入会直接抛 `InvalidUpdateError`；消息列表应用 ID 驱动的 `add_messages`，重置用 `Overwrite`。
2. **Q：LangGraph 中 `interrupt()` 恢复时为什么会重复执行前面的代码？生产环境怎么防重复扣款？**
   - **答题要点**：Checkpoint 落在 Superstep 边界，`Command(resume=...)` 恢复时会从节点函数开头重跑直到命中 `interrupt()`。防重复策略：① 将外部副作用拆到前置独立节点（已完成超步不再重跑）；② 或包进 `@task` 走结果缓存；③ 外部调用一律带稳定 `Idempotency-Key`；④ 严禁 `try/except` 包裹 `interrupt()`，且审批链路显式配置 `durability="sync"`。
3. **Q：LangChain v1.0 为什么移除了 `AgentExecutor`？新版 `create_agent` + Middleware 和直接用 LangGraph 怎么选？**
   - **答题要点**：旧版 `AgentExecutor` 是黑盒循环、缺乏持久化与 HITL；v1.0 将其迁入 `langchain-classic`，新版 `create_agent` 直接跑在 LangGraph Pregel 上，通过 `@before_model`/`@wrap_model_call` 等 Middleware 注入脱敏、摘要、审批与重试。标准单 Agent + 护栏优先用 `create_agent` + Middleware 降样板代码；涉及多分支状态机、动态 Map-Reduce（`Send`）或跨子图跳转（`Command`）时下沉到 LangGraph `StateGraph`。
4. **Q：如果公司同时有 Python AI 团队和 Java 核心交易/业务团队，怎么协同？**
   - **答题要点**：Java 核心资产封装为 **MCP Server (Streamable HTTP + OAuth 2.1)** 或 **A2A Agent 节点**，Python 侧推理编排通过标准协议安全调用；前台知识库可用 Dify 孵化，核心主链路用 LangGraph 或 Spring AI Alibaba 自研，彻底避免跨语言硬耦合。

---

## 8. 参考与链接引用

- `[R-1]` LangGraph 官方文档：Pregel Runtime (`docs.langchain.com/oss/python/langgraph/pregel`)、Graph API、Checkpointers / Durability 与 Interrupts
- `[R-2]` LangChain v1.0 发布说明与 Middleware 指南 (`docs.langchain.com/oss/python/releases/langchain-v1`、`docs.langchain.com/oss/python/langchain/middleware/custom`)
- `[R-3]` OpenAI Agents SDK / Claude Agent SDK / PydanticAI / CrewAI / Dify / Spring AI Alibaba 官方文档
