# Lesson 05 · Prompt Evaluation & Regression Gates

> **Lab**: `labs/stage05_prompt_quality.py` · **Code**: `agent_forge/prompting.py`, `agent_forge/evals.py`

## Guiding Questions

1. Why should prompts be versioned, checksummed, and gated in CI like production code?
2. What distinguishes static **prompt linting** from behavioral **golden regression** and **drift detection**?
3. How do you block a prompt change from reaching production when it fixes one edge case but breaks three existing invariants?

## Five-Stage Prompt Quality Gate

```mermaid
flowchart LR
    Edit["Prompt Revision"] --> Hash["1. SHA-256 Checksum & Version"]
    Hash --> Lint["2. Static Lint<br/>(placeholders, ambiguity, safety rules)"]
    Lint --> Gold["3. Golden Dataset Run"]
    Gold --> Drift["4. Score & Format Drift Check"]
    Drift --> Gate{"Pass >= Threshold?"}
    Gate -->|Yes| Ship["Promote to Active"]
    Gate -->|No| Block["CI Fail / Rollback"]
```

## Key Engineering Practices

- **Immutable Prompt Versioning**: Every prompt template carries a version ID and content checksum; traces record the exact prompt checksum used for every run so regressions are reproducible.
- **Deterministic Static Lint**: Catch structural defects before spending a single LLM token—missing required output sections (`Facts`, `Risk Disclosures`), unclosed template variables, or conflicting instructions.
- **Golden Test Suite**: Maintain a curated set of representative + adversarial inputs with deterministic assertions (JSON schema validity, citation presence, refusal on policy violations).
- **CI Integration**: Run `python3 -m agent_forge --prompt-eval` in pull requests to block unverified prompt edits.
