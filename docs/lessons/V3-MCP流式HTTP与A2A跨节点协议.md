# V3 · MCP Streamable HTTP、A2A 跨节点协议与协议栈全景（M3）

> **模块归属**：模块四（L11–L13） ｜ **架构里程碑**：M3（标准化互联与前后端协议层）
> **核心代码**：`agent_forge/mcp/http_server.py`、`agent_forge/a2a.py`、`agent_forge/streaming.py`、`AGENTS.md`
> **实验脚本**：`labs/v3_03_mcp_http_a2a.py` ｜ **CLI**：`--mcp-http` / `--a2a`

---

## 0. 思考题

1. 为什么 MCP 要从旧版 `/sse` + `/messages` 双端点演进到单一 `/mcp` 端点的 Streamable HTTP？`Mcp-Session-Id` 和 `Accept` 头分别起什么作用？
2. 远程部署 MCP Server 时，为什么不能只用一个管理员账号连接后台数据库？OAuth 2.1 Bearer 鉴权和用户身份透传防的是什么风险？
3. 既然已经有了 MCP，为什么还需要 A2A（Agent2Agent）协议？调用确定性工具和委派自治智能体在状态机与透明度上有什么本质区别？
4. 在企业多智能体系统中，AG-UI、A2A、MCP 和 `AGENTS.md` 四层协议分别连接谁、解决什么问题？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | MCP Streamable HTTP 单端点多路复用（`POST/GET/DELETE /mcp`）与 `Mcp-Session-Id` | `mcp/http_server.py` |
| K2 | MCP 生产安全：OAuth 2.1 Bearer Token 校验与 401 拦截 | `mcp/http_server.py` |
| K3 | A2A 服务发现：`/.well-known/agent-card.json` 能力声明规范 | `a2a.py` |
| K4 | A2A 任务状态机与 JSON-RPC 方法（`tasks/send` / `tasks/get` / `tasks/cancel`） | `a2a.py` |
| K5 | 协议栈四层分工矩阵（MCP vs A2A vs AG-UI vs `AGENTS.md`） | 正文 §3.3 |

---

## 2. 核心概念术语表

| 术语 | 精确定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| **Streamable HTTP** | MCP 新一代远程传输规范，用单个 `/mcp` HTTP 端点按需返回 JSON 或升级 SSE | 易混淆：旧版强制拆成 `/sse` + `/messages` 两个端点，难做无状态负载均衡 | `mcp/http_server.py` |
| **Mcp-Session-Id** | `initialize` 握手时由 Server 签发的会话标识，后续请求必须在 Header 携带 | 反例：不校验 Session 直接放行工具调用，易遭重放或状态混乱 | `MCPSessionRegistry` |
| **Agent Card** | 发布在 `/.well-known/agent-card.json` 的标准元数据，声明 Agent 技能与模态 | 区别：MCP `tools/list` 描述具体函数，Agent Card 描述整个自治 Agent | `a2a.AgentCard` |
| **A2A Task 状态机** | `submitted -> working -> input-required / completed / failed / canceled` | 反例：用同步 RPC 硬等耗时几分钟的远端 Agent 任务直到 HTTP 超时 | `a2a.A2ATask` |

---

## 3. 深入原理

### 3.1 为什么 MCP 从旧版 SSE 演进到 Streamable HTTP
> **【R-1｜MCP 2025-06-18+ Transport 规范】** 旧版 HTTP+SSE 要求客户端始终维持一条长连接 `/sse`，在 Serverless / K8s 水平扩缩容和防火墙场景下极易断连且状态难迁移。**Streamable HTTP** 统一为一个 `/mcp` 端点：
- `POST /mcp`：发 JSON-RPC 请求；`Accept: application/json` 返回普通响应（轻量无状态），`Accept: text/event-stream` 则按需升级为流式 SSE（支持进度推送与多条服务端请求）；
- `GET /mcp`：可选打开独立 SSE 通道接收服务端主动通知；
- `DELETE /mcp`：显式终止并清理 `Mcp-Session-Id`。

### 3.2 A2A：为什么有了 MCP 还需要 Agent2Agent？
- **MCP 是纵向的（Agent ↔ Tool/Data）**：调用的是**无状态或确定性的工具函数**，调用方（Host）知道全部内部参数 Schema；
- **A2A 是横向的（Agent ↔ Agent）**：把外部协作方当成**不透明黑盒自治智能体**（可能由 LangGraph、Spring AI Alibaba 或 CrewAI 各自构建，彼此不共享内部 Prompt、记忆或工具）。通过 `/.well-known/agent-card.json` 发现技能，经 `tasks/send` 提交异步任务，如遇合规风险可流转为 `input-required` 等待人工，再回传 `Artifact`。

### 3.3 2026 AI Agent 四层协议栈全景

| 协议 | 连接双方 | 核心传输 | 解决的核心痛点 |
|---|---|---|---|
| **MCP** | Agent ↔ Tool / Data | `stdio` / **Streamable HTTP** | 消除 N 模型 × M 工具的胶水代码，统一工具/资源/模板接入 |
| **A2A** | Agent ↔ Agent | HTTP + JSON-RPC / gRPC | 解决跨团队、跨框架异构 Agent 的服务发现、长任务状态同步与 Artifact 交换 |
| **AG-UI** | Agent ↔ Frontend UI | HTTP + SSE | 统一前端渲染思考流、工具调用卡片、JSON Patch 状态同步与 HITL 弹窗 |
| **`AGENTS.md`** | Codebase ↔ Agent | 静态 Markdown | 为 Coding/工程 Agent 提供项目目录、测试命令与安全红线标准上下文 |

---

## 4. 时序图（MCP Streamable HTTP + A2A 协同）

```mermaid
sequenceDiagram
    participant E as 采编主编 Agent
    participant C as 合规审核 Agent (A2A)
    participant M as 财经数据 MCP Server (HTTP)
    E->>M: POST /mcp initialize (Bearer Token)
    M-->>E: 200 OK + Mcp-Session-Id
    E->>M: POST /mcp tools/call (Accept: text/event-stream)
    M-->>E: SSE event: message (行情快照)
    E->>C: GET /.well-known/agent-card.json
    C-->>E: AgentCard (skills: compliance_audit)
    E->>C: POST /a2a tasks/send (草稿)
    C-->>E: Task(status=completed / input-required, Artifact)
```

---

## 5. 分层架构图

```mermaid
flowchart TB
    UI["前端/控制台 (AG-UI over SSE)"] <--> Editor["主 Agent (Agent Forge Orchestrator)"]
    Editor <-- "横向 A2A (JSON-RPC + AgentCard)" --> Compliance["远端合规 Agent (A2AServer)"]
    Editor <-- "纵向 MCP (Streamable HTTP + OAuth 2.1)" --> MCPHTTP["远程数据网关 (MCPHTTPServer)"]
    Editor -. "stdio JSON-RPC" .-> MCPLocal["本地 MCP 子进程"]
```

---

## 6. 真实代码落点

- `agent_forge/mcp/http_server.py`：`MCPSessionRegistry`、`MCPHTTPServer`、`MCPStreamableHTTPClient`、`demo_mcp_http_report()`
- `agent_forge/a2a.py`：`AgentCard`、`A2ATask`、`Artifact`、`A2AServer`、`A2AClient`、`demo_a2a_report()`
- `AGENTS.md`：仓库根目录导航与红线规范

---

## 7. 动手实验与验收

```powershell
python3 -m agent_forge --mcp-http --json
python3 -m agent_forge --a2a --json
python3 labs/v3_03_mcp_http_a2a.py
python3 -W error::ResourceWarning -m unittest tests.test_v3_protocols_rag -v
```

---

## 8. 常见误区与生产边界

1. **误区**：把所有微服务都包装成 A2A Agent，或把另一个大 Agent 硬塞进 MCP Tool → **反例**：确定性 API 走 MCP Tool（低开销、强 Schema），需要多轮自主推理和长时状态交互的自治团队才走 A2A。
2. **诚实边界**：本仓库 OAuth 2.1 为静态 Bearer Token 校验演示，生产环境需对接真实 IdP（JWT 签名校验、PKCE、Scoped Token Exchange 与用户级 ReBAC 权限传递）。

---

## 9. 面试高频考点与追问反杀

1. **Q：MCP、A2A、AG-UI 三者是什么关系？面试让你设计跨团队多智能体平台怎么用？**
   - **答题要点**：**AG-UI 管“人对主 Agent”**（前后端流式交互与状态增量），**A2A 管“Agent 对 Agent”**（跨部门/跨框架黑盒能力发现与任务生命周期），**MCP 管“Agent 对工具与数据”**（统一挂接数据库/内部 API）。三者正交互补，不互相替代。
2. **Q：MCP 在企业生产环境落地最关键的 3 个工程问题是什么？**
   - **答题要点**：① 传输选 **Streamable HTTP** 替代 `stdio`，配合负载均衡与 `Mcp-Session-Id` 黏性/共享存储；② **身份与权限穿透**（OAuth 2.1 Token Exchange，防止 Agent 以高权限服务账号替低权限员工越权查数）；③ **工具数量爆炸导致的上下文膨胀与选错工具**（按角色动态暴露/RAG 检索工具描述）。

## 9.5 工程扩展：MCP 多服务管理器与 ACP (Agent Client Protocol)

为了补齐企业级开放协议拼图，Agent Forge 新增两项协议工程能力：

1. **多 MCP Server 统一管理与按任务延迟加载（`agent_forge/mcp/manager.py`）**：
   - `MCPManager` 支持集中管理多套 `stdio` / `Streamable HTTP` MCP 服务配置（`MCPServerConfig`），按任务关键词匹配自动连接并挂载命名空间工具，结束时经由 `close_all()` 确定性回收子进程与 HTTP 句柄（零 `ResourceWarning`）。
   - 演练：`python3 -m agent_forge --mcp-manager` / `GET /api/v1/capabilities/mcp` / `POST /api/v1/capabilities/mcp/auto-load`。
2. **ACP（Agent Client Protocol）客户端会话协议（`agent_forge/acp.py`）**：
   - 面向 IDE / 桌面端 / 终端客户端接入，实现标准 JSON-RPC 生命周期（`initialize` → `session/new` → `session/prompt` → `session/cancel`），支持流式 `session/update` 通知以及高风险写操作的客户端权限确认（未授权返回 `stopReason="permission_denied"`）。
   - 至此仓库完整贯通 **MCP（Agent ↔ 工具/数据）+ A2A（Agent ↔ Agent）+ ACP（Client/IDE ↔ Agent）+ AG-UI（Web UI ↔ Agent）** 四大开放协议。
   - 演练：`python3 -m agent_forge --acp` / `POST /api/v1/capabilities/acp/prompt`。

---

## 10. 参考与链接引用

- `[R-1]` Model Context Protocol Streamable HTTP & Authorization Spec: https://modelcontextprotocol.io/specification/
- `[R-2]` Agent2Agent (A2A) Protocol Specification: https://a2a-protocol.org/ （核心状态机与字段已内嵌正文）
