"""Stage 12 · Anthropic 五种 Workflow：同一任务对比控制流归属、成本、可预测性。"""
from _bootstrap import header, check  # noqa: F401
from findesk.workflows import Workflows

header(3, "Workflow 编排五模式",
       "Anthropic《Building effective agents》六模式；OpenAI Agents SDK examples/agent_patterns",
       "all-agentic-architectures「同一任务对比五种架构」；Hello-Agents 第 4/6 章",
       "你已用过 LangGraph StateGraph；重点不在 API，而在「控制流归谁」")

task = "生成一条贵金属快讯草稿并做合规复核"
rows = Workflows().compare(task)
print(f"\n任务：{task}\n")
print(f"{'模式':<34}{'LLM 调用':<10}{'控制流':<24}备注")
print("-" * 100)
for r in rows:
    print(f"{r.pattern:<34}{r.llm_calls:<10}{r.control_flow:<24}{r.note[:34]}")
print("\n判据：控制流写在代码里 = Workflow；交给模型决定 = Agent。")
print("本场景（步骤可预知、需合规确定性）应选 prompt_chaining + 局部 evaluator 修订环，")
print("而不是全流程自主 Agent —— 这正是 Anthropic「简单优先」的结论。")
check("五种模式全部可执行", len(rows) == 5)
check("成本差异可观测", len({r.llm_calls for r in rows}) >= 3)
check("每种模式标注了控制流归属", all(r.control_flow for r in rows))
print("\n思考题：① 什么信号出现时，才值得把 Workflow 升级成自主 Agent？② 分类路由的单点故障怎么测？")
