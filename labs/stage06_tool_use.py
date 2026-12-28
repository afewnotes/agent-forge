"""Stage 6 · 工具调用：schema 自动生成、结构化输出、确定性执行、结果回灌。

概念卡：
- 工具 = 契约（ACI）：描述写清楚，模型才选得对
- 12-Factor #4：Tools 只是结构化输出，执行权永远在确定性代码手里
- 工具按 只读/写入/高风险 分级（OpenAI 指南）
"""
from _bootstrap import header, check  # noqa: F401
from findesk.context import ContextBuilder
from findesk.llm import LLM
from findesk.tools import REGISTRY
from findesk.types import Message

header(1, "工具调用与结构化输出",
       "OpenAI Agents SDK function_tool（自动 schema）；Anthropic ACI / Writing tools for agents",
       "Hello-Agents 第 4 章；12-Factor Agents #4",
       "部分可跳：你做过四类对外数据接口；重点看 schema 由代码生成、执行由代码掌控")

specs = REGISTRY.specs(["market_snapshot", "calendar_events", "fetch_raw_news"])
print("\n① 自动生成的 JSON Schema（节选）：")
for s in specs:
    print(f"   {s['name']:20s} required={s['parameters']['required']}")

system = ContextBuilder().system_message("analyst", want_tool="market_snapshot")
msgs = [system.to_llm(), {"role": "user", "content": "查一下演示行情快照"}]
resp = LLM.complete(msgs, specs, "analyst")
tc = resp.tool_calls[0]
print(f"\n② 模型输出 tool_call：{tc.name}({tc.arguments})")
check("模型输出的是结构化调用而非自然语言指令", bool(resp.tool_calls))

r = REGISTRY.get(tc.name).run(**tc.arguments)
print(f"③ 确定性代码执行结果：ok={r.ok} chars={r.chars} truncated={r.truncated}")
print(f"   {r.as_content()[:160]}")
msgs.append({"role": "assistant", "content": resp.content,
             "tool_calls": [tc.to_dict()]})
msgs.append({"role": "tool", "name": tc.name, "tool_call_id": tc.id,
             "content": r.as_content()})
final = LLM.complete(msgs, specs, "analyst")
print(f"④ 结果回灌后的回答：{final.content[:140]}")
check("结果以 tool 角色回灌进消息序列", msgs[-1]["role"] == "tool")
check("工具执行返回结构化 ToolResult", r.ok and isinstance(r.chars, int))
print("\n实操：给 REGISTRY 自己注册一个新工具，再故意传错参数，观察 ToolResult 的错误形态。")
print("思考题：① schema 描述含糊会怎样影响工具选择？② 为什么要按风险分级？")
