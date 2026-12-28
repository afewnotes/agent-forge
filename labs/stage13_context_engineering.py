"""Stage 13 · 上下文工程：预算、裁剪、压缩、工具结果清理、结构化笔记、just-in-time。"""
from _bootstrap import header, check  # noqa: F401
from findesk.config import CFG
from findesk.context import ContextBuilder, Notes
from findesk.types import Message

header(4, "上下文工程（主战场）",
       "Anthropic《Effective context engineering》：context rot / 注意力预算 / compaction / note-taking / JIT",
       "Hello-Agents 第 9 章 GSSC；12-Factor #3 Own your context window / #9 错误压缩",
       "新知：多数线性工作流尚未处理 context rot；可结合数据管道裁剪与预算治理思路落地")

b = ContextBuilder(budget=700)
system = b.system_message("writer")
history = [Message("assistant", f"第 {i} 轮中间推理与工具结果 " + "数据" * 40)
           for i in range(12)]
user = Message("user", "请汇总成一条快讯")
notes = Notes(CFG.notes_path)
notes.clear()
notes.append("已确认事实", "XAUUSD 演示快照 change_pct=0.49；财经日历 2 条；均为虚构数据")

msgs = b.build(system, history, user, notes.read())
print(f"\n① 预算报告：{b.last_report}")
print(f"② 送入消息数：{len(msgs)}（原始历史 {len(history)} 条）")
print("③ 结构：")
for m in msgs:
    print(f"   [{m['role']:8s}] {m['content'][:76].replace(chr(10),' ')}")

# 超预算时的 tool 结果清理
b2 = ContextBuilder(budget=260)
b2.build(system, history[:8], user)
print(f"\n④ 紧预算下的清理标记：{b2.last_report['cleared_markers']} 处")

# just-in-time：只留标识符，用时再解析
text = "需要时再取：" + ContextBuilder.jit_reference("market", "XAUUSD")
resolved = ContextBuilder.resolve_jit(b, text, lambda kind, key: {"kind": kind, "key": key,
                                                                    "value": "2681.4(演示)"})
print(f"⑤ JIT：{text}\n   解析后：{resolved}")

check("上下文估算未超预算或已触发清理", b.last_report["estimated_tokens"] <= 700 or b.last_report["cleared_markers"] > 0)
check("旧历史被压缩成摘要", any("历史压缩摘要" in m["content"] for m in msgs))
check("NOTES.md 结构化笔记进入上下文", any("NOTES.md" in m["content"] for m in msgs))
check("JIT 引用可被按需解析", "2681.4" in resolved)
print("\n思考题：① 为什么「工具结果清理」是最安全的轻量压缩？② 压缩摘要丢了关键数字怎么办？")
