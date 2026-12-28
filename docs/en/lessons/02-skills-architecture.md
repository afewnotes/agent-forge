# Lesson 02 · Skills Architecture & Progressive Disclosure

> **Lab**: `labs/stage02_skills.py` · **Code**: `agent_forge/skills.py`, `skills/*/SKILL.md`

## Guiding Questions

1. Why does stuffing every enterprise SOP into the system prompt cause both token bloat and accuracy degradation?
2. How does 3-level progressive disclosure (`L1` → `L2` → `L3`) keep prompts lean while preserving full procedural fidelity?
3. How do **Skills (`SKILL.md`)**, **MCP**, and **`AGENTS.md`** divide responsibilities?

## Three-Level Progressive Disclosure

```mermaid
flowchart LR
    L1["L1: Metadata Index<br/>(name + description, ~50 tokens/skill)"] -->|BM25 / explicit @Skill match| L2["L2: Full SKILL.md<br/>(workflow & constraints loaded on demand)"]
    L2 -->|deep task needs| L3["L3: Bundled Assets<br/>(references/, deterministic scripts/)"]
```

- **L1 (Always Loaded)**: Only skill names and concise trigger descriptions are injected at startup, keeping baseline context overhead minimal even with dozens of skills.
- **L2 (On-Demand Load)**: When a task matches via BM25 auto-loading or explicit `@Skill` invocation, `SkillRegistry.load_full()` injects the full instructions and records an audit event.
- **L3 (Externalized References & Scripts)**: Heavy reference tables and deterministic calculations (formatting, validation, scoring) live in bundled scripts executed by code rather than asking the LLM to spend expensive decode tokens simulating deterministic logic.

## Boundary: Skills vs. MCP vs. `AGENTS.md`

| Mechanism | Primary Role | Loaded When | Example |
|---|---|---|---|
| **Skills (`SKILL.md`)** | Domain procedures, SOPs, output templates | Dynamically per task (L1 → L2 → L3) | Financial flash-brief writing guide |
| **MCP** | Standardized external tools, data, and resources | Connected server + lazy tool discovery | Database query, news API, ticketing |
| **`AGENTS.md`** | Repository build/test rules and coding invariants | Coding-agent session startup | `unittest -W error::ResourceWarning` |

## Verification

```bash
python3 -m agent_forge --skill-manager
python3 labs/stage02_skills.py
```
