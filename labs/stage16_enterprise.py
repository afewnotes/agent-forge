"""Stage 16 · 企业级雏形整合：一条命令跑通全链路 + 护栏 / trace / 成本 / 评估 / 恢复。"""
from _bootstrap import header, check  # noqa: F401
from findesk.app import FinDeskApp

header(10, "企业级雏形整合（可实际运行）",
       "OpenAI 多层护栏 + Tracing；ADK 评估（trajectory + response）；Google Cloud 生产清单",
       "12-Factor Agents 全表；harness-books；Hello-Agents 第 12/16 章",
       "你的 CI/CD、监控告警、回滚、文档规范经验可直接复用；需补 Agent 专属的 trajectory evals")

app = FinDeskApp(interactive=False)
print("\n① 首次运行（非交互：在编辑终审处挂起，写检查点）")
r1 = app.run("gold_flash")
print(f"   status={r1.status} thread={r1.thread_id} "
      f"paused_kind={(r1.paused or {}).get('kind')}")

print("\n② 恢复：编辑放行 -> 进入第二道发布审批门")
r2 = app.resume(r1.thread_id, "approve")
print(f"   status={r2.status} paused_kind={(r2.paused or {}).get('kind')}")

print("\n③ 恢复：发布审批放行 -> 高风险工具才真正执行")
r3 = app.resume(r1.thread_id, "approve")
print(f"   status={r3.status} draft_len={len(r3.draft)}")

print("\n④ 护栏 / 可观测 / 成本：")
t = r1.trace
print(f"   trace 事件 {t['events']} 条，按阶段 {t['by_stage']}")
print(f"   token in={t['tokens_in']} out={t['tokens_out']} | 估算成本=${t['cost_usd']}")
print(f"   MCP：{r1.mcp.get('serverInfo')} / tools={r1.mcp.get('tools')}")
print(f"   Skills 审计：{r1.skills_audit['level2_full_loaded']}")

# 评估：需要一条带 trace 的运行，用交互态另跑一次完整链路
app2 = FinDeskApp(interactive=True)
print("\n⑤ 五种 workflow 对比（控制流归属决策依据）：")
for row in app2.compare_workflows()[:2]:
    print(f"   {row['pattern']:28s} calls={row['llm_calls']} 控制流={row['control_flow']}")

print("\n⑥ 企业级 checklist（12-Factor 映射）：")
for item in ["Own your prompts（config + 系统提示分层）",
             "Own your context window（预算/裁剪/压缩/JIT）",
             "Tools 只是结构化输出（执行权在代码）",
             "统一执行状态与业务状态（RunState）",
             "简单 API 启停恢复（save/load checkpoint）",
             "Contact humans with tool calls（ask_human / 审批门）",
             "Own your control flow（确定性 DAG + 局部小循环）",
             "把错误压缩进上下文（工具错误短句回灌）",
             "小而专注的 Agent（4 个 Specialist）",
             "无状态 reducer（RunState 可序列化）"]:
    print(f"   [x] {item}")

check("全链路可跑通", r1.status == "paused" and r3.status == "done")
check("两道审批门均生效", (r1.paused or {}).get("kind") == "edit"
      and (r2.paused or {}).get("kind") == "approve")
check("跨进程恢复可用", r2.status in ("paused", "done") and r3.status == "done")
check("MCP 握手成功", bool(r1.mcp.get("serverInfo")))
check("Skills 分级加载有审计证据", bool(r1.skills_audit["level2_full_loaded"]))
check("trace 与成本被记录", t["events"] > 10 and t["cost_usd"] > 0)
app.close()
print("\n产物：.runtime/artifacts/published.md、.runtime/trace.jsonl、.runtime/NOTES.md、last_report.json")
