# Lesson 15 · Human-in-the-Loop (HITL) Approval Gates

> **Lab**: `labs/stage15_hitl.py` · **Code**: `agent_forge/hitl.py`, `agent_forge/services/workflows_service.py`

## Guiding Questions

1. Why must high-risk actions (external publishing, database writes, destructive edits) pause via a **persistent state machine** rather than an in-memory `input()` prompt?
2. How does cross-process `interrupt` / `resume` work using SQLite/PostgreSQL checkpoints?
3. What prevents an agent from retrying or routing around a rejected approval?

## Two-Stage HITL State Machine

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> PausedCompliance: Hit Gate 1 (Compliance Review)
    PausedCompliance --> Running: approve / edit-save
    PausedCompliance --> Aborted: reject
    Running --> PausedEditorial: Hit Gate 2 (Editorial Sign-off)
    PausedEditorial --> Published: approve
    PausedEditorial --> Aborted: reject
```

## Production Invariants

- **Cross-Process Durability**: On `interrupt`, Agent Forge persists the full workflow state, pending payload, and `thread_id` to SQLite/PostgreSQL and exits cleanly. A human operator approves later via CLI (`python3 -m agent_forge --resume <thread_id> --decision approve`) or the Web Review Center.
- **Hard Tool Binding**: `archive_article` and `publish_article` inspect `ApprovalGate` inside the tool implementation itself; any invocation without a valid approval token is rejected regardless of prompt instructions.
- **Auditability**: Every decision records `reviewer_id`, timestamp, decision (`approve` / `save` / `reject`), and any human-edited payload diff.

---

## Engineering Deep Dive: Browser Use / Computer Use Trade-offs & HITL Gates

| Approach | Token Cost | Precision & Speed | Blind Spots |
|---|---|---|---|
| **DOM / Accessibility Tree** | Low (5–10× cheaper than images) | Exact element semantics, fast | Canvas/WebGL, PDFs, remote desktops, obfuscated UIs |
| **Pure Vision (Pixel / SoM)** | High (image tokens) | Universal across arbitrary UIs | Coordinate drift on scaling/popups |
| **Hybrid (Production Default)** | Balanced | High accuracy + broad coverage | Slightly higher orchestration complexity |

**Production stack**: Use pruned Accessibility Trees as the primary selector, fall back to cropped VLM + Set-of-Marks screenshots for Canvas or visual verification, isolate untrusted web text from instructions, and enforce **domain allowlists + HITL approval gates** before login, payment, or form submission.
