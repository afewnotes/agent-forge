# Stage 03b · 任务拆解与 DAG 编排

> **实验**：`labs/stage03b_planning_orchestration.py` ｜ **代码**：`agent_forge/planner.py`、`orchestrator.py`、`agents.py`
> **难度**：★★★★★（全课程最难，建议精读）｜ **前置**：`03a` ｜ **后续**：`04`

---

## 0. 思考题

1. 计划为什么必须是一等可序列化对象？
2. 模型生成的计划不可信时怎么兜底？
3. 同层并行的调度循环怎么写？
4. 节点失败后为什么既要重试、又要重规划、还要补偿？
5. 幂等键由什么组成？
6. 快照恢复时最容易踩的坑是什么？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | Plan-and-Execute 学术与工程脉络 | §3.1 |
| K2 | `StepSpec` 全部字段与输出契约 `acceptance` | §3.2 |
| K3 | `Plan.validate()` 六类校验 + Kahn 环检测 | §3.3 |
| K4 | `layers()` 拓扑分层与并行依据 | §3.4 |
| K5 | 计划 hash / 序列化往返 / Mermaid 人工先审 | §3.5 |
| K6 | `Planner.decompose()`：routing、模板、LLM 计划、三级降级 | §3.6 |
| K7 | `replan()`：下线失败节点、激活降级路径、改指依赖 | §3.7 |
| K8 | DAGExecutor 八状态与主循环 | §3.8 |
| K9 | 条件路由 `when`、gate 延迟、线程池超时 | §3.9 |
| K10 | `BudgetGuard` 三重停止 + 告警 + 熔断 | §3.10 |
| K11 | 幂等键、重试退避、`acceptance` 断言 | §3.11 |
| K12 | Saga 补偿、快照 `snapshot()/restore()` | §3.12 |
| K13 | span 父子树与 `ExecutionReport` | §3.13 |
| K14 | 实测数据（5 层 / 峰值并行 2 / 89 事件） | §7 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| Plan | 目标 + 有序 `StepSpec` 集合 + 版本 + 来源 + 重规划日志 | 不是执行器；它只描述「要做什么」 | `planner.py::Plan` |
| StepSpec | 一个可调度最小任务单元 | 不是函数调用；含依赖、验收、降级、补偿元数据 | `planner.py::StepSpec` |
| DAG | 步骤间依赖构成的有向无环图 | 有环必须拒绝调度，不能「跑着看」 | `Plan._has_cycle` |
| 拓扑分层 | 把无依赖的节点归入同层，同层可真并行 | 不是「按书写顺序分组」 | `Plan.layers()` |
| 输出契约 | `acceptance` 必需子串/字段，执行后由代码断言 | 不是提示里「请包含」 | `_execute_step` |
| 重规划 replan | 失败后动态改写剩余计划，保留已完成结果 | 不是「重试一次」；会改变计划集合与 hash | `Planner.replan` |
| 幂等键 | `sha256(plan_hash + step.input_digest(context))` | 不是「按 step id 缓存」；计划版本变了必须重算 | `IdempotencyCache.key` |
| Saga 补偿 | 失败/预算耗尽时按完成逆序回滚有副作用的节点 | 不是数据库事务回滚；是业务补偿动作 | `_compensate` |
| 快照 | 结果 + 上下文 + 缓存的可序列化集合 | 不是把内存对象 pickle 下来 | `DAGExecutor.snapshot` |
| 预算护栏 | 步数 / 成本 / 墙钟三重停止条件 | 不是「成本控制报告」，是运行时熔断器 | `BudgetGuard` |
| `deferred_to_hitl` | 计划里可见但交由人工阶段执行的 gate | 不是「跳过」；状态要可审计 | `DAGExecutor` |

---

## 3. 原理

### 3.1 学术与工程脉络：为什么「先计划再并行」

```
ReAct(2022)                 边想边做，串行
→ Plan-and-Solve(ACL23)     先出完整计划再逐步解
→ ReWOO(2023)               计划里用 #E1 占位符表示上游结果
→ LLMCompiler(ICML24)       把计划编译成依赖图，独立任务并行执行
→ Plan-and-Execute(2024)    planner / executor / re-planner 三角色
→ 推理模型内化规划(2025)     模型自身承担部分规划，但工程上仍需可审计的 DAG
```

> **【R-1｜LLMCompiler (Kim et al., ICML 2024)】** 论文把自然语言计划编译成**任务依赖图**，由 task-fetching unit 并行发起独立调用，报告相对 ReAct 最多 **3.7× 延迟改善、6.7× 成本改善**。这是「先计划 → 分层并行」的量化依据，也是本项目把 `Plan.layers()` 直接交给 `ThreadPoolExecutor` 的理由。

> **【R-2｜Anthropic《Introduction to subagents》】** 官方要求「Decompose complex tasks across parallel Claude subagents and **orchestrate them deterministically**」；《Building effective agents》补充 orchestrator-workers 模式（中心 LLM 动态拆解、worker 执行、中心汇总）并强调「先找最简单方案，必要时才加复杂度」。本项目对应：`Planner.decompose` 拆、`DAGExecutor` 确定性调度、`Orchestrator` 汇总。

### 3.2 `StepSpec`：把「一步」写成可校验的数据

```python
@dataclass
class StepSpec:
    id: str; title: str
    kind: str = "agent"           # agent | tool | evaluate | gate | aggregate
    role: str = "assistant"
    depends_on: list[str] = ...   # 上游节点 id
    tools: list[str] = ...
    skills_hint: str = ""
    acceptance: list[str] = ...   # 输出契约：必需子串
    risk: str = "low"             # low | medium | high
    retries: int = 1
    timeout_s: float = 15.0
    fallback: str = ""            # 失败后的降级 step id / "skip" / "single_agent"
    compensate: str = ""          # Saga 补偿动作名
    when: str = ""                # 条件执行，形如 "publish=true&..."
    max_output_chars: int = 1500  # 子 Agent 只回传蒸馏摘要（03a）
```

`acceptance` 是最容易被低估的字段：它让「评估标准清晰」成为可执行的断言，而不是主观判断。`input_digest(context)` 只取**本步真正消费的上游输出**（`depends_on`），不带全局噪声，这是幂等键稳定的前提。

### 3.3 `Plan.validate()`：模型生成的计划一律先审

| 校验 | 失败示例 |
|---|---|
| 重复步骤 id | 两个 `collect` |
| 空计划 | LLM 返回 `{"steps":[]}` |
| 未知 kind | `"kind":"magic"` |
| 依赖不存在 | `depends_on:["ghost"]` |
| 未知角色 / 不可用工具 | 引用了未注册工具 |
| 风险等级非法 | `"risk":"critical"` |
| **环检测（Kahn）** | A→B→C→A |

Kahn 算法：统计入度 → 入度 0 入队 → 逐个出队并减邻节点入度 → 若访问数 < 节点数则有环。**有环计划绝不执行**，降级到最小可执行模板。

### 3.4 `layers()` 拓扑分层

```python
done = set(); remaining = list(self.steps)
while remaining:
    layer = [s for s in remaining if all(d in done for d in s.depends_on)]
    out.append(layer); done.update(s.id for s in layer)
    remaining = [s for s in remaining if s.id not in done]
```

同层节点彼此无依赖 → 可真并行。实测主链路计划分 **5 层**、峰值并行 **2**（`collect` 与 `analyze` 同层）。

### 3.5 计划是一等状态：hash / 序列化 / 人工先审

- `plan_hash = sha256(goal + steps + version)[:12]`：计划变更可检测，也是幂等键的一部分；
- `to_dict() / from_dict()`：可写进检查点、可跨进程回放；
- `mermaid()`：输出 `flowchart LR` 图，**人工可在执行前先审计划**（`15` 的 HITL 形态之一）；
- `source` 字段如实标注 `llm` / `template` / `replan` / `template(llm_fallback)`，不把模板计划伪装成模型生成。

### 3.6 `Planner.decompose()`：三级降级

```mermaid
flowchart TD
    A["目标 + 可用工具集"] --> B{"allow_llm ?<br/>（真实端点 + Key）"}
    B -- "是" --> C["_llm_plan：要求只输出 JSON"]
    C --> D{"正则取到 JSON 且校验通过 ?"}
    D -- "是" --> E["source=llm"]
    D -- "否" --> F["source=template(llm_fallback) + 记录原因"]
    B -- "否" --> G{"意图是简报/问答/术语 ?"}
    G -- "是" --> H["_simple_template（单 Agent 优先）"]
    G -- "否" --> I["_flash_template（采集/分析可并行 + gate）"]
    E --> J["Plan.validate(ROLES, tools)"]
    F --> J; H --> J; I --> J
    J --> K{"校验通过 ?"}
    K -- "是" --> L["emit(decompose) → 返回 Plan"]
    K -- "否" --> M["降级最小计划<br/>source=template(validated_fallback)"]
    M --> L
```

`_flash_template` **不是固定流水线换皮**：按目标关键词决定是否加 `analyze` 节点、按 `available_tools` 裁剪每个节点的工具、按 `want_publish` 决定是否加 `publish_gate`，初始 DAG 只保留主流程节点，避免冗余节点污染计划图。

**诚实边界**：离线 Mock 不产出合法 JSON 计划，所以默认走模板并在 trace 里标 `source=template`；只有配了真实端点才会尝试模型驱动拆解，解析/校验失败自动回退。

### 3.7 `replan()`：失败后动态改写剩余计划

步骤：① 从计划移除失败节点；② 若配置了显式 `fallback` 则激活之（去掉 `when` 条件），否则按需动态插入 `{failed_step_id}_recover`（单 Agent 直出最小可用结果，继承 `timeout_s` 与 `max_output_chars`）；③ 把原本依赖失败节点的边**改指到恢复节点**；④ 清理未被激活的条件节点；⑤ `version+1`、`source="replan"`、追加 `replan_log(failed, error, observation, activated, ts)`；⑥ 新计划也要 `validate()`，不合法则保守保留原结构并跳过失败节点。

> **【R-3｜LangGraph Plan-and-Execute 官方教程】** 该教程把系统分成 planner / executor / **re-planner** 三个角色：执行后把结果与观察交回 re-planner 决定「继续还是改计划」。本项目的 `DAGExecutor` 在检测到失败时调用 `self.replanner(plan, bad.step_id, bad.error, bad.output[:200])`，即 re-planner 回调；`BudgetGuard.max_replans=1` 防止反复重规划烧成本。

工程细节：若通过 `fallback` 激活了带 `when` 条件的预设节点，它此前可能被标成 `skipped`，需要在 `replan_applied` 分支清除旧状态，否则降级路径不会被调度。见 `orchestrator.py` 的 `replan_applied` 分支。

### 3.8 DAGExecutor：八状态与主循环

```python
PENDING, RUNNING, SUCCEEDED, FAILED, SKIPPED, CACHED, DEFERRED, COMPENSATED
```

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running : "进入 ready 层"
    running --> succeeded : "acceptance 满足"
    running --> cached : "幂等命中"
    running --> failed : "重试耗尽 / 超时 / 异常"
    pending --> skipped : "when 条件不满足"
    pending --> deferred_to_hitl : "kind in skip_kinds（gate）"
    failed --> pending : "replan 激活降级节点（清旧状态）"
    succeeded --> compensated : "预算耗尽 / 熔断 → Saga 逆序回滚"
    deferred_to_hitl --> [*] : "交由 HITL 阶段（15 讲）"
    succeeded --> [*]
```

主循环每轮：算 `pending` → 取第一个含 pending 的拓扑层 → 条件过滤 → 分离 deferred gate → 预算/熔断检查 → 提交线程池 → 汇总结果写 `ctx` → 若有失败则重规划或补偿终止 → 收口把未调度节点标 `skipped`。

### 3.9 条件路由、gate 延迟与超时

- `_condition(step, ctx)`：解析 `when="k=v&k2=v2"`，bool 自动转 `true/false`，全部满足才执行；
- `skip_kinds={"gate"}`：审批门在计划图里可见、状态记为 `deferred_to_hitl`，但**不在并发线程里调 `input()`**，交给 `15` 讲的 HITL 阶段；
- `ThreadPoolExecutor(max_workers=min(3, len(ready)))` + `wait(futures, timeout=max(timeout_s)+1)`；未完成 future `cancel()` 并记 `FAILED("执行超时")`；
- handler 抛异常也不许炸引擎，统一转成 `StepResult(FAILED, ...)`。

### 3.10 `BudgetGuard`：三重停止 + 告警 + 熔断

| 字段 | 默认值 | 含义 |
|---|---|---|
| `max_steps` | 24 | 步数上限 |
| `max_cost_usd` | 0.20 | 成本上限（从 tracer 实时汇总） |
| `max_seconds` | 90.0 | 墙钟上限 |
| `max_replans` | 1 | 重规划次数上限 |
| `warn_ratio` | 0.80 | 用量达到 80% 告警 |

`check()` 返回 `(ok, reason, metrics)`；任一上限触发 → `status=budget_exceeded` → 触发补偿 → 停。`CircuitBreaker` 连续 3 次失败打开，避免故障节点被重试/重规划反复拉起。

> **【R-4｜OWASP LLM10:2025 Unbounded Consumption】** 自主循环必须有配额与预算，否则失败重试、死循环、重规划会无限放大推理开销。上表即该条目的运行时落地；`04` 讲还有一层**报告级**的 `CostLedger.check()`，两者分工：这里是**熔断**，那里是**账目与门禁**。

### 3.11 幂等、重试与输出契约

```python
key = sha256(plan.plan_hash + "|" + step.input_digest(ctx))[:20]
if cache.get(key): return StepResult(status=CACHED)
for attempt in range(1, step.retries + 2):
    out = handler(step, feed)
    missing = [a for a in step.acceptance if a not in out]
    if not missing: cache.put(key, ...); return SUCCEEDED
    sleep(min(0.01 * attempt, 0.05))       # 指数退避（演示短间隔）
return FAILED(last_error)
```

三点：① 键含 `plan_hash`，计划一变缓存自然失效；② `input_digest` 只吃 `depends_on`，避免无关上下文变化导致缓存 miss；③ `acceptance` 不满足也算失败并重试，而不是「差一点就算过」。

> **【R-5｜12-Factor Agents #5 / #8】** #5「统一执行状态与业务状态」、#8「Own your control flow」；生产里幂等通常由 Temporal / 队列的 idempotency key 承担，本项目用内存态 + 可序列化快照演示同一机制。

### 3.12 Saga 补偿与快照恢复

`_compensate()` 按 `reversed(plan.steps)` 找出**已完成且声明了 `compensate`** 的节点，调用 `on_compensate` 回调并把状态改为 `COMPENSATED`，每步 emit 事件。

`snapshot()` = `{plan, results, context(strings only), cache}`；`restore()` 把 `results` 反解成 `StepResult`，把 `context` 放进 `_restored_context`（**注意：`context` 是字符串输出，不能当 `StepResult` 再取 `.output`**——这是真实修过的 bug）。恢复后已成功节点不重跑，实测 `r5.layers == 0`。

> **【R-6｜Temporal durable execution / LangGraph Persistence】** 长时工作流要能在进程重启后续跑，靠的是「事件/状态可持久化 + 幂等重放」。本项目的快照是教学级实现：无外部队列、无 exactly-once 保证；生产用 Postgres checkpointer / Temporal，见 `09`、`16`。

### 3.13 span 与执行报告

`run()` 建立 `invoke_agent` 根 span → 每层一个 `layer-N` span（parent=root）→ 每步一个 `step:xxx` span（parent=layer）。`ExecutionReport` 含 `plan_id / plan_hash / status / results / layers / replans / compensated / budget / parallel_peak / cache / duration_ms`，`to_dict()` 写入 `state.scratch["execution"]`，供 dashboard 与 Streamlit 渲染泳道图（`14`）。

---

## 4. 流程：完整调度循环

```mermaid
flowchart TD
    A["run(initial_context)"] --> B["创建 invoke_agent root span"]
    B --> C["计算 pending 集合"]
    C --> D{"pending 为空 ?"}
    D -- "是" --> Z["收口：未调度节点标 skipped → ExecutionReport"]
    D -- "否" --> E["Plan.layers() 取第一个含 pending 的层"]
    E --> F["_condition 过滤 → skipped / ready"]
    F --> G["分离 kind=gate → deferred_to_hitl"]
    G --> H["BudgetGuard.check(步数/成本/墙钟)"]
    H --> I{"ok ?"}
    I -- "否" --> J["budget_exceeded → _compensate → 结束"]
    I -- "是" --> K{"CircuitBreaker.open ?"}
    K -- "是" --> L["failed → 补偿 → 结束"]
    K -- "否" --> M["ThreadPoolExecutor 提交 ready"]
    M --> N["wait(timeout) / 超时节点标 FAILED"]
    N --> O["结果写 ctx、emit step_done、更新熔断"]
    O --> P{"本层有 FAILED ?"}
    P -- "否" --> C
    P -- "是" --> Q{"replanner 存在且重规划次数未用完 ?"}
    Q -- "是" --> R["replan → 清旧 skipped / 移除失败结果 → continue"]
    R --> C
    Q -- "否" --> S["failed → 补偿 → 结束"]
```

| 阶段 | 关键数据 | 失败语义 |
|---|---|---|
| 计划 | `Plan(plan_hash, version)` | 校验失败降级最小计划 |
| 分层 | `list[list[StepSpec]]` | 有环直接拒绝 |
| 执行 | `StepResult` | 重试 → 重规划 → 补偿 |
| 收口 | `ExecutionReport` | 状态可审计、可恢复 |

---

## 5. 框架图与数据关系

```mermaid
flowchart TD
    subgraph P["planner.py（只产出计划，不执行）"]
        P1["Planner.decompose / _llm_plan / replan"]
        P2["Plan: validate / layers / plan_hash / mermaid / to_dict"]
        P3["StepSpec: id/kind/role/depends_on/tools/acceptance/<br/>risk/retries/timeout/fallback/compensate/when"]
    end
    subgraph E["orchestrator.py（只执行，不改计划语义）"]
        E1["DAGExecutor.run / _execute_step / _condition"]
        E2["BudgetGuard / IdempotencyCache / CircuitBreaker"]
        E3["_compensate / snapshot / restore"]
        E4["StepResult / ExecutionReport"]
    end
    subgraph A["agents.py（装配）"]
        A1["Orchestrator：注入 handler / replanner / skip_kinds"]
        A2["SpecialistAgent：节点内小循环（03a）"]
    end
    subgraph OBS["observability.py / memory.py"]
        O1["SpanTracer 父子树"]
        O2["RunState.scratch['execution'] / 检查点"]
    end
    P1 --> P2 --> P3
    P2 --> E1
    E2 --> E1; E3 --> E1
    A1 --> P1; A1 --> E1; A2 --> A1
    E1 --> O1; E4 --> O2
```

```mermaid
classDiagram
    class Plan {
        +str goal
        +list~StepSpec~ steps
        +str plan_id
        +int version
        +str source
        +validate() list~str~
        +layers() list~list~StepSpec~~
        +plan_hash str
        +mermaid() str
    }
    class StepSpec {
        +str id
        +str kind
        +list depends_on
        +list acceptance
        +str fallback
        +str when
        +input_digest(ctx) str
    }
    class StepResult {
        +str step_id
        +str status
        +str output
        +int attempts
        +str idempotency_key
    }
    class ExecutionReport {
        +str status
        +dict results
        +list layers
        +list replans
        +int parallel_peak
    }
    Plan "1" *-- "n" StepSpec
    ExecutionReport "1" *-- "n" StepResult
```

---

## 6. 代码落点

| 文件 | 关键符号 |
|---|---|
| `planner.py` | `STEP_KINDS`, `StepSpec`, `Plan.validate/_has_cycle/layers/plan_hash/mermaid/to_dict/from_dict`, `_flash_template`, `_simple_template`, `Planner.decompose/_llm_plan/replan` |
| `orchestrator.py` | 8 个状态常量, `StepResult`, `BudgetGuard`, `IdempotencyCache`, `CircuitBreaker`, `ExecutionReport`, `DAGExecutor.run/_execute_step/_condition/_compensate/snapshot/restore/report_text` |
| `agents.py` | `Orchestrator.run`（装配 `Planner` + `DAGExecutor` + `replanner` 回调）、`_result()` |
| `app.py` | `_checkpoint_out()` 带出 plan/execution，`_finalize_resume()` 回写报告 |
| `tracing.py` | `Tracer.emit()` 线程安全；`Tracer.load()` 从 `trace.jsonl` 重建完整轨迹 |

装配片段（真实代码）：

```python
plan = self.planner.decompose(task, scenario=state.scenario,
                              available_tools=tools, want_publish=want_publish)
ex = DAGExecutor(plan, handler, self.tracer, max_workers=3, spans=self.spans,
                 parent_span=self.parent_span,
                 budget=BudgetGuard(...), cache=IdempotencyCache(),
                 replanner=lambda p, sid, err, obs: self.planner.replan(p, sid, err, obs),
                 skip_kinds={"gate"})
report = ex.run({"_goal": task})
state.scratch["execution"] = report.to_dict()   # v2.1 修复：执行报告进检查点
```

---

## 7. 动手实验与实测

```bash
python3 labs/stage03b_planning_orchestration.py
python3 -m agent_forge --json                 # 看 plan.source / execution.layers / parallel_peak
python3 -m agent_forge --dashboard           # 泳道图与 DAG 图数据
```

实测（2026-11-20，v2.2）：主链路 Plan DAG **5 层**、峰值并行 **2**；完整 trace **89 事件**、`eval overall=1.0`；重规划与降级节点被正确激活；成本护栏「放行」。

`labs/stage03b` 的 13 项 `[PASS]` 覆盖：计划校验、拓扑分层、序列化往返与 hash 稳定、Mermaid 可人工先审、DAG 全程成功、峰值并行≥2、每节点有 `StepResult`、span 父子树与关键路径、幂等命中不重复调用（hits≥4）、失败触发重规划并激活降级节点、步数预算耗尽停止、快照恢复后已完成节点不重跑。

## 8. 验收标准

| `[PASS]` 项 | 判据 | 知识点 |
|---|---|---|
| 计划通过结构/依赖/能力校验 | `plan.validate(...) == []` | K3 |
| 拓扑分层且首层可并行 | `len(layers)>=3 and len(layers[0])>=2` | K4 |
| 计划可序列化往返且 hash 稳定 | `from_dict(to_dict())` 后 hash 不变 | K5 |
| 计划可被人工先审 | `"flowchart" in plan.mermaid()` | K5 |
| 同层真并行 | `report.parallel_peak >= 2` | K4, K8 |
| 幂等缓存命中且不重复调用 | `cache.hits>=4` 且调用数不变 | K11 |
| 失败触发重规划 | `replans` 非空且降级节点成功 | K7 |
| 步数预算耗尽即停止 | `status=="budget_exceeded"` | K10 |
| 快照恢复后已完成节点不重跑 | `len(run().layers)==0` | K12 |

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「计划用模型生成才叫 Agent」 | 模板计划 + 确定性执行往往更可靠；`source` 如实标注即可 |
| 「DAG 就是流程图」 | DAG 是**可校验、可执行、可重排、可快照**的数据结构 |
| 「重试就够了，不用重规划」 | 工具永久性不可用时重试只会烧钱，需要换路径 |
| 「幂等按 step id 缓存」 | 计划版本与上游输入变了必须重算，否则复用错误结果 |
| 「快照直接 pickle 内存对象」 | 要可跨版本/跨进程；`context` 是字符串不是 `StepResult` |
| 「gate 节点在线程里 input() 等审批」 | 并发 + 阻塞输入会死锁；必须 deferred 到 HITL 阶段 |

**到生产的差距**：内存线程池 → 分布式队列 / Temporal；内存缓存 → Redis / DB 幂等表；快照 → Postgres checkpointer；单 plan_hash → 版本化计划仓库；补偿 → 真实业务反向操作与对账。

---

## 10. 动手验证题
1. 若把 `BudgetGuard.max_replans` 从 1 改成 3，什么情况下会显著增加成本而收益为零？（提示：永久性故障 + 每次重规划都要重新调度层）
2. `acceptance` 用「子串包含」做断言有什么漏洞？在真实系统里你会换成什么？（提示：`05` 的 golden 回归 / JSON Schema / 结构化输出）
3. 为什么 `publish_gate` 必须 `deferred_to_hitl` 而不是 `skipped`？（提示：审计要能证明「这道门存在且被人工处理过」）

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | LLMCompiler (ICML 2024) | https://arxiv.org/abs/2312.04511 | §3.1 并行与量化收益 |
| [R-2] | Anthropic《Building effective agents》 | https://www.anthropic.com/research/building-effective-agents | §3.1, §3.10 |
| [R-3] | LangChain《Plan-and-Execute》/ Functional API | https://www.langchain.com/blog/introducing-the-langgraph-functional-api | §3.7 |
| [R-4] | OWASP Top 10 for LLM 2025 · LLM10 | https://genai.owasp.org/llm-top-10/ | §3.10 |
| [R-5] | 12-Factor Agents #5/#8 | https://github.com/humanlayer/12-factor-agents | §3.11 |
| [R-6] | Temporal Durable Execution / LangGraph Persistence | https://docs.langchain.com/oss/python/langgraph/persistence | §3.12 |
| [R-7] | OpenAI《A practical guide to building agents》 | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf | §3.6 拆任务 |
| [R-8] | Claude Academy · Introduction to subagents | https://anthropic.com/learn/build-with-claude | 课程顺序 |

---

> 上一讲：[03a Subagents](03a-Subagents角色分工与上下文隔离.md) ｜ 下一讲：[04 成本控制](04-成本控制与模型分层.md) ｜ [索引](README.md)

---

## 工程深化：Durable Execution、毒丸事件与死信队列（DLQ）

### 1. 长耗时 Agent 的 Durable Execution（Temporal / Checkpointer）

运行数十分钟的长任务随时可能遭遇进程重启或上游超时。Durable Execution 的核心是将**确定性编排逻辑（Workflow）**与**非确定性外部交互（LLM 调用、写数据库、发消息等 Activity）**严格解耦：

- 每次已完成的 LLM 响应写入持久化事件日志（Event History），重启回放时直接读取历史返回值，绝不重复计费重调模型；
- 所有外部写操作必须携带基于 `(workflow_id, step_id)` 生成的确定性 `Idempotency-Key`；
- 跨系统部分写入失败时走 Saga 补偿，并通过 Activity Heartbeat 检测僵尸任务与触发人工接管。

### 2. 异步队列中的毒丸事件（Poison Pill）与死信队列（DLQ）

在异步文档解析或工单多 Agent 队列中，单条格式损坏、引用已删资源或触发确定性 Bug 的“毒丸消息”若无限重试，会占满 Worker 拖垮所有健康任务：

1. **有界 Redrive 策略**：在 SQS / RabbitMQ / Pub/Sub / Service Bus 中区分瞬时网络错与终态 Schema 错，超过重试次数或耗时上限即转入 DLQ；
2. **保留完整排障现场**：DLQ 消息需保留原始 Payload、`error_reason`、`attempt_count`、`workflow_id`、`handler_version` 与时间戳，方便直接定位失败的工具参数；
3. **受控幂等重放**：根因修复后执行人工/受控重放，复用稳定 `Idempotency-Key` 并核查状态机，避免先前部分成功的副作用被重复执行，也不允许在主队列与 DLQ 之间自动无限反弹。
