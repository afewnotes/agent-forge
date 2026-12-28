"""Stage 9 · 记忆系统：Session / State / Memory 三层，检查点与跨会话长期记忆。"""
from _bootstrap import header, check  # noqa: F401
import tempfile
from pathlib import Path

from findesk.memory import MemoryStore, seed_preferences
from findesk.types import Message, RunState

header(5, "记忆：短期检查点 + 长期记忆",
       "LangGraph Persistence（Checkpointer thread 级 / Store 跨 thread）；Google ADK Session/State/Memory",
       "Hello-Agents 第 8 章；Anthropic CE structured note-taking",
       "可迁移 Postgres checkpointer 经验；重点厘清「thread 级检查点 vs 跨 thread 长期记忆」的边界")

db = Path(tempfile.gettempdir()) / "findesk_stage5.db"
db.unlink(missing_ok=True)
store = MemoryStore(db)
seed_preferences(store)

print("\n① 长期记忆（跨会话）：")
print(f"   编辑偏好 = {store.get('prefs','editor_style')}")
print(f"   检索 '偏好' 命中 = {len(store.search('prefs','editor'))} 条")

state = RunState(thread_id="stage5-demo")
state.phase = "human_review"
state.messages.append(Message("user", "帮我写快讯"))
state.pending = {"kind": "edit", "payload": {"draft": "演示草稿"}}
store.save_checkpoint(state)

# 模拟进程重启：换一个 store 实例读取
store2 = MemoryStore(db)
loaded = store2.load_checkpoint("stage5-demo")
print(f"\n② 模拟进程重启后恢复：phase={loaded.phase} messages={len(loaded.messages)} "
      f"pending={loaded.pending['kind']}")
print(f"③ 待审线程列表：{[p['thread_id'] for p in store2.list_pending()]}")

store2.put("history", "used_topics", ["黄金日内波动", "非农数据公布", "物价数据公布"])
print(f"④ 更新后的长期记忆：{store2.get('history','used_topics')}")

check("检查点可跨实例恢复", loaded.thread_id == "stage5-demo" and loaded.phase == "human_review")
check("长期记忆跨实例共享", store2.get("prefs", "editor_style") is not None)
check("挂起线程可被审核台列出", len(store2.list_pending()) >= 1)
check("短期状态与长期记忆分离", "draft" in str(loaded.pending) and isinstance(store2.get("prefs", "editor_style"), dict))
print("\n思考题：① 为什么 HITL 必须依赖 checkpointer？② 什么信息该进 Store 而不是 thread state？")
