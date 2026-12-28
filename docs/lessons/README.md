# 架构演进手册 · 索引与阅读规范（Agent Forge · L1 → L5 · 27 份）

> **Agent Forge 分层架构体系（L1 → L5 五层演进）**：按 **L1 LLM 基础 → L2 AI 应用开发 → L3 Agent 工程 → L4 生产工程化 → L5 产品与业务落地** 组织全部 **27 份架构手册** + 互动网页工作台 `tutorial.html` + 渐进演进分支 `learn/v5-step-by-step`。
> 贯穿系统：**Agent Forge**（企业级 AI Agent 编排与运营平台参考实现，默认以「财经资讯研究 + 多渠道分发」为端到端业务样板，突出 **单 Agent `AgentLoop` → 多 Agent `Orchestrator` + `SpecialistAgent` + 强类型 `AgentPacket`** 与 **自研 DAG ↔ LangGraph 双引擎** 演进）。

---

## 0. L1 → L5 分层导航（含主链路外独立 Labs 映射）

| 层级 | 定位 | 包含讲义 | 对应实验脚本 (`labs/`) 与 CLI |
|---|---|---|---|
| **L1 LLM 基础** | 模型接入、消息/Token/成本、前缀缓存、上下文压缩、微调与推理策略 | `00`, `01`, `S1`, `S2`, `S3` | 主线：`labs/stage01_concepts.py`；**主链路外独立专题**：`labs/topic_cache_tokens.py`（`--cache`/`--compress`）、`labs/topic_model_adaptation.py`（`--finetune`/`--reasoning`） |
| **L2 AI 应用开发** | Prompt 门禁、结构化输出、Tool Calling、标准 RSS/REST 新闻源、RAG/图谱与记忆 | `05`, `06`, `07`, `09`, `13`, `V2` | `stage05_prompt_quality.py`, `stage06_tool_use.py`, `stage07_rag_knowledge.py`, `stage09_memory.py`, `stage13_context_engineering.py`, `v3_02_agentic_rag_memory.py`（`--sources`/`--structured`/`--agentic-rag`/`--memory-evolve`） |
| **L3 Agent 工程** | ReAct 循环、Skills 渐进披露、**单→多 Agent（`AgentPacket` 数据流）**、Plan DAG、MCP/A2A 协议 | `08`, `02`, `12`, `03a`, `03b`, `10`, `11`, `V3` | `stage08_agent_loop.py`, `stage02_skills.py`, `stage12_workflow_patterns.py`, `stage03a_subagents.py`, `stage03b_planning_orchestration.py`, `stage10_mcp_basics.py`, `stage11_security_mcp_advanced.py`；演进对照：`--single-vs-multi`；**独立协议实验**：`v3_03_mcp_http_a2a.py`（`--mcp-http`/`--a2a`） |
| **L4 生产工程化** | AI 网关限流路由、AG-UI SSE、AST 沙箱、成本护栏、**Langfuse 统一观测**、HITL 审批、红队与 Ragas | `V1`, `04`, `14`, `15`, `V4` | `v3_01_gateway_streaming_sandbox.py`, `stage04_cost_control.py`, `stage14_evals_observability.py`, `stage15_hitl.py`；**主链路外独立实验**：`v3_04_redteam_eval_frameworks.py`（`--redteam`/`--eval-v3`/`--multimodal`） |
| **L5 产品与业务落地** | 企业财经新闻研究 + **标准 REST 多渠道分发** + 13 面板运营管理台（含 RBAC 权限隔离 & 个性化记忆）、9 大主流框架选型与面试实战 | `16`, `V5`, `V6` | `stage16_enterprise.py`（`--draft-push`/`--serve`）；**主链路外独立对照**：`v3_04_redteam_eval_frameworks.py`（`--frameworks`）；权限与记忆规划见 `../07-用户权限隔离与个性化记忆演进规划.md` |

---

## 1. 讲义清单（27 份：1 预备课 + 17 主线讲 + 3 专题 + 6 进阶与面试）

| # | 讲义 | 官方课程 | 实验脚本 | 核心代码 | 难度 |
|---|---|---|---|---|---|
| **00** | [LLM 基础原理与模型接入](00-LLM基础原理与模型接入.md) | Claude Platform 101 前置 / 两家 API 官方文档 | `labs/stage01_concepts.py` | `config.py`, `llm.py` | ★★☆☆☆ |
| 01 | [概念与最小闭环](01-概念与最小闭环.md) | Claude Platform 101 | `labs/stage01_concepts.py` | `types.py`, `llm.py`, `context.py` | ★☆☆☆☆ |
| 02 | [Skills 原理及设计](02-Skills原理及设计.md) | Introduction to agent skills (6 课) | `labs/stage02_skills.py` | `skills.py`, `skills/*/SKILL.md` | ★★★★☆ |
| 03a | [Subagents：角色分工与上下文隔离](03a-Subagents角色分工与上下文隔离.md) | Introduction to subagents (4 课) | `labs/stage03a_subagents.py` | `agents.py`, `context.py` | ★★★★☆ |
| 03b | [任务拆解与 DAG 编排](03b-任务拆解与DAG编排.md) | 同上「拆解 + 确定性编排」 | `labs/stage03b_planning_orchestration.py` | `planner.py`, `orchestrator.py` | ★★★★★ |
| 04 | [成本控制与模型分层](04-成本控制与模型分层.md) | Choosing the right effort level | `labs/stage04_cost_control.py` | `costing.py`, `orchestrator.py::BudgetGuard` | ★★★☆☆ |
| 05 | [提示词质量评估与回归门禁](05-提示词质量评估与回归门禁.md) | Building with the Claude API · prompting | `labs/stage05_prompt_quality.py` | `prompting.py` | ★★★☆☆ |
| 06 | [工具调用与结构化输出](06-工具调用与结构化输出.md) | Building with the Claude API · tool use | `labs/stage06_tool_use.py` | `tools.py`, `guardrails.py` | ★★☆☆☆ |
| 07 | [企业知识库 / RAG / 向量库 / 图谱](07-企业知识库RAG向量库与知识图谱.md) | Building with the Claude API · RAG | `labs/stage07_rag_knowledge.py` | `knowledge.py`, `rag.py`, `vectorstore.py`, `kg.py` | ★★★★★ |
| 08 | [手写 Agent Loop](08-手写Agent-Loop.md) | Build a tool-using agent / Agent SDK | `labs/stage08_agent_loop.py` | `loop.py`, `types.py` | ★★☆☆☆ |
| 09 | [记忆系统](09-记忆系统.md) | Building with the Claude API · agents (memory) | `labs/stage09_memory.py` | `memory.py`, `types.py::RunState` | ★★★★☆ |
| 10 | [MCP 基础](10-MCP基础.md) | Introduction to MCP (10 课) | `labs/stage10_mcp_basics.py` | `mcp/server.py`, `mcp/client.py` | ★★★★☆ |
| 11 | [MCP 进阶与安全治理](11-MCP进阶与安全治理.md) | MCP: Advanced Topics (11 课) | `labs/stage11_security_mcp_advanced.py` | `security.py`, `mcp/*` | ★★★★☆ |
| 12 | [Workflow 五模式与 Agent 判据](12-Workflow五模式与Agent判据.md) | Building effective agents | `labs/stage12_workflow_patterns.py` | `workflows.py`, `loop.py` | ★★★☆☆ |
| 13 | [上下文工程](13-上下文工程.md) | Effective context engineering | `labs/stage13_context_engineering.py` | `context.py`, `config.py` | ★★★★☆ |
| 14 | [评估、链路追踪与可视化](14-评估链路追踪与可视化.md) | Building evaluations + HF Bonus 2 | `labs/stage14_evals_observability.py` | `observability.py`, `evals.py`, `integrations.py`, `ui/` | ★★★★★ |
| 15 | [人机交互 HITL](15-人机交互HITL.md) | Building effective agents(checkpoint) + OpenAI HITL | `labs/stage15_hitl.py` | `hitl.py`, `memory.py`, `web.py` | ★★★★★ |
| 16 | [企业级整合](16-企业级整合.md) | Production patterns / Managed Agents | `labs/stage16_enterprise.py` | `app.py`, `__main__.py`, `web.py` | ★★★★★ |

> 每份主线讲义的文件名与 `labs/stage*.py` 编号一一对应；`03a`/`03b` 是同一官方课程的两次课（角色分工 → 拆解编排）。

### 2.1 专题讲义（v2.3 新增，不计入 17 个 Stage）

主线按官方课程顺序走完后，专题补上「工程上一定会遇到、但官方课程线没有单独成课」的四个主题。三份专题都沿用同样的 11 节结构与自包含规范，各自带一个可运行实验脚本与一条 CLI 命令。

| # | 讲义 | 主题 | 实验脚本 | 核心代码 | CLI |
|---|---|---|---|---|---|
| **S1** | [缓存 / Token 节省 / 上下文压缩](S1-缓存Token节省与上下文压缩.md) | prompt caching 与 KV cache、四层缓存、完整 token 口径、8 条节省策略、五级压缩流水线与关键事实接地检查 | `labs/topic_cache_tokens.py` | `caching.py`, `compress.py`, `llm.py` observer, `app.py` 报告接入 | `--cache` / `--compress` |
| **S2** | [大模型微调与数据飞轮](S2-大模型微调与数据飞轮.md) | SFT 三元组、质量门禁与确定性切分、LoRA/QLoRA 参数与显存、训练成本、A/B 回归门禁、数据飞轮 | `labs/topic_model_adaptation.py` | `finetune.py` | `--finetune` |
| **S3** | [Few-shot 与 CoT 推理策略](S3-FewShot与CoT推理策略.md) | zero-shot / few-shot / CoT / few-shot+CoT / self-consistency 五策略、完整 token 对照、缓存联动、隐藏思维链安全边界 | `labs/topic_model_adaptation.py` | `reasoning.py` | `--reasoning` |

### 2.2 v3.0 企业级进阶、主流框架与面试实战（6 份 `V1–V6`）

| # | 讲义 | 主题 | 实验脚本 | 核心代码 | CLI |
|---|---|---|---|---|---|
| **V1** | [AI 网关、AG-UI 流式与代码沙箱](V1-AI网关流式AGUI与代码沙箱.md) | 令牌桶限流/租户配额/分层路由、AG-UI SSE、AST+`python -I` 沙箱、Schema 修复环 | `labs/v3_01_gateway_streaming_sandbox.py` | `gateway.py`, `streaming.py`, `sandbox.py`, `structured.py` | `--gateway` / `--stream` / `--sandbox` / `--structured` |
| **V2** | [Agentic RAG 与可演化记忆](V2-AgenticRAG可演化记忆与增量索引.md) | 增量分层索引、Cross-Encoder 精排、自纠错拒答、冲突时序链与 TTL/Reflexion | `labs/v3_02_agentic_rag_memory.py` | `rag.py`, `memory.py` | `--agentic-rag` / `--memory-evolve` |
| **V3** | [MCP Streamable HTTP 与 A2A 协议](V3-MCP流式HTTP与A2A跨节点协议.md) | `POST/GET/DELETE /mcp` + Session + OAuth 2.1、A2A Agent Card 与跨节点委派 | `labs/v3_03_mcp_http_a2a.py` | `mcp/http_server.py`, `a2a.py`, `AGENTS.md` | `--mcp-http` / `--a2a` |
| **V4** | [OWASP 红队、Ragas 评估与多模态 Voice](V4-OWASP红队Ragas评估与多模态Voice.md) | OWASP Agentic ASI01–10 红队、Ragas 四维、Judge 偏置校准、Canary 灰度、多模态/Voice | `labs/v3_04_redteam_eval_frameworks.py` | `redteam.py`, `evals.py`, `multimodal.py` | `--redteam` / `--eval-v3` / `--multimodal` |
| **V5** | [国内外主流 Agent 框架实战对照与选型](V5-国内外主流Agent框架实战对照与选型.md) | LangGraph / OpenAI SDK / Claude SDK / PydanticAI / CrewAI / Dify / Coze / Spring AI Alibaba / Qwen-Agent | `labs/v3_04_redteam_eval_frameworks.py` | `frameworks/compare.py` | `--frameworks` |
| **V6** | [企业级系统设计与 AI Agent 面试实战手册](V6-企业级系统设计与AI-Agent面试实战手册.md) | 30+ 高频真题（含追问反杀）+ 4 套大厂白板系统设计（客服/Agent Forge/Coding/Text-to-SQL） | — | 全仓综合 + 网页面试闪卡 | — |

### 2.3 配套互动网页工作台 `tutorial.html` (v3.0)

直接用浏览器打开 `docs/lessons/tutorial.html`（**单文件、零依赖、离线可用**，内嵌全部 **38 份** Markdown 文档 = 27 份讲义 + 11 份配套架构、权限与记忆规划及索引文档）：

- **M0 → M5 项目演进时间轴**：拖动里程碑查看系统如何一步步长成企业级架构；
- **6 种可切换图示视图**：10 域能力 / 分层架构 / 上下文分层 / 数据流 / **协议栈全景** / **企业网关与部署拓扑**；
- **左侧 27 份讲义 + 11 份配套文档页内渲染 + 搜索 + 学习进度打卡**（`localStorage` 持久化）；
- **16 个互动演示**：原 10 个核心演示 + **AG-UI SSE（支持连本地 `--serve` 真实流）**、**Agentic RAG 自纠错**、**MCP HTTP + A2A 报文**、**9 大框架交互选型器**、**红队与沙箱拦截**、**AI 网关路由计费器**；
- **面试高频实战闪卡自测**：48 张结构化闪卡可翻卡自检与掌握度打卡。

---

## 3. 统一结构（每讲规范）

| 节 | 内容 | 作用 |
|---|---|---|
| 0 | **思考题** | 直接列出本讲核心问题 |
| 1 | **知识点清单** K1…Kn | 覆盖本讲能力落点 |
| 2 | **核心概念术语表**：术语 / 定义 / 反例 / 代码落点 | 统一术语与边界 |
| 3 | **原理**：直白工程拆解、设计取舍、`【R-n】` 引用块（网页中默认收缩） | 讲透机制不绕弯 |
| 4 | **流程图 / 时序图**（Mermaid）+ 逐步讲解表 | 流程可见 |
| 5 | **框架图 / 分层图 / 状态图**（Mermaid）+ 模块职责说明 | 架构可见 |
| 6 | **代码落点**：真实类 / 函数签名 / 字段 / 配置 | 讲义与仓库对齐 |
| 7 | **动手实验**：命令、预期输出、检查项 | 可复现 |
| 8 | **验收标准**：逐条 `[PASS]` 与判据 | 可判定 |
| 9 | 常见误区 / 边界 / 从雏形到生产 | 明确生产差距 |
| 10 | 动手验证题 | 改参数推演自检 |
| 11 | **参考与链接引用**（网页中默认收缩） | 仅作溯源延伸 |

> 专题 `S1`/`S2`/`S3` 同样遵守 11 节；区别只在「实验脚本」是 `labs/topic_*.py` 而非 `labs/stage*.py`。

---

## 4. 全项目知识点覆盖映射（8 域 → 讲义）

依据 `docs/04-企业级Agent能力全景.md`（8 域 62 项）。下表保证**每一项能力都有讲义落点**，没有「只写在代码里、讲义没讲」的空白。

| 域 | 能力范围 | 主讲义 | 补充讲义 |
|---|---|---|---|
| A 认知与决策 | Agent 定义、Workflow/Agent 判据、ReAct、循环终止、修订环、输出契约 | `01`, `08`, `12` | `03b`（acceptance 契约）, **`S3`**（推理策略） |
| B 任务拆解与编排 | Plan DAG、拓扑分层并行、状态机、条件路由、重规划、重试/超时/降级/熔断、幂等、补偿、预算、快照 | `03b` | `04`（预算）, `14`（span）, **`S1`**（L3 幂等缓存） |
| C 上下文与知识 | token 预算、裁剪/压缩、NOTES.md、JIT、知识库摄取/ACL/版本、开源向量库、BM25+向量+RRF、引用接地、知识图谱/GraphRAG | `13`, `07` | `00`（token/embedding）, `11`（投毒）, **`S1`**（五级压缩与接地检查） |
| D 记忆 | Session/State/Memory 三层、检查点、跨 thread 长期记忆、中断恢复 | `09` | `15`（resume）, `16`（跨进程） |
| E 工具与协议 | JSON Schema、ACI、并行 tool calls、风险分级、MCP 三类原语/stdio/JSON-RPC/进阶 | `06`, `10`, `11` | `00`（两家协议差异） |
| F 人机交互 | 四形态审批、interrupt/resume、审核台、可解释面板 | `15` | `14`（可视化）, `16`（双入口） |
| G 治理与安全 | 内容护栏、提示注入、PII/密钥脱敏、最小权限、供应链、哈希审计链、OWASP 映射、提示词门禁 | `11`, `05` | `04`（LLM10 预算）, `00`（密钥）, **`S3`**（隐藏思维链不外泄） |
| H 工程与运营 | 成本归属/分层/护栏、span 树、p95/SLO、Langfuse OTLP、双轨评估、回归门禁、可视化、测试、集成状态 | `04`, `14`, `16` | `07`（检索回归）, **`S1`**（完整 token 口径 + 缓存净收益）, **`S2`**（A/B 门禁 + 数据飞轮） |

**模型与基础设施层**（不属于 8 域但项目必需）：`00` 覆盖 LLM 原理、token/成本口径、OpenAI/Anthropic 双适配、API Key 配置与脱敏、primary/fallback 路由；**`S1`** 覆盖 KV cache / prompt caching 的运行时机制与四层缓存边界；**`S2`** 覆盖模型适配（提示工程 → RAG → 缓存 → LoRA → 继续预训练 → 蒸馏）的决策矩阵。

---

## 5. 引用与链接规范

1. 正文里需要外部依据时，用 `> **【R-n｜资料名】** ...` 引用块写出核心结论（在 `tutorial.html` 中默认收缩，点击才展开）；
2. `[R-n]` 编号在单份讲义内独立，从 1 开始；同一结论不重复编号；
3. 文末参考章节列「编号｜资料名｜URL｜本讲用到哪一节」，在网页中同样默认折叠；
4. 数值、结论、协议字段直接用直白工程语言写在正文；社区资料只作对照与延伸，官方资料定「什么是对的」。

---

## 6. 图例（Mermaid 怎么用）

| 图类型 | Mermaid 关键字 | 用于表达 | 出现在 |
|---|---|---|---|
| 流程图 | `flowchart TD/LR` | 控制流、分支、依赖 DAG | 每讲 §4 / §5 |
| 时序图 | `sequenceDiagram` | 进程间消息（Client↔Server、审批↔恢复） | `10`, `11`, `15` |
| 状态图 | `stateDiagram-v2` | 节点状态机（pending→running→…） | `03b`, `15` |
| 分层/框架图 | `flowchart` + `subgraph` | 模块分层、能力域、部署栈 | 每讲 §5、`16` |
| 类/数据图 | `classDiagram` | 数据结构关系（Plan/StepSpec/StepResult） | `00`, `03b`, `09` |

> 图后**必须**跟一张「逐步讲解表」或一段编号说明，避免只给图不给解释。
> Markdown 渲染器需支持 Mermaid（GitHub / VS Code Markdown Preview Mermaid Support / 多数现代文档站均支持）。
> **需要交互**（切换视图、点选节点、缩放、拖滑块、单步播放）时，用 `tutorial.html`；Mermaid 是静态图，不承担互动职责。

---

## 7. 阅读路径（针对 10+ 年后端 / 大数据、做过 LLM 流水线的读者）

| 段 | 建议 | 理由 |
|---|---|---|
| `00`, `01` | 通读（若已熟悉大模型基础可略过 `00` §3.1–§3.2，但**不要跳配置与协议差异**） | 术语与成本口径统一，双模型适配是新内容 |
| `06` | 快速过 | 对外接口经验可迁移 |
| `02`, `03a`, `03b`, `08` | **精读 + 手写** | 建立「控制流归属 + 计划先行」心智，是从线性 LangGraph 图升级的关键 |
| `04`, `05`, `07`, `10`, `11`, `13`, `14` | 重点实操 | 逐章改同一个项目并跑验收 |
| `09`, `12`, `15`, `16` | 结合生产工程经验对照着读 | 用已有 CI/CD、监控、Postgres checkpointer 经验反过来审视原型 |
| `12` 的 §3 | **必读** | 工作流与 Agent 的区别配了可运行实例 |
| `S1` → `tutorial.html` 演示 2/3/4/10 | **成本敏感时优先读** | 缓存、token 口径、压缩是线上账单差异最大的三处；网页演示可直接拖参数看变化 |
| `S3` → `S2` | 按「先提示策略、后微调」的顺序 | 微调成本高且不可逆，先证明提示策略已到瓶颈再谈 LoRA |

---

## 8. 运行与验收（讲义里的命令都在这里汇总）

```bash
cd /path/to/agent-forge

# 模型配置（脱敏显示两家 API Key 状态）
python3 -m agent_forge --config
python3 -m agent_forge --config --json

# 工作流 vs Agent 对照实例
python3 -m agent_forge --workflow-vs-agent

# v2.3 专题四条命令
python3 -m agent_forge --cache         # prompt 前缀命中/失效、四层缓存、节省策略与成本复盘
python3 -m agent_forge --compress      # 五级压缩、压缩比、逐级 token、关键事实接地检查
python3 -m agent_forge --finetune      # SFT 数据集 / LoRA 参数与显存 / 训练成本 / A-B 门禁
python3 -m agent_forge --reasoning     # 五策略质量与完整 token 成本对照（--json 可看字段）

# 主链路（离线 Mock，零 Key）
python3 -m agent_forge --json
python3 -m agent_forge --resume <thread_id> --decision approve
python3 -m agent_forge --resume <thread_id> --decision approve

# 单讲实验 / 全量实验 / 专题实验
python3 labs/stage12_workflow_patterns.py
for f in labs/stage*.py; do python "$f"; done
python3 labs/topic_cache_tokens.py
python3 labs/topic_model_adaptation.py

# 12 项通用 Agent 能力中心 CLI（均支持离线零 Key 实跑）
python3 -m agent_forge --hooks               # 生命周期钩子与中间件（PII脱敏/缓存短路/限流/审计）
python3 -m agent_forge --handoff             # 动态多 Agent 控制权移交
python3 -m agent_forge --timetravel          # 检查点时间旅行、分支 Fork 与 Diff
python3 -m agent_forge --tool-discovery      # 动态工具发现与延迟加载（BM25 + Token 节省）
python3 -m agent_forge --semantic-cache      # L1 精确 + L2 语义响应缓存
python3 -m agent_forge --auto-compress       # 水位驱动上下文自动压缩
python3 -m agent_forge --skill-manager       # Skill 生命周期管理与 BM25 自动加载
python3 -m agent_forge --mcp-manager         # MCP 多服务管理与按任务延迟挂载
python3 -m agent_forge --acp                 # ACP (Agent Client Protocol) 会话与权限确认
python3 -m agent_forge --reflection          # Actor-Critic 反思修正闭环
python3 -m agent_forge --debate              # 多角色辩论与加权投票共识（含合规一票否决）

# 全量测试
python3 -W error::ResourceWarning -m unittest discover -s tests -v
```

**实测基线（2026-11-20，代码 v2.3 全量复跑）**：

| 项 | 结果 |
|---|---|
| 单测 | **66 项 OK**（v1 11 + v2 10 + v2.2 13 + v2.3 32），`-W error::ResourceWarning` 亦通过 |
| Stage | **17 个全绿 / 125 项 `[PASS]` / `LAB_FAIL=0`** |
| 专题实验 | `topic_cache_tokens.py` **PASS=23 FAIL=0**；`topic_model_adaptation.py` **PASS=23 FAIL=0** |
| 新 CLI | `--cache` / `--compress` / `--finetune` / `--reasoning` 与全部旧专项命令均 `rc=0` |
| 端到端 | `paused(edit) → paused(approve) → done`，`eval overall=1.0`；`dashboard.json` timeline **89** 条、`execution=succeeded`、`cost.prompt_cache` 已落盘；`last_report.eval=1.0` |
| 缓存复盘接入主链路 | 末次运行 `calls=7`、`hit_rate=0.4286`；`RunReport.cache` 与 `cost["prompt_cache"]` 在挂起 / 恢复 / 完成三条路径均保留 |
| `--cache` | 5 次调用：首次未命中，2/3/5 次复用 76 token 前缀，第 4 次改动 system 后骤降到 24 —— 前缀失效是逐段的 |
| `--compress` | **2883 → 603 token**（压缩比 0.2092），预算 900 达标；关键事实 `['0.49%','2026-11-20','RISK:LOW','XAUUSD','2681.4']` 全部保留，`grounding.preserved=True` |
| `--finetune` | SFT 8 条、质量门禁通过、`train=6 val=2`、泄漏 `[]`；LoRA 8,388,608 参数（0.1198% 基座），显存粗估 16.248 GB；A/B `0.35 → 1.0`，门禁放行 |
| `--reasoning` | 五策略 `zero_shot=0.2`，其余 1.0；`cheapest_passing=cot`（按总 token）；`self_consistency×3` **1023 输入 + 177 输出 = 1200 总 token / $0.002596** |
| `tutorial.html` | 54,183 字符 / 849 行；HTMLParser 校验 `unclosed=[] mismatch=[]`；`node --check rc=0`；22 份 Markdown 全部被网页索引引用 |
| 双模型配置 | `--config --json` 输出两家端点且**无明文 Key**（正则扫描 `sk-*` 未命中） |

---

## 9. 工程边界说明

- 讲义配套代码是**可运行的教学实现**：向量库支持 Qdrant/Chroma 并在不可用时透明降级为教学本地存储，所有行情 / 日历 / 资讯 / 制度语料均为虚构演示值。
- 真实模型端点（OpenAI / Anthropic）已实现协议级适配与单测，默认 `mock` 离线可跑通全链路。
- `S1` 的缓存系数（读 0.10× / 写 1.25×）、`S2` 的 LoRA 显存与成本估算、`tutorial.html` 的互动计算器均为建立工程直觉的教学估算，不作为厂商真实报价。

> 完整设计见 `../00-教程总纲.md`，能力逐项状态见 `../04-企业级Agent能力全景.md`，验收清单见 `../02-能力矩阵与验收.md`，重构演进见 `../06-企业级重构与演进路线图.md`，多用户权限隔离与个性化记忆架构见 `../07-用户权限隔离与个性化记忆演进规划.md`。
