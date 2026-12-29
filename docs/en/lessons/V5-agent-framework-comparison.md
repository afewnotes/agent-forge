# Advanced V5 · Agent Framework Comparison, LangGraph State Machine & Enterprise Selection

> **Lab**: `labs/v3_04_redteam_eval_frameworks.py` · **Code**: `frameworks/compare.py`, `agent_forge/engines/`

## Guiding Questions

1. When should a team build a lightweight custom harness versus adopting **LangGraph**, **LangChain v1.0 (`create_agent`)**, **OpenAI Agents SDK**, **Claude Agent SDK**, **PydanticAI**, or a visual builder like **Dify / Coze**?
2. How does **LangGraph's Pregel BSP runtime** execute parallel supersteps, enforce pure-function reducers, and handle `interrupt()` re-execution idempotency and durability modes (`sync` / `async` / `exit`)?
3. Why did **LangChain v1.0** archive `AgentExecutor` into `langchain-classic` and standardize on `create_agent` + **Agent Middleware** on top of LangGraph?
4. How do you design an **engine adapter boundary** (`agent_forge/engines/`) so you can swap orchestration engines without rewriting domain logic?

## 1. Engineering Selection Matrix

| Category | Representative Frameworks | Strengths | Trade-offs |
|---|---|---|---|
| **Graph / State-Machine Engines** | LangGraph (`StateGraph` / Functional API), LlamaIndex Workflows | Explicit state graphs, durable checkpoints, native HITL `interrupt()`/resume, Time Travel | Steeper abstraction surface; requires reducer & idempotency discipline |
| **Standardized Middleware Agents** | LangChain v1.0 (`create_agent` + Middleware) | Built directly on LangGraph Pregel; composable PII, summarization, HITL & retry hooks | Legacy `AgentExecutor` moved to `langchain-classic` |
| **Lightweight SDKs** | OpenAI Agents SDK, Claude Agent SDK, PydanticAI | Fast onboarding, clean handoffs, strong typing & structured outputs | Less opinionated on distributed queues & multi-tenant ops |
| **Multi-Agent Role Frameworks** | AutoGen, CrewAI | Rapid prototyping of role-based collaboration | Harder to enforce deterministic DAGs and strict cost bounds |
| **Visual / Low-Code Platforms** | Dify, Coze | Business-user accessibility, quick internal workflow demos | Limited GitOps, testing, and custom security/RBAC control |
| **Enterprise Ecosystem SDKs** | Spring AI Alibaba, Semantic Kernel | Native JVM/.NET enterprise integration (Dubbo/Nacos/MQ/RBAC) | Python ML/agent ecosystem bridged via MCP/HTTP |

## 2. LangGraph Execution Loop & Internal State Machine (Pregel BSP)

Both `StateGraph.compile()` and the Functional API `@entrypoint` compile down to a **Pregel** runtime modeled after Google's Bulk Synchronous Parallel (BSP) execution model. Each execution advances in discrete **Supersteps**, each with three phases:

1. **Plan**: Select all nodes (actors) subscribed to channels updated in the previous superstep.
2. **Execution**: Run all selected nodes in parallel. Writes made during this phase are **isolated** and invisible to sibling nodes until the next superstep.
3. **Update**: Apply all emitted writes to their target channels via reducers and persist a checkpoint according to the configured durability mode. Execution halts when no nodes are active and no messages are in flight, or raises `GraphRecursionError` when `recursion_limit` is exceeded.

### Channels, Pure Reducers & Dynamic Control Flow

- **Channels**: `LastValue` (default last-write-wins; concurrent writes from parallel nodes without a reducer raise `InvalidUpdateError`), `Topic` (PubSub with optional deduplication/accumulation), and `BinaryOperatorAggregate`.
- **Pure Reducers (`Annotated[T, reducer]`)**: LangGraph stores raw per-step writes and reconstructs state on read/replay, so reducers **must be pure functions** of `(state, writes)` with no in-place mutation or nondeterministic calls (`uuid4()`, `datetime.now()`). Use `add_messages` (ID-based upsert/replace/delete for HITL edits) instead of append-only `operator.add`, and use `Overwrite(value)` to reset/replace a reduced field.
- **Dynamic Control Flow**: Use `Send(node_name, partial_state)` for runtime fan-out / Map-Reduce, and `Command(update=..., goto=..., resume=...)` to atomically combine state updates with routing (including multi-agent handoffs, parent/subgraph navigation, and interrupt resumption).

### Checkpointers, Durability Modes & `interrupt()` Production Rules

- **Durability Modes (`durability="sync" | "async" | "exit"`, default `"async"`)**:
  - `"sync"`: Persists synchronously before advancing to the next superstep (~1.5–1.8 ms/step on Postgres/SQLite—negligible next to LLM latency). Required for HITL, financial workflows, and strict crash recovery.
  - `"async"`: Persists asynchronously while the next superstep runs; fast lightweight nodes risk losing multiple steps or initial state on abrupt process death.
  - `"exit"`: Persists only on completion, error, or interrupt; a mid-run crash leaves 0 checkpoints, causing `invoke(None, config)` to fail with `EmptyInputError` unless the caller persists the initial input externally.
- **`interrupt()` Production Invariants**:
  1. Never wrap `interrupt()` in a bare `try/except` block (it suspends execution via an internal control exception).
  2. Never conditionally reorder or loop `interrupt()` nondeterministically inside a single node (split branches with conditional edges instead).
  3. Keep interrupt payloads strictly JSON-serializable.
  4. **Re-execution Idempotency**: Checkpoints are saved at **superstep boundaries**. On `Command(resume=...)`, the interrupted node **re-executes from line 1** up to `interrupt()`. Any external side effect before `interrupt()` must be idempotent (with a stable `Idempotency-Key`), moved to a preceding node, or wrapped in `@task`.
- **Time Travel & Naming**: Use `get_state_history()` → select `checkpoint_id` → `update_state()` / `invoke(None, config)` to fork and replay. Note that LangGraph Platform / Cloud was renamed to **LangSmith Deployment** in October 2025.

### Graph API (`StateGraph`) vs. Functional API (`@entrypoint` / `@task`)

Both share the Pregel runtime and can be composed together. Choose **Graph API** when you need explicit shared state/reducers, per-superstep checkpoints, graph visualization, and fine-grained time travel; choose **Functional API** when wrapping existing imperative Python control flow (`if`/`for`) with durable execution and minimal boilerplate.

## 3. LangChain v1.0 (`create_agent` + Middleware) vs. Legacy `AgentExecutor` & LCEL

Released in October 2025, **LangChain v1.0** moved `AgentExecutor` and `langgraph.prebuilt.create_react_agent` into `langchain-classic` and standardized on **`langchain.agents.create_agent`**, built directly on the **LangGraph Pregel runtime**:

- Inherits native persistence, streaming, HITL, and time travel, with native tool calling, **structured output integrated in the main loop** (no extra LLM round-trip), and Standard Content Blocks.
- **Composable Agent Middleware**:
  - **Node-style hooks** (`@before_agent`, `@before_model`, `@after_model`, `@after_agent`): return state update dicts merged through reducers.
  - **Wrap-style hooks** (`@wrap_model_call`, `@wrap_tool_call`): control execution flow for retries, model fallbacks, caching, and dynamic tool filtering (returning `ExtendedModelResponse` or `Command`).
  - **Prebuilt middleware**: `PIIMiddleware`, `SummarizationMiddleware`, `HumanInTheLoopMiddleware`, `ShellToolMiddleware`.
- **LCEL / `Runnable`**: Scoped to stateless linear chains and data transforms; stateful loops, retries, and HITL standardize on `create_agent` or LangGraph.

## 4. Enterprise 3-Layer Stack & Decoupling Principle

Enterprise deployments typically separate three layers: **Orchestration & Model Interface** (LangChain OSS `create_agent` + Middleware + `langchain-mcp-adapters`), **Durable State-Machine Runtime** (LangGraph Pregel + `PostgresSaver` + cross-thread `Store`), and **Observability & Operations** (LangSmith Tracing/Evals + LangSmith Deployment or self-hosted Kubernetes/OTel).

Keep **domain services, tool contracts, storage, RBAC, and evaluation gates** in framework-agnostic Python modules (`agent_forge/services/`), and treat the orchestration engine (`Orchestrator`, `create_agent`, or `LangGraph StateGraph`) as a swappable adapter behind a clean interface.
