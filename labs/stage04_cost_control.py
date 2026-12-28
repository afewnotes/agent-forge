"""Stage 4 · 成本控制：预算护栏、逐节点归属、模型分层、缓存节省。

官方依据：Anthropic《Choosing the right effort level in Claude Code》（effort 决定
模型为任务投入多少资源，默认档通常正确）、《Building with the Claude API》
production patterns；OpenAI 指南「先用最强模型建 eval 基线，再在准确率不降的节点
换小模型」；OTel GenAI 语义约定按 span 归属 token/成本；OWASP LLM10:2025
Unbounded Consumption（必须有预算与配额）。
社区依据：12-Factor #3 Own your context window；harness-books 成本治理。
学习起点：如果已接 Langfuse 逐节点成本报表，本阶段重点补『预算是运行时停止条件』而非事后账单。
"""
from _bootstrap import header, check  # noqa: E402
from findesk.costing import CostLedger, CostPolicy  # noqa: E402
from findesk.orchestrator import BudgetGuard  # noqa: E402
from findesk.tracing import Tracer  # noqa: E402

header(4, "成本控制与模型分层",
       "Anthropic Choosing the right effort level；OpenAI 模型选型/eval 基线；OWASP LLM10",
       "12-Factor #3；harness-books；OTel GenAI 按 span 归属成本",
       "Langfuse 逐节点成本经验可迁移；重点补预算护栏与路由决策的可审计性")

print("\n① 构造一次带成本归属的运行")
tr = Tracer("lab-cost")
for actor, tin, tout, cost in [("planner", 1200, 300, 0.0036),
                               ("collector", 900, 180, 0.0024),
                               ("analyst", 1100, 220, 0.0030),
                               ("writer", 1500, 500, 0.0052),
                               ("reviewer", 1300, 260, 0.0035)]:
    tr.emit("llm_call", actor, "complete", {"tool_calls": []}, tin, tout, cost)
ledger = CostLedger(tr)
attr = ledger.attribution()
print(f"   by_actor={list(attr['by_actor'])}")
check("成本按 actor 归属且金额可复算",
      len(attr["by_actor"]) == 5
      and abs(sum(v["cost_usd"] for v in attr["by_actor"].values())
              - tr.summary()["cost_usd"]) < 1e-6)

print("\n② 模型分层 / effort 路由")
routes = ledger.routing_plan(["planner", "reviewer", "writer", "analyst", "collector"])
for r in routes:
    print(f"   {r['role']:10s} tier={r['tier']:9s} effort={r['effort']:7s} {r['reason']}")
check("规划/合规用强档、检索抽取用快档",
      CostLedger.route("planner")["tier"] == "strong"
      and CostLedger.route("collector")["tier"] == "cheap")
check("复杂度可覆盖默认档",
      CostLedger.route("collector", "high")["tier"] == "balanced")
check("路由决策声明了非报价口径",
      all("非报价" in r["note"] for r in routes))

print("\n③ 预算护栏：放行 / 告警 / 拒绝")
v = ledger.check()
print(f"   verdict={v['verdict']} usage={v['usage']}")
check("正常用量放行", v["passed"] and not v["breaches"])
strict = CostLedger(tr, CostPolicy(max_cost_usd=0.01, alert_ratio=0.5))
v2 = strict.check()
check("超预算被拒绝并给出上限", not v2["passed"] and "cost" in v2["breaches"])
check("成本最高的节点被定位", len(v2["top_cost_actors"]) > 0)
budget = BudgetGuard(max_steps=2, max_cost_usd=0.001)
ok, reason, metrics = budget.check(executed=3, tracer=tr, started_at=0)
check("编排层步数/成本双停止条件", not ok and "步数上限" in reason)

print("\n④ 幂等 / 缓存节省核算")
sav = ledger.cache_savings(3)
print(f"   {sav}")
check("缓存命中折算为可解释的估算",
      sav["avoided_llm_calls_est"] == 3 and sav["avoided_cost_usd_est"] > 0
      and "估算" in sav["note"])

print("\n⑤ 成本报告（供可视化界面消费）")
report = ledger.report(cache_hits=3, exec_report={"status": "succeeded"})
check("报告含护栏/归属/路由/节省/定价口径",
      all(k in report for k in ("verdict", "attribution", "routing",
                                "cache_savings", "pricing_note")))
print("\n结论：成本不是一个总数，是『谁花的、该不该花、超了怎么停、省了怎么算』四件事。")
