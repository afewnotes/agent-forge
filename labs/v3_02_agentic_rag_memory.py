"""V2 Lab: Agentic RAG Self-Correction, Incremental Delta Index & Evolving Temporal Memory.

Run: python3 labs/v3_02_agentic_rag_memory.py
Zero external dependencies (Python 3.11+ stdlib only).
"""
from __future__ import annotations

import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header  # noqa: E402


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]{2,}", text.lower()))


class IncrementalAgenticRAG:
    """Primary index + real-time delta buffer with query rewrite & abstention."""

    SYNONYMS = {"金价": "xauusd gold", "黄金": "xauusd gold", "通胀": "cpi inflation"}

    def __init__(self) -> None:
        self.primary: dict[str, str] = {
            "doc-1": "XAUUSD spot gold rose 0.49% after US CPI cooled to 2.7%.",
            "doc-2": "Compliance policy forbids buy or sell recommendations.",
        }
        self.delta: dict[str, str] = {}

    def upsert_delta(self, doc_id: str, text: str) -> dict[str, int]:
        self.delta[doc_id] = text
        return {"delta_upserted": 1, "primary_docs": len(self.primary), "delta_docs": len(self.delta)}

    def compact(self) -> dict[str, int]:
        moved = len(self.delta)
        self.primary.update(self.delta)
        self.delta.clear()
        return {"compacted_docs": moved, "primary_docs": len(self.primary)}

    def _search(self, query: str) -> list[tuple[str, float]]:
        q_toks = tokenize(query)
        merged = {**self.primary, **self.delta}
        scored = []
        for doc_id, body in merged.items():
            d_toks = tokenize(body)
            overlap = len(q_toks & d_toks)
            if overlap:
                scored.append((doc_id, round(overlap / max(1, len(q_toks)), 3)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored

    def query(self, raw_query: str, min_score: float = 0.25, max_attempts: int = 3) -> dict[str, object]:
        attempts = []
        current = raw_query
        for i in range(max_attempts):
            hits = self._search(current)
            top = hits[0][1] if hits else 0.0
            attempts.append({"attempt": i + 1, "query": current, "top_score": top})
            if top >= min_score:
                return {"status": "answered", "citations": [h[0] for h in hits[:2]], "attempts": attempts}
            # Rewrite query with domain synonyms
            rewritten = current
            for k, v in self.SYNONYMS.items():
                if k in rewritten:
                    rewritten = f"{rewritten} {v}"
            current = rewritten + " snapshot"
        return {"status": "abstained", "citations": [], "attempts": attempts}


class EvolvingMemory:
    """SQLite temporal fact store with superseded_by chains, TTL pruning & Reflexion lessons."""

    def __init__(self, db_path: Path) -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            """CREATE TABLE facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity TEXT, attr TEXT, value TEXT,
                expires_at REAL, superseded_by INTEGER
            )"""
        )
        self.conn.execute("CREATE TABLE lessons (id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, lesson TEXT)")
        self.conn.commit()

    def upsert_fact(self, entity: str, attr: str, value: str, ttl_s: float | None = None) -> dict[str, object]:
        exp = (time.time() + ttl_s) if ttl_s is not None else None
        cur = self.conn.execute(
            "SELECT id FROM facts WHERE entity=? AND attr=? AND superseded_by IS NULL ORDER BY id DESC LIMIT 1",
            (entity, attr),
        )
        prev = cur.fetchone()
        new_id = self.conn.execute(
            "INSERT INTO facts(entity, attr, value, expires_at, superseded_by) VALUES(?,?,?,?,NULL)",
            (entity, attr, value, exp),
        ).lastrowid
        conflict_resolved = False
        if prev is not None:
            self.conn.execute("UPDATE facts SET superseded_by=? WHERE id=?", (new_id, prev[0]))
            conflict_resolved = True
        self.conn.commit()
        return {"fact_id": new_id, "conflict_resolved": conflict_resolved}

    def prune_expired(self, now: float | None = None) -> int:
        ts = now if now is not None else time.time()
        cur = self.conn.execute("DELETE FROM facts WHERE expires_at IS NOT NULL AND expires_at <= ?", (ts,))
        self.conn.commit()
        return cur.rowcount

    def history(self, entity: str, attr: str) -> list[dict[str, object]]:
        rows = self.conn.execute(
            "SELECT id, value, superseded_by FROM facts WHERE entity=? AND attr=? ORDER BY id ASC",
            (entity, attr),
        ).fetchall()
        return [{"id": r[0], "value": r[1], "superseded_by": r[2]} for r in rows]

    def active_facts(self, entity: str) -> list[dict[str, object]]:
        rows = self.conn.execute(
            "SELECT id, attr, value FROM facts WHERE entity=? AND superseded_by IS NULL ORDER BY id ASC",
            (entity,),
        ).fetchall()
        return [{"id": r[0], "attr": r[1], "value": r[2]} for r in rows]

    def add_lesson(self, topic: str, lesson: str) -> None:
        self.conn.execute("INSERT INTO lessons(topic, lesson) VALUES(?,?)", (topic, lesson))
        self.conn.commit()

    def recall_lessons(self, topic: str) -> list[str]:
        rows = self.conn.execute("SELECT lesson FROM lessons WHERE topic=?", (topic,)).fetchall()
        return [r[0] for r in rows]

    def close(self) -> None:
        self.conn.close()


def main() -> None:
    header("V2", "Agentic RAG Self-Correction, Incremental Index & Evolving Memory",
           official="Corrective/Agentic RAG; bi-temporal knowledge memory",
           community="Delta buffer + compaction; Reflexion episodic lessons")

    rag = IncrementalAgenticRAG()
    up = rag.upsert_delta("doc-delta-1", "XAUUSD intraday volatility widened during London session.")
    check("Delta upsert indexes new doc without rebuilding primary index", up["delta_upserted"] == 1)

    sc = rag.query("最近金价和通胀怎么看")
    check("Colloquial query succeeds after synonym rewrite",
          sc["status"] == "answered" and len(sc["citations"]) >= 1,
          f"attempts={len(sc['attempts'])} citations={sc['citations']}")

    ab = rag.query("quantum submarine recipe")
    check("Out-of-domain query abstains after max retries",
          ab["status"] == "abstained" and len(ab["attempts"]) == 3)

    cmp_res = rag.compact()
    check("Background compact merges delta buffer into primary index", cmp_res["compacted_docs"] == 1)

    with tempfile.TemporaryDirectory() as td:
        mem = EvolvingMemory(Path(td) / "evolving.db")
        try:
            mem.upsert_fact("XAUUSD", "regime", "range-bound")
            upd = mem.upsert_fact("XAUUSD", "regime", "elevated-volatility")
            mem.upsert_fact("XAUUSD", "flash_hint", "temporary note", ttl_s=-1.0)
            pruned = mem.prune_expired()
            hist = mem.history("XAUUSD", "regime")
            active = mem.active_facts("XAUUSD")
            mem.add_lesson("compliance", "Always attach explicit Risk label before publishing.")
            lessons = mem.recall_lessons("compliance")
        finally:
            mem.close()

    check("Conflicting entity/attribute update creates superseded_by chain",
          upd["conflict_resolved"] is True and hist[0]["superseded_by"] == hist[1]["id"])
    check("Expired TTL memory is pruned cleanly", pruned == 1)
    check("Active memory retains latest non-superseded value",
          len(active) == 1 and active[0]["value"] == "elevated-volatility")
    check("Reflexion lesson is persisted and recalled", len(lessons) == 1)

    finish()


if __name__ == "__main__":
    main()
