"""Stage 1 · 概念与最小闭环：消息结构、token 与成本口径。

概念卡：
- 一次 LLM 调用 = messages(上下文) -> 输出 token；system/user/assistant/tool 是四种角色
- token 是「有限资源」，成本按输入/输出分别计价（估算 ≠ 实测）
- Agent 定义（Anthropic 2025）：LLM 在循环中自主使用工具；只有一次调用不算 Agent
"""
from _bootstrap import ROOT, check, header  # noqa: F401
from findesk.context import ContextBuilder
from findesk.llm import LLM, cost_usd, estimate_tokens
from findesk.types import Message

header(0, "概念与最小闭环",
       "OpenAI《A practical guide to building agents》；HF Agents Course Unit1",
       "Hello-Agents 第 1–3 章（定义 / 发展史 / LLM 基础）",
       "可跳读：已有 LLM API 接入与成本核算经验者，只需快速对齐术语与口径")

builder = ContextBuilder()
system = builder.system_message("assistant")
user = Message("user", "用一句话说明什么是财经快讯")
messages = builder.build(system, [], user)
resp = LLM.complete(messages, None, "assistant")

print("\n① 送到模型的消息：")
for m in messages:
    print(f"   [{m['role']:8s}] {m['content'][:70]}...")
print(f"\n② 模型输出：{resp.content[:120]}")
print(f"③ token：in={resp.tokens_in} out={resp.tokens_out} | 估算成本=${resp.cost_usd:.6f}")
print(f"④ 口径说明：estimate_tokens 用「中文 1 字≈1 token」估算，生产需换 tiktoken；"
      f"单价见 config.py，非报价。")

check("消息含 system 与 user 两类角色", {m["role"] for m in messages} >= {"system", "user"})
check("token 与成本均被计入", resp.tokens_in > 0 and resp.tokens_out > 0 and resp.cost_usd > 0)
check("估算口径可被公式复现", abs(resp.cost_usd - cost_usd(resp.tokens_in, resp.tokens_out)) < 1e-9)
print("\n思考题：① 一次 LLM 调用为什么不算 Agent？② in/out 单价不同会怎样影响上下文裁剪策略？")
