"""Stage 14 · 评估 + 链路追踪监控 + 可视化（官方收尾章节）。

官方依据：Anthropic《Building evaluations》（eval 驱动改进、与人工校准）、
HF AI Agents Course Bonus Unit 2「Agent Observability and Evaluation」、
Google ADK 评估（trajectory + final response 双轨）、OpenTelemetry GenAI 语义约定
（invoke_agent / chat / execute_tool / retrieve / planning / memory span，
 gen_ai.usage.* 属性，内容捕获默认关闭）。
社区依据：12-Factor #1/#11；Langfuse / Jaeger / Streamlit。
学习起点：如果已接 Langfuse 与监控告警，本阶段重点补「每条 trace 可评分、每个分数
可回查 trace」的闭环，以及 span 树/关键路径/p95/错误率。
"""
from __future__ import annotations

from _bootstrap import header, check  # noqa: E402
from findesk.evals import Evaluator  # noqa: E402
from findesk.integrations import LangfuseAdapter, OTLPExporter, integration_status  # noqa: E402
from findesk.observability import (Metrics, SpanTracer,  # noqa: E402
                                   dashboard_model)
from findesk.tracing import Tracer  # noqa: E402

header(14, "评估体系与链路追踪监控",
       "Anthropic Building evaluations；HF Bonus Unit 2；Google ADK 双轨评估；OTel GenAI 约定",
       "12-Factor #1/#11；Langfuse / Jaeger / Streamlit",
       "Langfuse + 告警经验可迁移；重点补 span 树、p95、SLO 与评估-轨迹闭环")

DRAFT = ("【快讯】演示稿\n事实依据：MCP market_snapshot(XAUUSD)、"
         "MCP calendar_events(2026-11-20)、MCP fetch_raw_news(all)。\n"
         "风险标记：RISK:LOW | 命中:无 | 处置:放行")

print("\n① 构造一条可评分的 trace（LLM 调用 + 工具 + span）")
tr = Tracer("lab-eval")
sp = SpanTracer(tr)
root = sp.start("invoke_agent", {"gen_ai.operation.name": "invoke_agent"})
for tool in ("fetch_raw_news", "market_snapshot", "calendar_events"):
    s = sp.start("execute_tool", {"gen_ai.operation.name": "execute_tool",
                                  "tool.name": tool}, parent=root)
    tr.emit("llm_call", "collector", "complete",
            {"tool_calls": [tool], "model": "mock"}, 500, 100, 0.0012)
    tr.emit("tool_result", tool, "ok", {"chars": 120})
    sp.end(s, {"status": "OK"})
sp.end(root, {"status": "OK"})
tr.emit("guardrail", "check_output", "evaluate", {"level": "LOW"})
check("span 形成父子关系与关键路径",
      len(sp.tree()) == 1 and len(sp.summary()["critical_path"]) >= 2)
check("OTLP span 含标准属性",
      all("gen_ai.operation.name" in s["attributes"][1]["key"] or
          any(a["key"] == "gen_ai.operation.name" for a in s["attributes"])
          for s in sp.otlp_spans()))

print("\n② 指标与 SLO")
m = Metrics.from_trace(tr)
s = m.summary()
print(f"   counters={list(s['counters'])[:6]} latency={s['latency_ms']} "
      f"error_rate={s['error_rate']} tool_success={s['tool_success_rate']}")
check("工具成功率/错误率被计算",
      s["tool_success_rate"] == 1.0 and s["error_rate"] == 0.0)
check("SLO 判定可用", isinstance(s["slo"]["passed"], bool))
lf_status = LangfuseAdapter().status()
check("统一观测至 Langfuse OTLP 端点",
      "/api/public/otel/v1/traces" in lf_status["otlp_endpoint"])

print("\n③ 评估：trajectory + outcome 双轨")
ev = Evaluator(tr).run(DRAFT)
print(f"   overall={ev['overall']} trajectory={ev['trajectory']['score']} "
      f"outcome={ev['outcome']['score']}")
check("轨迹指标覆盖预期工具", ev["trajectory"]["score"] == 1.0)
check("结果指标含必含项/禁词/护栏等级",
      ev["outcome"]["score"] == 1.0 and "guardrail_level" in ev["outcome"])
check("双轨综合分", ev["overall"] >= 0.9)

print("\n④ 统一可视化数据契约（内置 Web 与 Streamlit 共用）")
model = dashboard_model(tracer=tr, spans=sp, metrics=m, evaluation=ev,
                        cost={"verdict": {"verdict": "放行"}},
                        plan={"plan_id": "demo", "steps": []})
check("契约含 trace/span/指标/成本/评估/时间线",
      all(k in model for k in ("trace", "span_tree", "metrics", "cost",
                               "evaluation", "timeline")))
check("每条 trace 事件可回查（评分可下钻）",
      len(model["timeline"]) == len(tr.events))

print("\n⑤ 开源平台导出（未启动服务时降级留档）")
payload = OTLPExporter.payload(sp.otlp_spans())
check("OTLP/JSON 结构合法",
      "resourceSpans" in payload
      and len(payload["resourceSpans"][0]["scopeSpans"][0]["spans"]) == sp.summary()["spans"])
offline = OTLPExporter().to_file(sp.otlp_spans())
print(f"   本地留档：{offline}")
status = integration_status()
print(f"   接入状态：vector={status['vector_db']['backend']} "
      f"streamlit={status['streamlit']['available']} "
      f"langfuse_configured={status['langfuse']['configured']}")
check("集成状态如实报告后端与降级原因",
      "production_ready_vector" in status and "mode" in status["vector_db"])

print("\n⑥ 可视化入口")
from findesk import web  # noqa: E402
page = web.render_index().decode("utf-8")
# 全新环境可能还没有 dashboard.json，此时页面会显示空态而不是报错
check("内置控制台可渲染（零依赖，含空态）",
      "FinDesk" in page and "审批门" in page and
      ("<svg" in page or "暂无计划数据" in page))
print("   Streamlit：pip install -e \".[ui]\" && "
      "python -m streamlit run ui/streamlit_app.py")
print("   内置：python -m findesk --serve   |   Langfuse OTLP 导出：python -m findesk --export-otel")
print("\n闭环：trace → eval → 发现缺口 → 改 prompt/Skill → 再 eval → 回归门禁。")
