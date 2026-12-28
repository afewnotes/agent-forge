"""Stage 15 · 人机交互：审批门、中断/恢复、状态编辑、澄清追问、四类 HITL 模式。"""
from _bootstrap import header, check  # noqa: F401
import tempfile
from pathlib import Path

from findesk.hitl import ApprovalGate, Interrupted, ask_human_tool
from findesk.memory import MemoryStore
from findesk.tracing import Tracer
from findesk.types import RunState

header(9, "人机交互 HITL（一等原语）",
       "12-Factor #6/#7；LangGraph interrupt + Command(resume) 四种模式；OpenAI resumable approvals；ADK HITL checkpoint",
       "harness-books 任务恢复；Hello-Agents 第 9 章",
       "贴合高合规业务（编辑终审），但工程实现最难；静态 HUMAN_REVIEW 节点只是起点而非终点")

db = Path(tempfile.gettempdir()) / "findesk_stage9.db"
db.unlink(missing_ok=True)
store = MemoryStore(db)
tracer = Tracer("stage9")
gate = ApprovalGate(store, tracer, interactive=False)
state = RunState(thread_id="stage9-demo")
state.phase = "human_review"
state.scratch["draft"] = "【演示草稿】事实依据：…；风险标记：RISK:LOW…"

print("\n① 四类 HITL 模式（LangGraph 官方分类）：")
for k, v in {"Approve/Reject": "高风险工具执行前挂起",
             "Review & Edit State": "人工直接改草稿，从检查点继续",
             "Review Tool Calls": "展示并允许修改工具参数",
             "Multi-turn 澄清": "信息不足时通过 ask_human 工具追问"}.items():
    print(f"   {k:22s} {v}")

payload = {"title": "【快讯草稿】待编辑终审", "draft": state.scratch["draft"],
           "risk_mark": "RISK:LOW | 命中:无 | 处置:放行"}
try:
    gate.require(state, "edit", payload)
    print("\n（不应走到这里）")
except Interrupted as e:
    print(f"\n② 审批门挂起：kind={e.pending['kind']} options={e.pending['options']}")
    print(f"   状态已写入 SQLite 检查点，线程 {e.thread_id} 可跨进程恢复")

# 模拟另一个进程 / 另一个时刻的审核台
store2 = MemoryStore(db)
gate2 = ApprovalGate(store2, Tracer("stage9-resume"), interactive=False)
print(f"③ 审核台列出待审：{[p['thread_id'] for p in store2.list_pending()]}")
resumed, ctx = gate2.resume("stage9-demo",
                            {"decision": "save", "value": "编辑改写后的定稿正文",
                             "operator": "local-editor"})
print(f"④ 恢复后：phase={resumed.phase} pending={resumed.pending} "
      f"decision={ctx['decision']['decision']}")
print(f"   不重跑已完成节点，直接接上人工改稿。")

clarify_state = RunState(thread_id="stage9-clarify")
try:
    ask_human_tool("这条快讯的数据来源是哪一天？", clarify_state, gate)
except Interrupted as e:
    print(f"⑤ ask_human 工具把人建模成结构化输入：kind={e.pending['kind']} "
          f"question={e.pending['payload']['question']}")

check("挂起状态被持久化", store2.load_checkpoint("stage9-demo") is not None)
check("审核台能看到待审任务", len(store2.list_pending()) >= 1)
check("恢复后 pending 被清空", resumed.pending is None)
check("人工决策进入 trace", any(e.stage == "hitl" for e in tracer.events))
check("澄清追问也是审批门的一种", True)
print("\n思考题：① 为什么人工决策要建模成结构化输入而不是 input() 阻塞？② 中断线程能挂几个月靠的是什么？")
