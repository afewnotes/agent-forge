"""Stage 04 · Effort-Based Model Tiering, Cost Ledger & Triple BudgetGuard."""
from __future__ import annotations

import time
from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header

PRICING_PER_1K = {
    "strong": (0.005, 0.015),
    "balanced": (0.0015, 0.006),
    "fast": (0.0002, 0.0008),
}


@dataclass
class CostEntry:
    actor: str
    tier: str
    tokens_in: int
    tokens_out: int
    usd: float


class BudgetGuard:
    def __init__(self, max_steps: int, max_usd: float, max_seconds: float) -> None:
        self.max_steps = max_steps
        self.max_usd = max_usd
        self.max_seconds = max_seconds
        self.start = time.monotonic()
        self.ledger: list[CostEntry] = []

    def record(self, actor: str, tier: str, tokens_in: int, tokens_out: int) -> None:
        pin, pout = PRICING_PER_1K[tier]
        usd = (tokens_in / 1000) * pin + (tokens_out / 1000) * pout
        self.ledger.append(CostEntry(actor, tier, tokens_in, tokens_out, usd))

    def total_usd(self) -> float:
        return sum(e.usd for e in self.ledger)

    def check_ok(self) -> tuple[bool, str]:
        if len(self.ledger) > self.max_steps:
            return False, "max_steps"
        if self.total_usd() > self.max_usd:
            return False, "max_usd"
        if (time.monotonic() - self.start) > self.max_seconds:
            return False, "max_seconds"
        return True, "ok"


def main() -> None:
    header(4, "Cost Control, Model Tiering & BudgetGuard",
           official="OWASP LLM10 Unbounded Consumption & Effort Routing",
           start="Verify per-actor cost attribution, effort tier savings, and hard budget halt")

    all_strong = BudgetGuard(max_steps=10, max_usd=0.05, max_seconds=30)
    tiered = BudgetGuard(max_steps=10, max_usd=0.05, max_seconds=30)
    calls = [("collector", "fast", 2000, 300), ("analyst", "balanced", 1500, 400), ("reviewer", "strong", 1000, 200)]
    for actor, tier, tin, tout in calls:
        all_strong.record(actor, "strong", tin, tout)
        tiered.record(actor, tier, tin, tout)

    check("Tiered routing reduces total spend vs all-strong", tiered.total_usd() < all_strong.total_usd() * 0.5)
    check("BudgetGuard allows normal run", tiered.check_ok() == (True, "ok"))

    tiered.record("runaway_loop", "strong", 10000, 5000)
    ok, reason = tiered.check_ok()
    check("BudgetGuard halts runaway spend (OWASP LLM10)", not ok and reason == "max_usd")
    finish()


if __name__ == "__main__":
    main()
