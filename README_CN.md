# Agent Forge

[English](README.md) | 简体中文

覆盖 L1 LLM 基础到 L5 系统设计的 AI Agent 工程教程，配套零依赖 Python 3.11+ 标准库实验与双语离线阅读器（`tutorial.html`）。

## 目录

| 路径 | 说明 |
| --- | --- |
| `tutorial.html` | 离线双语工作台（27 讲、6 份指南、16 个实验、48 张闪卡） |
| `docs/` | 中文指南与讲义 |
| `docs/en/` | 英文指南与讲义 |
| `labs/` | 24 个纯标准库可执行实验 |
| `scripts/build_tutorial.py` | 将中英文文档打包内嵌至 `tutorial.html` |
| `tests/` | 内嵌同步、语法与闪卡完整性测试 |

## 课程层级

| 层级 | 核心主题 | 对应实验 |
| --- | --- | --- |
| L1 | 双协议 LLM、上下文预算、前缀缓存、五级压缩 | `stage01`, `stage13`, `topic_cache_tokens` |
| L2 | 工具契约、结构化输出、RAG、可演化记忆 | `stage06`, `stage07`, `v3_02` |
| L3 | ReAct Loop、Skills、Plan DAG、MCP、A2A、HITL | `stage02`–`03b`, `stage08`–`12`, `stage15`, `v3_03` |
| L4 | AI 网关、SSE、沙箱、评估、OTel、红队测试 | `stage04`–`05`, `stage14`, `v3_01`, `v3_04` |
| L5 | 分发集成、框架选型、系统设计与面试 | `stage16`, `build_step_by_step.py` |

## 使用

浏览器直接打开 `tutorial.html`，或使用 Python 3.11+ 运行实验（无需安装包或 API Key）：

```bash
python3 labs/build_step_by_step.py --list
python3 labs/build_step_by_step.py --all
python3 labs/stage04_cost_control.py
```

## 开发

修改文档后执行重建与校验：

```bash
python3 scripts/build_tutorial.py
python3 scripts/build_tutorial.py --check
python3 -W error::ResourceWarning -m unittest discover -s tests -v
```

## 协议

MIT
