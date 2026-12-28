# Agent Forge

**Agent Forge** 是一套面向后端与全栈工程师的企业级 AI Agent 工程实战教程，按 **L1 LLM 基础 → L2 AI 应用开发 → L3 Agent 工程 → L4 生产工程化 → L5 系统设计与面试** 五层递进。

仓库包含 **27 份自包含体系讲义**、**24 个可执行验收实验**（涵盖 ReAct、Skills、Plan DAG、Agentic RAG、MCP/A2A、HITL、成本护栏、OWASP 红队与 Ragas 评估），以及零依赖离线可用的 **互动网页工作台（`tutorial.html`）**，帮助你从零手写核心机制，平滑迈向生产级 Agent 架构落地。

## 目录结构

- `docs/00-教程总纲.md` ~ `docs/05-实战项目一步步构建指南.md`：课程总纲、调研来源、能力矩阵与分步构建指南
- `docs/lessons/`：27 份体系化讲义（L1 → L5 + 专题 S1–S3 + 进阶 V1–V6）及单文件离线互动工作台 `tutorial.html`
- `labs/`：对应各 Stage 与专题的可执行验收实验脚本
- `scripts/build_tutorial.py`：将全量 Markdown 文档安全内嵌到 `docs/lessons/tutorial.html` 并做完整性校验
- `tests/test_tutorial_html.py`：校验内嵌文档同步与 48 张闪卡结构完整性

## 快速开始

### 1. 直接阅读互动教程（零依赖）

直接在浏览器中打开 `docs/lessons/tutorial.html`（离线可用，无需启动服务）。

### 2. 运行实验脚本（依赖 `findesk` 运行时）

实验脚本 `labs/*.py` 会导入 `findesk` 运行时。推荐以下任一方式关联：

```bash
# 方式 A：本地开发期关联同级目录的 findesk 源码（推荐）
pip install -e ../findesk

# 方式 B：通过环境变量指定主项目路径（无需 pip install）
FINDESK_ROOT=/path/to/findesk python3 labs/stage04_cost_control.py
```

若本仓库与 `findesk` 位于同一父目录下（如 `workspace/findesk` 与 `workspace/agent-forge`），`labs/_bootstrap.py` 会自动探测兄弟目录 `../findesk`。

### 3. 修改讲义后同步 `tutorial.html`

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v
```
