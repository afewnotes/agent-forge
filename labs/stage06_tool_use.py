"""Stage 06 · Tool Contracts (ACI), Output Truncation & Bounded Schema Repair Loop."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header

ALLOWED_RISK = {"low", "medium", "high"}


def truncate_tool_output(raw: str, max_chars: int = 800, artifact_id: str = "art_01") -> str:
    if len(raw) <= max_chars:
        return raw
    return raw[:max_chars] + f"... [truncated; full payload in {artifact_id}]"


def validate_brief(payload: dict) -> list[str]:
    errs = []
    if not isinstance(payload.get("title"), str) or not payload["title"].strip():
        errs.append("title must be non-empty string")
    if payload.get("risk_level") not in ALLOWED_RISK:
        errs.append(f"risk_level must be one of {sorted(ALLOWED_RISK)}")
    return errs


def repair_structured_json(responses: list[str], max_retries: int = 2) -> tuple[dict | None, int]:
    for attempt, raw in enumerate(responses[: max_retries + 1]):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.S)
        try:
            obj = json.loads(cleaned)
        except json.JSONDecodeError:
            continue
        if not validate_brief(obj):
            return obj, attempt
    return None, max_retries


def main() -> None:
    header(6, "Tool Use (ACI) & Bounded Schema Repair",
           official="Anthropic ACI Design & Structured Output Validation",
           start="Verify tool output budgeting and bounded JSON schema repair")

    huge = "x" * 2000
    trimmed = truncate_tool_output(huge, max_chars=800)
    check("Tool output capped with JIT artifact handle", len(trimmed) < 900 and "art_01" in trimmed)

    mock_turns = [
        '```json\n{"title": "Gold Flash", "risk_level": "extreme"}\n```',
        '{"title": "Gold Flash", "risk_level": "medium"}',
    ]
    repaired, attempts = repair_structured_json(mock_turns, max_retries=2)
    check("Schema repair recovers on retry within bound", repaired is not None and attempts == 1)

    failed, _ = repair_structured_json(['{"title": ""}', "not-json", '{"title": "x", "risk_level": "bad"}'], max_retries=2)
    check("Schema repair fails closed when retries exhausted", failed is None)
    finish()


if __name__ == "__main__":
    main()
