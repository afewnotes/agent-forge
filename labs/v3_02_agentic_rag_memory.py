"""v3.0 实验 02：Agentic RAG 自纠错、增量实时索引与可演化记忆。

运行：python labs/v3_02_agentic_rag_memory.py
对应讲义：docs/lessons/V2-AgenticRAG可演化记忆与增量索引.md
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from findesk.memory import demo_memory_evolution_report
from findesk.rag import demo_agentic_rag_report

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
print("v3.0 Lab 02 · Agentic RAG 自纠错 / 增量索引 / 可演化记忆")
print("=" * 78)

rag = demo_agentic_rag_report()
sc = rag["self_correction_case"]
ab = rag["abstention_case"]
print(f"① Agentic RAG：增量写入={rag['incremental_upsert']} | 自纠错轮次={len(sc['attempts'])}")
check("增量写入无需重建全量索引", rag["incremental_upsert"]["delta_upserted"] == 1)
check("口语模糊查询经改写后命中并回答", sc["status"] == "answered" and len(sc["citations"]) >= 1)
check("领域外无关查询连续未达阈值后主动拒答", ab["status"] == "abstained" and len(ab["attempts"]) == 3)
check("后台 compact 合并主索引成功", rag["compact"]["compacted_docs"] > 0)

mem = demo_memory_evolution_report()
print(f"② 可演化记忆：冲突链长度={len(mem['history_chain'])} | 清理过期={mem['pruned_expired_count']}")
check("同实体同属性冲突更新生成 superseded_by 时序链",
      mem["conflict_update"]["conflict_resolved"] is True
      and mem["history_chain"][0]["superseded_by"] is not None)
check("TTL 过期记忆被成功遗忘清理", mem["pruned_expired_count"] == 1)
check("当前有效记忆保留最新值", mem["active_facts_after_prune"][0]["value"] == "振幅抬升")
check("Reflexion 失败教训成功写回并可召回", len(mem["reflexion_lessons"]) >= 1)

print(f"\nLAB_SUMMARY PASS={PASS} FAIL={FAIL}")
if FAIL:
    sys.exit(1)
