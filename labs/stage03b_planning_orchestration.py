"""Stage 3b · 任务拆解与 DAG 编排：Planner → Plan(DAG) → Executor → Re-planner。

官方依据：Anthropic《Introduction to subagents》「Decompose complex tasks across
parallel Claude subagents and orchestrate them deterministically」；
《Building effective agents》orchestrator-workers / parallelization；
OpenAI 指南「prompt agents to break down tasks」「define clear actions」。
社区依据：Plan-and-Solve(ACL23) / ReWOO(23) / LLMCompiler(ICML24, 依赖图并行) /
LangGraph Plan-and-Execute 官方教程（planner-executor-replanner）；12-Factor #8。
学习起点：与固定线性工作流（如静态 StateGraph）对照——这里把「固定图」升级为
「运行时生成、可失败重规划、可并行、可回放」的执行计划。
"""
from _bootstrap import header, check  # noqa: E402
from findesk.observability import SpanTracer  # noqa: E402
from findesk.orchestrator import BudgetGuard, DAGExecutor  # noqa: E402
from findesk.planner import Plan, Planner  # noqa: E402
from findesk.tracing import Tracer  # noqa: E402

header(3, "任务拆解与 DAG 编排",
       "Anthropic Introduction to subagents / Building effective agents（拆解+确定性编排+并行）",
       "LLMCompiler 依赖图并行；LangGraph Plan-and-Execute 三节点；12-Factor #8 Own your control flow",
       "线性工作流经验可直接迁移；重点补『计划由谁生成、失败谁重排、并行怎么调度』")

GOAL = "生成一条贵金属快讯草稿，附事实依据与风险标记，并完成合规复核与编辑终审"
TOOLS = {"fetch_raw_news", "market_snapshot", "calendar_events",
         "glossary_lookup", "fact_check", "archive_article"}

print("\n① 任务拆解（Planner 只产出计划，不执行）")
planner = Planner()
plan = planner.decompose(GOAL, available_tools=TOOLS, want_publish=True)
layers = plan.layers()
print(f"   source={plan.source} hash={plan.plan_hash} steps={[s.id for s in plan.steps]}")
print(f"   分层={[[s.id for s in l] for l in layers]}")
check("计划通过结构/依赖/能力校验", plan.validate(Planner.ROLES, TOOLS) == [])
check("拓扑分层且首层可并行", len(layers) >= 3 and len(layers[0]) >= 2)
check("计划可序列化往返且 hash 稳定",
      Plan.from_dict(plan.to_dict()).plan_hash == plan.plan_hash)
check("计划可被人工先审（Mermaid 图）", "flowchart" in plan.mermaid())

print("\n② 确定性编排（真并行 + 状态机 + span）")
tracer = Tracer("lab-plan")
spans = SpanTracer(tracer)
calls = []


def handler(step, feed):
    calls.append(step.id)
    return (f"{step.id} 结果：事实 归因 合规 事实依据 风险标记 RISK:LOW "
            f"上游={';'.join(str(feed.get(d, ''))[:20] for d in step.depends_on)}")


ex = DAGExecutor(plan, handler, tracer, max_workers=3, spans=spans,
                 budget=BudgetGuard(max_steps=24, max_cost_usd=0.2),
                 replanner=lambda p, sid, err, obs: planner.replan(p, sid, err, obs))
rep = ex.run({"_goal": GOAL})
print(f"   status={rep.status} layers={rep.layers} peak={rep.parallel_peak}")
check("DAG 全程执行成功", rep.status == "succeeded")
check("同层真并行（峰值≥2）", rep.parallel_peak >= 2)
check("每个节点有 StepResult", all(r.status in ("succeeded", "cached", "skipped", "deferred_to_hitl")
                                for r in rep.results.values()))
check("span 形成父子树与关键路径",
      len(spans.tree()) >= 1 and len(spans.summary()["critical_path"]) >= 3)

print("\n③ 幂等重放（同一计划+同一输入不应重复执行）")
before = len(calls)
ex2 = DAGExecutor(plan, handler, Tracer("lab-plan-replay"), cache=ex.cache)
rep2 = ex2.run({"_goal": GOAL})
check("幂等缓存命中且不重复调用", rep2.cache["hits"] >= 4 and len(calls) == before)

print("\n④ 失败 → 动态重规划（re-planner）")
tr2 = Tracer("lab-replan")
failed = []


def flaky(step, feed):
    if step.id == "analyze":
        raise RuntimeError("模拟行情工具不可用")
    return f"{step.id} 结果：事实 归因 合规 事实依据 风险标记 RISK:LOW"


ex3 = DAGExecutor(planner.decompose(GOAL, available_tools=TOOLS), flaky, tr2,
                  replanner=lambda p, sid, err, obs: planner.replan(p, sid, err, obs))
r3 = ex3.run({"_goal": GOAL})
print(f"   status={r3.status} replans={r3.replans} layers={r3.layers}")
check("失败触发重规划并动态插入恢复节点",
      r3.status == "succeeded" and len(r3.replans) == 1
      and r3.results.get("analyze_recover", None) is not None
      and r3.results["analyze_recover"].status == "succeeded")

print("\n⑤ 预算护栏与快照恢复")
ex4 = DAGExecutor(planner.decompose(GOAL, available_tools=TOOLS), handler,
                  Tracer("lab-budget"), budget=BudgetGuard(max_steps=1))
r4 = ex4.run({"_goal": GOAL})
check("步数预算耗尽即停止", r4.status == "budget_exceeded")
snap = ex.snapshot()
ex5 = DAGExecutor(plan, handler, Tracer("lab-restore"))
ex5.restore(snap)
r5 = ex5.run({"_goal": GOAL})
check("快照恢复后已完成节点不重跑", r5.status == "succeeded" and len(r5.layers) == 0)

print("\n⑥ 对照：这个场景为什么不用纯 ReAct")
print("   计划先于执行 → 可人工先审、可审计、可并行；失败只影响局部并触发 replan；")
print("   纯 ReAct 每一步都重新推理，路径不可预审，独立工具也无法并行。")
