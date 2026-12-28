# V5 · 国内外主流 Agent 框架实战对照与选型（M5）

> **模块归属**：模块七（L22–L23） ｜ **核心代码**：`frameworks/compare.py`
> **实验脚本**：`labs/v3_04_redteam_eval_frameworks.py` ｜ **CLI**：`--frameworks` / `--frameworks --json`

---

## 0. 思考题

1. 同样一套采编任务，LangGraph、OpenAI Agents SDK、Claude Agent SDK、PydanticAI、CrewAI 各自把控制流交给了代码还是模型？
2. 国内团队做选型时，什么时候该选 Dify（私有化低代码）、Coze（公有云快速验证）、Spring AI Alibaba（Java 微服务集成）或 Qwen-Agent？
3. 为什么说大模型基座趋同后，框架选型的胜负手在 Harness（状态持久化、权限隔离、可观测）和现有 IT 资产融合？
4. 什么样的简单流程坚决不要上多 Agent 框架？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 国外 5 大框架：LangGraph / OpenAI Agents SDK / Claude Agent SDK / PydanticAI / CrewAI | `frameworks/compare.py` |
| K2 | 国内 4 大平台/框架：Dify / Coze / Spring AI Alibaba / Qwen-Agent | `frameworks/compare.py` |
| K3 | 低代码平台 vs 代码原生框架的扩展边界与二开方式 | 正文 §3.2 |
| K4 | 企业级确定性选型决策树与面试标准三段式回答 | `recommend_framework()` |

---

## 2. 核心概念术语表

| 框架 / 平台 | 核心控制流哲学 | 最大优势 | 常见踩坑 / 局限 |
|---|---|---|---|
| **LangGraph** | 有状态有向循环图（StateGraph + Checkpointer） | 确定性编排 + 跨天 HITL `interrupt()` 最强 | 简单线性任务模板代码偏繁琐 |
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

- **LangGraph**：用 `StateGraph(AgentState)` 显式定义节点与条件边，编译时挂载 `PostgresSaver` 与 `interrupt_before=['publish']`，最贴近 `Agent Forge` 的 Plan DAG + SQLite Checkpointer 思想；
- **OpenAI Agents SDK**：用 `handoffs=[reviewer]` 表达角色切换，用 `output_guardrails` 拦截违规词；
- **Claude Agent SDK**：通过 `ClaudeAgentOptions(setting_sources=['project'])` 自动加载 `SKILL.md` 与 `mcp__*` 工具；
- **PydanticAI**：通过 `output_type=FlashNewsBrief` 强制每次响应落入强类型模型并自动触发校验重试；
- **Spring AI Alibaba**：通过 `ChatClient` + `SafeguardAdvisor` + `MessageChatMemoryAdvisor` 直接接入 Spring Boot / RocketMQ 微服务集群。

### 3.2 企业级选型决策树（`recommend_framework`）

```mermaid
flowchart TD
    Start["企业立项选型"] --> Q1{"主力后端是 Java 微服务体系?"}
    Q1 -- "是" --> SAA["Spring AI Alibaba (复用 Dubbo/Nacos/MQ)"]
    Q1 -- "否" --> Q2{"需要低代码可视化快速上线?"}
    Q2 -- "是" --> Q3{"需要内网私有化/数据不出域?"}
    Q3 -- "是" --> Dify["Dify (开源私有化 + Plugin 二开)"]
    Q3 -- "否" --> Coze["Coze (极速多端验证)"]
    Q2 -- "否 (纯代码)" --> Q4{"需要强控制流 + 持久化 HITL?"}
    Q4 -- "是" --> LG["LangGraph"]
    Q4 -- "否" --> Q5{"核心诉求?"}
    Q5 -- "强类型 API 集成" --> PAI["PydanticAI"]
    Q5 -- "轻量 Handoff/多角色" --> OAI["OpenAI Agents SDK / CrewAI"]
```

---

## 4. 真实代码落点

- `frameworks/compare.py`：`FRAMEWORKS`（10 套完整对比与代码片段）、`recommend_framework()`、`demo_frameworks_report()`

---

## 5. 动手实验与验收

```powershell
python3 -m agent_forge --frameworks --json
python3 labs/v3_04_redteam_eval_frameworks.py
```

---

## 6. 常见误区与生产边界

1. **误区**：迷信单一框架“一把梭”，或为了炫技用多 Agent 框架写一个本来 3 步 `if/else` 就能跑完的表单流水线。
2. **核心洞察**：大模型基座能力日益趋同，**真正决定企业落地成败的是 Harness（驾驭层）**——状态持久化、权限隔离、可观测性、评估门禁与既有 IT 资产融合能力。

---

## 7. 面试高频考点与追问反杀

1. **Q：为什么选 LangGraph 而不是传统 LangChain Chain，或者为什么用 Dify 而不全手写？**
   - **答题要点**：
     - **Chain vs LangGraph**：Chain 适合无环线性流水线，一旦遇到 ReAct 循环、失败重规划、多天挂起的 HITL 审批，必须用有状态图（StateGraph + Checkpointer）。
     - **Dify vs 纯手写**：前台知识库与快速孵化用 Dify 降本提效，通过 Custom Plugin / Service API 接入；核心高并发、强事务、深嵌入内部 ERP/风控链路则用代码框架（LangGraph / Spring AI Alibaba）掌控每一行控制流。
2. **Q：如果公司同时有 Python AI 团队和 Java 核心交易/业务团队，怎么协同？**
   - **答题要点**：Java 核心资产封装为 **MCP Server (Streamable HTTP + OAuth 2.1)** 或 **A2A Agent 节点**，Python 侧推理编排通过标准协议安全调用，彻底避免跨语言硬耦合。

---

## 8. 参考与链接引用

- `[R-1]` LangGraph / OpenAI Agents SDK / Claude Agent SDK / PydanticAI / CrewAI / Dify / Spring AI Alibaba 官方文档（对比摘要与代码模板已内嵌正文）
