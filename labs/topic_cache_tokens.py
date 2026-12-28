"""Special Topic S1: LLM Prompt Caching, Token Accounting & Multi-Level Context Compression.

Run: python3 labs/topic_cache_tokens.py
Zero external dependencies (Python 3.11+ stdlib only).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header  # noqa: E402


def est_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4) if text else 0


class PrefixPromptCache:
    """Block-level KV prefix cache simulator with exact response cache."""

    def __init__(self, block_size: int = 32, price_per_1k_in: float = 0.003, discount: float = 0.9) -> None:
        self.block_size = block_size
        self.price_per_1k_in = price_per_1k_in
        self.discount = discount
        self._seen_blocks: list[list[str]] = []
        self._exact_cache: dict[str, str] = {}
        self.calls = 0
        self.hits = 0
        self.cached_tokens_total = 0
        self.events: list[dict[str, int | bool | str]] = []

    def _split_blocks(self, text: str) -> list[str]:
        return [text[i : i + self.block_size] for i in range(0, len(text), self.block_size)]

    def call(self, prefix: str, dynamic: str, role: str = "assistant") -> dict[str, int | bool]:
        full = prefix + "\n" + dynamic
        blocks = self._split_blocks(full)
        best_match = 0
        for prev in self._seen_blocks:
            matched = 0
            for a, b in zip(blocks, prev):
                if a == b:
                    matched += 1
                else:
                    break
            best_match = max(best_match, matched)
        self._seen_blocks.append(blocks)
        cached_tok = best_match * (self.block_size // 4)
        total_tok = est_tokens(full)
        hit = cached_tok > 0
        self.calls += 1
        if hit:
            self.hits += 1
            self.cached_tokens_total += cached_tok
        # Record hashed fingerprint only — never leak raw prompt text.
        fp = hashlib.sha256(full.encode("utf-8")).hexdigest()[:12]
        self.events.append({"role": role, "fingerprint": fp, "hit": hit, "cached": cached_tok, "total": total_tok})
        return {"hit": hit, "cached": cached_tok, "uncached": max(0, total_tok - cached_tok)}

    def exact_get_or_set(self, key: str, value: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self._exact_cache.setdefault(digest, value)

    def report(self) -> dict[str, object]:
        hit_rate = round(self.hits / max(1, self.calls), 3)
        saved_usd = round((self.cached_tokens_total / 1000.0) * self.price_per_1k_in * self.discount, 6)
        return {
            "calls": self.calls,
            "hits": self.hits,
            "hit_rate": hit_rate,
            "cached_input_tokens_total": self.cached_tokens_total,
            "saved_cost_usd_est": saved_usd,
            "events": list(self.events),
            "net_benefit": "净收益 = 缓存读取折扣节省 - 首次写入溢价（高复用前缀正向收益）",
        }


def estimate_full_call_tokens(**parts: str) -> dict[str, object]:
    counts = {k: est_tokens(v) for k, v in parts.items()}
    input_keys = ("system", "notes", "summary", "history", "tool_results", "user", "tools_schema")
    in_tok = sum(counts.get(k, 0) for k in input_keys)
    out_tok = counts.get("output", 0)
    return {"parts": counts, "input_tokens": in_tok, "output_tokens": out_tok, "total_tokens": in_tok + out_tok}


class ContextCompressor:
    """Five-level progressive context compressor with key-fact grounding check."""

    FACT_RE = re.compile(r"\b(?:XAUUSD|RISK:[A-Z]+|\d{4}-\d{2}-\d{2}|\d+(?:\.\d+)?%?)\b")

    def extract_facts(self, messages: list[dict[str, str]]) -> set[str]:
        facts: set[str] = set()
        for m in messages:
            facts.update(self.FACT_RE.findall(m["content"]))
        return facts

    def compress(self, messages: list[dict[str, str]], budget: int = 300, drop_facts: bool = False) -> dict[str, object]:
        orig_tok = sum(est_tokens(m["content"]) for m in messages)
        facts_before = self.extract_facts(messages)
        stages: list[dict[str, object]] = [{"level": "L0_raw", "tokens": orig_tok}]

        sys_msgs = [m for m in messages if m["role"] == "system"]
        user_tail = [messages[-1]] if messages and messages[-1]["role"] == "user" else []
        middle = [m for m in messages if m not in sys_msgs and m not in user_tail]

        # L1: trim redundant tool payloads
        l1 = []
        for m in middle:
            c = m["content"]
            if m["role"] == "tool" and len(c) > 80:
                kept_facts = " ".join(sorted(self.FACT_RE.findall(c)))
                c = c[:40] + ("" if drop_facts else f" [{kept_facts}]")
            l1.append({"role": m["role"], "content": c})
        cur = sys_msgs + l1 + user_tail
        stages.append({"level": "L1_tool_trim", "tokens": sum(est_tokens(m["content"]) for m in cur)})

        # L2: fold older turns into structured summary note
        if sum(est_tokens(m["content"]) for m in cur) > budget:
            pinned = "" if drop_facts else ("Pinned facts: " + " ".join(sorted(facts_before)))
            summary_msg = {"role": "assistant", "content": f"[SUMMARY] {len(l1)} turns folded. {pinned}".strip()}
            cur = sys_msgs + [summary_msg] + user_tail
            stages.append({"level": "L2_rolling_summary", "tokens": sum(est_tokens(m["content"]) for m in cur)})

        final_tok = sum(est_tokens(m["content"]) for m in cur)
        facts_after = self.extract_facts(cur)
        lost = sorted(facts_before - facts_after)
        return {
            "original_tokens": orig_tok,
            "final_tokens": final_tok,
            "compression_ratio": round(final_tok / max(1, orig_tok), 3),
            "within_budget": final_tok <= budget,
            "stages": stages,
            "compressed_messages": cur,
            "grounding": {"preserved": len(lost) == 0, "lost_facts": lost},
        }


def main() -> None:
    header("S1", "Prompt Caching, Token Accounting & Context Compression",
           official="Prompt caching / KV prefix reuse & effective context engineering",
           community="12-Factor #3 Own your context window; OTel GenAI usage schema")

    # 1. Prefix cache sequence
    cache = PrefixPromptCache(block_size=24)
    stable_sys = "SYSTEM_COMPLIANCE_RULES_V1::NO_INVESTMENT_ADVICE::VERIFY_FACTS::" * 4
    r0 = cache.call(stable_sys, "Task 1: gold snapshot")
    r1 = cache.call(stable_sys, "Task 2: silver snapshot")
    r2 = cache.call(stable_sys, "Task 3: macro brief")
    r3 = cache.call("CHANGED_" + stable_sys, "Task 4: invalidated prefix")
    r4 = cache.call(stable_sys, "Task 5: restored prefix")
    rep = cache.report()

    check("Prefix cache achieves hits on stable system prefix", rep["hits"] >= 3, f"hits={rep['hits']}")
    check("Mutating system prefix drops cached tokens", r3["cached"] < r2["cached"], f"{r2['cached']} -> {r3['cached']}")
    check("Restoring stable prefix recovers full reuse", r4["hit"] and r4["cached"] > r3["cached"], f"cached={r4['cached']}")
    hit_val = cache.exact_get_or_set("gold_flash_v1", "cached_draft")
    check("Exact response cache returns stored payload", cache.exact_get_or_set("gold_flash_v1", "new") == hit_val)

    # Cache-friendly vs naive layout A/B
    naive = PrefixPromptCache(block_size=24)
    naive.call("ts=10:00 " + stable_sys, "q1")
    naive_r = naive.call("ts=10:01 " + stable_sys, "q2")
    friendly = PrefixPromptCache(block_size=24)
    friendly.call(stable_sys, "ts=10:00 q1")
    friendly_r = friendly.call(stable_sys, "ts=10:01 q2")
    check("Cache-friendly layout (static prefix first) gains reusable tokens",
          friendly_r["cached"] > naive_r["cached"],
          f"naive={naive_r['cached']} friendly={friendly_r['cached']}")
    check("Observer events hash prompts instead of leaking raw text",
          all("Task 1" not in str(e) for e in rep["events"]))

    # 2. Full 7-part input + output token accounting
    budget = estimate_full_call_tokens(
        system="Compliance rule " * 20,
        notes="NOTES XAUUSD 2681.4",
        summary="Rolling summary",
        history="Turn 1 " * 30,
        tool_results="Snapshot " * 60,
        user="Draft a concise market brief",
        tools_schema=json.dumps([{"name": "market_snapshot"}]),
        output="Final draft text",
    )
    in_keys = ("system", "notes", "summary", "history", "tool_results", "user", "tools_schema")
    check("All 7 input prompt components accounted for", all(budget["parts"][k] > 0 for k in in_keys))
    check("Total input equals exact sum of 7 components",
          budget["input_tokens"] == sum(budget["parts"][k] for k in in_keys))
    check("Output tokens billed separately", budget["output_tokens"] == budget["parts"]["output"])

    # 3. Progressive compression & fact grounding
    raw_msgs = (
        [{"role": "system", "content": "Strict compliance boundary."}]
        + [{"role": "tool", "content": f"XAUUSD 2681.4 0.49% 2026-11-20 RISK:LOW " + "payload " * 60} for _ in range(8)]
        + [{"role": "assistant", "content": "Intermediate reasoning notes " * 12} for _ in range(4)]
        + [{"role": "user", "content": "Summarize key points"}]
    )
    comp = ContextCompressor()
    good = comp.compress(raw_msgs, budget=200, drop_facts=False)
    check("Compression achieves significant reduction within budget",
          good["within_budget"] and good["compression_ratio"] < 0.4,
          f"{good['original_tokens']} -> {good['final_tokens']} ({good['compression_ratio']})")
    check("Grounding check confirms zero lost key facts", good["grounding"]["preserved"] is True)
    check("Message slot invariants preserved (system first, user last)",
          good["compressed_messages"][0]["role"] == "system" and good["compressed_messages"][-1]["role"] == "user")

    bad = comp.compress(raw_msgs, budget=200, drop_facts=True)
    check("Dropping facts triggers grounding failure",
          bad["grounding"]["preserved"] is False and len(bad["grounding"]["lost_facts"]) > 0,
          f"lost={bad['grounding']['lost_facts'][:3]}")

    finish()


if __name__ == "__main__":
    main()
