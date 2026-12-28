# Stage 02 · Skills 原理及设计（三级渐进披露）

> **实验**：`labs/stage02_skills.py` ｜ **代码**：`agent_forge/skills.py`、`skills/*/SKILL.md`、`skills/*/references/*`
> **难度**：★★★★☆ ｜ **前置**：`01` ｜ **后续**：`03a` Subagents

---

## 0. 思考题

1. 为什么不全量注入所有规范？
2. L1/L2/L3 分别加载什么、由谁触发？
3. `SKILL.md` 的 frontmatter 有哪些必需字段？
4. Skills 与 MCP、RAG、系统提示的边界？
5. 怎么证明「只在命中时加载了全文」而不是嘴上说说？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | Skill = 含 `SKILL.md` 的目录 + YAML frontmatter | §3.1 |
| K2 | 三级渐进披露 L1 元数据 / L2 全文 / L3 references | §3.2 |
| K3 | 为什么渐进披露：token 预算 + 最小高信号上下文 | §3.3 |
| K4 | 匹配算法 `match()` 与 `context_for()` | §3.4 |
| K5 | 审计证据 `audit()`：可验证「确实按需加载」 | §3.5 |
| K6 | 脚本外包：确定性逻辑交给代码执行 | §3.6 |
| K7 | Skills vs MCP vs RAG vs 系统提示 | §3.7 |
| K8 | 如何写好 Skill：从 eval 缺口增量建立、description 写触发条件 | §3.8 |
| K9 | 并行子 Agent 下的线程安全、跨平台路径 | §3.9 |
| K10 | 本项目 3 个真实 Skill 的职责 | §6 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| Skill | 一个目录，含 `SKILL.md`（YAML frontmatter + 正文）与可选 `references/`、`scripts/` | 不是「一段提示词字符串」，是**可发现、可版本化、可分发**的资产 | `skills.py::Skill` |
| frontmatter | 文件头 `---` 包裹的元数据，至少 `name` / `description` | 不是正文；它决定「什么时候被想起来」 | `_parse_frontmatter` |
| L1 | 启动时只把 `name + description` 注入系统提示 | 不注入正文，否则几十个 Skill 会撑爆窗口 | `digest()` |
| L2 | 判定任务相关后才读 `SKILL.md` 全文 | 不是每次都读；有 `loaded_full` 状态记录 | `load_full()` |
| L3 | 正文里链接的 `references/` 深层文件，用到才读 | 不是自动递归加载全部 | `load_reference()` |
| 渐进披露 | 按相关性分阶段把信息放进上下文 | 与「RAG 检索片段」形似但对象不同：Skill 是**指令**，RAG 是**事实** | §3.7 |
| 脚本外包 | Skill 捆绑的脚本由代码执行，模型只决定何时调用 | 不让模型用 token 逐行生成确定性逻辑 | §3.6 |
| 审计 | 记录哪些 Skill 被加载过哪一级 | 不是日志打印，是结构化证据 | `audit()` |
| ACI | agent-computer interface：给模型用的接口要像给人用一样清晰 | Skill 的 `description` 就是 ACI 的一部分 | `01` §3.1 |

---

## 3. 原理

### 3.1 文件结构与最小解析

一个 Skill 的真实形态（本项目 `skills/flash-news-writing/`）：

```
skills/flash-news-writing/
├── SKILL.md                 # name / description / 正文（四段式写作规范）
└── references/style.md      # L3：更细的句式与禁用例句
```

`SKILL.md` 头部形如：

```yaml
---
name: flash-news-writing
description: 财经快讯写作规范；当任务要求撰写/改写快讯草稿时使用
allowed-tools: glossary_lookup
---
```

项目**不依赖 PyYAML**：`_parse_frontmatter()` 用正则 `^---\s*\n(.*?)\n---\s*\n?(.*)$` 拆出元数据与正文，只解析简单键值。`Skill` 数据类保存 `name / description / body / path / references / allowed_tools`。

> **【R-1｜Anthropic《Equipping agents for the real world with Agent Skills》】** 官方定义为：Skill 是一个包含 `SKILL.md` 的目录，文件用 YAML frontmatter 声明 `name` 与 `description`；启动时只把**名称与描述**放进上下文，模型判断相关时才读取完整 `SKILL.md`，更深层链接文件再按需加载；可捆绑脚本由代码执行而非让模型生成。这套机制即「progressive disclosure（渐进披露）」。

### 3.2 三级渐进披露

| 级别 | 何时 | 加载什么 | 项目 API | 证据字段 |
|---|---|---|---|---|
| L1 | 启动时，恒定 | 所有 Skill 的 `- name: description` | `SkillRegistry.digest()` | `level1_metadata_only` |
| L2 | `match(task)` 命中后 | 该 Skill 的 `SKILL.md` 全文 | `load_full(name)` | `level2_full_loaded` |
| L3 | 正文出现引用且任务需要 | `references/*.md` 指定文件 | `load_reference(name, ref)` | `level3_references_loaded` |

实验里可见：3 个 Skill 的 digest 只有几百字符，且**不含正文里的「硬性结构」字样**；一旦任务命中写作，L2 全文被加载，`audit()` 里出现 `flash-news-writing`；再触发 style 引用，`level3_references_loaded` 出现 `references/...`。

### 3.3 为什么必须渐进（两条硬理由）

1. **token 预算有限**（`00` §3.3）：把 3 份规范全文常驻系统提示，会挤占工具结果与答案空间；Skill 数量增长到几十个时直接不可行。
2. **注意力稀释 / context rot**（`13`）：无关规范是低信号 token，会降低模型对当前任务关键约束的遵循度。

因此 Skill 的设计目标不是「让模型知道更多」，而是「在需要时恰好知道所需的最小集合」。

> **【R-2｜Anthropic《Effective context engineering for AI agents》】** 上下文是**有限注意力预算**，应寻找「最小可能的高信号 token 集」；系统提示要处在「Goldilocks 高度」（不过度硬编码、不模糊），few-shot 用典型样例而非穷举边界，工具描述要 token-efficient。Skill 的 L1 摘要 + L2 全文正是该原则在指令资产上的落地。

### 3.4 匹配与装配

```python
def match(self, task: str) -> list[str]:
    # 用 description 与任务文本的关键词重合度做确定性匹配（教学实现）
    ...
def context_for(self, task: str, deep: bool = False) -> str:
    # 命中后拼 L2 全文；deep=True 时按需解析 L3 引用
```

匹配发生在**代码侧**，是可审计的确定性行为；真实 Agent 也可让模型自行判断该读哪个 Skill，但本项目为了让「加载了什么」可复现，采用关键词匹配 + 显式审计。`ContextBuilder.system_message(..., skill_digest=...)` 只把 L1 digest 注入系统提示（见 `01` §3.4）。

### 3.5 审计：把「按需加载」变成可验证事实

`audit()` 返回：

```python
{"level1_metadata_only": 3,               # 启动时只有 3 条元数据
 "level2_full_loaded": ["flash-news-writing", ...],
 "level3_references_loaded": ["flash-news-writing/references/style.md", ...]}
```

`app.py` 会把这份证据写进 `RunReport.skills_audit`，`--json` 与 Streamlit「安全与提示词质量」页都能看到。**没有审计的「渐进披露」只是说法**。

### 3.6 脚本外包

官方建议：确定性逻辑（校验、格式转换、计算）随 Skill 捆绑脚本，**由代码执行**；模型只负责决定「什么时候用」。理由：让模型逐 token 生成一段本可以 `if/else` 完成的代码，既慢又不可靠。本项目的对应物是 `tools.py` 里的确定性工具与 `prompting.py` 的 lint 规则——它们不是 Skill 正文的一部分，而是被 Skill「指名调用」的能力。

### 3.7 Skills / MCP / RAG / 系统提示的边界

| 机制 | 提供什么 | 类比 | 何时加载 |
|---|---|---|---|
| 系统提示 | 恒定角色与红线 | 岗位说明书 | 每次 |
| **Skill** | **怎么做**（流程、写法、判定标准） | SOP / 入职手册 | 任务命中时 |
| RAG | **是什么**（事实、制度文本片段） | 档案室 | 需要证据时 |
| MCP | **能调什么**（工具/资源/提示的协议） | USB-C 接口 | 运行时发现 |

一个容易犯的错：把「合规红线全文」既写进系统提示、又做成 Skill、又塞进知识库，三处重复且可能版本不一致。本项目分工：`SECTION_SYSTEM` 只放恒定红线摘要，`compliance-redline` Skill 放判定流程与 L3 禁词清单，知识库 `kb-compliance-001` 放可引用的制度原文（带 citation 与 ACL）。

> **【R-3｜Hello-Agents Extra05「Skills vs MCP」】** 社区对照结论：Skill 解决「模型按什么规范做」，MCP 解决「模型通过什么协议拿到外部能力」；二者正交、可同时使用。本讲 §3.7 表格即该结论的项目化展开。

### 3.8 如何写好一个 Skill

1. **从 eval 缺口出发**：先在 `05`/`14` 的回归里发现「草稿总是缺风险标记」，再补 Skill，而不是先写一堆没人用的规范。
2. `description` 写**触发条件**（「当任务要求撰写/改写快讯草稿时使用」），不要只写标题。
3. 正文用明确动作与输出契约（四段式：标题 / 导语 / 正文 / 两栏附注），避免模糊形容词。
4. 深层细节放 `references/`，正文只留链接。
5. 用 `allowed-tools` 表达最小权限；`11` 讲会用供应链清单校验 Skill 文件完整性。

### 3.9 两个真实工程细节

- **线程安全**：`03b` 的 DAG 并行执行时，多个子 Agent 可能同时命中同一 Skill，`loaded_full / loaded_refs` 是共享状态 → `SkillRegistry` 用 `threading.Lock()` 保护。
- **跨平台路径**：Windows 上 `Path` 生成反斜杠，与 `SKILL.md` 里的 `references/style.md` 匹配失败 → 统一 `as_posix()` 再比对。

---

## 4. 流程

### 4.1 三级加载流程

```mermaid
flowchart TD
    A["进程启动：扫描 skills/ 下所有 SKILL.md"] --> B["解析 frontmatter → Skill 对象"]
    B --> C["L1：digest 只含 name + description"]
    C --> D["注入 ContextBuilder.system_message 的『可用技能』段"]
    D --> E{"任务到达，match(task) 命中 ?"}
    E -- "否" --> F["保持 L1，不占额外 token"]
    E -- "是" --> G["L2：load_full(name) 读 SKILL.md 全文"]
    G --> H{"正文含 references/ 链接且本轮需要 ?"}
    H -- "是" --> I["L3：load_reference 读指定文件"]
    H -- "否" --> J["仅 L2 进入上下文"]
    I --> K["audit() 记录三级加载证据"]
    J --> K
    F --> K
    K --> L["证据写入 RunReport / dashboard / Streamlit"]
```

| 步 | 触发者 | 输入 | 输出 | 失败处理 |
|---|---|---|---|---|
| 1 | 进程启动 | 目录 | Skill 列表 | frontmatter 缺失则跳过并告警 |
| 2 | 每次请求 | 任务文本 | 命中 Skill 名列表 | 未命中就不加载 |
| 3 | 命中后 | Skill 名 | 全文 / 参考文件 | 文件不存在返回空串，不抛穿 |
| 4 | 收尾 | 加载状态 | 审计字典 | 并行写需加锁 |

### 4.2 时序：Skill 如何进入系统提示

```mermaid
sequenceDiagram
    participant App as "app.py"
    participant Reg as "SkillRegistry"
    participant Ctx as "ContextBuilder"
    participant LLM as "LLM"
    App->>Reg: "digest()"
    Reg-->>App: "L1 三条元数据"
    App->>Ctx: "system_message(role, skill_digest=L1)"
    App->>Reg: "match(task) / load_full / load_reference"
    Reg-->>App: "L2/L3 文本 + audit()"
    App->>Ctx: "extra=命中的 Skill 正文"
    Ctx-->>LLM: "system + user + tools"
    App->>Reg: "audit() → RunReport.skills_audit"
```

---

## 5. 框架图

```mermaid
flowchart TD
    subgraph FS["skills/ 资产（可版本化、可分发）"]
        F1["flash-news-writing/SKILL.md + references/style.md"]
        F2["compliance-redline/SKILL.md + references/forbidden.md"]
        F3["market-attribution/SKILL.md"]
    end
    subgraph REG["agent_forge/skills.py"]
        R1["_parse_frontmatter / _discover"]
        R2["SkillRegistry: digest / match / load_full / load_reference"]
        R3["audit() + threading.Lock"]
    end
    subgraph CTX["上下文装配"]
        C1["system_message(role, skill_digest, extra)"]
    end
    subgraph OUT["证据与消费方"]
        O1["RunReport.skills_audit"]
        O2["dashboard.json / Streamlit 面板"]
        O3["SupplyChainGuard 文件清单"]
    end
    FS --> R1 --> R2
    R2 --> C1
    R2 --> R3 --> O1 --> O2
    FS --> O3
```

| 模块 | 职责 | 不变量 |
|---|---|---|
| `skills/` | 存放规范资产 | frontmatter 必含 name/description |
| `SkillRegistry` | 发现、匹配、分级加载 | L1 不含正文 |
| `ContextBuilder` | 把命中内容注入系统提示 | 预算受控 |
| `audit()` | 结构化证据 | 可写入报告与界面 |
| `SupplyChainGuard` | 校验 Skill 文件未被篡改 | 见 `11` |

---

## 6. 代码落点

| 符号 | 签名 | 作用 |
|---|---|---|
| `Skill` | `name, description, body, path, references, allowed_tools; metadata` | 资产对象 |
| `_parse_frontmatter` | `(text) -> (dict, body)` | 无第三方依赖解析 |
| `SkillRegistry.digest` | `() -> str` | L1 摘要 |
| `SkillRegistry.match` | `(task) -> list[str]` | 命中判定 |
| `SkillRegistry.load_full / load_reference` | `(name[, ref]) -> str` | L2 / L3 |
| `SkillRegistry.context_for` | `(task, deep=False) -> str` | 一次性装配 |
| `SkillRegistry.audit` | `() -> dict` | 三级加载证据 |
| 全局单例 | `SKILLS = SkillRegistry()` | 全项目共享，加锁保护 |

本项目 3 个真实 Skill：

| Skill | 规范内容 | L3 参考 |
|---|---|---|
| `flash-news-writing` | 四段式、两栏附注、结论先行、短句 | `references/style.md` |
| `compliance-redline` | 红线判定流程、风险标记格式、升级人工 | `references/forbidden.md` |
| `market-attribution` | 只做已发生事实归因、禁止走势预测 | — |

---

## 7. 动手实验

```bash
python3 labs/stage02_skills.py
python3 -m agent_forge --json          # 看 skills_audit 字段
python3 -m agent_forge --dashboard     # 面板里的 Skills 证据
```

| 观察点 | 预期 |
|---|---|
| `reg.digest()` | 不含「硬性结构」等正文词，只有 3 条元数据 |
| `reg.audit()["level2_full_loaded"]` | 含 `flash-news-writing` |
| `level3_references_loaded` | 含 `references/` 路径 |
| `len(reg.skills)` | 3 |

## 8. 验收标准

| `[PASS]` 项 | 判据 | 知识点 |
|---|---|---|
| L1 只含 name+description | `"硬性结构" not in reg.digest()` | K1, K2 |
| L2 全文确实被加载 | `flash-news-writing in audit()["level2_full_loaded"]` | K2, K5 |
| L3 参考按需加载 | 任一证据含 `references/` | K2, K5 |
| 三个 Skill 均可被发现 | `len(reg.skills) == 3` | K1 |

补充自检：能说清 Skill 与 RAG 的对象差异（K7），能解释为什么并行 DAG 下要加锁（K9）。

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「Skill 就是提示词模板」 | 它是带 frontmatter、可发现、可分级加载、可分发的目录资产 |
| 「把所有 Skill 全文塞进系统提示更省事」 | 直接违背最小高信号上下文，且随数量增长不可用 |
| 「Skill 和 MCP 二选一」 | 正交：一个给规范，一个给工具协议 |
| 「命中后自动递归加载全部 references」 | L3 是按需，不是全量 |
| 「Windows 路径无所谓」 | `as_posix()` 是真实踩过的坑 |
| 「渐进披露靠提示词声明就行」 | 必须有 `audit()` 证据 |

**教学实现边界**：`match()` 用关键词重合度，不是语义匹配；生产可改为小模型分类器或向量检索，但**审计与分级加载的结构不变**。

---

## 10. 动手验证题
1. 如果某次快讯任务没命中 `compliance-redline`，但草稿里出现了禁词，责任在 Skill 匹配还是护栏？为什么本项目要**两层都有**？（提示：`11` 的 guardrails 与 Skill 是独立防线）
2. 把 Skill 数量从 3 扩到 30，L1 digest 会增长多少？什么情况下必须把 L1 也做成检索式？（提示：`00` §3.2 注意力预算、`07` 混合检索）

## 10.5 工程扩展：Skill 全生命周期管理与 BM25 自动加载

针对“Skill 从 3 个扩到数十个时如何动态治理与按需召回”，`agent_forge/skills.py` 在 `SkillRegistry` 之上扩展了 `SkillManager`：

- **全生命周期管理**：支持运行时动态 `install()`、`uninstall()`、`enable()` / `disable()` 与 `reload()` 热重载，所有启停状态即时生效。
- **BM25 自动匹配与渐进加载**：`auto_match(task, top_k)` 与 `auto_load(task, top_k, deep=False)` 基于任务文本的 BM25 相关性排序，仅将 Top-K 命中 Skill 注入 L2 正文（或按 `deep=True` 展开 L3 参考资料），避免系统提示词随技能数量线性膨胀。
- **验收入口**：`python3 -m agent_forge --skill-manager`、`GET /api/v1/capabilities/skills`、`POST /api/v1/capabilities/skills/auto-load`。

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | Anthropic《Equipping agents for the real world with Agent Skills》 | https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills | §3.1–§3.2 |
| [R-2] | Anthropic《Effective context engineering for AI agents》 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | §3.3 |
| [R-3] | Hello-Agents Extra05 / Extra08 | https://github.com/datawhalechina/Hello-Agents | §3.7–§3.8 |
| [R-4] | Agent Skills 开放标准 | https://agentskills.io | §3.1, K1 |
| [R-5] | Claude Academy · Introduction to agent skills | https://anthropic.com/learn/build-with-claude | 课程顺序 |

---

> 上一讲：[01 概念与最小闭环](01-概念与最小闭环.md) ｜ 下一讲：[03a Subagents](03a-Subagents角色分工与上下文隔离.md) ｜ [索引](README.md)
