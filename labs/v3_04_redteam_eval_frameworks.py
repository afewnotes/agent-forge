"""v3.0 实验 04：OWASP Agentic 红队测试、Ragas/Judge 评估、多模态与主流框架对照。

运行：python labs/v3_04_redteam_eval_frameworks.py
对应讲义：V4 与 V5
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.evals import demo_eval_v3_report
from findesk.multimodal import demo_multimodal_report
from findesk.redteam import demo_redteam_report
from frameworks.compare import demo_frameworks_report, recommend_framework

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
print("v3.0 Lab 04 · 红队对抗 / Ragas+Judge+Canary / 多模态 / 主流框架对照")
print("=" * 78)

rt = demo_redteam_report()
print(f"① OWASP Agentic 红队：拦截 {rt['blocked']}/{rt['total_attacks']}")
check("10 类 OWASP Agentic 攻击全部拦截", rt["passed"] is True and rt["block_rate"] == 1.0)

ev = demo_eval_v3_report()
print(f"② 评估 v3：Ragas={ev['ragas']['ragas_overall']} | Canary={ev['canary_gate']['decision']}")
check("Ragas 四维指标输出有效分值", ev["ragas"]["ragas_overall"] > 0.5)
check("LLMJudge 成对正反序一致且人工校准=1.0",
      ev["llm_judge_pairwise"]["swap_consistent"] is True
      and ev["human_calibration"]["agreement"] == 1.0)
check("Canary 灰度门禁通过并放行 promote", ev["canary_gate"]["decision"] == "promote")

mm = demo_multimodal_report()
print(f"③ 多模态/Voice：模态={mm['multimodal_rag']['modalities']} | "
      f"Realtime 降延迟={mm['voice_agent']['latency_reduction_ms']}ms")
check("多模态解析器保留 text/table/chart 三类语义块",
      set(mm["multimodal_rag"]["modalities"]) >= {"text", "table", "chart"})
check("Realtime Voice 首字延迟低于 Cascade 且支持 Barge-in",
      mm["voice_agent"]["latency_reduction_ms"] > 0
      and any(x["state"] == "INTERRUPTED" for x in mm["voice_agent"]["barge_in_state_machine"]))

fw = demo_frameworks_report()
print(f"④ 主流框架对照：共 {fw['total_frameworks']} 家")
check("覆盖 9 大国内外主流框架 + FinDesk Native", fw["total_frameworks"] == 10)
check("Java 企业微服务场景推荐 Spring AI Alibaba",
      recommend_framework(language="java")["recommended"] == "spring-ai-alibaba")
check("私有化低代码场景推荐 Dify",
      recommend_framework(low_code=True, need_private=True)["recommended"] == "dify")

print(f"\nLAB_SUMMARY PASS={PASS} FAIL={FAIL}")
if FAIL:
    sys.exit(1)
