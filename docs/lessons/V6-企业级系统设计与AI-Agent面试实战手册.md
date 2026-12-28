# V6 · 企业级系统设计与 AI Agent 面试实战手册（终局压轴）

> **模块归属**：模块七（L25） ｜ **定位**：AI 应用开发 / Agent 工程师面试高频考点 + 大厂系统设计题全拆解
> **配套资源**：`docs/lessons/tutorial.html`（内置「面试高频实战闪卡自测」）

---

## 0. 思考题

1. 如何把本课程的五大核心板块（编排控制流、RAG 与上下文、协议与安全、评估与观测、框架选型）串成面试白板上的可落地方案？
2. 面对日活 10 万级智能客服、多 Agent 内容研究平台、Coding Agent、Text-to-SQL 四类高频系统设计题，各自的首要瓶颈和关键护栏是什么？
3. 在白板估算成本与延迟时，如何同时把缓存命中率、模型分层比例、输入/输出单价差与持久化断点恢复讲清楚？

---

## 1. 五大板块高频面试真题与反杀要点

### 模块 A：Agent 核心原理与编排架构
1. **Agent 与普通 ChatBot / Workflow 的本质区别是什么？**
   - **要点**：ChatBot 是开环（一问一答）；Workflow 控制流在**代码**里（路径可预知）；Agent 是闭环（Planning → Action → Observation → Re-decision），控制流由**模型**动态决定。工程最佳实践是「**外层确定性 DAG + 局部微循环 Micro Agent**」。
2. **为什么必须亲手写一遍 ReAct Agent Loop？框架帮你藏掉了什么？**
   - **要点**：框架隐藏了 `tool_calls` 解析与确定性分发、上下文预算裁剪、`max_turns` 与工具签名死循环检测、错误压缩回灌（12-Factor #9）、以及高风险工具强制拦截（无审批门绝不放行）。
3. **Plan-and-Execute / LLMCompiler 相比纯 ReAct 强在哪？**
   - **要点**：ReAct 每步串行调用 LLM 决定下一步，延迟高、成本高；Plan DAG 先拆解出依赖图，无依赖节点**同层并发**，结合幂等缓存、熔断器、Saga 逆序补偿与失败重规划（Re-planner），显著降低延迟与 Token 开销。
4. **多 Agent 为什么经常“越拆越差”？什么时候坚决不拆？**
   - **要点**：Cognition 指出上下文碎片化（Context Fragmentation）是多 Agent 首要失败模式——子代理看不到彼此完整上下文导致指令冲突。遵循「单 Agent 能搞定绝不拆」；只有工具集 > 20、职责或权限边界严格隔离（如撰稿员禁用外部写工具、审核员独占 restricted 知识库）才拆分，且子 Agent 只回传蒸馏摘要。
5. **LangGraph `interrupt()` / HITL 审批门如何在跨天/跨进程场景下不占线程资源？**
   - **要点**：抛出控制流中断信号前，将完整 `RunState`（消息、scratch、pending 审批载荷）持久化到 SQLite/Postgres Checkpointer，工作进程立即释放退出；人工审核后再按 `thread_id` 加载检查点从断点精确续跑，不重跑前序已完成节点。

### 模块 B：RAG、记忆与上下文工程
6. **企业语料小时级/分钟级更新，向量索引怎么做？**
   - **要点**：不能全量重建 HNSW。采用 **CDC 监听变更 + 分层增量索引**（写入进热增量池，删除走 Tombstone 墓碑过滤，检索时双路归并，低峰期后台 Compact 合并主索引）。
7. **传统 RAG 与 Agentic RAG 的区别？召回率和准确率冲突怎么解？**
   - **要点**：Agentic RAG 具备 Query 改写/分解、检索结果相关性自检（Grading）、多轮纠错与无法回答时主动拒答（Abstention）。召回与准确率调优：粗排用 **BM25 + Dense Vector + RRF 混合检索**保召回，精排用 **Cross-Encoder Rerank + 文档去重**提精准。
8. **Prompt Caching / KV Cache 原理是什么？为什么有时候缓存命中率突然归零？**
   - **要点**：缓存在 Prefill 阶段计算好的 KV 状态，要求**从最开头起的最长公共前缀逐字节完全一致**（包括 `model`、`tools_schema`、`system`、`NOTES`）。在 system 末尾拼时间戳、随机 UUID 或动态打乱工具列表顺序，会导致后续整段前缀全部失效！注意：缓存只省输入 Prefill，输出 Decode Token 不打折。
9. **上下文窗口变长为什么效果反而变差（Context Rot）？怎么系统省 Token？**
   - **要点**：注意力稀释 + 中间丢失（Lost in the Middle）。优化手段：Cache-friendly 排布（静态放前动态放尾）+ 5 级压缩流水线（截断 → 清理陈旧工具输出 → 抽取式摘要 → 笔记外置 `NOTES.md` → 层次化合并）+ **压缩前后关键事实接地检查**，确保数字、日期、风险标记不丢失。
10. **Mem0 / Zep / Letta 这类现代记忆系统解决了什么痛点？**
    - **要点**：解决“全量对话硬塞向量库导致新旧事实冲突、记忆膨胀发臭”。通过结构化实体抽取、冲突消解（`superseded_by` 时序链）、TTL 过期遗忘以及 Reflexion 失败教训回流，让记忆真正可治理、可审计。

### 模块 C：MCP / A2A / AG-UI 协议与工程安全
11. **MCP 解决了什么痛点？Streamable HTTP 比旧版 SSE 强在哪？**
    - **要点**：统一 Agent 与外部工具/资源/模板的“USB-C 接口”，解耦 N 模型 × M 工具集成。Streamable HTTP 用单一 `/mcp` 端点替代双端点，按需返回 JSON 或升级 SSE，配合 `Mcp-Session-Id` 与 OAuth 2.1 Bearer 鉴权，完美适配企业网关与 Serverless 扩缩容。
12. **MCP、A2A、AG-UI 三层协议如何协同？**
    - **要点**：**AG-UI** 管 Agent ↔ 前端 UI（标准化 SSE 思考流、工具卡片、状态 Patch 与 HITL）；**A2A** 管 Agent ↔ 异构 Agent（`agent-card.json` 发现与异步 Task 生命周期）；**MCP** 管 Agent ↔ 工具/数据源。
13. **Agent 生成代码要执行怎么保证安全？为什么仅过滤 `import os` 不够？**
    - **要点**：`().__class__.__mro__[1].__subclasses__()` 可不写任何 `import` 完成反射逃逸。必须做 **AST 静态白名单（禁危险导入/内置函数/双下划线魔术属性） + 隔离沙箱（`python -I` / Firecracker MicroVM / gVisor + 无网络出口 + 墙钟超时 + 输出截断）**。
14. **如何防范间接提示词注入与“致命三联（Lethal Trifecta）”？**
    - **要点**：当“私有敏感数据 + 不可信外部内容（网页/RAG文档）+ 外泄通道（发邮件/调外网API）”三者同时具备时即高危。防线：切断任意一环——RAG 片段显式声明为不可信数据、按角色最小权限控制工具与知识库 ACL、高风险写/外发动作强制 HITL 审批门、出站内容走 `SecretScanner` 脱敏。

### 模块 D：评估、观测与主流框架选型
15. **如何评估非确定性 Agent？LLM-as-Judge 怎么避免偏置？**
    - **要点**：**Trajectory（工具/路径命中）+ Outcome + Ragas 四维（Faithfulness / Relevancy / Precision / Recall）**。Judge 必须用结构化 Rubric、做**正反序成对比较消除 Position Bias**、并与人工标注计算一致率校准，最后经 Canary 灰度四维门禁才全量发布。
16. **大厂问国内外框架选型（LangGraph / OpenAI SDK / Dify / Coze / Spring AI Alibaba）怎么答？**
    - **要点**：**大模型趋同，胜负手在 Harness 与 IT 资产融合**。Java 主力后端首选 Spring AI Alibaba（复用 Dubbo/Nacos/MQ）；需要私有化快速交付用 Dify（Plugin 二开）；极速公有云多端验证用 Coze；复杂状态机与长时 HITL 首选 LangGraph；强类型 Python API 集成用 PydanticAI。

---

## 2. 四套大厂压轴系统设计题（白板作答模板）

### 题目 1：日活 10 万的企业级智能客服 Agent 系统
```mermaid
flowchart LR
    User["多端用户"] --> GW["AI 网关 (SSE/AG-UI + 令牌桶限流 + 租户配额)"]
    GW --> Intent["轻量路由 (fast 模型: 闲聊/查库/工单)"]
    Intent -- "知识问答" --> ARAG["Agentic RAG (增量索引 + Rerank + 拒答)"]
    Intent -- "业务办理" --> Graph["有状态编排 (Checkpointer + MCP 调 CRM/工单)"]
    Graph -- "退款/改密等高危" --> HITL["人工坐席审批门"]
    ARAG & Graph --> Guard["护栏与脱敏 (PII/红线)"] --> OTel["OTel Trace + Canary 评估"]
```
- **定量估算口径**：假设日活 10 万、人均 5 轮、单轮 1500 in + 300 out token，通过「70% 高频问题走 L1 语义/前缀缓存 + 意图路由将简单分类分流给快档模型」，可将日均成本压降 60%+，同时通过 Redis Session + Postgres Checkpointer 支撑秒级故障恢复。

### 题目 2：Agent Forge 企业财经新闻研究与多渠道分发 Agent 平台（本课程贯穿系统）
- **核心架构**：标准 RSS/REST 新闻源 (`sources.py`) → `Planner(DAG)` 拆解 → `L1 并行(Collector || Analyst)` 产出强类型 `AgentPacket` (`ResearchBundle` / `AnalysisBrief`) → `L2 Writer(融合 Agentic RAG + GraphRAG + EvolvingMemory)` → `L3 Reviewer(FactCheckReport) + Evaluator-Optimizer 修订环` → `ResearchReport(facts/inferences 分离)` → `L4 编辑终审与发布放行双 HITL 门` → `RestChannelPublisher` 标准 REST 多渠道分发 + `RedTeam + Ragas + OTLP/Langfuse 全闭环`。

### 题目 3：企业级 Coding Agent（对标 Claude Code / Cursor Agent）
- **核心设计**：① 通过 `AGENTS.md` 注入仓库构建/测试/红线规范；② 代码检索用 AST 符号索引 + 增量索引替代暴力塞全库；③ 执行命令全部进隔离沙箱（禁止越界读写与外网外泄）；④ 对 `git push` / 删库 / 改生产配置设 `ApprovalGate`；⑤ 强依赖 **Prompt Caching**（固定仓库结构与工具 Schema 前缀，多轮修 Bug 命中率 >80%）。

### 题目 4：企业级 Text-to-SQL 数据分析 Agent
- **核心设计**：① Schema RAG（按用户权限过滤只召回可见表结构 + 业务口径词典）；② 生成 SQL 后先做 **AST 只读校验（禁 DROP/DELETE/UPDATE，强制 LIMIT）**；③ 在只读沙箱/备库执行，报错信息（列不存在/语法错）走 **Repair Loop** 自动修复重跑；④ 结果集过大时走 `CodeSandbox` 做 Python 统计聚合与图表摘要，严禁把十万行明文塞回上下文。
