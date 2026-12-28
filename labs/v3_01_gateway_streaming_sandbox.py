"""v3.0 实验 01：AI 网关、AG-UI SSE 流式、受限代码沙箱与结构化输出修复环。

运行：python labs/v3_01_gateway_streaming_sandbox.py
对应讲义：docs/lessons/V1-AI网关流式AGUI与代码沙箱.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.gateway import ModelRouter, demo_gateway_report
from findesk.sandbox import ASTSafetyChecker, demo_sandbox_report
from findesk.streaming import AGUI_EVENT_TYPES, demo_stream_report, stream_scenario
from findesk.structured import demo_structured_report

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
print("v3.0 Lab 01 · AI 网关 / AG-UI SSE 流式 / 代码沙箱 / 结构化输出修复环")
print("=" * 78)

gw = demo_gateway_report()
statuses = [r["status"] for r in gw["records"]]
print(f"① AI 网关状态序列：{statuses}")
check("网关包含正常放行/降级/配额拦截/令牌桶限流四类结果",
      statuses == ["ok", "fallback", "quota_exceeded", "rate_limited"])
check("ModelRouter 将 planner 路由至 strong 档位",
      ModelRouter.select("planner")["tier"] == "strong")
check("ModelRouter 将 collector 路由至 fast 档位",
      ModelRouter.select("collector")["tier"] == "fast")

st = demo_stream_report()
evs = list(stream_scenario("gold_flash", delay_s=0.0))
print(f"② AG-UI SSE 事件数：{st['metrics']['total_events']} | TTFT={st['metrics']['ttft_ms']}ms")
check("AG-UI 流首尾事件分别为 RUN_STARTED 与 RUN_FINISHED",
      evs[0].type == "RUN_STARTED" and evs[-1].type == "RUN_FINISHED")
check("AG-UI 流包含 TOOL_CALL_START 与 TEXT_MESSAGE_CONTENT",
      "TOOL_CALL_START" in st["event_types_emitted"]
      and "TEXT_MESSAGE_CONTENT" in st["event_types_emitted"])
check("所有 SSE 事件类型均属于 AGUI_EVENT_TYPES",
      all(e.type in AGUI_EVENT_TYPES for e in evs))

sb = demo_sandbox_report()
print(f"③ 代码沙箱测试数：{len(sb['cases'])} | all_matched={sb['all_matched']}")
check("合法计算执行成功且恶意逃逸/超时全部拦截", sb["all_matched"] is True)
ok_ast, _ = ASTSafetyChecker.check("import os\nos.system('ls')")
check("AST 静态拦截 os 导入", ok_ast is False)

sr = demo_structured_report()
print(f"④ 结构化输出修复环：attempts={sr['attempts']} | passed={sr['passed']}")
check("脏 JSON 经自动修复环通过强校验", sr["passed"] is True and sr["attempts"] == 3)
check("最终输出包含期望字段", sr["final_data"]["symbol"] == "XAUUSD")

print(f"\nLAB_SUMMARY PASS={PASS} FAIL={FAIL}")
if FAIL:
    sys.exit(1)
