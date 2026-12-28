"""Stage 14 · Span Trees, p95 Latency SLO & Dual-Track Evaluation."""
from __future__ import annotations

import math
from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


@dataclass
class Span:
    name: str
    parent: str | None
    latency_ms: float
    tokens: int


def p95(values: list[float]) -> float:
    s = sorted(values)
    idx = max(0, math.ceil(0.95 * len(s)) - 1)
    return s[idx]


def evaluate_dual_track(output: str, required_terms: list[str], tool_calls: int, max_tools: int) -> dict:
    outcome_ok = all(t in output for t in required_terms)
    trajectory_ok = tool_calls <= max_tools
    return {"outcome_ok": outcome_ok, "trajectory_ok": trajectory_ok, "passed": outcome_ok and trajectory_ok}


def main() -> None:
    header(14, "Evaluation, Span Tracing & p95 SLO",
           official="OpenTelemetry GenAI & Dual-Track Evals",
           start="Verify hierarchical span rollup, p95 calculation, and trajectory + outcome evaluation")

    spans = [
        Span("run_root", None, 420.0, 2100),
        Span("collector", "run_root", 120.0, 600),
        Span("analyst", "run_root", 180.0, 900),
        Span("writer", "run_root", 120.0, 600),
    ]
    latencies = [110.0, 125.0, 130.0, 140.0, 155.0, 160.0, 180.0, 210.0, 250.0, 980.0]
    ev_pass = evaluate_dual_track("Facts: gold 2642. Risk Disclosure.", ["Facts:", "Risk Disclosure"], tool_calls=3, max_tools=5)
    ev_fail = evaluate_dual_track("Facts: gold 2642. Risk Disclosure.", ["Facts:", "Risk Disclosure"], tool_calls=12, max_tools=5)

    check("Child span tokens roll up to root span", sum(s.tokens for s in spans if s.parent == "run_root") == spans[0].tokens)
    check("p95 captures tail latency spike", p95(latencies) == 980.0)
    check("Dual-track eval passes when both outcome & trajectory succeed", ev_pass["passed"])
    check("Dual-track eval catches inefficient trajectory despite good outcome", ev_fail["outcome_ok"] and not ev_fail["passed"])
    finish()


if __name__ == "__main__":
    main()
