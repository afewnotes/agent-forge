"""Stage 09 · Three-Tier Memory: Working Context, SQLite Checkpoints & User-Scoped Long-Term Store."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


class MiniMemoryDB:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE checkpoints (thread_id TEXT PRIMARY KEY, state_json TEXT)")
        self.conn.execute("CREATE TABLE user_memory (user_id TEXT, key TEXT, value TEXT, PRIMARY KEY(user_id, key))")

    def save_checkpoint(self, thread_id: str, state: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO checkpoints VALUES (?, ?)", (thread_id, json.dumps(state)))
        self.conn.commit()

    def load_checkpoint(self, thread_id: str) -> dict | None:
        row = self.conn.execute("SELECT state_json FROM checkpoints WHERE thread_id=?", (thread_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def put_user_memory(self, user_id: str, key: str, value: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO user_memory VALUES (?, ?, ?)", (user_id, key, value))
        self.conn.commit()

    def get_user_memories(self, user_id: str) -> dict[str, str]:
        rows = self.conn.execute("SELECT key, value FROM user_memory WHERE user_id=?", (user_id,)).fetchall()
        return dict(rows)

    def close(self) -> None:
        self.conn.close()


def main() -> None:
    header(9, "Memory Systems: Checkpointer vs. User-Scoped Store",
           official="Session / State / Long-Term Memory Separation",
           start="Verify durable thread checkpointing and strict per-user long-term memory isolation")

    db = MiniMemoryDB()
    try:
        db.save_checkpoint("th-100", {"step": "analyst", "facts": ["CPI cooled 0.2%"]})
        db.put_user_memory("alice", "style", "concise bullet points")
        db.put_user_memory("bob", "style", "detailed narrative")

        cp = db.load_checkpoint("th-100")
        check("Checkpoint persists and restores thread state", cp is not None and cp["step"] == "analyst")
        check("User memories are strictly isolated by user_id", db.get_user_memories("alice")["style"] != db.get_user_memories("bob")["style"])
        check("Unknown thread returns None cleanly", db.load_checkpoint("th-missing") is None)
    finally:
        db.close()
    finish()


if __name__ == "__main__":
    main()
