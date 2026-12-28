"""Stage 02 · Skills 3-Level Progressive Disclosure (L1 -> L2 -> L3) & Audit Trail."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


@dataclass
class Skill:
    name: str
    description: str
    body: str
    scripts: dict[str, str] = field(default_factory=dict)


class SkillRegistry:
    def __init__(self, skills: list[Skill]) -> None:
        self._skills = {s.name: s for s in skills}
        self.audit_log: list[dict] = []

    def l1_index(self) -> str:
        return "\n".join(f"- {s.name}: {s.description}" for s in self._skills.values())

    def match_l2(self, task: str) -> list[str]:
        tokens = set(re.findall(r"[a-z0-9\u4e00-\u9fff]+", task.lower()))
        scored = []
        for s in self._skills.values():
            hay = set(re.findall(r"[a-z0-9\u4e00-\u9fff]+", f"{s.name} {s.description}".lower()))
            overlap = len(tokens & hay)
            if overlap:
                scored.append((overlap, s.name))
        return [name for _, name in sorted(scored, reverse=True)]

    def load_full(self, name: str, actor: str = "writer") -> str:
        s = self._skills[name]
        self.audit_log.append({"level": "L2", "skill": name, "actor": actor, "chars": len(s.body)})
        return s.body


def main() -> None:
    header(2, "Skills Progressive Disclosure (L1 -> L2 -> L3)",
           official="Anthropic Agent Skills (SKILL.md)",
           start="Verify lean L1 startup index, on-demand L2 loading, and audit logging")

    reg = SkillRegistry([
        Skill("news-brief", "Write concise financial news flash briefs with citations and risk disclosures",
              "# News Brief SOP\n1. Separate facts from inferences.\n2. Attach source links.\n" * 10,
              scripts={"format_brief.py": "deterministic formatter"}),
        Skill("sql-audit", "Review SQL migrations for locking and index regressions",
              "# SQL Audit SOP\nCheck table locks and missing indexes.\n" * 10),
    ])
    l1 = reg.l1_index()
    matches = reg.match_l2("draft a financial news flash with citations")
    l2 = reg.load_full(matches[0])

    check("L1 index stays compact vs full bodies", len(l1) < sum(len(s.body) for s in reg._skills.values()))
    check("Task routes to relevant skill only", matches == ["news-brief"])
    check("L2 load returns full SOP body", "Separate facts from inferences" in l2)
    check("Audit log captures L2 skill load", len(reg.audit_log) == 1 and reg.audit_log[0]["skill"] == "news-brief")
    finish()


if __name__ == "__main__":
    main()
