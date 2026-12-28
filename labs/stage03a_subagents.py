"""Stage 3a · Subagents：上下文隔离、蒸馏摘要、评审环、何时不该拆。

官方课程位置：Anthropic《Introduction to subagents》（4 课，45min）——
「Decompose complex tasks across parallel Claude subagents and orchestrate them deterministically」。
任务拆解与 DAG 调度见 stage03b_planning_orchestration.py。
"""
from _bootstrap import header, check  # noqa: F401
from findesk.agents import ROLE_DEFS, SpecialistAgent
from findesk.planner import Planner
from findesk.hitl import ApprovalGate
from findesk.memory import MemoryStore
from findesk.skills import SKILLS
from findesk.tools import REGISTRY
from findesk.tracing import Tracer
from findesk.types import RunState

header(3, "Subagents：角色分工与上下文隔离",
       "Anthropic《Introduction to subagents》；OpenAI 管理者/去中心化模式；Cognition 反对意见",
       "TradingAgents 角色制；Hello-Agents 第 6/13 章；crewAI 角色工单",
       "新领域：你有 13 个业务域服务拆分经验，可迁移「按边界拆」的判断，但要学上下文隔离")

tracer = Tracer("stage6")
state = RunState(scenario="stage6")
collector = SpecialistAgent("collector", "采集去重", "fetch_raw_news",
                            ["fetch_raw_news"], "采集 快讯", tracer, REGISTRY)
analyst = SpecialistAgent("analyst", "行情核对", "market_snapshot,calendar_events",
                          ["market_snapshot", "calendar_events"], "行情 归因", tracer, REGISTRY)
writer = SpecialistAgent("writer", "撰写草稿", None, None, "快讯 草稿", tracer, REGISTRY)

o1 = collector.run(state, "生成贵金属快讯草稿")
o2 = analyst.run(state, "核对行情与日历", o1.content)
o3 = writer.run(state, "写草稿", (o1.content + "\n" + o2.content)[:1200])

print("\n① 各角色只回传蒸馏摘要（互不共享完整历史）：")
for o in (o1, o2, o3):
    print(f"   {o.role:10s} {len(o.content):4d} chars | skills={o.skills_loaded}")
print(f"\n② Draft 片段：{o3.content[:150]}...")

events = [e for e in tracer.events if e.stage == "multiagent"]
print(f"③ trace 中 multiagent 事件：{len(events)} 条")
tools = {"fetch_raw_news", "market_snapshot", "calendar_events",
         "glossary_lookup", "fact_check", "archive_article"}
plan = Planner().decompose("生成贵金属快讯草稿并完成合规复核与编辑终审",
                           available_tools=tools)
roles = [s.role for s in plan.steps if s.kind == "agent" and not s.when]
print(f"④ 角色清单（由 Planner 按目标动态生成）：{roles} | 注册表 {list(ROLE_DEFS)}")

print("\n⑤ 何时不该拆（社区共识）：")
print("   - 上下文碎片化是多 Agent 首要失败模式；子 Agent 看不到主 Agent 的完整推理")
print("   - 工具 < 20 个、无多层条件分支时，单 Agent 更可靠")
print("   - 每多一个 Agent，多一份协调成本、延迟与评估负担")

check("三个 Specialist 各自独立运行", len({o.role for o in (o1, o2, o3)}) == 3)
check("子 Agent 只回传摘要（有长度上限）", all(len(o.content) <= 1500 for o in (o1, o2, o3)))
check("Skills 按角色命中", any(o.skills_loaded for o in (o1, o2, o3)))
check("多 Agent 事件进入 trace", len(events) >= 3)
print("\n思考题：① 什么规模的工具集才值得拆？② handoff 与 agents-as-tools 的差别是什么？")
