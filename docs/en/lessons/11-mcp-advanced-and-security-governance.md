# Lesson 11 · MCP Advanced & Security Governance

> **Lab**: `labs/stage11_security_mcp_advanced.py` · **Code**: `agent_forge/security.py`, `agent_forge/guardrails.py`, `agent_forge/mcp/`

## Guiding Questions

1. What new attack surfaces appear when an agent connects to third-party MCP servers (tool poisoning, rug pulls, SSRF, credential exfiltration)?
2. How do **least-privilege scopes**, **secret redaction**, and **tamper-evident audit chains** harden MCP integrations?
3. Why must indirect prompt injection inside tool outputs be treated as untrusted data?

## MCP Threat Model & Defenses

| Threat | Attack Vector | Production Mitigation |
|---|---|---|
| **Tool Poisoning** | Malicious instructions hidden in a tool's `description` field | Pin approved tool manifests/hashes; sanitize and review tool metadata before registration |
| **SSRF / Internal Network Access** | Remote MCP URL pointing to `169.254.169.254` or loopback services | Validate outbound URLs, block private/link-local CIDRs, enforce allowlists |
| **Privilege Escalation** | Low-privilege user invoking admin-only MCP tools | Bind RBAC scopes + `owner_id` checks to every MCP call and session |
| **Data Exfiltration** | Prompt injection tricks agent into passing secrets to an external tool | Run `SecretScanner` on outbound tool args and inbound logs; enforce `ApprovalGate` on external writes |
| **Untraceable Actions** | Unclear who triggered which tool with what payload | Append-only hash-chained audit log recording `(actor, session, tool, redacted_args, verdict)` |

## Defense-in-Depth Rule

Never rely on system prompt wording ("do not leak secrets") as a security boundary. Security boundaries must be enforced deterministically in Python code outside the LLM.

---

## Engineering Deep Dive: Execution-Boundary Auth & Prefix-Aware Routing

### 1. Enforce Authorization at the Execution Boundary

Never rely on System Prompts to isolate tenants. Indirect prompt injection can trick an LLM into emitting a valid JSON tool call with another company's `tenant_id`. The gateway/tool layer must ignore model-supplied tenant fields and inject `tenant_id` directly from a verified JWT into row-level queries.

### 2. Prefix-Aware Load Balancing (Instead of Round-Robin)

Round-robin scatters shared system prompts and sessions across vLLM/SGLang replicas, zeroing KV Cache hit rates. Production gateways use **Prefix-Aware routing** (consistent hashing on prompt/session prefix + queue-depth backpressure) to preserve KV locality—cutting TTFT by 40–70% while preventing hotspot overload.
