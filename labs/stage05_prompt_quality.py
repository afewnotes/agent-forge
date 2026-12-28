"""Stage 05 · Prompt Checksum Versioning, Static Lint & Golden Regression Gate."""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


def prompt_checksum(template: str) -> str:
    return hashlib.sha256(template.encode("utf-8")).hexdigest()[:12]


def lint_prompt(template: str) -> list[str]:
    issues: list[str] = []
    if "{task}" not in template:
        issues.append("missing {task} placeholder")
    if "Risk Disclosure" not in template:
        issues.append("missing required Risk Disclosure section")
    if re.search(r"\{[^{}]*$", template):
        issues.append("unclosed brace")
    return issues


def run_golden_gate(render_fn, cases: list[tuple[str, str]], threshold: float = 1.0) -> tuple[bool, float]:
    passed = sum(1 for task, expected in cases if expected in render_fn(task))
    rate = passed / len(cases)
    return rate >= threshold, rate


def main() -> None:
    header(5, "Prompt Evaluation & Regression Gates",
           official="CI Prompt Versioning & Golden Gates",
           start="Verify deterministic prompt checksums, static lint rules, and golden pass-rate gating")

    bad_prompt = "Summarize {topic} quickly."
    good_prompt = "Task: {task}\nOutput sections: Facts, Sources, Risk Disclosure."
    cases = [("Gold CPI move", "Risk Disclosure"), ("Fed rate decision", "Facts")]

    check("Static lint flags missing placeholder & required sections", len(lint_prompt(bad_prompt)) == 2)
    check("Static lint passes compliant prompt", lint_prompt(good_prompt) == [])
    check("Checksum detects any prompt mutation", prompt_checksum(good_prompt) != prompt_checksum(good_prompt + " "))
    ok, rate = run_golden_gate(lambda t: good_prompt.format(task=t), cases)
    check("Golden regression gate passes at 100%", ok and rate == 1.0)
    finish()


if __name__ == "__main__":
    main()
