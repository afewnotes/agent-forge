# V1 · AI 网关、AG-UI 流式传输、代码沙箱与结构化输出（M0–M1）

> **模块归属**：模块一（L02–L03）& 模块二（L06） ｜ **架构里程碑**：M0–M1（可控模型网关与安全执行内核）
> **核心代码**：`agent_forge/gateway.py`、`agent_forge/streaming.py`、`agent_forge/sandbox.py`、`agent_forge/structured.py`、`agent_forge/web.py`
> **实验脚本**：`labs/v3_01_gateway_streaming_sandbox.py` ｜ **CLI**：`--gateway` / `--stream` / `--sandbox` / `--structured`

---

## 0. 思考题

1. 企业级 AI 网关的限流、配额、分层路由与主备降级应按什么顺序拦截请求？为什么测试环境的流量不能直接用全局限流挡？
2. 为什么大模型流式输出首选 SSE 而不是 WebSocket？`TTFT` 和 `TPOT` 分别反映哪一段体验，流发到一半后端报错怎么通知前端？
3. 为什么在沙箱里只禁止 `import os` 仍然会被 `().__class__.__mro__[1].__subclasses__()` 绕过？AST 白名单 + 隔离进程分别防哪一层？
4. 开启 JSON 模式后为什么还会出现类型错（如把布尔值当整数）或枚举越界？校验修复环为什么要设最大重试次数？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 令牌桶限流（Token Bucket）与多租户配额隔离（`TenantQuota`） | `gateway.py` |
| K2 | 模型分层路由（strong / balanced / fast）与主备自动降级 | `gateway.py` |
| K3 | TTFT（首字延迟）与 TPOT（单 Token 生成延迟）指标口径 | `gateway.py`, `streaming.py` |
| K4 | AG-UI 标准 SSE 事件生命周期（`RUN_*` / `TOOL_CALL_*` / `TEXT_MESSAGE_*` / `STATE_DELTA` / `HITL_REQUIRED`） | `streaming.py`, `web.py` |
| K5 | AST 静态白名单拦截 + `python -I` 进程隔离 + 墙钟超时熔断 | `sandbox.py` |
| K6 | 容错 JSON 抽取 + `SchemaSpec` 校验 + 错误回灌修复环 | `structured.py` |

---

## 2. 核心概念术语表

| 术语 | 精确定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| **AI 网关** | 位于应用与多模型供应商之间的控制平面，承担限流、配额、路由、降级与统一遥测 | 反例：业务代码里写死 `api_key` 和 `if/else` 调接口 | `gateway.AIGateway` |
| **TTFT / TPOT** | TTFT 为请求发出到收到首个输出 token 的耗时；TPOT 为后续每个输出 token 的平均耗时 | 反例：只看总耗时，导致长回复把流式卡顿掩盖掉 | `streaming.measure_stream_metrics` |
| **AG-UI 协议** | Agent-User Interaction Protocol，通过 HTTP+SSE 标准化文本流、工具状态、状态增量与 HITL 事件 | 反例：每个后端自定义 JSON 格式，前端被迫写死解析 | `streaming.AGUIEvent` |
| **代码沙箱** | 具备独立文件系统、受限环境变量、模块白名单与超时强杀的执行容器/进程 | 反例：直接 `exec(llm_code)`，等同给模型开了宿主机 root shell | `sandbox.CodeSandbox` |
| **修复环** | 解析或 Schema 校验失败时，把具体报错字段与约束回灌模型触发重试 | 反例：解析失败直接抛异常或只让模型“再试一次”不给错因 | `structured.StructuredOutputRunner` |

---

## 3. 深入原理

### 3.1 AI 网关：四级漏斗拦截与路由
> **【R-1｜企业级 AI 网关最佳实践】** 生产高并发场景下，单个死循环 Agent 或突发流量可以在几分钟内打穿全公司预算或触发上游 429 限流雪崩。网关必须按照 **令牌桶限流 → 租户配额校验 → 复杂度路由 → 主备熔断降级** 的顺序处理每一次模型调用。

1. **令牌桶限流（`TokenBucketLimiter`）**：按固定速率 `rate_per_sec` 补充令牌，桶上限 `capacity` 允许可控突发；线程锁保护保证并发准确，耗尽即快速失败（429），保护上游不被打垮。
2. **多租户配额（`TenantQuota`）**：每个业务线独立统计 `used_tokens` 与 `used_cost_usd`，防止测试环境或低优先级任务挤占核心生产预算。
3. **分层路由（`ModelRouter`）**：规划/合规审核路由到 `strong`，撰稿路由到 `balanced`，采集/抽取路由到 `fast`；主端点异常时无缝切换备用模型并记入 `status="fallback"`。

### 3.2 AG-UI over SSE 流式传输
> **【R-2｜AG-UI 规范】** 相比 WebSocket，SSE（`Content-Type: text/event-stream`）基于标准 HTTP、天然支持浏览器 `EventSource` 断线重连且完美穿过企业网关/Nginx。

标准事件帧格式：
```text
event: TOOL_CALL_START
data: {"type": "TOOL_CALL_START", "step": "analyst", "payload": {"toolName": "market_snapshot"}}

```
`web.py` 新增 `/api/stream`，浏览器点击「连接实时 SSE 事件流」即可用原生 `EventSource` 实时接收事件。

### 3.3 安全代码沙箱（AST + 隔离进程）
当 Agent 需要运行统计脚本（如计算 XAUUSD 日内均价与波动率）时，必须经过**两道防线**：
1. **静态 AST 检查（`ASTSafetyChecker`）**：遍历抽象语法树，仅放行 `math / statistics / json / datetime / decimal / collections / itertools`，拦截 `eval / exec / open / __import__` 以及 `__subclasses__` 等双下划线反射逃逸链；
2. **动态隔离执行（`CodeSandbox`）**：写入 `TemporaryDirectory`，以 `python -I`（忽略用户站点包与环境变量）+ 清空环境变量 + `timeout_s` 墙钟超时 + 输出截断执行。

### 3.4 结构化输出强校验修复环
`extract_json()` 自动剥离 Markdown 代码围栏与尾逗号，随后交给 `SchemaSpec.validate()` 校验类型（特别防 Python `isinstance(True, int) == True` 陷阱）、枚举集合、数值上下界与数组最小长度；若失败，把精确报错拼成 `feedback` 传入下一轮 `generator_fn(attempt, feedback)`，直到通过或达到 `max_retries`。

---

## 4. 流程图（网关与流式/修复主链路）

```mermaid
flowchart LR
    Req["请求(tenant, role)"] --> TB{"令牌桶限流"}
    TB -- "拒绝(429)" --> R429["快速失败记录"]
    TB -- "放行" --> TQ{"租户配额检查"}
    TQ -- "超额" --> RQ["配额拦截"]
    TQ -- "通过" --> MR["ModelRouter 档位路由"]
    MR --> LLM["Primary/Fallback 调用"]
    LLM --> SSE["AG-UI SSE 事件流"]
    LLM --> Struct["extract_json + SchemaSpec"]
    Struct -- "校验失败" --> Repair["错误回灌自修复"]
    Repair --> LLM
```

| 步骤 | 动作 | 失败处置 |
|---|---|---|
| 1 | 令牌桶扣除 1 个请求令牌 | 返回 `status="rate_limited"` |
| 2 | 校验租户剩余 Token 与美元预算 | 返回 `status="quota_exceeded"` |
| 3 | 按 `role` 与 `complexity` 选取模型档位 | 主端点异常自动切换备用模型 |
| 4 | 产出 AG-UI SSE 流或进入 Schema 修复环 | 超出 `max_retries` 返回失败轨迹 |

---

## 5. 分层架构图

```mermaid
flowchart TB
    subgraph Interface["接口与流式层"]
        Web["web.py (/api/stream, /api/health)"]
        Stream["streaming.py (AGUIEvent, SSE)"]
    end
    subgraph Control["网关与契约控制层"]
        GW["gateway.py (Limiter / Quota / Router)"]
        Struct["structured.py (SchemaSpec / Repair)"]
    end
    subgraph Exec["安全执行层"]
        SB["sandbox.py (ASTChecker + python -I)"]
    end
    Web --> Stream
    GW --> Stream
    GW --> Struct
    Exec --> Web
```

---

## 6. 真实代码落点

- `agent_forge/gateway.py`：`TokenBucketLimiter`、`TenantQuota`、`ModelRouter`、`AIGateway.invoke()`、`demo_gateway_report()`
- `agent_forge/streaming.py`：`AGUIEvent`、`format_sse()`、`stream_scenario()`、`measure_stream_metrics()`
- `agent_forge/sandbox.py`：`ASTSafetyChecker.check()`、`CodeSandbox.run()`、`demo_sandbox_report()`
- `agent_forge/structured.py`：`SchemaSpec.validate()`、`extract_json()`、`StructuredOutputRunner.run_with_repair()`
- `agent_forge/web.py`：`GET /api/health`、`GET /api/stream`

---

## 7. 动手实验与验收

```powershell
python3 -m agent_forge --gateway --json
python3 -m agent_forge --stream --json
python3 -m agent_forge --sandbox --json
python3 -m agent_forge --structured --json
python3 labs/v3_01_gateway_streaming_sandbox.py
python3 -W error::ResourceWarning -m unittest tests.test_v3_runtime -v
```

**验收标准**：`v3_01_gateway_streaming_sandbox.py` 输出 `FAIL=0`；`tests.test_v3_runtime` 12 项全绿；网关四类状态、沙箱 1 成功 + 3 拦截、结构化 3 轮修复全部复现。

---

## 8. 常见误区与生产边界

1. **误区**：以为用 `re.sub` 过滤字符串 `"os"` 就能防代码注入 → **反例**：`__import__('o'+'s')` 或 `getattr(__builtins__, ...)` 轻松绕过，必须走 AST 树级别检查 + OS/容器级隔离。
2. **诚实边界**：`CodeSandbox` 为教学级进程沙箱（无 cgroups 内存/CPU 强隔离与网络命名空间），生产高危多租户执行应使用 **Firecracker / gVisor / E2B**。

---

## 9. 面试高频考点

1. **Q：高并发场景下 AI 网关怎么设计？如何防止单租户或死循环 Agent 打爆预算？**
   - **答题要点**：四道防线——① 令牌桶限流（QPS/TPM 双维度）；② 多租户预算与日配额隔离；③ 复杂度分层路由 + Primary/Fallback 熔断；④ 上下游统一 TTFT/TPOT 与成本归属埋点。
   - **追问要点**：如果问“流式 SSE 报错发生在已经发了一半 HTTP 200 响应之后怎么办？”——回答：**SSE 一旦发出 `200 OK` 头部就不能再改 HTTP 状态码，必须在流内发送标准错误事件（如 AG-UI 的 `RUN_ERROR`）并显式关闭流，同时保留已生成前缀用于断点或重试**。
2. **Q：为什么有了 Constrained Decoding 还需要校验修复环？**
   - **答题要点**：受限解码只保语法（JSON 合法、字段名存在），但无法覆盖跨字段业务约束（如 `risk_level=HIGH` 时必须附带 `reason`）或某些开源/本地小模型不支持严格 grammar；因此需要“受限解码 + Schema 业务校验 + 错误回灌修复环”双保险。
3. **Q：Python 沙箱里为什么只靠禁止 `import os` 仍然不安全？**
   - **答题要点**：利用 `().__class__.__mro__[1].__subclasses__()` 无需任何 `import` 即可沿着对象继承链找到 `os._wrap_close` 或 `subprocess.Popen` 实现 RCE。因此 AST 必须同时拦截双下划线魔术属性与危险内置函数，且外部需隔离进程/MicroVM。

---

## 10. 参考与链接引用

- `[R-1]` AG-UI Protocol Specification (HTTP + SSE): https://docs.ag-ui.com/
- `[R-2]` OpenAI Structured Outputs & E2B Code Sandbox Concepts: https://platform.openai.com/docs/guides/structured-outputs （核心原理与代码已内嵌正文）

---

## 工程深化：沙箱五方案选型与 429 重试风暴治理

### 1. 代码执行沙箱五方案对比

| 方案 | 内核隔离强度 | 典型冷启动 | Python/C 扩展生态 | 生产定位 |
|---|---|---|---|---|
| **Firecracker MicroVM（E2B / Modal）** | 独立内核（强） | ~125ms（快照恢复） | 完整 Linux / pip | 多租户不可信 LLM 代码执行首选基线 |
| **gVisor / Kata Containers** | 拦截系统调用 / 轻虚机（强） | ~100–300ms | 较完整（I/O 有损耗） | Kubernetes 原生安全隔离场景 |
| **WASM（WASI）** | 内存沙箱（强） | < 5ms | NumPy/Pandas 与网络受限 | 轻量插件、纯计算/边缘函数 |
| **普通 Docker** | 共享宿主机内核（弱） | ~100ms | 完整 | 仅限内部可信脚本，严禁裸跑未知 LLM 代码 |
| **`python -I` 进程隔离** | 无内核隔离 | < 20ms | 完整 | 仅限本地单机教学与开发演示 |

### 2. 429 重试风暴（Retry Storm）与分层重试放大

多层框架各自默认重试会相乘放大（例如 `SDK 3× × 编排层 3× × Agent Loop 3× = 27×`），且部分厂商把 429 拒绝请求仍计入每分钟限额；同时硬配额 429（如 `enforced_spend_limit_reached` 无 `Retry-After` 头）重试多少次都必败。

**企业网关治理四原则**：
1. **单一重试归属权**：仅底层 Client 执行瞬时重试，关闭 SDK 与上层隐式重试；
2. **区分可重试与硬配额 429**：严格遵守 `Retry-After` + Full Jitter 指数退避，硬配额直接熔断/切备路；
3. **发送前 Token 令牌桶准入**：同时约束 RPM / ITPM / OTPM / 并发数，并按响应真实 `usage` 结算修正，把等待留在本地队列；
4. **前后台优先级队列隔离**：防止夜间批处理任务打满配额饿死在线交互对话。
