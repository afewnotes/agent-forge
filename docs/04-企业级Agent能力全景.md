# 企业级 Agent 能力全景（Agent Forge v3.0 · 10 域 82 项）

> 版本：v3.0 ｜ 2026-11-24
> 目的：回答「一个完整的企业级 Agent 系统到底需要哪些能力，教程覆盖到哪一步，哪些属于生产级外部基础设施路线」。
> 原则：**不把教学占位说成已实现，不把自研 demo 说成生产组件**。每项都有状态、依据、代码落点与可验证证据。

---

## 0. 图例与统计口径

| 状态 | 含义 |
|---|---|
| ✅ **已实现可验证** | 有真实代码 + lab / 单测 / CLI 可复现证据，不是伪代码 |
| 🟡 **教学级实现** | 机制真实但规模/精度是演示级（如 Mock 模型、标准库进程沙箱、单机 HTTP） |
| 📖 **概念 + 对照实验** | 讲清原理、给出选型与代码模板对照，不重复造第三方生产基础设施 |
| ⛔ **明确不做** | 属于大规模多租户云原生基础设施（K8s/OPA/真实 GPU 训练），列入 §10 迁移路线 |

统计口径（v3.0）：**10 个能力域 / 82 个能力点**（原 8 域 62 项 + v3.0 新增 I 网关/流式/沙箱 10 项 + J 协议互联/多模态/主流框架 10 项）；其中 **✅ 59、🟡 16、📖 4、⛔ 3**。

---

## 1. 全景总览

| 域 | 能力点数 | 官方/工业界落点 | 主要代码 |
|---|---:|---|---|
| A 认知与决策 | 6 | Building effective agents / Building evaluations | `planner.py`, `loop.py`, `agents.py`, `reasoning.py` |
| B 任务拆解与编排 | 16 | Introduction to subagents / Building effective agents | `planner.py`, `orchestrator.py` |
| C 上下文与知识 | 13 | RAG / Agentic RAG / Effective context engineering | `context.py`, `compress.py`, `knowledge.py`, `rag.py`, `vectorstore.py`, `kg.py` |
| D 记忆 | 6 | Persistence / Mem0 / Zep / Letta / Reflexion | `memory.py`, `hitl.py` |
| E 工具与协议 | 10 | Intro to MCP / Streamable HTTP / A2A / `AGENTS.md` | `tools.py`, `mcp/*`, `a2a.py`, `AGENTS.md` |
| F 人机交互 | 7 | Checkpoint + HITL + AG-UI | `hitl.py`, `web.py`, `ui/`, `streaming.py` |
| G 治理与安全 | 8 | OWASP LLM 2025 + OWASP Agentic 2026 + Promptfoo | `guardrails.py`, `security.py`, `redteam.py`, `prompting.py` |
| H 工程与运营 | 16 | OTel GenAI / Ragas / Judge / Canary / FinOps | `costing.py`, `caching.py`, `observability.py`, `evals.py`, `finetune.py` |
| **I 网关、流式与执行沙箱（v3.0）** | **10** | **AI Gateway / AG-UI SSE / E2B Sandbox / Structured Outputs** | **`gateway.py`, `streaming.py`, `sandbox.py`, `structured.py`** |
| **J 生态扩展：多模态、Voice 与主流框架（v3.0）** | **10** | **Multimodal RAG / Realtime Voice / 9 大主流框架对照** | **`multimodal.py`, `frameworks/compare.py`** |

---

## A. 认知与决策

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| A1 | Agent vs Workflow 判据（控制流归代码还是模型） | Anthropic《Building effective agents》 | `workflows.py` `--compare` | ✅ | 五模式输出 `control_flow` 字段 |
| A2 | 推理范式：ReAct / Plan-and-Solve / ReWOO / LLMCompiler / Reflexion | Plan-and-Solve(ACL23)、ReWOO(23)、LLMCompiler(ICML24)、Reflexion(23) | `loop.py`, `planner.py`, Stage 03b/08 | 🟡 | ReAct 与 Plan-and-Execute 真实现；Reflexion 只做修订环（1 轮），未做语言反馈记忆 |
| A3 | 自主循环与终止条件（max_turns / 结构化输出 / 错误 / 重复检测） | OpenAI 指南 exit conditions；12-Factor #8 | `loop.py` | ✅ | 死循环签名检测、max_turns、错误压缩回灌 |
| A4 | 自我评审与修订（evaluator-optimizer） | Anthropic 五模式 | `agents.py` 修订环 | ✅ | trace 有 `evaluator_optimizer.revise`，如实二次判定 |
| A5 | 不确定性 / 置信度与「何时交给人」 | OpenAI 风险分级 + failure threshold | `guardrails.py` HIGH/MEDIUM/LOW、`hitl.py` | 🟡 | 用规则等级代替模型置信度；无校准过的概率输出 |
| A6 | 结构化输出与输出契约校验 | OpenAI Agents SDK / Anthropic ACI | `planner.StepSpec.acceptance`、`prompting.py` | ✅ | 计划节点与提示词模板都有机器可判契约 |

## B. 任务拆解与编排（本轮补齐的重点）

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| B1 | **目标 → 子任务拆解**（动态增删节点、按工具可用性裁剪） | Anthropic《Introduction to subagents》 | `planner.Planner.decompose` | ✅ | 不同目标产出不同 DAG；`validate()` 拦截未知角色/工具/环 |
| B2 | 模型驱动计划 + 确定性模板兜底 | OpenAI「prompt agents to break down tasks」 | `_llm_plan` / 模板路由 | 🟡 | 真实端点才尝试 LLM 计划；离线 Mock 走模板并在 trace 标注 `source` |
| B3 | 计划作为一等状态（版本 hash、序列化、Mermaid、人工先审） | Anthropic 上下文工程「把计划存外部记忆」 | `Plan.to_dict/from_dict/plan_hash/mermaid` | ✅ | Stage 03b 往返一致性 + 控制台 DAG 图 |
| B4 | 依赖图 / 环检测 / 拓扑分层 | LLMCompiler task-fetching unit | `Plan.layers/validate` | ✅ | Kahn 环检测；分层结果可打印 |
| B5 | **同层真并行调度** | Anthropic parallelization + subagents | `DAGExecutor` + `ThreadPoolExecutor` | ✅ | `ExecutionReport.parallel_peak` ≥2；Tracer/Skill 加锁保证线程安全 |
| B6 | 状态机（pending/running/succeeded/failed/skipped/cached/deferred/compensated） | 12-Factor #5 统一执行状态与业务状态 | `orchestrator.StepResult` | ✅ | 每步状态可查 |
| B7 | 条件路由 / 按需恢复路径 | Anthropic routing；OpenAI edge cases | `StepSpec.when` + replan | ✅ | 支持条件步骤 `when` 路由；失败后由 `replan` 动态插入恢复节点 |
| B8 | **失败后动态重规划（re-planner）** | LangGraph Plan-and-Execute / AdaPlanner | `Planner.replan` + `DAGExecutor` | ✅ | Stage 03b 注入 `analyze` 失败 → 动态插入 `analyze_recover` 续跑 |
| B9 | 输出契约驱动的节点级验收 | 《Building evaluations》 | `StepSpec.acceptance` | ✅ | 缺字段即失败并触发重试/重规划 |
| B10 | 重试 + 指数退避 | 生产可靠性 | `_execute_step` | ✅ | trace `step_retry` |
| B11 | 超时 / 取消 / 墙钟上限 | OpenAI exit conditions | `wait(timeout)` + `BudgetGuard` | ✅ | 未完成 future 标 failed(timeout) |
| B12 | 降级 / 熔断 / 错误压缩 | 12-Factor #9；OWASP LLM10 | `CircuitBreaker`, fallback 节点 | ✅ | 连续失败打开熔断；错误短句回灌 |
| B13 | 幂等重放（step + 输入 digest） | Temporal / 队列 idempotency key | `IdempotencyCache` | ✅ | Stage 03b 重放命中且不重复调用 handler |
| B14 | 补偿事务（Saga，逆序回滚副作用） | 分布式事务经验迁移 | `_compensate` | 🟡 | 真实回调与状态记录；演示语料无真实外部副作用可回滚 |
| B15 | 预算护栏（步数 / token / 成本 / 墙钟 / 重规划次数） | OWASP LLM10 Unbounded Consumption | `BudgetGuard`, `CostPolicy` | ✅ | 步数耗尽返回 `budget_exceeded` |
| B16 | 快照恢复 / 长任务可恢复执行 | LangGraph checkpointer / Temporal | `snapshot/restore`, `RunState` | ✅ | 已完成节点不重跑；跨进程 `--resume` 经 SQLite |

**多 Agent 拓扑补充**：orchestrator-workers（✅）、agents-as-tools / 管理者模式（🟡，子 Agent 由编排层调用）、handoff 去中心化（📖，只做概念与选型对照）、swarm / 黑板（📖）、「何时不该拆」（✅，Stage 03a 明确列出三条社区共识）。

## C. 上下文与知识（本轮补齐）

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| C1 | token 预算 / 历史裁剪 / 压缩 | Anthropic《Effective context engineering》 | `context.py` | ✅ | `last_report` 含 budget/compacted/cleared |
| C2 | 工具结果清理 / 结构化笔记 NOTES.md | 同上 | `context.py`, `Notes` | ✅ | 长上下文不超预算且关键事实留存 |
| C3 | just-in-time 上下文 / 最小高信号集 | 同上 | `ContextBuilder.jit_reference/resolve_jit` | ✅ | Stage 13 验证 |
| C4 | 子 Agent 上下文隔离 + 蒸馏摘要 | Anthropic multi-agent research | `SpecialistAgent` (budget=1200) | ✅ | 只回传 ≤1500 字摘要 |
| C5 | **企业知识库构建**（摄取/清洗/去重/分块/元数据/ACL/增量/版本/回滚） | OpenAI「use existing documents」；HF Unit3 | `knowledge.py` | ✅ | catalog.json / manifest.json / rollback；writer 看不到 restricted |
| C6 | **RAG 混合检索**（BM25 + 向量 + RRF + 重排） | Anthropic RAG 模块；HF Unit3 | `rag.py` | ✅ | `HybridRetriever.retrieve` 返回三路结果 |
| C7 | **开源向量数据库使用**（Qdrant REST / Chroma，非自研） | Qdrant / Chroma 官方文档 | `vectorstore.py`, `deploy/` | ✅ | 工厂自动探测，报告 `production_ready`；Docker compose 可起 |
| C8 | 向量索引原理 demo（SQLite + LSH + 余弦精排） | ANN 教学 | `TeachingVectorStore` | 🟡 | **仅原理理解 demo**，降级时显式标 `production_ready=false` |
| C9 | 真实 embedding 可插拔 | OpenAI-compatible /embeddings | `OpenAICompatibleEmbedder` | 🟡 | 默认哈希特征（非语义），配置端点后切换 |
| C10 | 引用溯源 / 接地校验 / 防幻觉粗检 | Anthropic evaluations；OWASP LLM09 | `rag.grounding_check` | 🟡 | 词项覆盖率，非 NLI/LLM-as-judge |
| C11 | **知识图谱**（实体/三元组/实体链接/多跳/冲突检测/Mermaid） | 官方 RAG 章节延伸 + Microsoft GraphRAG | `kg.py` | ✅ | 冲突 `(CPI,属于)` 被检出并裁决前不注入 |
| C12 | GraphRAG（子图扩展 + 片段拼装） | GraphRAG 社区实践 | `GraphRAG.hybrid_context` | ✅ | 控制台显示子图与引用 |
| C13 | 检索质量独立评估（hit@k、召回率） | Anthropic《Building evaluations》 | `evaluate_retrieval`, `recall_at_k` | ✅ | hit@3=1.0；LSH recall@k 可量化 |

## D. 记忆

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| D1 | 三层术语（Session / State / Memory） | Google ADK / LangGraph | `memory.py` | ✅ | Stage 09 |
| D2 | 短期检查点（thread 级、可序列化 RunState） | LangGraph Checkpointer | `MemoryStore` + `RunState.to_dict` | ✅ | 换实例/换进程读回 |
| D3 | 长期记忆（跨 thread 偏好 / 事实 / 情景片段） | LangGraph Store | `put/get/add_episode` | ✅ | Stage 09 |
| D4 | 中断恢复（interrupt / resume） | LangGraph interrupt | `hitl.py` | ✅ | 两道门 + 跨进程 `--resume` |
| D5 | 遗忘 / TTL / 记忆冲突消解 | Mem0 / Zep 时序知识图谱 | `memory.EvolvingMemory` | ✅ | `superseded_by` 冲突链 + `prune_expired` TTL 清理 |
| D6 | 经验库 / 反馈闭环（Reflexion 式） | Reflexion(23) | `memory.EvolvingMemory` | ✅ | `reflexion_lessons` 失败教训写回与召回 |

## E. 工具与协议

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| E1 | function calling / schema 自动生成 / 执行权在代码 | OpenAI Agents SDK；12-Factor #4 | `tools.py`, `loop.py` | ✅ | Stage 06 |
| E2 | ACI：工具描述像给人写 API doc | Anthropic《Writing tools for agents》 | `tools.py` spec | 🟡 | 描述完整，未做工具有效性 A/B 评测 |
| E3 | 工具风险分级 + 最小权限白名单 | OpenAI 指南；OWASP LLM06 | `guardrails.check_tool_permission`, `SecurityPolicy` | ✅ | 高风险需审批、角色越权拒绝 |
| E4 | 并行工具调用 | Anthropic parallel tool calls | `llm.py #WANT_TOOL=a,b` | ✅ | analyst 一次并行调行情+日历 |
| E5 | **MCP 三类原语**（tools / resources / prompts） | modelcontextprotocol.io | `mcp/server.py`, `client.py` | ✅ | `initialize/tools/list/tools/call/resources/list/read/prompts/list` |
| E6 | stdio JSON-RPC 真子进程 + stdout 纪律 | MCP 官方 quickstart | `mcp/*` | ✅ | Server 可独立启动，日志走 stderr |
| E7 | MCP 进阶（notifications / capabilities / Server 侧白名单） | Anthropic MCP Advanced Topics | `client.notify`, `server.handle` | ✅ | Stage 11 |
| E8 | MCP 远程传输 / OAuth 2.1 / Session | MCP 2025-06-18+ Streamable HTTP | `mcp/http_server.py` | ✅ | `POST/GET/DELETE /mcp` + `Mcp-Session-Id` + Bearer 401 拦截 |
| E9 | A2A 跨节点协作协议 | Google A2A Spec | `a2a.py` | ✅ | `/.well-known/agent-card.json` 发现 + `tasks/send` 状态机 |
| E10 | 沙箱 / 代码执行隔离 | Anthropic / E2B Sandbox | `sandbox.py`, `security.py` | ✅ | AST 白名单 + `python -I` 隔离进程 + 超时拦截（教学级） |

## F. 人机交互

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| F1 | Approve / Reject 审批门 | LangGraph HITL；OpenAI approvals | `hitl.ApprovalGate` | ✅ | 发布前第二道门 |
| F2 | Review & Edit State（改稿后从检查点续跑） | LangGraph | `hitl` + `app.resume` | ✅ | 不重跑前序节点 |
| F3 | Review Tool Calls（展示工具名与参数） | LangGraph | 审批 payload | ✅ | 可 `edit_args` |
| F4 | 多轮澄清 / 把人建模成结构化工具调用 | 12-Factor #7 | `ask_human_tool` | ✅ | HIGH 命中时升级人工 |
| F5 | 审核台（控制台 + Web + Streamlit 审批页） | 12-Factor #11 | `web.py`, `ui/streamlit_app.py` | ✅ | `/act` 与 Streamlit 按钮均可审批 |
| F6 | 可解释性：计划、风险标记、trace、成本都对人可见 | Anthropic 透明可解释原则 | 控制台 7 个面板 | ✅ | 计划 DAG、执行泳道、span 树、成本图 |
| F7 | 通知渠道 / 超时升级 / 多人会签 | 生产审批流 | — | ⛔ | 生产用 Temporal + IM/Webhook + 审批策略 |

## G. 治理与安全

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| G1 | 多层输入/输出护栏（注入/禁词/未来断言/PII/结构缺项） | OpenAI 七类护栏 | `guardrails.py` | ✅ | 两栏附注 + `RISK:` 齐备才放行 |
| G2 | 提示注入与间接注入防护 | OWASP LLM01；Simon Willison lethal trifecta | `check_input`, RAG 上下文警示 | 🟡 | 规则级；无分类器/可信内容隔离执行环境 |
| G3 | 敏感信息脱敏 / 外泄检测 / 系统提示泄露 | OWASP LLM02/07 | `SecretScanner`, `SecretPolicy` | ✅ | 密钥/手机/邮箱/证件/内部路径识别与替换 |
| G4 | 最小权限 / 过度代理（功能、权限、自治三最小化） | OWASP LLM06 | `SecurityPolicy.authorize` | ✅ | Stage 11 四组授权断言 |
| G5 | **供应链完整性**（Skill / MCP Server 文件 hash 清单） | OWASP LLM03；MCP 安全默认值 | `SupplyChainGuard` | ✅ | 变更即拒绝加载并留档 |
| G6 | **防篡改审计链**（hash-chain） | 合规审计 | `AuditChain` | 🟡 | 本地文件级完整性；生产需 WORM / 外部签名 |
| G7 | **提示词质量治理**（版本/lint/golden/漂移/A-B/发布门禁） | Anthropic Building evaluations；12-Factor #2 | `prompting.py` | ✅ | lint 无 error + 回归 1.0 才放行 |
| G8 | 合规红线与业务边界（不做投资建议/不接真实行情） | 金融合规业务约束 | 全局护栏 + 文档 | ✅ | 所有演示数据虚构、归档只写本地 |

**OWASP LLM 2025 映射**：LLM01 注入 🟡 / LLM02 敏感信息 ✅ / LLM03 供应链 ✅ / LLM04 数据投毒 📖（ACL + 来源元数据，无投毒检测）/ LLM05 输出处理 ✅ / LLM06 过度代理 ✅ / LLM07 系统提示泄露 🟡 / LLM08 向量与嵌入弱点 🟡（payload ACL，无加密/隔离多租户）/ LLM09 错误信息 ✅（引用 + 接地 + 图谱冲突）/ LLM10 无界消耗 ✅（五重预算）。

## H. 工程与运营

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| H1 | 结构化事件 trace（Log every run） | HF Bonus 2；OpenAI Tracing | `tracing.py` | ✅ | 线程安全 jsonl |
| H2 | **链路追踪 span 树 / 关键路径 / OTLP 导出** | OTel GenAI 语义约定 | `observability.SpanTracer`, `OTLPExporter` | ✅ | `invoke_agent → layer → step`；可推 Jaeger/Langfuse |
| H3 | 指标：计数器 / p50-p95-p99 / 错误率 / 工具成功率 / SLO | OTel Metrics | `Metrics` | ✅ | `Metrics.from_trace` |
| H4 | Langfuse v3 统一 LLM 观测（OTLP HTTP） | 开源 LLM 可观测栈 | `integrations.py`, `web.py`, `deploy/` | ✅ | `/api/public/otel/v1/traces` + 本地留档降级 |
| H5 | **成本控制：预算护栏 / 逐节点归属 / 告警** | Anthropic effort level；OWASP LLM10 | `costing.py` | ✅ | `--cost` 输出用量与 verdict |
| H6 | 模型分层路由（planner/reviewer 强档，检索抽取快档） | OpenAI「先建基线再降档」 | `CostLedger.route` | 🟡 | 输出决策与相对量级；离线 Mock 不真切模型 |
| H7 | 缓存 / 幂等节省核算 | 生产实践 | `IdempotencyCache`, `cache_savings` | ✅ | 标注为估算口径 |
| H8 | 评估双轨（trajectory + outcome） | Google ADK；HF Bonus 2 | `evals.py` | ✅ | overall=1.0 实测 |
| H9 | 提示词/检索回归门禁 + 漂移检测 | Anthropic Building evaluations | `prompting.py`, `rag.evaluate_retrieval` | ✅ | 变更且下降即阻断 |
| H10 | Ragas / LLM-as-Judge / 人工校准 / Canary 灰度 | Ragas / G-Eval / DeepEval | `evals.py`, `prompting.py` | ✅ | Ragas 四维 + 正反序防 Position Bias + 人工一致率 + Canary 门禁 |
| H11 | 测试体系（单元 / 端到端 / 故障注入 / 资源泄漏告警即错误） | 12-Factor；工程规范 | `tests/`, labs 注入失败 | ✅ | 21 tests + 17 labs 全绿 |
| H12 | **可视化界面（成熟开源框架优先）** | 用户要求 | `ui/streamlit_app.py`（主）、`web.py`（零依赖备用） | ✅ | Streamlit 8 页 + 内置 SVG 控制台 |
| H13 | 配置化 / 模型可插拔 / primary-fallback | 12-Factor #2；生产网关实践 | `config.py`, `llm.RoutedLLM` | ✅ | 无 Key 自动退回 Mock |
| H14 | CI/CD、灰度、回滚、多租户与配额 | 生产工程 | — | ⛔ | 见 §10 |
| H15 | 分布式队列 / K8s / 水平扩展 / 高可用 | 生产工程 | — | ⛔ | 见 §10 |
| H16 | 故障演练 / 混沌测试 / SLA 告警联动 | 生产工程 | `DAGExecutor` 故障注入 | 🟡 | 可注入节点失败与预算耗尽，未接告警系统 |

## I. 网关、流式与结构化契约（v3.0 新增 10 项）

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| I1 | 令牌桶限流（Token Bucket） | 高并发网关防护 | `gateway.TokenBucketLimiter` | ✅ | 线程安全计数与匀速补充，`--gateway` 实测 429 |
| I2 | 多租户 Token 与预算配额 | 平台 FinOps 隔离 | `gateway.TenantQuota` | ✅ | 按租户拦截超额调用 |
| I3 | 复杂度路由与主备自动降级 | 企业 AI Gateway | `gateway.ModelRouter` / `AIGateway` | ✅ | strong/balanced/fast 分层 + fallback 记录 |
| I4 | 流式 TTFT / TPOT 延迟拆解 | 流式 SLO 监控 | `gateway.py`, `streaming.py` | ✅ | `measure_stream_metrics` 量化首字与逐字延迟 |
| I5 | AG-UI 标准事件流（SSE） | AG-UI v1.0 Spec | `streaming.py`, `web.py` | ✅ | `RUN_STARTED`→`TOOL_CALL_*`→`TEXT_MESSAGE_*`→`/api/stream` |
| I6 | Web 控制台原生 SSE 实时订阅 | 前后端解耦 | `web.py` | ✅ | `/api/stream` + 浏览器 `EventSource` |
| I7 | 容错 JSON 抽取（围栏/尾逗号） | 结构化输出工程 | `structured.extract_json` | ✅ | `test_v3_runtime.py` 锁定 |
| I8 | Schema 强校验与错因回灌修复环 | PydanticAI / Structured Outputs | `structured.StructuredOutputRunner` | ✅ | 3 轮自动修复并拦截 `bool` 伪装 `int` |
| I9 | AST 静态代码白名单校验 | 代码执行安全 | `sandbox.ASTSafetyChecker` | ✅ | 拦截危险模块、`eval/open` 与 `__subclasses__` |
| I10 | `python -I` 隔离进程与超时熔断 | E2B / Firecracker 思路 | `sandbox.CodeSandbox` | 🟡 | 教学级进程沙箱；高危多租户生产换 MicroVM |

## J. 生态扩展：Agentic RAG、红队、多模态与主流框架（v3.0 新增 10 项）

| # | 能力 | 依据 | 落点 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| J1 | 增量分层索引（Delta + 墓碑 + Compact） | 实时 RAG 索引架构 | `rag.IncrementalIndexer` | ✅ | 热写/逻辑删/合并主索引不全量重建 |
| J2 | Cross-Encoder 交互精排 | 高级 RAG 调优 | `rag.CrossEncoderReranker` | 🟡 | 标准库确定性特征精排，预留外部 HTTP Rerank |
| J3 | Agentic RAG 自纠错与主动拒答 | HF Unit 3 / Self-RAG | `rag.AgenticRAG` | ✅ | 改写命中 + 领域外问题 `abstained` |
| J4 | OWASP Agentic Top 10 (ASI01–10) 映射 | OWASP Agentic 2026 | `security.OWASP_AGENTIC_2026` | ✅ | 全 10 项对应 Agent Forge 控制落点 |
| J5 | 自动化红队对抗测试套件 | Promptfoo 范式 | `redteam.RedTeamSuite` | ✅ | 10 类攻击 100% 拦截，`--redteam` 可复现 |
| J6 | 多模态研报（文本/表格/图表）切片 | Layout-Aware RAG | `multimodal.MultimodalDocumentParser` | ✅ | 保留表头与 VLM 图表摘要，不截断表格 |
| J7 | Voice Agent 架构与 Barge-in 状态机 | Realtime Voice Spec | `multimodal.VoiceAgentSimulator` | 🟡 | 延迟拆解与打断状态机模拟（无音频编解码） |
| J8 | 国外 5 大主流框架同题代码对照 | LangGraph/OpenAI/Claude/Pydantic/CrewAI | `frameworks/compare.py` | 📖 | 统一 Agent Forge 场景惯用模板与优劣势剖析 |
| J9 | 国内 4 大企业框架同题对照与选型器 | Dify/Coze/Spring AI Alibaba/Qwen-Agent | `frameworks/compare.py` | ✅ | `recommend_framework()` 程序化决策树 |
| J10 | 仓库级 `AGENTS.md` 与大厂面试系统设计 | 2026 工程标准 | `AGENTS.md`, `V6` 手册 | ✅ | 30+ 高频真题 + 4 套系统设计图 |

---

## 9. 按官方教程顺序的落点（用户指定：Anthropic / Claude Academy 主线）

| 官方分组 / 课程 | Stage | 本表主要能力 | 实验脚本 |
|---|---|---|---|
| Start here · Claude Platform 101 | 01 | A1/A3、token 成本口径 | `stage01_concepts.py` |
| Learn Claude Code · Introduction to agent skills（6 课） | 02 | Skills 三级渐进披露 | `stage02_skills.py` |
| Learn Claude Code · **Introduction to subagents**（4 课） | 03a/03b | **B1–B16**、C4 | `stage03a_subagents.py`, `stage03b_planning_orchestration.py` |
| Learn Claude Code · Choosing the right effort level | 04 | H5–H7 | `stage04_cost_control.py` |
| Learn the Claude API · Prompt engineering（16 课） | 05 | G7、A6、H9 | `stage05_prompt_quality.py` |
| Learn the Claude API · Tool use | 06 | E1–E4 | `stage06_tool_use.py` |
| Learn the Claude API · **RAG** | 07 | C5–C13 | `stage07_rag_knowledge.py` |
| Learn the Claude API · Agents / Agent SDK overview | 08 | A2/A3、E1 | `stage08_agent_loop.py` |
| Learn the Claude API · Agents (memory) | 09 | D1–D4 | `stage09_memory.py` |
| Build agents with MCP and tool use · Intro to MCP（10 课） | 10 | E5–E6 | `stage10_mcp_basics.py` |
| MCP: Advanced Topics（11 课） | 11 | E7、G1–G6 | `stage11_security_mcp_advanced.py` |
| Building effective agents | 12 | A1/A4、workflow 五模式 | `stage12_workflow_patterns.py` |
| Effective context engineering | 13 | C1–C4 | `stage13_context_engineering.py` |
| Building evaluations + HF Bonus Unit 2 | 14 | H1–H4、H8–H12 | `stage14_evals_observability.py` |
| Building effective agents(checkpoint) + OpenAI human intervention | 15 | F1–F6 | `stage15_hitl.py` |
| Production patterns / Claude Managed Agents | 16 | 全链路整合、G8、H11 | `stage16_enterprise.py` |

> 其它官方课程只做**并排对照表**，不再决定顺序：HF Agents Course（Unit0–4 + Bonus2）、
> OpenAI《A practical guide to building agents》章节序、Google ADK / Kaggle 5-Day、
> Microsoft AI Agents for Beginners。详见 `00-教程总纲.md` §3.3。

---

## 10. 从雏形到生产：明确没做的 3 类 + 路线

| 类别 | 生产方案 | 为什么本教程不做 |
|---|---|---|
| ⛔ 状态与执行 | Postgres checkpointer + Store、Redis、Temporal / 持久化工作流、分布式队列、K8s HPA | 需要真实基础设施与多进程一致性，超出「单命令可跑」边界 |
| ⛔ 协议与身份 | MCP Streamable HTTP + OAuth 2.1、MCP Registry、A2A、多租户鉴权与配额、SSO | 需要真实服务端与证书体系 |
| ⛔ 治理与运营 | WORM 审计、Policy-as-Code（OPA）、输入输出分类器、DLP、灰度/canary、SLA 告警联动、Agentic RL | 属于平台工程与安全合规建设，不是教程雏形 |
| 🟡 精度升级 | 真实 embedding（bge-m3 / text-embedding）、混合检索 + rerank 模型、LLM-as-judge 定期人工校准、向量库多租户隔离 | 已留接口与降级标注，接上即可替换 |
| 🟡 记忆升级 | Memory Bank / 向量库 TTL、冲突合并、Reflexion 经验库、遗忘策略 | 已有分层与留痕，缺策略层 |

**迁移顺序建议**：① 开 Qdrant + 真实 embedding → ② 把 SQLite checkpointer 换 Postgres → ③ 接 OTel Collector / Langfuse v3 观测栈 → ④ 把规则护栏换成 Policy-as-Code + 分类器 → ⑤ 用 Temporal 托管长时 HITL → ⑥ 上多租户与灰度。

---

## 11. 诚实边界（复述）

- 这是**工程学习与架构参考项目**；所有行情/日历/资讯/制度文本均为虚构演示值。
- 不接真实行情、交易、发布系统；护栏禁止投资建议、收益承诺、代客交易与未来断言。
- 离线 Mock 模型不理解提示词，因此「提示词质量」评估拆成**提示词结构断言**与**输出断言**两部分，不拿 Mock 输出反推提示词好坏。
- 向量库未启动时自动降级到 `TeachingVectorStore`，报告与控制台都会显式标 `production_ready=false`；**自研向量存储只用于原理理解**。
- token 与成本为估算口径，单价为演示值，不是报价。
