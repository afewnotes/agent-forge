# Primary References & Industry Sources

Every architectural pattern, evaluation metric, and security control in Agent Forge is grounded in primary engineering documentation, peer-reviewed papers, and open protocol specifications.

## 1. Agent Architecture & Context Engineering

| Ref | Source | Key Engineering Principles Adopted | Mapped Lessons |
|---|---|---|---|
| **R-1** | Anthropic, *Building Effective Agents* | Workflow vs. Agent boundary (control-flow ownership), 5 composable workflow patterns, ACI (Agent-Computer Interface) design | `01`, `06`, `08`, `12` |
| **R-2** | Vaswani et al., *Attention Is All You Need* (2017) | Self-attention scaling, positional sensitivity, and context dilution mechanics | `00`, `13` |
| **R-3** | OpenAI, *A Practical Guide to Building Agents* | Model / Tools / Instructions triad, baseline-then-downgrade model tiering, human intervention guardrails | `00`, `04`, `15` |
| **R-4** | Anthropic, *Effective Context Engineering for AI Agents* | Context rot mitigation, structured note-taking, JIT retrieval, subagent context isolation, compaction | `03a`, `13`, `S1` |
| **R-5** | Dex Horthy, *12-Factor Agents* | Owning prompts and context windows, compact error feedback loops, stateless reducer control flow, pause/resume | `08`, `13`, `15` |
| **R-6** | Yao et al., *ReAct: Synergizing Reasoning and Acting* (2023) | Interleaved Thought–Action–Observation execution loop | `08` |

## 2. Open Protocols (MCP, A2A, ACP, AG-UI)

| Ref | Specification | Scope in Agent Forge | Mapped Lessons |
|---|---|---|---|
| **P-1** | Model Context Protocol (MCP) | Tools / Resources / Prompts primitives, stdio JSON-RPC, Streamable HTTP transport, OAuth 2.1 | `10`, `11`, `V3` |
| **P-2** | Agent2Agent Protocol (A2A) | Agent Card discovery (`/.well-known/agent.json`), cross-node task delegation and artifact exchange | `V3` |
| **P-3** | Agent Client Protocol (ACP) | Structured session lifecycle, streaming updates, client-side permission confirmation | `V3`, `16` |
| **P-4** | AG-UI Event Protocol | Typed Server-Sent Events (`RUN_STARTED`, `TEXT_MESSAGE_CONTENT`, `TOOL_CALL_*`, `RUN_ERROR`) | `V1` |

## 3. Retrieval, Security, Evaluation & Observability

| Ref | Source | Scope in Agent Forge | Mapped Lessons |
|---|---|---|---|
| **S-1** | OWASP Top 10 for LLM Applications (2025) & Agentic AI Threats (ASI01–10) | Prompt injection defense, unbounded consumption budgets, secret redaction, least-privilege tool governance, red-team suite | `04`, `11`, `V4` |
| **S-2** | Ragas Framework & LLM-as-a-Judge Literature | Faithfulness, Answer Relevancy, Context Precision/Recall, position/verbosity bias calibration | `05`, `14`, `V4` |
| **S-3** | OpenTelemetry GenAI Semantic Conventions & Langfuse v4 | Trace/Span tree modeling, token/cost attribution, OTLP export, prompt versioning | `14`, `16` |
| **S-4** | Cormack et al., *Reciprocal Rank Fusion (RRF)* | Rank-based fusion of lexical (BM25) and dense vector retrieval without score calibration | `07`, `V2` |
| **S-5** | Hu et al., *LoRA: Low-Rank Adaptation of Large Language Models* | Parameter-efficient fine-tuning, VRAM budgeting, and SFT data flywheel gates | `S2` |
