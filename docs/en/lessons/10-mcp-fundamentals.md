# Lesson 10 · MCP Fundamentals: Primitives & stdio JSON-RPC

> **Lab**: `labs/stage10_mcp_basics.py` · **Code**: `agent_forge/mcp/server.py`, `agent_forge/mcp/client.py`, `agent_forge/mcp/manager.py`

## Guiding Questions

1. What N×M integration problem does the **Model Context Protocol (MCP)** solve?
2. How do MCP's three primitives—**Tools**, **Resources**, and **Prompts**—differ in who controls invocation?
3. How does the `stdio` JSON-RPC 2.0 handshake (`initialize` → `tools/list` → `tools/call`) work under the hood?

## MCP Three Primitives

| Primitive | Control Model | Purpose | Example |
|---|---|---|---|
| **Tools** | Model-controlled | Executable actions with JSON Schema inputs | `fetch_market_snapshot`, `publish_draft` |
| **Resources** | Application-controlled | Read-only structured context addressed by URI | `news://latest`, `kb://policy/risk` |
| **Prompts** | User-controlled | Reusable parameterized workflow templates | `weekly_macro_brief` |

## stdio JSON-RPC 2.0 Lifecycle

```mermaid
sequenceDiagram
    participant Host as Agent Forge MCP Client
    participant Srv as MCP Server (subprocess)
    Host->>Srv: initialize (protocolVersion, capabilities)
    Srv-->>Host: result (serverInfo, capabilities)
    Host->>Srv: notifications/initialized
    Host->>Srv: tools/list
    Srv-->>Host: tools[] (name, description, inputSchema)
    Host->>Srv: tools/call (name, arguments)
    Srv-->>Host: content[] (text/json, isError)
```

## Engineering Discipline

- **Strict `stdout` Framing**: In `stdio` transport, `stdout` is reserved exclusively for newline-delimited JSON-RPC frames; all server logs must go to `stderr`.
- **Lazy Multi-Server Management**: `MCPManager` (`agent_forge/mcp/manager.py`) registers multiple servers with `owner_id` isolation, connects on demand per task, and tears down idle subprocesses cleanly to prevent resource leaks.

---

## Engineering Deep Dive: MCP vs. Native Function Calling vs. CLI / Code Execution

Not every tool belongs behind an MCP server:

| Pattern | Core Strength | Main Limitation | Best Fit |
|---|---|---|---|
| **MCP** | Cross-host `N+M` discovery and standardized enterprise OAuth/RBAC | Mounting 50+ tools bloats prompts by 15K–30K schema tokens and hurts tool accuracy | Reusable cross-client & enterprise SaaS connectors |
| **Native Function Calling** | Thinnest protocol and lowest latency | Coupled to a single host app | High-frequency core app-internal tools |
| **CLI / Code Execution (CodeAct)** | Loops, filtering, and aggregation run inside a sandbox; only a compact summary enters context | Requires sandbox isolation and audit | Large log/table aggregation and multi-step data pipelines |
