# Advanced V3 · MCP Streamable HTTP & A2A Protocol

> **Lab**: `labs/v3_03_mcp_http_a2a.py` · **Code**: `agent_forge/mcp/http_server.py`, `agent_forge/a2a.py`, `agent_forge/acp.py`

## Guiding Questions

1. Why did MCP introduce **Streamable HTTP** to replace legacy dual-endpoint HTTP+SSE for remote servers?
2. How do **OAuth 2.1**, **Session IDs**, and **CSRF/SSRF checks** secure remote MCP servers?
3. How do **MCP** (agent-to-tool) and **A2A** (agent-to-agent) complement each other in distributed multi-agent architectures?

## Protocol Boundary Matrix

| Protocol | Connects | Discovery Mechanism | Primary Payload |
|---|---|---|---|
| **MCP** | Agent ↔ Tools / Data | `tools/list`, `resources/list` | JSON-RPC tool calls, structured resources |
| **A2A** | Agent ↔ Peer Agent | `/.well-known/agent.json` (Agent Card) | Asynchronous tasks, status updates, artifacts |
| **ACP** | Client / IDE ↔ Agent | Session handshake | Streaming notifications, permission prompts |
| **AG-UI** | Frontend UI ↔ Agent | SSE endpoint | Typed UI lifecycle & delta events |

## Streamable HTTP MCP & A2A Delegation

- **MCP Streamable HTTP**: Consolidates client requests and optional server-initiated SSE streaming onto a single `/mcp` endpoint with `Mcp-Session-Id` header binding and OAuth 2.1 Bearer authentication—simplifying load balancing and stateless/stateful scaling.
- **A2A Cross-Node Delegation**: An orchestrator discovers a remote specialist via its **Agent Card** (capabilities, auth schemes, endpoint URL), dispatches a scoped task, polls or streams state transitions (`submitted → working → completed`), and validates returned artifacts before merging them into the local DAG.
