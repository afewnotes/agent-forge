# Agent Forge

[English](README.md) | 简体中文

Agent Forge 是一套面向工程实践的 AI Agent 教程，按 **L1 LLM 基础 → L2 AI 应用开发 → L3 Agent 工程 → L4 生产工程化 → L5 系统设计与面试** 五层递进组织。

仓库包含 27 份中英文自包含讲义（英文版位于 `docs/en/`，中文版位于 `docs/`）、24 个可执行验收实验（覆盖 ReAct、Skills、Plan DAG、Agentic RAG、MCP/A2A、HITL、成本护栏、OWASP 红队与 Ragas 评估），以及单文件离线可用的双语互动网页工作台（`tutorial.html`，默认英文，顶栏支持一键切换 `EN / 中文`）。

配套运行平台：[FinDesk](https://github.com/afewnotes/findesk)。

`Python 3.11+` · `MIT License` · `Bilingual Offline Workbench (EN / 中文)`

## 目录结构

- `tutorial.html`：单文件、零依赖、离线可用的双语互动网页工作台（内嵌全部 35 份英文 + 35 份中文 Markdown 文档与 48 张双语面试闪卡）
- `docs/en/`：英文工程版 6 份架构文档（`00-syllabus.md` ~ `05-step-by-step-build-guide.md`）及 27 讲讲义（`docs/en/lessons/`）
- `docs/`：中文版 6 份架构文档（`00-教程总纲.md` ~ `05-实战项目一步步构建指南.md`）及 27 讲讲义（`docs/lessons/`）
- `labs/`：对应各 Stage 与专题的可执行验收实验脚本
- `scripts/build_tutorial.py`：将中英文全量 Markdown 文档内嵌到根目录 `tutorial.html` 并执行完整性校验
- `tests/test_tutorial_html.py`：校验中英文内嵌文档同步、JS 语法与 48 张双语闪卡完整性

## 快速开始

### 1. 打开互动网页工作台（零依赖）

直接在浏览器中打开根目录下的 `tutorial.html`（离线可用，无需启动服务；可在顶栏随时切换 **EN / 中文**）。

### 2. 运行实验脚本（依赖 `findesk` 运行时）

实验脚本 `labs/*.py` 依赖 [FinDesk](https://github.com/afewnotes/findesk) 运行时，可通过以下任一方式关联：

```bash
# 方式 A：关联同级目录的 findesk 源码（推荐）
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

## 开源协议

MIT License
