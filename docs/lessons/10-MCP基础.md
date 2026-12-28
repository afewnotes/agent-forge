# Stage 10 · MCP 基础（开发与调用）

> **实验**：`labs/stage10_mcp_basics.py` ｜ **代码**：`agent_forge/mcp/server.py`、`client.py`、`tools.py`
> **难度**：★★★★☆ ｜ **前置**：`09` ｜ **后续**：`11` MCP 进阶与安全

---

## 0. 思考题

1. MCP 的三类原语是什么，与普通函数工具有何不同？
2. 为什么 stdio 传输里「日志写 stderr」是铁律？
3. `tools/list` 的运行时发现为什么比硬编码更重要？
4. 为什么 Client 和 Server 都要做白名单？
5. 协议错误为什么要转成 `ToolResult` 而不是抛异常？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | Host / Client / Server 三角与「USB-C」定位 | §3.1 |
| K2 | 三类原语 tools / resources / prompts | §3.2 |
| K3 | JSON-RPC 2.0 与 stdio 帧（一行一个 JSON） | §3.3 |
| K4 | `initialize` 握手：protocolVersion / serverInfo / capabilities / instructions | §3.4 |
| K5 | stdout 纪律：日志走 stderr | §3.5 |
| K6 | `tools/list` 运行时发现 → 本地注册 | §3.6 |
| K7 | `tools/call` 与 Server 侧白名单 | §3.7 |
| K8 | 协议错误作为结构化 `ToolResult` 返回 | §3.8 |
| K9 | 双端最小权限与子进程管道关闭 | §3.9 |
| K10 | MCP vs Skills vs 普通工具 | §3.10 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| MCP | Model Context Protocol，模型与外部能力之间的开放协议 | 不是「另一个 Agent 框架」 | `mcp/*` |
| Host | 运行 Agent 的应用（本项目 `app.py`） | 不是 Server | — |
| Client | Host 内与 Server 通信的一端 | 一个 Client 对应一个 Server 会话 | `MCPClient` |
| Server | 暴露 tools/resources/prompts 的独立进程 | 不是「HTTP 服务」；本项目是 stdio 子进程 | `server.py` |
| tools | 模型可调用的动作（有 inputSchema） | 与 resources 区分：tools 有副作用可能 | `TOOLS` |
| resources | 可读取的上下文数据（URI 标识） | 不是工具调用 | `RESOURCES` |
| prompts | 可复用的提示模板 | 不是 Skill 文件 | `PROMPTS` |
| JSON-RPC | `{jsonrpc, id, method, params}` / `{jsonrpc, id, result|error}` | 不是 REST；通知没有 id 且**不响应** | `handle()` |
| stdio 传输 | 一行一个 JSON 消息，父子进程通过管道交换 | 不是 socket；stdout 被协议独占 | `client.py` |
| 运行时发现 | `tools/list` 返回什么就注册什么 | 不是把工具名写死在 Client | `mcp_tools()` |

---

## 3. 原理

### 3.1 为什么需要协议

> **【R-1｜modelcontextprotocol.io 官方文档】** MCP 被类比为 **USB-C**：用统一接口把 LLM 应用连接到外部数据源与工具。架构是 **Host → Client → Server**：Host 内可有多个 Client，每个 Client 与一个 Server 保持会话；Server 暴露三类原语 **tools / resources / prompts**。传输支持 **stdio**（本地子进程）与 **Streamable HTTP**（远程），消息层是 **JSON-RPC 2.0**。

没有协议时，每个 Agent 项目都要为每种数据源写一套适配；有协议后，Server 可被不同 Host 复用，工具清单通过发现获得。

### 3.2 三类原语

| 原语 | 方法 | 本项目内容 |
|---|---|---|
| tools | `tools/list` / `tools/call` | `market_snapshot`、`calendar_events`、`fetch_raw_news`、`glossary_lookup`（4 个，全部只读、虚构数据） |
| resources | `resources/list` / `resources/read` | `agent://…` 开头的合规红线等资源 |
| prompts | `prompts/list` | 可复用的快讯提示模板 |

区分要点：**tools 是动作**（可能改变外部状态，需权限），**resources 是数据**（只读上下文，需标注不可信），**prompts 是模板**（可复用的指令片段）。

### 3.3 JSON-RPC 与 stdio 帧

请求 / 响应：

```json
{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
{"jsonrpc":"2.0","id":1,"result":{"tools":[...]}}
```

错误：

```json
{"jsonrpc":"2.0","id":2,"error":{"code":-32602,"message":"工具不在白名单: xyz"}}
```

通知（如 `notifications/initialized`）**没有 id，Server 返回 `None` 不响应**——若误回一条消息，会打乱 Client 按 id 匹配的读取顺序。

`Server.handle()` 的真实分支：

```python
def handle(req: dict) -> dict | None:
    if req.get("method","").startswith("notifications/"):
        return None
    ...
    if method == "tools/call":
        if name not in {t["name"] for t in TOOLS}:
            return _error(rid, -32602, f"工具不在白名单: {name}")
```

### 3.4 `initialize` 握手

```
Client → {"method":"initialize","params":{"protocolVersion":"2025-06-18", ...}}
Server ← {"serverInfo":{"name":"agent-forge-server","version":"1.0.0"},
          "protocolVersion":"2025-06-18","capabilities":{...},"instructions":"..."}
Client → notifications/initialized（单向，不期待响应）
```

`SERVER_INFO` / `PROTOCOL_VERSION = "2025-06-18"` 写在 `server.py`。`instructions` 是 Server 给 Host 的使用说明（例如「数据均为虚构演示值」）。

### 3.5 stdout 纪律

stdio 传输下 **stdout 是协议通道**：任何 `print()` 调试、日志、traceback 都会变成非法 JSON 帧，让 Client 解析失败。因此 `server.py` 模块文档第一条就写：

> **所有日志写 stderr，stdout 只输出协议 JSON（否则会破坏 JSON-RPC 帧）。**

`main()` 里异常用 `traceback.print_exc(file=sys.stderr)`。`11` 讲会把这条升级为安全默认值的一部分。

> **【R-2｜MCP 官方 stdio / 安全规范】** 官方明确 STDIO server 不得向 stdout 写非协议内容，并要求本地安全默认值、最小权限、工具来源校验；远程传输建议 OAuth 2.1。本项目用 stdio + 白名单演示本地最小权限。

### 3.6 运行时发现 → 本地注册

```mermaid
sequenceDiagram
    participant H as "app.py（Host）"
    participant C as "MCPClient"
    participant S as "server.py 子进程"
    participant R as "ToolRegistry"
    H->>C: "connect()"
    C->>S: "spawn python3 -m agent_forge.mcp.server"
    C->>S: "initialize"
    S-->>C: "serverInfo / instructions / capabilities"
    C->>S: "notifications/initialized（不期待响应）"
    C->>S: "tools/list"
    S-->>C: "4 个工具 schema"
    C->>R: "mcp_tools(client, REGISTRY) 包装注册"
    H->>C: "call_tool('market_snapshot', {symbol:'XAUUSD'})"
    C->>S: "tools/call"
    S-->>C: "result（含 XAUUSD 演示数据）"
    C-->>H: "ToolResult(ok=True, ...) / 失败时 ok=False"
```

注册用的是工厂函数 `make_runner(client, name)` **固定闭包参数**——早期用 lambda 导致所有工具都指向最后一个 name，是真实修过的 bug。另一个坑是**二次 `json.dumps`**：MCP 返回已经是文本，Registry 再序列化一次会让结果变成带引号的字符串。

### 3.7 Server 侧白名单

`tools/call` 先校验 `name in {t["name"] for t in TOOLS}`，不在白名单返回 `-32602`。这是**第二道**权限：Client 侧也做风险分级与 schema 映射（第一道）。双端校验的理由：Server 可能被其它 Host 连接，不能假设 Client 一定可信。

### 3.8 协议错误不抛穿 loop

```python
def call_tool(self, name, arguments) -> ToolResult:
    try:
        r = self.request("tools/call", {"name": name, "arguments": arguments})
    except RuntimeError as e:
        return ToolResult(False, None, f"MCP 调用失败: {e}")
```

原因：MCP 是外部进程，超时/解析失败/工具拒绝都是**预期内的运行事件**，应像普通工具失败一样进入 `08` 的错误压缩与重试，而不是让整个 Agent 崩溃。

### 3.9 子进程生命周期

`close()` 显式关闭 `stdin/stdout/stderr` 三根管道，必要时 `terminate()` / `kill()`。否则 Windows 下 `-W error::ResourceWarning` 会报未关闭管道，且进程可能残留。`app.close()` 在主链路结束时调用。

### 3.10 MCP vs Skills vs 普通工具

| | 提供 | 边界 | 加载方式 |
|---|---|---|---|
| 普通工具 | 本地函数能力 | 同进程 | 启动时注册 |
| **MCP** | 跨进程/跨语言能力协议 | 独立 Server，可远程 | **运行时发现** |
| Skills | 做事规范与流程 | 文件资产 | 命中时渐进加载（`02`） |

三者可同时使用：MCP 给「能调什么」，Skill 给「按什么规范调」，Registry 给上层统一调用面。

---

## 4. 流程：完整调用

```mermaid
flowchart TD
    A["app.bootstrap()"] --> B["MCPClient.connect() 起子进程"]
    B --> C["initialize 握手"]
    C --> D["tools/list 发现 4 个工具"]
    D --> E["包装成 Tool(source='mcp') 注册 REGISTRY"]
    E --> F["主链路 Agent 产出 tool_call"]
    F --> G{"Server 白名单校验"}
    G -- "通过" --> H["执行只读演示数据函数"]
    G -- "拒绝" --> I["JSON-RPC error -32602"]
    H --> J["result → ToolResult(ok=True)"]
    I --> K["ToolResult(ok=False, error)"]
    J --> L["AgentLoop 回灌 role=tool 消息"]
    K --> M["错误压缩 / 重试 / 或向人求助"]
    L --> N["app.close() 关闭三根管道"]
    M --> N
```

| 步 | 输入 | 输出 | 失败处理 |
|---|---|---|---|
| 2–3 | spawn | serverInfo | 子进程起不来 → 降级本地工具 |
| 4 | `tools/list` | 4 schema | 空清单则跳过注册 |
| 6–7 | `tools/call` | result/error | 结构化 `ToolResult` |
| 9 | 关闭 | 无残留进程 | terminate/kill 兜底 |

---

## 5. 框架图

```mermaid
flowchart LR
    subgraph HOST["Host 进程：app.py"]
        H1["AgentLoop / Orchestrator"]
        H2["MCPClient（JSON-RPC 客户端）"]
        H3["ToolRegistry（本地 + MCP）"]
    end
    subgraph SERVER["Server 子进程：mcp/server.py"]
        S1["handle(req) 分发"]
        S2["TOOLS / RESOURCES / PROMPTS"]
        S3["白名单校验"]
        S4["只读演示数据 agent_forge/data/*.json"]
    end
    H1 --> H3
    H3 -. "统一 Tool 接口" .-> H1
    H2 -- "stdin：一行一个 JSON" --> S1
    S1 -- "stdout：仅协议 JSON" --> H2
    S1 -. "stderr：日志/异常" .-> LOG["stderr（不污染帧）"]
    S1 --> S2 --> S3 --> S4
```

| 边界 | 规则 |
|---|---|
| stdout | 只发 JSON-RPC 响应 |
| stderr | 所有日志 / traceback |
| Client | 按 id 匹配响应，通知不等待 |
| Server | 未知工具一律拒绝 |

---

## 6. 代码落点

| 符号 | 签名 / 常量 | 作用 |
|---|---|---|
| `server.py` | `SERVER_INFO`, `PROTOCOL_VERSION="2025-06-18"`, `TOOLS/RESOURCES/PROMPTS` | Server 元数据与原语 |
| `server.py::handle` | `(req) -> dict | None` | 方法分发；通知返回 None |
| `server.py::main` | stdio 读循环 | 独立启动 `python3 -m agent_forge.mcp.server` |
| `client.py::MCPClient` | `connect / request / notify / call_tool / read_resource / list_prompts / close` | 客户端 |
| `client.py::mcp_tools` | `(client, registry) -> list[str]` | 发现并注册 |
| `app.py::bootstrap` | 组装 MCP + 本地工具 | 主链路 |
| `guardrails/security` | 风险分级 / 白名单（见 `11`） | 双端最小权限 |

---

## 7. 动手实验

```bash
python3 labs/stage10_mcp_basics.py
python3 -m agent_forge.mcp.server          # 独立启动 Server（stdin 等待 JSON-RPC）
python3 -m agent_forge --no-mcp --json     # 对照：不启 MCP，只用本地工具
```

`labs/stage10` 的 6 项 `[PASS]`：握手拿到 `serverInfo.name == "agent-forge-server"`、工具是运行时发现而非硬编码（4 个）、工具已注册进本地 Registry、`tools/call` 真实返回含 `XAUUSD` 的数据、Server 侧白名单拦截未授权工具（`not bad.ok`）。

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 握手 | `info["serverInfo"]["name"] == "agent-forge-server"` | K4 |
| 发现 | `len(info["tools"]) == 4` | K6 |
| 注册 | `all(REGISTRY.get(n) for n in names)` | K6 |
| 调用 | `r.ok and "XAUUSD" in r.as_content()` | K7 |
| 白名单 | 未知工具 `not bad.ok` | K7, K9 |

补充自检：能解释为什么通知不能回复（K3）、为什么日志必须走 stderr（K5）。

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「MCP 就是远程函数调用」 | 还有 resources / prompts / notifications，且是开放协议 |
| 「在 Server 里 print 调试没事」 | 会污染 stdout 帧，Client 解析直接失败 |
| 「工具清单写死在 Client 更省事」 | 失去发现能力；Server 升级就不同步 |
| 「协议异常应该抛给上层」 | 外部进程故障是预期事件，转成结构化结果 |
| 「MCP 与 Skills 二选一」 | 正交：一个给能力协议，一个给做事规范 |

**到生产的差距**：Streamable HTTP + OAuth 2.1、MCP Registry 与版本管理、远程 Server 鉴权、资源订阅、采样 sampling、并发会话与连接池、超时与熔断策略（`11` 展开）。

---

## 10. 动手验证题
1. 若 Server 在 `notifications/initialized` 后回了一条响应，Client 会怎样？（提示：按 id 匹配错位，后续响应被当成上一条）
2. 为什么 `tools/call` 的白名单要放在 Server 而不是只放 Client？（提示：Server 可能被不可信 Host 直连）

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | MCP 官方文档（架构 / 原语 / 传输） | https://modelcontextprotocol.io | §3.1–§3.3 |
| [R-2] | MCP 安全最佳实践 / stdio 规范 | https://modelcontextprotocol.io/specification | §3.5, §3.9 |
| [R-3] | Claude Academy · Introduction to MCP | https://anthropic.com/learn/build-with-claude | 课程顺序 |
| [R-4] | Hello-Agents 第 10 章（MCP/A2A/ANP） | https://github.com/datawhalechina/Hello-Agents | §3.10 |
| [R-5] | MCP quickstart weather server | https://modelcontextprotocol.io/quickstart/server | 对照实验 |

---

> 上一讲：[09 记忆系统](09-记忆系统.md) ｜ 下一讲：[11 MCP 进阶与安全治理](11-MCP进阶与安全治理.md) ｜ [索引](README.md)

---

## 工程深化：MCP vs 原生 Function Calling vs CLI / Code Execution

不是所有工具都该封装成 MCP Server。三种接入方式在生态复用、上下文开销与数据处理能力上各有清晰边界：

| 方案 | 核心优势 | 典型短板 | 最佳适用场景 |
|---|---|---|---|
| **MCP** | 跨客户端 `N+M` 标准化发现、统一 OAuth/RBAC 治理与生态复用 | 一次性挂载 50+ 工具会吃掉 15K–30K Schema Token，显著拉低选型准确率 | 跨宿主复用的企业连接器与外部 SaaS 能力 |
| **原生 Function Calling** | 协议最薄、延迟最低、与业务代码紧耦合可控 | 无法直接被外部第三方宿主复用 | 应用内部高频核心原子工具 |
| **CLI / Code Execution（CodeAct）** | 模型写脚本在沙箱内完成循环、过滤与聚合，只把 20 行摘要回传上下文 | 需要代码沙箱隔离与安全审计 | 大批量日志/表格聚合、多步数据管道与复杂组合调用 |
