"""Stage 08 · Hand-Rolled ReAct Agent Loop with Loop Guard, Compact Errors & ApprovalGate."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


def run_react_loop(scripted_turns: list[dict], *, max_turns: int = 5, gate_approved: bool = False) -> tuple[str, list[str]]:
    seen_calls: set[str] = set()
    observations: list[str] = []
    for _turn in range(max_turns):
        if not scripted_turns:
            return "final_answer", observations
        step = scripted_turns.pop(0)
        if step["type"] == "answer":
            return "final_answer", observations
        sig = f"{step['tool']}:{json.dumps(step['args'], sort_keys=True)}"
        if sig in seen_calls:
            return "loop_guard", observations
        seen_calls.add(sig)
        if step["tool"] == "publish_article" and not gate_approved:
            return "gate_denied", observations
        if step["tool"] == "flaky_api":
            observations.append("Error: upstream timeout (retry with fallback)")
        else:
            observations.append(f"ok:{step['tool']}")
    return "max_turns", observations


def main() -> None:
    header(8, "Hand-Rolled ReAct Agent Loop",
           official="Yao et al. (ReAct) & 12-Factor Agents #9",
           start="Verify normal completion, duplicate loop_guard, compact error feedback, and fail-closed ApprovalGate")

    stop1, obs1 = run_react_loop([{"type": "tool", "tool": "flaky_api", "args": {"id": 1}}, {"type": "answer"}])
    stop2, _ = run_react_loop([{"type": "tool", "tool": "search", "args": {"q": "gold"}}] * 3)
    stop3, _ = run_react_loop([{"type": "tool", "tool": "publish_article", "args": {"id": 1}}], gate_approved=False)
    stop4, _ = run_react_loop([{"type": "tool", "tool": "publish_article", "args": {"id": 1}}], gate_approved=True)

    check("Compact error observation allows recovery to final_answer", stop1 == "final_answer" and "timeout" in obs1[0])
    check("Duplicate (tool, sorted_args) triggers loop_guard", stop2 == "loop_guard")
    check("High-risk tool fails closed without ApprovalGate", stop3 == "gate_denied")
    check("High-risk tool executes once gate approved", stop4 == "final_answer")
    finish()


if __name__ == "__main__":
    main()
