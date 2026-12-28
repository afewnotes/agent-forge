"""专题实验（不计入 17 个 Stage 编号）：大模型缓存 / Token 节省 / 上下文压缩。

运行：python labs/topic_cache_tokens.py
对应讲义：docs/lessons/S1-缓存Token节省与上下文压缩.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.caching import (PromptCache, ExactResponseCache, demo_cache_report,
                             estimate_full_call_tokens, cache_layers,
                             token_saving_plan, cache_tracking)
from findesk.compress import ContextCompressor, demo_compress_report
from findesk.llm import LLM

PASS = 0
FAIL = 0


def check(name: str, cond: bool) -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}")
    else:
        FAIL += 1
        print(f"[FAIL] {name}")


print("=" * 78)
print("专题 S1 · 大模型缓存 / Token 节省 / 上下文压缩")
print("官方依据：两家 prompt caching / KV cache 定价模型；Anthropic Effective context engineering")
print("社区依据：12-Factor #3 Own your context window；OTel GenAI 语义约定（usage 口径）")
print("=" * 78)

# ---------- ① 前缀缓存：命中 / 失效 / 成本 ----------
print("\n① Prompt 前缀缓存（真实调用序列复盘）")
r = demo_cache_report()
print(f"   逐次命中：{[x['hit'] for x in r['demo']['per_call']]}")
print(f"   命中率={r['hit_rate']}  复用输入={r['cached_input_tokens_total']} token  "
      f"估算节省=${r['saved_cost_usd_est']}")
check("至少一次命中", r["hits"] >= 1)
check("改动 system 后前缀复用长度骤降（逐段失效）",
      r["demo"]["per_call"][3]["cached"] < r["demo"]["per_call"][2]["cached"])
check("回到稳定前缀恢复完整复用", r["demo"]["per_call"][4]["hit"] is True
      and r["demo"]["per_call"][4]["cached"] > r["demo"]["per_call"][3]["cached"])
check("精确响应缓存命中", r["demo"]["exact_response_cache_hit"] == "缓存的草稿")
check("四层缓存齐全", len(r["layers"]) == 4
      and any("prompt 前缀" in x["layer"] for x in r["layers"]))
check("节省策略矩阵覆盖压缩/缓存/分层", len(r["saving_plan"]) >= 7
      and any("压缩" in x["strategy"] for x in r["saving_plan"]))
lay = r["layout_comparison"]
print(f"   排布 A/B：naive 复用 {lay['naive']['cached_input_tokens']} token / "
      f"友好排布 {lay['cache_friendly']['cached_input_tokens']} token")
check("缓存友好排布提升可复用前缀长度", lay["cached_token_gain"] > 0)
check("净收益口径如实标注", "net_benefit" in r
      and "净收益" in r["net_benefit"])

# ---------- ② 完整 token 口径 ----------
print("\n② Token 完整口径（所有 prompt 组成部分都计入）")
budget = estimate_full_call_tokens(
    system="合规红线" * 20, notes="NOTES 关键事实 2681.4",
    summary="历史压缩摘要", history="第 1 轮 " * 30,
    tool_results="快照返回 " * 60, user="生成一条快讯",
    tools_schema=json.dumps([{"name": "market_snapshot"}]), output="草稿正文")
print(f"   parts={budget['parts']}")
print(f"   in={budget['input_tokens']} out={budget['output_tokens']} total={budget['total_tokens']}")
check("七个输入组成部分全部计入", all(budget["parts"][k] > 0 for k in
      ("system", "notes", "summary", "history", "tool_results", "user", "tools_schema")))
check("输入 = 七部分之和", budget["input_tokens"] == sum(
      budget["parts"][k] for k in ("system", "notes", "summary", "history",
                                   "tool_results", "user", "tools_schema")))
check("输出单独计价", budget["output_tokens"] == budget["parts"]["output"])

# ---------- ③ 多级上下文压缩 ----------
print("\n③ 上下文压缩：逐级 token 与关键事实接地检查")
cr = demo_compress_report()
print(f"   {cr['original_tokens']} → {cr['final_tokens']} token，压缩比 {cr['compression_ratio']}，"
      f"达标={cr['within_budget']}")
for s in cr["stages"]:
    print(f"     {s['level']:18s} → {s['tokens']:5d} token")
print(f"   关键事实 {cr['key_facts_before']}")
print(f"   接地 preserved={cr['grounding']['preserved']} lost={cr['grounding']['lost_facts']}")
check("压缩比显著小于 1", cr["compression_ratio"] < 0.6)
check("压缩后进入预算", cr["within_budget"] is True)
check("逐级记录 token", len(cr["stages"]) >= 2)
check("关键事实全部保留", cr["grounding"]["preserved"] is True)
check("消息槽位未破坏", cr["messages_out"] > 0
      and cr["compressed_messages"][-1]["role"] == "user"
      and cr["compressed_messages"][0]["role"] == "system")
check("五级说明齐全", len(cr["levels_reference"]) == 5)

# 故意丢弃事实，且事实只存在于「会被折叠」的旧消息里 → 接地检查必须报错
bad = ContextCompressor().compress(
    [{"role": "system", "content": "红线"}] +
    [{"role": "tool", "content": "XAUUSD 2681.4 0.49% 2026-11-20 RISK:LOW " + "数据" * 120}
     for _ in range(10)] +
    [{"role": "assistant", "content": "中间推理过程"} for _ in range(5)] +
    [{"role": "user", "content": "汇总"}],
    budget=900, drop_facts=True)
check("丢弃关键事实时接地检查报错", bad["grounding"]["preserved"] is False
      and len(bad["grounding"]["lost_facts"]) > 0)

# ---------- ④ observer 与真实 LLM 调用 ----------
print("\n④ 缓存 observer 接入真实 LLM 单例")
rep: dict = {}
with cache_tracking(rep):
    for _ in range(2):
        LLM.complete([{"role": "user", "content": "演示调用"}], None, "assistant")
print(f"   calls={rep.get('calls')} hits={rep.get('hits')} hit_rate={rep.get('hit_rate')}")
check("observer 捕获到两次真实调用", rep.get("calls") == 2)
check("第二次命中稳定前缀", rep.get("hits") == 1)
check("报告不泄漏 prompt 正文", all("演示调用" not in str(e) for e in rep.get("events", [])))

# ---------- ⑤ 主链路报告接入 ----------
print("\n⑤ 主链路 RunReport.cache（真实运行一次）")
from findesk.app import FinDeskApp
app = FinDeskApp(interactive=False)
out = app.run("gold_flash")
c = out.cache or {}
print(f"   status={out.status} cache_calls={c.get('calls')} hits={c.get('hits')} "
      f"hit_rate={c.get('hit_rate')} saved=${c.get('saved_cost_usd_est')}")
check("主链路报告带缓存复盘", c.get("calls", 0) > 0)
check("缓存复盘口径完整", all(k in c for k in
      ("hit_rate", "cached_input_tokens_total", "pricing", "note")))
app.close()

print(f"\n结果：PASS={PASS} FAIL={FAIL}")
sys.exit(1 if FAIL else 0)
