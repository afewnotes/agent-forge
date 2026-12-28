"""Stage 15 · Cross-Process HITL State Machine & Non-Bypassable ApprovalGate."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


class HITLGate:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("CREATE TABLE approvals (thread_id TEXT PRIMARY KEY, status TEXT, payload TEXT)")

    def interrupt(self, thread_id: str, payload: dict) -> str:
        self.conn.execute("INSERT OR REPLACE INTO approvals VALUES (?, ?, ?)", (thread_id, "paused", json.dumps(payload)))
        self.conn.commit()
        return "paused"

    def resume(self, thread_id: str, decision: str) -> str:
        status = "approved" if decision == "approve" else "rejected"
        self.conn.execute("UPDATE approvals SET status=? WHERE thread_id=?", (status, thread_id))
        self.conn.commit()
        return status

    def publish_article(self, thread_id: str) -> tuple[bool, str]:
        row = self.conn.execute("SELECT status FROM approvals WHERE thread_id=?", (thread_id,)).fetchone()
        if not row or row[0] != "approved":
            return False, "denied: missing approval"
        return True, "published"

    def close(self) -> None:
        self.conn.close()


def main() -> None:
    header(15, "Human-in-the-Loop (HITL) Approval Gates",
           official="Persistent Interrupt/Resume & Non-Bypassable Gate",
           start="Verify paused publish is denied, approved thread succeeds, and rejected thread aborts")

    gate = HITLGate()
    try:
        gate.interrupt("th-hitl-1", {"draft": "Gold flash"})
        ok_before, _ = gate.publish_article("th-hitl-1")
        gate.resume("th-hitl-1", "approve")
        ok_after, msg = gate.publish_article("th-hitl-1")

        gate.interrupt("th-hitl-2", {"draft": "Unverified rumor"})
        gate.resume("th-hitl-2", "reject")
        ok_rej, _ = gate.publish_article("th-hitl-2")

        check("Publish blocked while checkpoint is paused", not ok_before)
        check("Publish succeeds after explicit approve", ok_after and msg == "published")
        check("Publish remains blocked after reject", not ok_rej)
    finally:
        gate.close()
    finish()


if __name__ == "__main__":
    main()
