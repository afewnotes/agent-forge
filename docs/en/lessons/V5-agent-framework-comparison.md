# Advanced V5 · Agent Framework Comparison & Selection

> **Lab**: `labs/v3_04_redteam_eval_frameworks.py` · **Code**: `agent_forge/engines/`

## Guiding Questions

1. When should a team build a lightweight custom harness versus adopting **LangGraph**, **OpenAI Agents SDK**, **Claude Agent SDK**, **PydanticAI**, or a visual builder like **Dify / Coze**?
2. What hidden lock-in costs appear when an agent framework owns your state persistence, prompt templates, or observability schema?
3. How do you design an **engine adapter boundary** (`agent_forge/engines/`) so you can swap orchestration engines without rewriting domain logic?

## Engineering Selection Matrix

| Category | Representative Frameworks | Strengths | Trade-offs |
|---|---|---|---|
| **Graph / State-Machine Engines** | LangGraph, LlamaIndex Workflows | Explicit state graphs, durable checkpoints, native HITL interrupt/resume | Steeper abstraction surface; version churn risk |
| **Lightweight SDKs** | OpenAI Agents SDK, Claude Agent SDK, PydanticAI | Fast onboarding, clean handoffs, strong typing & structured outputs | Less opinionated on distributed queues & multi-tenant ops |
| **Multi-Agent Role Frameworks** | AutoGen, CrewAI | Rapid prototyping of role-based collaboration | Harder to enforce deterministic DAGs and strict cost bounds |
| **Visual / Low-Code Platforms** | Dify, Coze | Business-user accessibility, quick internal workflow demos | Limited GitOps, testing, and custom security/RBAC control |
| **Enterprise Ecosystem SDKs** | Spring AI, Semantic Kernel | Native JVM/.NET enterprise integration | Slower adoption of cutting-edge agent protocols |

## Decoupling Principle

Keep **domain services, tool contracts, storage, RBAC, and evaluation gates** in framework-agnostic Python modules (`agent_forge/services/`), and treat the orchestration engine (`Orchestrator` vs. `LangGraph StateGraph`) as a swappable adapter behind a clean interface.
