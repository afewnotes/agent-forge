# Lesson Index & Authoring Conventions

This directory contains the English engineering editions of all 27 Agent Forge lessons, organized into three tracks:

- **Core Track (`00`–`16`)**: End-to-end progression from LLM wire protocols to enterprise multi-agent operations.
- **Special Topics (`S1`–`S3`)**: Deep dives into caching/compression, fine-tuning/data flywheels, and prompting/reasoning strategies.
- **Advanced Production & Interviews (`V1`–`V6`)**: AI gateways, Agentic RAG, Streamable HTTP MCP & A2A, OWASP red-teaming & Ragas, framework trade-offs, and system design interviews.

## Core Track (18 Lessons)

| ID | Title | Layer | Verification Lab |
|---|---|---|---|
| `00` | [LLM Fundamentals & Dual-Protocol Integration](00-llm-fundamentals.md) | L1 | `labs/stage01_concepts.py` |
| `01` | [Agent Concepts & Minimal Closed Loop](01-concepts-and-minimal-loop.md) | L1 | `labs/stage01_concepts.py` |
| `02` | [Skills Architecture & Progressive Disclosure](02-skills-architecture.md) | L3 | `labs/stage02_skills.py` |
| `03a` | [Subagents & Context Isolation](03a-subagents-and-context-isolation.md) | L3 | `labs/stage03a_subagents.py` |
| `03b` | [Task Decomposition & Plan DAG Orchestration](03b-task-decomposition-and-dag-orchestration.md) | L3 | `labs/stage03b_planning_orchestration.py` |
| `04` | [Cost Control & Model Tiering](04-cost-control-and-model-tiering.md) | L1 | `labs/stage04_cost_control.py` |
| `05` | [Prompt Evaluation & Regression Gates](05-prompt-evals-and-regression-gates.md) | L4 | `labs/stage05_prompt_quality.py` |
| `06` | [Tool Use (ACI) & Structured Output](06-tool-use-and-structured-output.md) | L2 | `labs/stage06_tool_use.py` |
| `07` | [Enterprise RAG, Vector Stores & Knowledge Graphs](07-enterprise-rag-vector-db-and-kg.md) | L2 | `labs/stage07_rag_knowledge.py` |
| `08` | [Hand-Rolled ReAct Agent Loop](08-hand-rolled-agent-loop.md) | L3 | `labs/stage08_agent_loop.py` |
| `09` | [Memory Systems: Session, State & Long-Term](09-memory-systems.md) | L2 | `labs/stage09_memory.py` |
| `10` | [MCP Fundamentals: Primitives & stdio JSON-RPC](10-mcp-fundamentals.md) | L3 | `labs/stage10_mcp_basics.py` |
| `11` | [MCP Advanced & Security Governance](11-mcp-advanced-and-security-governance.md) | L4 | `labs/stage11_security_mcp_advanced.py` |
| `12` | [Five Workflow Patterns & Agent Criteria](12-workflow-patterns-and-agent-criteria.md) | L3 | `labs/stage12_workflow_patterns.py` |
| `13` | [Context Engineering](13-context-engineering.md) | L3 | `labs/stage13_context_engineering.py` |
| `14` | [Evaluation, Tracing & Observability](14-evals-tracing-and-observability.md) | L4 | `labs/stage14_evals_observability.py` |
| `15` | [Human-in-the-Loop (HITL) Approval Gates](15-human-in-the-loop.md) | L4 | `labs/stage15_hitl.py` |
| `16` | [Enterprise Integration & Production Readiness](16-enterprise-integration.md) | L5 | `labs/stage16_enterprise.py` |

## Special Topics & Advanced Track (9 Lessons)

| ID | Title | Layer | Verification Lab |
|---|---|---|---|
| `S1` | [Caching, Token Economics & Context Compression](S1-caching-token-savings-and-compression.md) | L1 | `labs/topic_cache_tokens.py` |
| `S2` | [LLM Fine-Tuning & Data Flywheel](S2-fine-tuning-and-data-flywheel.md) | L1 | `labs/topic_model_adaptation.py` |
| `S3` | [Few-Shot & Chain-of-Thought Reasoning](S3-few-shot-and-cot-reasoning.md) | L1 | `labs/topic_model_adaptation.py` |
| `V1` | [AI Gateway, AG-UI Streaming & Code Sandbox](V1-ai-gateway-ag-ui-and-code-sandbox.md) | L1/L4 | `labs/v3_01_gateway_streaming_sandbox.py` |
| `V2` | [Agentic RAG, Evolving Memory & Incremental Indexing](V2-agentic-rag-evolving-memory-and-incremental-indexing.md) | L2 | `labs/v3_02_agentic_rag_memory.py` |
| `V3` | [MCP Streamable HTTP & A2A Protocol](V3-mcp-streamable-http-and-a2a.md) | L3 | `labs/v3_03_mcp_http_a2a.py` |
| `V4` | [OWASP Red-Teaming, Ragas & Multimodal Voice](V4-owasp-redteam-ragas-and-voice.md) | L4 | `labs/v3_04_redteam_eval_frameworks.py` |
| `V5` | [Agent Framework Comparison & Selection](V5-agent-framework-comparison.md) | L5 | `labs/v3_04_redteam_eval_frameworks.py` |
| `V6` | [Enterprise System Design & AI Agent Interviews](V6-system-design-and-interview-guide.md) | L5 | `tutorial.html` (48 Flashcards) |
