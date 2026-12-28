"""v3.0 实验 03：MCP Streamable HTTP（OAuth 2.1 + Session）与 A2A 跨节点协议。

运行：python labs/v3_03_mcp_http_a2a.py
对应讲义：docs/lessons/V3-MCP流式HTTP与A2A跨节点协议.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.a2a import demo_a2a_report
from findesk.mcp.http_server import demo_mcp_http_report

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
print("v3.0 Lab 03 · MCP Streamable HTTP + A2A 水平协作协议")
print("=" * 78)

mh = demo_mcp_http_report()
print(f"① MCP Streamable HTTP：未鉴权={mh['unauthorized_status_blocked']} | session={mh['session_id']}")
check("未带 OAuth 2.1 Bearer Token 返回 401", mh["unauthorized_status_blocked"] == 401)
check("初始化握手分配 Mcp-Session-Id", mh["session_id"].startswith("mcpsess_"))
check("发现工具并经 SSE 模式成功调用",
      "market_snapshot" in mh["discovered_tools"] and mh["sse_tool_call_result"]["isError"] is False)
check("DELETE /mcp 显式销毁会话", mh["session_closed"]["terminated"] is True)

a2a = demo_a2a_report()
print(f"② A2A 协议：发现节点={a2a['discovered_card']['name']} | 正常任务={a2a['completed_task']['status']}")
check("通过 /.well-known/agent-card.json 发现远端 Agent",
      a2a["discovered_card"]["name"] == "FinDesk-Compliance-Agent")
check("合规任务状态机流转 submitted -> working -> completed",
      a2a["completed_task"]["history"] == ["submitted", "working", "completed"])
check("高危越线稿件升级为 input-required",
      a2a["escalated_task"]["status"] == "input-required")

print(f"\nLAB_SUMMARY PASS={PASS} FAIL={FAIL}")
if FAIL:
    sys.exit(1)
