"""Stage 01 · LLM Fundamentals, Dual-Protocol Payload Mapping & Secret Masking."""
from __future__ import annotations

import re
from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


@dataclass
class Message:
    role: str
    content: str
    tool_call_id: str = ""


def estimate_tokens(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    return int(cjk + (len(text) - cjk) / 4) + 1


def mask_secret(secret: str) -> str:
    s = secret.strip()
    if not s:
        return "<unset>"
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


def build_openai_payload(messages: list[Message], model: str) -> dict:
    return {
        "model": model,
        "messages": [
            {"role": m.role, "content": m.content, **({"tool_call_id": m.tool_call_id} if m.tool_call_id else {})}
            for m in messages
        ],
    }


def build_anthropic_payload(messages: list[Message], model: str, max_tokens: int = 1024) -> dict:
    sys_parts = [m.content for m in messages if m.role == "system"]
    wire: list[dict] = []
    for m in messages:
        if m.role == "system":
            continue
        if m.role == "tool":
            wire.append({
                "role": "user",
                "content": [{"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.content}],
            })
        else:
            wire.append({"role": m.role, "content": m.content})
    return {"model": model, "max_tokens": max_tokens, "system": "\n".join(sys_parts), "messages": wire}


def main() -> None:
    header(1, "LLM Fundamentals & Dual-Protocol Adapter",
           official="OpenAI Chat Completions & Anthropic Messages API",
           start="Verify token estimation, secret masking, and wire-level protocol normalization")

    msgs = [
        Message("system", "You are a concise financial research assistant."),
        Message("user", "Summarize spot gold drivers."),
        Message("tool", '{"spot_gold": 2642.5}', tool_call_id="tc_1"),
    ]
    oai = build_openai_payload(msgs, "gpt-4o-mini")
    ant = build_anthropic_payload(msgs, "claude-3-5-sonnet")

    check("Token estimator positive & CJK-aware", estimate_tokens("黄金价格 2642 USD") > estimate_tokens("gold"))
    check("OpenAI keeps system in messages[0]", oai["messages"][0]["role"] == "system")
    check("Anthropic lifts system to top-level field", bool(ant["system"]) and all(m["role"] != "system" for m in ant["messages"]))
    check("Anthropic maps tool output to user/tool_result", ant["messages"][-1]["role"] == "user" and ant["messages"][-1]["content"][0]["type"] == "tool_result")
    check("Anthropic includes required max_tokens", ant["max_tokens"] == 1024)
    check("mask_secret redacts long keys", mask_secret("sk-ant-1234567890abcdef") == "sk-a...cdef")
    check("mask_secret fully masks short secrets (<=8)", mask_secret("abcd1234") == "********")
    finish()


if __name__ == "__main__":
    main()
