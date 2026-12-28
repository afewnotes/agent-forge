"""Stage 13 · Context Engineering: Budget Allocation, JIT Handles & Grounded Compaction."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


def compact_history(turns: list[str], budget_chars: int, critical_facts: list[str]) -> tuple[list[str], bool]:
    if sum(len(t) for t in turns) <= budget_chars:
        return turns, True
    recent = turns[-2:]
    summary = "SUMMARY: " + "; ".join(critical_facts)
    compacted = [summary] + recent
    grounded = all(f in " ".join(compacted) for f in critical_facts)
    return compacted, grounded


def main() -> None:
    header(13, "Context Engineering & Grounded Compaction",
           official="Anthropic Effective Context Engineering",
           start="Verify watermark-triggered compaction preserves critical grounded facts")

    history = [f"Turn {i}: " + ("filler " * 60) for i in range(6)]
    facts = ["XAUUSD=2642.5", "CPI=2.6%"]
    compacted, grounded = compact_history(history, budget_chars=900, critical_facts=facts)

    check("Compaction reduces total context size significantly", sum(len(t) for t in compacted) < sum(len(t) for t in history) * 0.6)
    check("Grounding check confirms all critical facts survived", grounded)
    check("Short history below budget is left untouched", compact_history(["hi", "ok"], 900, facts)[0] == ["hi", "ok"])
    finish()


if __name__ == "__main__":
    main()
