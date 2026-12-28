# Stage 15 · 人机交互 HITL（审批门 / 中断恢复 / 状态编辑 / 澄清追问）

> **实验**：`labs/stage15_hitl.py`、`labs/stage16_enterprise.py` ｜ **代码**：`agent_forge/hitl.py`、`app.py`、`memory.py`、`web.py`、`ui/streamlit_app.py`
> **难度**：★★★★★ ｜ **前置**：`09`/`14` ｜ **后续**：`16` 企业级整合

---

## 0. 思考题

1. LangGraph 归纳的四类 HITL 模式分别是什么？
2. 为什么人工决策必须是结构化输入而不是阻塞式 `input()`？
3. `Interrupted` 异常如何同时服务交互与非交互两条路径？
4. 两道审批门与高风险工具之间的关系？
5. 跨进程恢复靠什么？为什么恢复后要重算评估与成本？
6. 本项目哪些 HITL 形态是真实现、哪些只在契约里声明？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 四类 HITL 模式与官方定义 | §3.1 |
| K2 | 12-Factor #6 简单启停恢复 / #7 人作为工具调用 | §3.1 |
| K3 | `Interrupted` 控制流异常与非交互挂起 | §3.2 |
| K4 | `pending` 结构与 options 映射 | §3.2 |
| K5 | 控制台审批台的输入解析（正文不被改） | §3.3 |
| K6 | `RunState` 状态机与 SQLite 检查点 | §3.4 |
| K7 | 两道审批门：`edit` → `approve` → 高风险工具 | §3.5 |
| K8 | 人工决策的三种分支（save / approve / reject） | §3.5 |
| K9 | 跨进程恢复与完整轨迹重算 | §3.6 |
| K10 | 两个审核界面（内置 Web `/act` / Streamlit 审批门页） | §3.7 |
| K11 | 审计链与 trace 中的人工决策证据 | §3.8 |
| K12 | 教学边界：未实现的会签 / 鉴权 / 超时 / 改参 | §9 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| HITL | Human-in-the-loop：在关键决策点把人接入控制流 | 不是「出结果后给人看一眼」 | `hitl.py` |
| interrupt | 暂停执行并持久化状态，等待外部输入 | 不是 sleep / 阻塞等待 | `ApprovalGate.require` |
| resume | 用结构化决策从检查点继续，**不重跑已完成节点** | 不是「重新跑一遍」 | `ApprovalGate.resume` / `AgentApp.resume` |
| thread_id | 检查点主键，一次业务运行一个线程 | 不是 run_id；run_id 是轨迹标识 | `RunState.thread_id` |
| pending | 挂起时写入状态的待决事项（id/kind/phase/payload/options） | 不是「打印出来的提示文本」 | `build_pending` |
| decision | `{decision, value, operator, at}` 结构化人工输入 | 不是自由文本；`value` 才是改稿正文 | `_console_loop` / `--decision/--value` |
| 审批门 | 高风险动作执行前的强制拦截点 | 不是内容护栏（`guardrails`）；护栏自动，审批门等人 | `ApprovalGate` |
| 控制流异常 | 用 `Interrupted` 把「挂起」冒泡到组装层统一落盘 | 反例：在工具里吞掉异常导致状态不一致 | `Interrupted` |
| 检查点 | SQLite 中序列化的完整 `RunState` | 内存态重启即丢 | `MemoryStore.save_checkpoint` |
| 编辑终审 | 人工可直接改草稿正文，从检查点继续 | 与「Approve/Reject」是不同模式 | `kind="edit"` + `save` |

---

## 3. 原理

### 3.1 四类模式与官方依据

> **【R-1｜LangGraph interrupt / HITL】** 官方分类内嵌：
> ① **Approve / Reject**：在关键动作（尤其高风险工具）前暂停，人批准或拒绝；
> ② **Review & Edit State**：暂停后让人直接修改状态（如草稿正文），再用修改后的状态继续；
> ③ **Review Tool Calls**：在执行前展示工具名与参数，允许人修改参数或拒绝调用；
> ④ **Multi-turn 澄清**：信息不足时通过 `ask_human` 类工具向人追问，回答作为结构化输入回灌。
> 实现机制是 `interrupt()` 暂停 + `Command(resume=...)` 恢复；**被中断的线程不占用运行资源，可跨进程、跨机器、甚至跨月恢复**，这正是「长时审批」的工程依据。

> **【R-2｜12-Factor Agents #6 / #7】** #6「简单 API 启停恢复」：用最朴素的 save/load 接口让运行可暂停、可恢复、可放到队列里；#7「Contact humans with tool calls」：把「联系人」建模成一次**结构化工具调用**，Agent 能观察其返回值并继续，而不是把人塞进 `input()` 里阻塞。

> **【R-3｜OpenAI《A practical guide to building agents》/ Anthropic《Building effective agents》】** 前者把 **human intervention 列为关键护栏**，并建议按工具风险分级：只读自动执行、中风险校验、**高风险必须人工审核**；后者指出自主 Agent 需要 sandbox、停止条件与 **checkpoint 等待人**。二者共同给出「什么时候必须有人」的判据：**动作不可逆、影响外部世界、或误判代价高于等待成本**。

本项目的对应实现：

| 模式 | 落地 | 状态 |
|---|---|---|
| Approve / Reject | 第二道门 `kind="approve"`，放行后才执行 `archive_article` | ✅ 真实链路 |
| Review & Edit State | 第一道门 `kind="edit"` + `save:<正文>` 覆盖 `scratch["draft"]` | ✅ 真实链路 |
| Review Tool Calls | `options` 中声明 `tool_review: ["approve","reject","edit_args"]` | 🟡 契约已声明，`edit_args` 未接入工具执行路径（§9） |
| Multi-turn 澄清 | `ask_human_tool()` 把问题包装成 `kind="clarify"` 的待审项 | 🟡 可挂起并返回答案，未接入 `AgentLoop` 的工具循环（§9） |

### 3.2 `Interrupted`：让挂起成为可持久化的控制流

```python
class Interrupted(Exception):
    def __init__(self, thread_id: str, pending: dict): ...
```

`ApprovalGate.require(state, kind, payload)` 的固定顺序：

1. `build_pending()` 生成 `{id, kind, created_at, phase, payload, options}`；
2. 写 `state.pending = pending`、`state.phase = f"paused:{kind}"`；
3. `store.save_checkpoint(state)` —— **先落盘**；
4. `tracer.emit("hitl", "ApprovalGate", "interrupt", {...})` —— 留证据；
5. 若 `interactive=False` → `raise Interrupted(thread_id, pending)` 冒泡到 `app.run()`；
6. 若 `interactive=True` → 走 `_console_loop()` 直接返回 decision。

为什么必须是异常而不是返回值：挂起意味着**当前调用栈后面的所有步骤都不能执行**。用返回值需要每一层都判断并提前 return，任何一层漏判都会出现「pending 已设但主流程还在跑」的不一致。异常让组装层在唯一一处 `except Interrupted` 统一收尾。

`app.run()` 的收尾（v2.1 修复点）：

```python
except Interrupted as e:
    self.store.save_checkpoint(state)
    spans.end(root, {"status": "paused"}, status="OK")
    self._write_artifacts(tracer, spans,
                          out=self._checkpoint_out(state), sec=sec,
                          prompt_quality=prompt_quality)
    return RunReport(..., status="paused", paused=e.pending, ...)
```

即：**挂起时也要写 dashboard / 报告 / 成本 / 计划与执行数据**，否则审核台看到的是空面板，`--cost` / `--dashboard` 读到上一次的旧数据。`_checkpoint_out(state)` 带出 `plan / execution / draft / risk_mark / publish` 五个字段。

### 3.3 控制台审批台：输入解析的正确性细节

`_console_loop(pending)` 打印 payload（截断 1600 字符）与 options，然后循环读输入。关键规则：

```python
base = choice.split(":", 1)[0].strip().lower()      # 只归一化「操作名」
if base not in pending["options"]: continue
if base in ("approve", "save", "answer"):
    value = choice.split(":", 1)[1] if ":" in choice else ""   # 正文原样保留
    return {"decision": base, "value": value,
            "operator": "local-editor", "at": time.time()}
```

- **只对冒号前的命令名 lower**，冒号后的改稿正文/回答不做任何大小写、空白、换行改写 —— 这是 v1 修复的真实缺陷（`input().strip().lower()` 会毁掉编辑定稿）。
- `EOFError`（非交互管道 / 无 stdin）降级为 `reject`，避免挂死。
- `""` / `help` 重新打印选项，不误判为拒绝。

`decision` 契约：`{decision: approve|save|reject|answer|edit_args, value: str, operator: str, at: float}`。CLI 的 `--decision` / `--value`、Web 的 `/act` 表单、Streamlit 审批页都映射到同一个契约。

### 3.4 状态机与检查点

`RunState` 是可序列化 dataclass：`run_id / thread_id / phase / turn / messages / scratch / pending / created_at / updated_at`。`scratch` 存放草稿、风险标记、计划、执行报告、发布结果；`pending` 是挂起时的唯一待决事项。

```mermaid
stateDiagram-v2
    [*] --> init: RunState(scenario)
    init --> running: AgentApp.run
    running --> paused_edit: require("edit") + save_checkpoint + Interrupted
    paused_edit --> resumed_edit: resume(thread_id, save|approve|reject)
    resumed_edit --> paused_approve: require("approve")（归档前）
    paused_approve --> resumed_approve: resume(thread_id, approve|reject)
    resumed_approve --> done: 执行/拒绝归档 + _finalize_resume
    paused_edit --> done: reject 直接结束（rejected_at_editor_review）
    done --> [*]
```

| 转换 | 代码 | 不变量 |
|---|---|---|
| `require` | `hitl.py` | pending 写入 **先于** 抛异常 |
| `resume`（gate 层） | `ApprovalGate.resume` | 清 `pending`、`phase=resumed:<kind>`、再落盘、emit `hitl/resume` |
| `resume`（app 层） | `AgentApp.resume` | 不重跑节点，只接上人工决策；写审计链 |
| `_finalize_resume` | `app.py` | 用 `Tracer.load(run_id)` 的**完整轨迹**重算 eval / cost / dashboard / last_report |

> **【R-4｜LangGraph Persistence】** Checkpointer 是 **thread 级短期状态**（会话连续、HITL、time travel、容错），Store 是 **跨 thread 长期记忆**；`InMemorySaver` 重启即丢。本项目的 `MemoryStore`（SQLite）对应 Checkpointer，长期 KV / episodes 对应 Store，见 `09` 讲。

### 3.5 两道审批门与高风险工具

Agent Forge 主链路把「人」放在两个不同性质的位置：

| 门 | kind | 拦截对象 | options | 放行后 |
|---|---|---|---|---|
| ① 编辑终审 | `edit` | 草稿内容质量 / 合规表述 | `approve, save, reject` | 进入第二道门；`save:<正文>` 覆盖 `scratch["draft"]` |
| ② 发布审批 | `approve` | 高风险工具 `archive_article`（对外归档，不可逆） | `approve, reject` | 真正 `R.get("archive_article").run(...)`；拒绝则写 `rejected_at_publish_gate` |

关键设计：**高风险工具在审批前根本不会执行**。`app.resume()` 只在 `kind == "approve" and decision == "approve"` 分支里调用 `archive_article`，并把结果写进 `scratch["publish"]`、emit `tool_result / approved_and_executed`。这对应 OpenAI 的「高风险动作必须人工审核」与 OWASP LLM06「过度代理（Excessive Agency）」防护（`11`）。

三条分支：

```
save + value   → scratch["draft"] = value；emit hitl/edit_state_on_resume
approve        → 归档工具执行；emit tool_result/approved_and_executed
reject（编辑门）→ scratch["publish"] = rejected_at_editor_review，直接 finalize
reject（发布门）→ scratch["publish"] = rejected_at_publish_gate，直接 finalize
```

注意「拒绝」也是**合法终态**：`_finalize_resume` 仍然生成完整报告与评估，而不是抛异常或留半成品。

### 3.6 跨进程恢复：三件容易做错的事

1. **状态**：`MemoryStore(db)` 从同一 SQLite 文件 `load_checkpoint(thread_id)`；`list_pending()` 给审核台列待审线程。
2. **轨迹**：恢复进程新建的 `Tracer` 只有增量事件，必须用 `Tracer.load(run_id)` 重建完整 89 事件视图，否则 `trajectory_score` 退化为 0、`last_report` 变成 2 条事件的半成品（v2.1 修复）。
3. **基础设施**：恢复进程**不重复握手 MCP**（报告里明确写 `status="resume_process_no_new_handshake"`），也不重跑 `bootstrap_knowledge`；span 树沿用首轮快照，不重复建 span。

```python
def _finalize_resume(self, state, thread_id) -> RunReport:
    full = Tracer.load(state.run_id)              # 完整轨迹
    ev = Evaluator(full).run(draft)               # 重算评估
    cost = CostLedger(full).report(...)           # 重算成本
    # 回写 dashboard.json / last_report.json（保留首轮 span 树）
```

### 3.7 两个审核界面（同一数据契约）

| 界面 | 入口 | 行为 |
|---|---|---|
| 内置零依赖 Web | `python3 -m agent_forge --serve` → `/` 的「⑦ 人在回路」区 | `STORE.list_pending()` 列出待审，渲染草稿 / 风险标记 / 表单（`thread_id` 隐藏域、`value` textarea、三个按钮）→ POST `/act` → `APP.resume(tid, decision, value)` |
| Streamlit | `python3 -m streamlit run ui/streamlit_app.py` → 「审批门」页 | 读同一份 `.runtime/dashboard.json` + 检查点，调用 `AgentApp.resume` |
| CLI | `python3 -m agent_forge --resume <thread_id> --decision approve [--value ...]` | 无界面、可脚本化、可 CI 调用 |

三条入口都走同一个 `resume(thread_id, decision, value)`，因此**决策口径不会分裂**；这也是 `14` 讲「统一数据契约」在交互侧的延伸。

### 3.8 证据链

人工决策在三处留痕，缺一不可：

| 位置 | 证据 |
|---|---|
| `Tracer` | `hitl/interrupt`（kind、approval_id、phase、options）、`hitl/resume`（thread_id、approval_id、decision、operator）、`hitl/edit_state_on_resume`（new_chars）、`tool_result/approved_and_executed` |
| `AuditChain` | `audit.append("Editor", "resume", {thread, kind, decision})`，哈希链可校验（`11`） |
| `RunState` | `phase`、`pending` 清空、`scratch["publish"]` 终态 |

Web 控制台的总览页因此能同时展示「计划 DAG 节点 `deferred_to_hitl` 状态」与「审批门待办」，让人工决策在可观测视图里可见。

---

## 4. 流程

### 4.1 跨进程挂起 / 恢复时序

```mermaid
sequenceDiagram
    participant P1 as "进程 A：python3 -m agent_forge"
    participant G as "ApprovalGate"
    participant DB as "SQLite 检查点"
    participant UI as "审核台（Web / Streamlit / CLI）"
    participant P2 as "进程 B：--resume"
    P1->>G: require(state, "edit", payload)
    G->>DB: save_checkpoint(phase=paused:edit, pending=...)
    G->>P1: raise Interrupted(thread_id, pending)
    P1->>P1: _write_artifacts（dashboard / 报告 / 成本落盘）
    P1-->>UI: status=paused + thread_id
    Note over P1,UI: 进程 A 已退出，无阻塞、无资源占用
    UI->>DB: list_pending() → 展示待审
    UI->>P2: --resume <thread_id> --decision save --value "定稿正文"
    P2->>DB: load_checkpoint → pending 清空，phase=resumed:edit
    P2->>DB: 写入改稿后的 draft
    P2->>G: require(state, "approve", 归档预览) → 再次挂起
    UI->>P2: 第二次 --resume ... --decision approve
    P2->>P2: 执行 archive_article（高风险工具）
    P2->>P2: Tracer.load(run_id) 重算 eval / cost / dashboard
    P2-->>UI: status=done + 完整报告
```

| 步 | 输入 | 动作 | 输出 | 失败处理 |
|---|---|---|---|---|
| 1 | 草稿 + 风险标记 | `require("edit")` | pending + 检查点 | 非交互抛 `Interrupted` |
| 2 | Interrupted | 统一落盘 | 面板/报告可用 | 不吞异常 |
| 3 | thread_id + decision | `gate.resume` | `resumed:<kind>` | 无挂起则 `RuntimeError` |
| 4 | `save:<正文>` | 覆盖 scratch 草稿 | 人工定稿 | 空 value 不覆盖 |
| 5 | 第二门 `approve` | 再挂起 | 新 pending | 可跨第三个进程 |
| 6 | 放行 | 执行高风险工具 | `scratch["publish"]` | 拒绝写明确终态 |
| 7 | 完整轨迹 | `_finalize_resume` | 完整报告 | 旧报告 JSON 损坏时按空态重建 |

### 4.2 决策分支流程

```mermaid
flowchart TD
    A["resume(thread_id, decision, value)"] --> B{"pending.kind ?"}
    B -- "edit" --> C{"decision ?"}
    C -- "save + value" --> C1["覆盖 scratch.draft"] --> D["require('approve') → 再次挂起"]
    C -- "approve" --> D
    C -- "reject" --> R1["publish=rejected_at_editor_review"] --> F["_finalize_resume"]
    B -- "approve" --> E{"decision ?"}
    E -- "approve" --> E1["执行 archive_article"] --> F
    E -- "reject" --> R2["publish=rejected_at_publish_gate"] --> F
    F --> G["Tracer.load → Evaluator → CostLedger → 回写 dashboard / last_report"]
    G --> H["status=done"]
```

---

## 5. 框架图：HITL 在系统中的位置

```mermaid
flowchart TB
    subgraph CORE["执行层"]
        X1["Planner / DAGExecutor（03b）"]
        X2["SpecialistAgent / AgentLoop（03a / 08）"]
        X3["高风险工具 archive_article（06）"]
    end
    subgraph GATE["审批层（本讲）"]
        G1["ApprovalGate.require"]
        G2["pending 契约 + options"]
        G3["Interrupted 控制流异常"]
        G4["ApprovalGate.resume"]
        G5["ask_human_tool（人作为工具调用）"]
    end
    subgraph STATE["状态与证据"]
        S1["RunState / SQLite 检查点（09）"]
        S2["Tracer / trace.jsonl（14）"]
        S3["AuditChain 哈希链（11）"]
        S4["dashboard.json / last_report.json"]
    end
    subgraph HUMAN["人工入口"]
        H1["CLI --resume --decision --value"]
        H2["内置 Web /act 表单"]
        H3["Streamlit 审批门页"]
        H4["控制台审批台 --interactive"]
    end
    X1 --> G1
    X2 --> G1
    G1 --> G2 & G3
    G2 --> S1
    G3 --> S2 & S4
    G1 -. "交互态直接返回" .-> H4
    H1 & H2 & H3 --> G4
    G4 --> S1 & S3
    G5 --> G1
    G4 -. "放行后" .-> X3
    S2 -. "Tracer.load 重算" .-> S4
```

| 区域 | 关键不变量 |
|---|---|
| 审批层 | pending 先落盘再抛异常；清 pending 与改 phase 同一次事务语义 |
| 状态与证据 | 三个证据源一致；恢复用完整轨迹 |
| 人工入口 | 全部映射到同一 `resume()` 与同一 decision 契约 |
| 执行层 | 高风险工具只在放行分支执行 |

---

## 6. 代码落点

| 符号 | 签名 | 作用 |
|---|---|---|
| `hitl.py::Interrupted` | `(thread_id, pending)` | 控制流异常，携带挂起上下文 |
| `ApprovalGate.build_pending` | `(kind, state, payload) -> dict` | 生成 pending 与四类 options |
| `ApprovalGate.require` | `(state, kind, payload, on_resume=None) -> dict` | 落盘 + emit + 交互返回 / 非交互抛异常 |
| `ApprovalGate._console_loop` | `(pending) -> dict` | 审批台输入解析（正文不改写） |
| `ApprovalGate.resume` | `(thread_id, decision) -> (RunState, dict)` | 清 pending、改 phase、emit |
| `hitl.py::ask_human_tool` | `(question, state, gate) -> dict` | 把「联系人」建模为结构化工具调用 |
| `types.py::RunState` | dataclass，含 `pending` / `phase` / `scratch` | 可序列化状态载体 |
| `memory.py::MemoryStore.save_checkpoint / load_checkpoint / list_pending` | — | SQLite 检查点 |
| `app.py::AgentApp.run` | `except Interrupted` 分支 | 挂起时统一落盘治理/可视化产物 |
| `app.py::_checkpoint_out` | `(state) -> dict` | 带出 plan / execution / draft / risk_mark / publish |
| `app.py::AgentApp.resume` | `(thread_id, decision, value="") -> RunReport` | 两道门 + 三分支 |
| `app.py::_finalize_resume` | `(state, thread_id) -> RunReport` | 完整轨迹重算评估 / 成本 / 报告 |
| `web.py::Handler.do_POST /act` | 表单 → `APP.resume` | Web 审核台 |
| `ui/streamlit_app.py` 「审批门」页 | — | 主界面审批入口 |

---

## 7. 动手实验与实测

```bash
python3 labs/stage15_hitl.py
python3 labs/stage16_enterprise.py

# 真实主链路（三个进程、两次恢复）
python3 -m agent_forge                                  # status=paused, kind=edit
python3 -m agent_forge --resume <thread_id> --decision approve     # paused, kind=approve
python3 -m agent_forge --resume <thread_id> --decision approve     # done
python3 -m agent_forge --resume <thread_id> --decision save --value "编辑定稿正文"
python3 -m agent_forge --serve                         # Web 审核台 / 总览「⑦ 人在回路」
```

**Stage 15 lab 实测（2026-11-20，v2.2，离线 Mock）**：

```
① 四类 HITL 模式打印齐全
② 挂起：kind=edit options=['approve','save','reject']；状态写入 SQLite
③ 审核台列出待审：['stage9-demo']
④ 恢复后：phase=resumed:edit  pending=None  decision=save
⑤ ask_human 工具：kind=clarify question=这条快讯的数据来源是哪一天？
[PASS] ×5：状态持久化 / 待审可见 / pending 清空 / 决策进 trace / 澄清也是审批门
```

**Stage 16 / 端到端实测**：

```
① 首次运行：status=paused  paused_kind=edit
② 恢复 1  ：status=paused  paused_kind=approve
③ 恢复 2  ：status=done    draft_len=542
④ 首轮 trace 84 事件：span 26 / orchestration 25 / context 7 / llm_call 7 /
   tool_result 4 / multiagent 6 / hitl 1 …
   token in=5838 out=1309，估算成本 $0.016611
   MCP serverInfo={'name':'agent-forge-server','version':'1.0.0'}
   Skills L2 全文=['flash-news-writing','market-attribution','compliance-redline']
[PASS] ×6：全链路 / 两道门 / 跨进程恢复 / MCP 握手 / Skills 审计 / trace+成本
```

完整主链路恢复后轨迹为 **89 事件**、`eval overall=1.0`；差额来自两次恢复进程追加的 `hitl/resume`、`tool_result/approved_and_executed`、`eval/report` 等事件。

---

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 挂起状态持久化 | `load_checkpoint(thread_id) is not None` | K3, K6 |
| 审核台可见 | `len(list_pending()) >= 1` | K2, K10 |
| 恢复清 pending | `resumed.pending is None` | K6 |
| 决策进 trace | 存在 `stage == "hitl"` 的事件 | K11 |
| 两道门生效 | `r1.paused.kind == "edit"`，`r2.paused.kind == "approve"` | K7 |
| 全链路完成 | `r1.status == "paused"` 且 `r3.status == "done"` | K7, K9 |
| 高风险工具受控 | `archive_article` 只在 `kind=approve & decision=approve` 分支执行 | K7 |
| 报告完整 | 恢复后 `eval` 非 null、trace 为完整视图 | K9 |
| 拒绝是合法终态 | `scratch["publish"].status` 为 `rejected_at_*` | K8 |

---

## 9. 常见误区 / 诚实边界 / 从雏形到生产

| 误区 | 正确理解 |
|---|---|
| 「`input()` 等人就是 HITL」 | 阻塞式输入无法跨进程/跨天、无法从 Web 恢复、没有持久化证据 |
| 「审批通过 = 重新跑一遍」 | `resume` 不重跑已完成节点，只接上人工决策 |
| 「挂起时不用写报告」 | 审核台与 `--cost/--dashboard` 此刻就要能看数据 |
| 「拒绝是异常」 | 拒绝是合法终态，仍要产出完整报告与评估 |
| 「恢复进程的 trace 够用」 | 只有增量事件；必须用 `Tracer.load(run_id)` |
| 「把人当工具只是比喻」 | `ask_human_tool` 返回结构化 `answer`，可被 Agent 观察并继续 |

**教学边界（必须如实说明）**：
1. `tool_review` 的 `edit_args` **只声明在 options 契约里**，未接入 `ToolRegistry` 的参数改写路径；`clarify` 的 `ask_human_tool` 可挂起并返回答案，但**未注册进 `AgentLoop` 的可调用工具集**。这两类属于「机制讲清 + 契约可见」，不是完整落地（与 `docs/04` 的 🟡 状态一致）。
2. 无身份鉴权与权限模型：`operator` 固定为 `local-editor`，Web `/act` 无登录、无 CSRF 防护、无审批人与编辑人分离；`web.py` 的全局 `APP` 也不是线程安全的。
3. 无审批超时、到期自动升级、多人会签、审批意见版本化与撤回；检查点无 TTL、无归档、无并发审批锁（同一 thread 并发 resume 会互相覆盖）。
4. `RunState` 是单表单行 JSON 式快照，不是增量 checkpointer；不支持 time travel / 分支回放 / 大状态分片。
5. 未接入真实发布系统：`archive_article` 是本地演示工具，写入 `.runtime/artifacts/published.md`；拒绝分支也不发通知。
6. 生产需要：审批服务化 + 消息队列、幂等 key（`03b` 的 `IdempotencyCache` 思路）、WORM 审计存储、Policy-as-Code 判定哪些工具必须过门、审批 SLA 监控（`14`）。

---

## 10. 动手验证题
1. 为什么 `ApprovalGate.require` 必须**先** `save_checkpoint` 再 `raise Interrupted`？若顺序反过来，进程在两步之间被杀会发生什么？
2. 同一 `thread_id` 被两个审核员同时 `--resume`（一个 approve、一个 reject），会出现什么问题？如何用 `pending["id"]` 做乐观锁？
3. 若把 `archive_article` 改成幂等工具，是否还需要第二道审批门？（提示：风险不只来自重复执行，还来自**对外影响与合规授权**）
4. 为什么拒绝分支也要走 `_finalize_resume` 生成完整评估，而不是直接返回 `aborted`？

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | LangChain《Making it easier to build HITL agents with interrupt》 | https://www.langchain.com/blog/making-it-easier-to-build-human-in-the-loop-agents-with-interrupt | §3.1 |
| [R-2] | 12-Factor Agents #6 / #7 | https://github.com/humanlayer/12-factor-agents | §3.1, §3.2 |
| [R-3] | OpenAI《A practical guide to building agents》；Anthropic《Building effective agents》 | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf ｜ https://www.anthropic.com/research/building-effective-agents | §3.1, §3.5 |
| [R-4] | LangGraph Persistence（Checkpointer / Store） | https://docs.langchain.com/oss/python/langgraph/persistence | §3.4 |
| [R-5] | Google ADK / Google Cloud 架构组件指南（HITL checkpoints） | https://google.github.io/adk-docs/ ｜ https://cloud.google.com/architecture/choose-agentic-ai-architecture-components | §3.1 |
| [R-6] | OpenAI Agents SDK（resumable approval flows / human_in_the_loop） | https://openai.github.io/openai-agents-python/ | §3.1 |

---

> 上一讲：[14 评估、链路追踪与可视化](14-评估链路追踪与可视化.md) ｜ 下一讲：[16 企业级整合](16-企业级整合.md) ｜ [索引](README.md)

---

## 工程深化：Browser Use / Computer Use 工程选型与人机边界

当 Agent 需要直接操作浏览器或桌面 GUI 时，工程选型核心在于平衡**通用性、Token 成本与定位精度**：

| 方案 | Token 成本 | 定位精度与速度 | 盲区 |
|---|---|---|---|
| **DOM / Accessibility Tree** | 低（比截图省 5–10×） | 语义与选择器精准、速度快 | Canvas / WebGL、PDF、远程桌面、高度混淆前端 |
| **纯视觉截图（Pixel / SoM 编号框）** | 高（图像 Token 消耗大） | 跨平台通用，不依赖 DOM | 分辨率缩放易坐标漂移、易受弹窗遮挡 |
| **Hybrid 混合模式（生产推荐）** | 可控 | 兼顾高精度与全界面覆盖 | 实现复杂度略高 |

**生产落地三层防护**：优先读压缩后的 Accessibility Tree 定位元素，仅在 Canvas / 视觉校验或点击失败时截取局部图交由 VLM + SoM 兜底；对页面内容做提示注入隔离；对登录、支付、提交等不可逆动作强制加**域名白名单 + HITL 审批门**。
