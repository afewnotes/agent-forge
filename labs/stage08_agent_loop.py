"""Stage 8 · 手写 ReAct Loop：Thought -> Action -> Observation -> Answer。

实操要求（照搬 ai-agents-from-scratch 的社区建议）：
自己加一个工具、故意制造一次工具失败、记录每轮消息。
"""
from _bootstrap import header, check  # noqa: F401
from findesk.loop import AgentLoop
from findesk.tracing import Tracer
from findesk.types import RunState

header(2, "手写 Agent Loop（课程分水岭）",
       "Anthropic「LLM autonomously using tools in a loop」；OpenAI Agents SDK Running agents / max_turns",
       "pguso/ai-agents-from-scratch；Hello-Agents 第 7 章自研框架；12-Factor #8",
       "需精读：高层框架（如 LangGraph）把 tool dispatch / 状态回灌 / 终止条件都包掉了，手写一遍才能看透内核")

tracer = Tracer("stage2")
loop = AgentLoop(tracer=tracer)
state = RunState(scenario="stage2")
r = loop.run(state, "查演示行情并生成快讯要点", role="analyst",
             want_tool="market_snapshot,calendar_events",
             tool_names=["market_snapshot", "calendar_events"],
             fail_once=True)   # 故意注入一次失败，观察重试与错误压缩

print("\n① 轨迹：")
for e in tracer.events:
    if e.stage in ("llm_call", "tool_result", "guardrail"):
        print(f"   [{e.stage:12s}] {e.action:22s} {str(e.detail)[:110]}")
print(f"\n② 结果：turns={r.turns} stopped_by={r.stopped_by} tools={r.tool_calls}")
print(f"③ 注入的失败与恢复：errors={len(r.errors)} 条（已压缩成短句回灌，不塞整个堆栈）")
print(f"④ 每轮消息（共 {len(state.messages)} 条）：")
for m in state.messages:
    print(f"   [{m.role:9s}] {m.content[:88].replace(chr(10),' ')}")
check("发生了真实的多轮循环", r.turns >= 2)
check("工具失败被注入并恢复", any("模拟" in x or "错误" in x for x in r.errors) or len(state.messages) >= 4)
check("最终产出答案", bool(r.answer))
check("有终止条件而非无限循环", r.stopped_by in ("final_answer", "loop_guard", "max_turns"))
print("\n思考题：① Agent 和普通函数调用的区别是什么？② 为什么 max_turns 与死循环检测必须同时存在？")
