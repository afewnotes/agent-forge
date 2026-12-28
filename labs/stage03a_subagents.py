"""Stage 03a · Subagents, Context Isolation & Typed AgentPacket Handoffs."""
from __future__ import annotations

from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


@dataclass(frozen=True)
class ResearchBundle:
    facts: tuple[str, ...]
    sources: tuple[str, ...]


@dataclass(frozen=True)
class AnalysisBrief:
    facts: tuple[str, ...]
    inferences: tuple[str, ...]
    sources: tuple[str, ...]


def collector_agent(raw_html_noise: str) -> tuple[ResearchBundle, int]:
    private_ctx_chars = len(raw_html_noise)
    bundle = ResearchBundle(
        facts=("Spot gold rose 1.2% to $2,642/oz on softer US CPI.",),
        sources=("wire://market/gold-cpi-2026",),
    )
    return bundle, private_ctx_chars


def analyst_agent(bundle: ResearchBundle) -> AnalysisBrief:
    return AnalysisBrief(
        facts=bundle.facts,
        inferences=("Rate-cut expectations likely supported near-term safe-haven inflows.",),
        sources=bundle.sources,
    )


def main() -> None:
    header("03a", "Subagents & Context Isolation",
           official="Anthropic Effective Context Engineering (Subagent Isolation)",
           start="Verify noisy raw HTML stays inside collector while typed AgentPackets separate facts from inferences")

    noisy_dom = "<div>ad banner</div>" * 500 + "<p>Spot gold rose 1.2% to $2,642/oz</p>"
    bundle, private_chars = collector_agent(noisy_dom)
    brief = analyst_agent(bundle)

    handoff_chars = sum(len(f) for f in bundle.facts) + sum(len(s) for s in bundle.sources)
    check("Collector isolates raw DOM noise from downstream agent", handoff_chars < private_chars / 50)
    check("AnalysisBrief preserves grounded facts verbatim", brief.facts == bundle.facts)
    check("Facts and inferences are strictly partitioned", bool(brief.facts) and bool(brief.inferences) and brief.facts != brief.inferences)
    finish()


if __name__ == "__main__":
    main()
