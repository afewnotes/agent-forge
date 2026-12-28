"""V1 Lab: AI Gateway (Routing/Quota/Rate-Limit), AG-UI SSE Stream, AST Sandbox & Structured Repair Loop.

Run: python3 labs/v3_01_gateway_streaming_sandbox.py
Zero external dependencies (Python 3.11+ stdlib only).
"""
from __future__ import annotations

import ast
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header  # noqa: E402


class ModelRouter:
    TIERS = {
        "planner": {"tier": "strong", "model": "strong-reasoning-v1"},
        "writer": {"tier": "balanced", "model": "balanced-gen-v1"},
        "collector": {"tier": "fast", "model": "fast-extract-v1"},
    }

    @classmethod
    def select(cls, role: str) -> dict[str, str]:
        return cls.TIERS.get(role, {"tier": "balanced", "model": "balanced-gen-v1"})


class AIGateway:
    def __init__(self, daily_quota: int = 1000, bucket_capacity: int = 2) -> None:
        self.daily_quota = daily_quota
        self.used_quota = 0
        self.tokens = bucket_capacity

    def request(self, role: str, est_tokens: int, primary_down: bool = False) -> dict[str, str]:
        if self.used_quota + est_tokens > self.daily_quota:
            return {"status": "quota_exceeded", "model": "none"}
        if self.tokens <= 0:
            return {"status": "rate_limited", "model": "none"}
        self.tokens -= 1
        self.used_quota += est_tokens
        route = ModelRouter.select(role)
        if primary_down:
            return {"status": "fallback", "model": "fallback-lite-v1"}
        return {"status": "ok", "model": route["model"]}


AGUI_EVENT_TYPES = {
    "RUN_STARTED",
    "TOOL_CALL_START",
    "TOOL_CALL_END",
    "TEXT_MESSAGE_START",
    "TEXT_MESSAGE_CONTENT",
    "TEXT_MESSAGE_END",
    "RUN_FINISHED",
}


@dataclass(frozen=True)
class AGUIEvent:
    type: str
    payload: dict[str, object]

    def to_sse(self) -> str:
        return f"event: {self.type}\ndata: {json.dumps(self.payload, ensure_ascii=False)}\n\n"


def stream_agui_run(run_id: str) -> list[AGUIEvent]:
    return [
        AGUIEvent("RUN_STARTED", {"run_id": run_id}),
        AGUIEvent("TOOL_CALL_START", {"tool": "market_snapshot"}),
        AGUIEvent("TOOL_CALL_END", {"tool": "market_snapshot", "ok": True}),
        AGUIEvent("TEXT_MESSAGE_START", {"role": "assistant"}),
        AGUIEvent("TEXT_MESSAGE_CONTENT", {"delta": "XAUUSD 2681.4 (+0.49%)"}),
        AGUIEvent("TEXT_MESSAGE_END", {}),
        AGUIEvent("RUN_FINISHED", {"run_id": run_id, "status": "ok"}),
    ]


class ASTSafetyChecker:
    BLOCKED_IMPORTS = {"os", "sys", "subprocess", "socket", "shutil", "pathlib"}
    BLOCKED_CALLS = {"eval", "exec", "__import__", "open", "compile"}

    @classmethod
    def check(cls, code: str) -> tuple[bool, str]:
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return False, f"syntax_error: {exc}"
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in cls.BLOCKED_IMPORTS:
                        return False, f"blocked_import:{alias.name}"
            elif isinstance(node, ast.ImportFrom):
                if (node.module or "").split(".")[0] in cls.BLOCKED_IMPORTS:
                    return False, f"blocked_import:{node.module}"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in cls.BLOCKED_CALLS:
                    return False, f"blocked_call:{node.func.id}"
            elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
                return False, f"blocked_dunder:{node.attr}"
        return True, "ok"

    @classmethod
    def run_safe(cls, code: str) -> dict[str, object]:
        ok, reason = cls.check(code)
        if not ok:
            return {"ok": False, "reason": reason, "result": None}
        env: dict[str, object] = {"__builtins__": {"abs": abs, "len": len, "round": round, "sum": sum, "min": min, "max": max}}
        exec(compile(code, "<sandbox>", "exec"), env, env)
        return {"ok": True, "reason": "ok", "result": env.get("result")}


def structured_repair_loop(raw_outputs: list[str], required_keys: set[str]) -> dict[str, object]:
    for attempt, raw in enumerate(raw_outputs, start=1):
        cleaned = raw.strip().removeprefix("```json").removesuffix("```").strip()
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and required_keys.issubset(data.keys()):
            return {"passed": True, "attempts": attempt, "final_data": data}
    return {"passed": False, "attempts": len(raw_outputs), "final_data": None}


def main() -> None:
    header("V1", "AI Gateway, AG-UI SSE Streaming, AST Sandbox & Structured Repair",
           official="AG-UI event protocol; defense-in-depth AST execution sandbox",
           community="Tiered model routing, token-bucket rate limiting, JSON repair loop")

    # 1. Gateway routing, fallback, quota, rate-limit
    gw = AIGateway(daily_quota=500, bucket_capacity=2)
    statuses = [
        gw.request("planner", 150)["status"],
        gw.request("collector", 150, primary_down=True)["status"],
        gw.request("writer", 300)["status"],  # exceeds remaining 200 quota
        gw.request("collector", 50)["status"],  # bucket empty -> rate_limited
    ]
    check("Gateway emits ok / fallback / quota_exceeded / rate_limited",
          statuses == ["ok", "fallback", "quota_exceeded", "rate_limited"],
          str(statuses))
    check("ModelRouter maps planner -> strong and collector -> fast",
          ModelRouter.select("planner")["tier"] == "strong"
          and ModelRouter.select("collector")["tier"] == "fast")

    # 2. AG-UI SSE stream
    t0 = time.perf_counter()
    events = stream_agui_run("run-v1-01")
    ttft_ms = round((time.perf_counter() - t0) * 1000, 3)
    types = [e.type for e in events]
    check("AG-UI stream starts with RUN_STARTED and ends with RUN_FINISHED",
          types[0] == "RUN_STARTED" and types[-1] == "RUN_FINISHED")
    check("AG-UI stream emits TOOL_CALL_START and TEXT_MESSAGE_CONTENT",
          "TOOL_CALL_START" in types and "TEXT_MESSAGE_CONTENT" in types, f"ttft={ttft_ms}ms")
    check("All emitted events belong to AGUI_EVENT_TYPES and serialize to SSE",
          all(e.type in AGUI_EVENT_TYPES and e.to_sse().startswith("event: ") for e in events))

    # 3. AST sandbox
    good = ASTSafetyChecker.run_safe("prices = [2670.0, 2681.4]\nresult = round(sum(prices)/len(prices), 2)")
    bad_os = ASTSafetyChecker.run_safe("import os\nos.system('ls')")
    bad_dunder = ASTSafetyChecker.run_safe("result = ().__class__.__mro__")
    check("Safe numeric computation succeeds in sandbox", good["ok"] and good["result"] == 2675.7)
    check("AST checker blocks os import", not bad_os["ok"] and "blocked_import" in bad_os["reason"])
    check("AST checker blocks dunder attribute escape", not bad_dunder["ok"] and "blocked_dunder" in bad_dunder["reason"])

    # 4. Structured output repair loop
    dirty_stream = [
        "not json at all",
        '{"symbol": "XAUUSD"}',  # missing price
        '```json\n{"symbol": "XAUUSD", "price": 2681.4}\n```',
    ]
    sr = structured_repair_loop(dirty_stream, {"symbol", "price"})
    check("Dirty JSON passes schema validation via repair loop",
          sr["passed"] is True and sr["attempts"] == 3 and sr["final_data"]["symbol"] == "XAUUSD")

    finish()


if __name__ == "__main__":
    main()
