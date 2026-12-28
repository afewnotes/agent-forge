"""Stage 12 · Five Composable Workflow Patterns & Workflow vs. Agent Benchmark."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


def run_deterministic_workflow(query: str) -> dict:
    # Code owns control flow: exact 3 predefined stages
    s1 = f"fetched:{query}"
    s2 = f"analyzed:{s1}"
    s3 = f"formatted:{s2}"
    return {"mode": "workflow", "llm_calls": 3, "steps_known_before_run": True, "output": s3}


def run_dynamic_agent(query: str, needs_extra_lookup: bool = True) -> dict:
    # Model owns control flow: turns vary dynamically
    turns = 1
    if needs_extra_lookup:
        turns += 1
    return {"mode": "agent", "llm_calls": turns, "steps_known_before_run": False, "output": f"agent:{query}"}


def evaluator_optimizer(draft: str, max_iters: int = 3) -> tuple[str, int]:
    cur = draft
    for i in range(1, max_iters + 1):
        if "Risk Disclosure" in cur:
            return cur, i
        cur += " | Risk Disclosure: synthetic demo."
    return cur, max_iters


def main() -> None:
    header(12, "Workflow Patterns & Agent Control-Flow Criteria",
           official="Anthropic Building Effective Agents",
           start="Compare deterministic workflow vs dynamic agent and verify bounded evaluator-optimizer")

    wf = run_deterministic_workflow("spot gold")
    ag = run_dynamic_agent("spot gold", needs_extra_lookup=True)
    polished, iters = evaluator_optimizer("Gold rose 1.2%.")

    check("Workflow step count is known before execution", wf["steps_known_before_run"] and wf["llm_calls"] == 3)
    check("Agent decides turn count dynamically at runtime", not ag["steps_known_before_run"] and ag["llm_calls"] == 2)
    check("Evaluator-Optimizer converges within bound", "Risk Disclosure" in polished and iters <= 2)
    finish()


if __name__ == "__main__":
    main()
