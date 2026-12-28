# Advanced V1 · AI Gateway, AG-UI Streaming & Code Sandbox

> **Lab**: `labs/v3_01_gateway_streaming_sandbox.py` · **Code**: `agent_forge/gateway.py`, `agent_forge/streaming.py`, `agent_forge/sandbox.py`, `agent_forge/structured.py`

## Guiding Questions

1. How do the four AI Gateway defenses (**token bucket**, **tenant quota**, **effort routing**, **provider fallback**) work together under traffic spikes?
2. Why does LLM streaming prefer **Server-Sent Events (SSE)** over WebSockets, and how do you handle mid-stream errors after HTTP `200 OK` has already been sent?
3. Why is AST whitelisting alone unsafe for running model-generated Python, and what does `python -I` subprocess isolation add?

## AI Gateway Four-Stage Pipeline

```mermaid
flowchart LR
    Req["Agent LLM Request"] --> TB["1. TokenBucketLimiter<br/>(429 on burst exhaustion)"]
    TB --> TQ["2. TenantQuota<br/>(per-tenant USD/RPM cap)"]
    TQ --> ER["3. Effort Router<br/>(strong / balanced / fast)"]
    ER --> FB["4. Primary -> Fallback<br/>(timeout/5xx failover + trace)"]
```

## AG-UI over SSE & Mid-Stream Failure Handling

- **Metrics**: **TTFT** (Time to First Token) governs perceived responsiveness; **TPOT** (Time Per Output Token) governs reading fluency.
- **Why SSE**: Native HTTP/1.1 & HTTP/2 compatibility, transparent traversal of enterprise L7 proxies, built-in `EventSource` reconnection. Reserve WebSockets/WebRTC for full-duplex audio.
- **Mid-Stream Errors**: Once HTTP `200 OK` headers are flushed, you cannot change the HTTP status code to `500`. Emit a typed AG-UI `RUN_ERROR` event frame, persist any partial checkpoint, and close the stream cleanly.

## Defense-in-Depth Code Sandbox

Executing model-generated code requires layered containment (`agent_forge/sandbox.py`):
1. **Static AST Validation**: Reject disallowed imports (`os`, `subprocess`, `socket`, `ctypes`), dunder attribute traversal (`__subclasses__`, `__globals__`), and `eval`/`exec`.
2. **Process Isolation (`python3 -I`)**: Run in isolated mode (ignores `PYTHONPATH` and user site-packages) inside a temporary directory with strict wall-clock timeouts and stripped environment variables (no API keys).
3. **Production Escalation**: For untrusted multi-tenant code execution, move to microVMs or gVisor/Firecracker sandboxes (e.g., E2B, Modal).

---

## Engineering Deep Dive: Sandbox Trade-offs & 429 Retry Storm Prevention

### 1. Code Sandbox Comparison

| Sandbox | Kernel Isolation | Cold Start | Python/C-Ext Support | Production Role |
|---|---|---|---|---|
| **Firecracker MicroVM (E2B / Modal)** | Dedicated kernel (strong) | ~125ms (snapshot) | Full Linux / pip | Multi-tenant untrusted LLM code baseline |
| **gVisor / Kata** | Syscall / micro-VM (strong) | ~100–300ms | Broad (I/O overhead) | Kubernetes-native secure isolation |
| **WASM (WASI)** | Memory sandbox (strong) | < 5ms | Limited NumPy/network | Lightweight plugins & pure compute |
| **Plain Docker** | Shared host kernel (weak) | ~100ms | Full | Trusted internal scripts only |
| **`python -I` subprocess** | None | < 20ms | Full | Local dev & teaching demos only |

### 2. Preventing 429 Retry Storms

Stacked retries multiply traffic (`SDK 3× × Orchestrator 3× × Loop 3× = 27×`), rejected 429s can still burn per-minute quotas, and hard spend caps (`enforced_spend_limit_reached`) never succeed on retry.

1. **Single retry owner**: Retry transient errors only in the lowest-level client; disable implicit SDK/loop retries.
2. **Classify 429s**: Honor `Retry-After` + Full Jitter backoff for transient limits; trip immediately on hard spend caps.
3. **Pre-send token-bucket admission**: Gate RPM, ITPM, OTPM, and concurrency locally (reconciled against actual `usage`).
4. **Priority queues**: Isolate interactive chat from background batch jobs.
