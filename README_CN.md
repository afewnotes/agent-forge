# Agent Forge

[English](README.md) | 简体中文

Agent Forge 是一套完全独立、面向工程实践的 AI Agent 教程，按 **L1 LLM 基础 → L2 AI 应用开发 → L3 Agent 工程 → L4 生产工程化 → L5 系统设计与面试** 五层递进组织。

仓库包含 27 份中英文自包含讲义（英文版位于 `docs/en/`，中文版位于 `docs/`）、24 个基于 Python 3.11+ 标准库的零依赖可执行实验（覆盖 ReAct、Skills、Plan DAG、Agentic RAG、MCP/A2A、HITL、成本护栏、OWASP 红队与 Ragas 评估），以及单文件离线可用的双语互动网页工作台（`tutorial.html`，按浏览器语言自动切换，顶栏支持一键切换 `EN / 中文`）。

可选生产级参考实现：[Agent Forge](https://github.com/afewnotes/agent_forge)。

`Python 3.11+` · `零外部依赖` · `MIT License` · `Bilingual Offline Workbench (EN / 中文)`

## 目录结构

- `tutorial.html`：单文件、零依赖、离线可用的双语互动网页工作台（自动识别浏览器语言，内嵌全部 35 份英文 + 35 份中文 Markdown 文档与 48 张双语面试闪卡）
- `docs/en/`：英文工程版 6 份架构文档（`00-syllabus.md` ~ `05-step-by-step-build-guide.md`）及 27 讲讲义（`docs/en/lessons/`）
- `docs/`：中文版 6 份架构文档（`00-教程总纲.md` ~ `05-实战项目一步步构建指南.md`）及 27 讲讲义（`docs/lessons/`）
- `labs/`：24 个基于 Python 3.11+ 标准库的独立可执行验收实验（无需 `pip install`，不依赖外部仓库）
- `scripts/build_tutorial.py`：将中英文全量 Markdown 文档内嵌到根目录 `tutorial.html` 并执行完整性校验
- `tests/test_tutorial_html.py`：校验中英文内嵌文档同步、JS 语法与 48 张双语闪卡完整性

## 快速开始

### 1. 打开互动网页工作台（零依赖）

直接在浏览器中打开根目录下的 `tutorial.html`（离线可用，无需启动服务；中文浏览器默认进入中文，非中文浏览器默认进入英文，可在顶栏随时切换 **EN / 中文**）。

### 2. 运行实验脚本（仅需 Python 3.11+ 标准库）

`labs/` 下的全部实验均已自包含，无需安装第三方包、无需 API Key，也不依赖 `agent_forge`：

```bash
# 直接运行任意 Stage / 专题 / v3 实验
python3 labs/stage04_cost_control.py
python3 labs/v3_03_mcp_http_a2a.py

# 或运行 12 步 L1–L5 增量构建闭环演练
python3 labs/build_step_by_step.py --list
python3 labs/build_step_by_step.py --all
```

### 3. 修改讲义后同步 `tutorial.html`

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest tests/test_tutorial_html.py -v
```

## 开源协议

MIT License
