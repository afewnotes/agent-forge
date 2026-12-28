# Lesson 04 · Cost Control & Model Tiering

> **Lab**: `labs/stage04_cost_control.py` · **Code**: `agent_forge/costing.py`, `agent_forge/config.py`, `agent_forge/gateway.py`

## Guiding Questions

1. Why does model tiering reduce **unit price** rather than **token count**, and which nodes should never be downgraded blindly?
2. What is the safe engineering sequence for downgrading models without regressing output quality?
3. Why is a triple-bound `BudgetGuard` (steps, USD spend, wall-clock time) a security control (OWASP LLM10) rather than just a FinOps optimization?

## Effort-Based Model Tiering

| Tier | Typical Roles | Characteristics | Downgrade Risk |
|---|---|---|---|
| **Strong** | Planner, Compliance Reviewer, Final Judge | Highest reasoning reliability; errors here amplify across the entire DAG | **High** — keep on strong tier |
| **Balanced** | Analyst, Writer | Good synthesis-to-cost ratio | **Medium** — downgrade only with golden gate |
| **Fast** | Collector, Deduplicator, Classifier, Router | High-volume, narrow schema tasks | **Low** — primary cost-saving lever |

## Safe Downgrade Protocol ("Baseline First, Then Tier Down")

1. Run the full workflow on the **strong** model tier and record the golden evaluation baseline (e.g., `pass_rate = 1.0`).
2. Downgrade one narrow node at a time (e.g., intent router or extraction step) to the `fast` tier.
3. Re-run the golden regression gate (`--prompt-eval` / `--eval`); ship the downgrade only if quality delta stays within tolerance.

## Cost Attribution & `BudgetGuard`

- **Per-Actor & Per-Stage Ledger**: Track `tokens_in`, `tokens_out`, and estimated USD separately for every `(tenant, run_id, stage, actor)` using separate input/output unit pricing.
- **Triple Stop Condition**: Enforce hard limits on (1) `max_steps`, (2) `max_usd`, and (3) `max_wall_seconds` to neutralize runaway loops (OWASP LLM10: Unbounded Consumption).
