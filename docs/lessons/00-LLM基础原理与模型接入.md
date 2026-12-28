# 预备课 00 · LLM 基础原理与模型接入（OpenAI / Anthropic）

> **实验**：`labs/stage01_concepts.py` ｜ **代码**：`agent_forge/config.py`、`agent_forge/llm.py`、`agent_forge/types.py`
> **难度**：★★☆☆☆ ｜ **前置**：无 ｜ **后续**：`01` 概念与最小闭环

---

## 0. 思考题

1. LLM 输出一个字（token）的计算过程是什么？为什么输出比输入慢、比输入贵？
2. 「上下文窗口 200K」到底约束的是谁？为什么历史越长效果越差？
3. 预训练 / SFT / RLHF 分别给了模型什么能力？工具调用能力是哪一步来的？
4. 幻觉为什么不可根除？因此 RAG、工具、引用、护栏分别解决哪一段问题？
5. OpenAI 与 Anthropic 的请求头、system 位置、工具 schema、工具结果回灌、token 字段分别差在哪？
6. 本项目怎么配 API Key？`--config` 为什么不会泄露密钥？没 Key 为什么照样能跑完全课程？

---

## 1. 知识点清单

| 编号 | 知识点 | 本讲落点 |
|---|---|---|
| K1 | 逐字生成与外挂控制循环 | §3.1 |
| K2 | 注意力分配与长上下文衰减原因 | §3.2 |
| K3 | token 切分估算、上下文窗口、in/out 分摊 | §3.3 |
| K4 | 训练三阶段：预训练 / SFT / RLHF | §3.4 |
| K5 | 采样参数 temperature / top_p / max_tokens / stop | §3.5 |
| K6 | 幻觉的成因与工程对策 | §3.6 |
| K7 | 推理成本：prefill、decode、KV cache、in/out 分价、prompt caching | §3.7 |
| K8 | 消息角色 system / user / assistant / tool | §3.8 |
| K9 | OpenAI Chat Completions 请求 / 响应结构 | §3.9 |
| K10 | Anthropic Messages API 请求 / 响应结构 | §3.9 |
| K11 | 两家工具调用与工具结果回灌的字段映射 | §3.9、§4 |
| K12 | API Key 配置表、环境变量、脱敏显示 | §3.10、§5 |
| K13 | primary / fallback 路由与「零 Key 可跑」设计 | §3.11 |
| K14 | 密钥不落盘、不进 trace / 报告 / 日志的安全边界 | §3.12 |

---

## 2. 核心概念（精确定义 + 反例）

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| token | 模型处理的最小文本单位，是分词器切出来的片段编号；不是「字」也不是「词」 | 中文 1 字 ≈ 1 token 只是**估算**，真实取决于分词器；`estimate_tokens()` 明确标注估算口径 | `llm.py::estimate_tokens` |
| 逐字生成 | 每次只吐出下一个 token，再把它拼回输入末尾继续生成下一个 | 不是「一次性吐出整段」；因此输出越长耗时越久 | §3.1 |
| 注意力权重 | 模型生成新词时，按相关性给前文每个位置分配权重并汇总信息 | 不是「去数据库搜索」；上下文越长，关键指令分到的权重越少 | §3.2 |
| 上下文窗口 | 单次请求中「输入 token + 输出 token」共享的上限 | 不是「能存多少历史」；历史是应用层每次重新拼进去的 | `CFG.context_budget_tokens` |
| 预训练 | 在海量文本上练「根据前文预测下一词」，学会语言规律和常识 | 预训练模型**不会听指令**，只会顺着往下续写 | §3.4 |
| SFT | 用「指令 → 理想回答」样例微调，学会按指令格式作答 | 不等于灌入新知识；主要是把回答格式与调工具习惯定下来 | §3.4 |
| RLHF / DPO | 用人类偏好排序调整回答风格、有用性与安全边界 | 改变「回答倾向」，不消除编造事实的幻觉 | §3.4 |
| temperature | 控制输出随机度的开关；数值越低越稳定确定 | 不是「创意百分比」；设为 0 也不保证每次结果一模一样 | §3.5 |
| 幻觉 | 模型输出了流畅但无法由输入或事实支撑的内容 | 不能靠「提示它别说谎」根治；要靠外部事实与校验 | `rag.py::grounding_check` |
| KV cache | 解码时缓存每层注意力已算出的 K/V，避免重复计算历史 | 缓存的是计算中间量，不是「对话记忆」；进程结束即消失 | §3.7 |
| prefill / decode | 首次并行处理整段输入 / 之后逐 token 串行生成 | 这就是为什么输入便宜、输出贵且慢 | §3.7 |
| system 消息 | 设定角色与边界的高优先级指令 | Anthropic 里**不是** messages 的一条，而是顶层 `system` 字段 | `llm.py::build_payload` |
| tool_call | 模型输出的结构化「我要调用某工具 + 参数」 | 模型**不执行**工具；执行权在代码 | `types.py::ToolCall` |
| API Key | 服务端鉴权凭据，等价于账号口令 | 不是配置项文本；绝不进日志 / 报告 / 版本库 | `config.py::mask_secret` |
| backend | 本项目选择的模型后端：`mock` / `openai` / `anthropic` | 不是「模型名」；模型名由 `*_MODEL` 变量单独指定 | `CFG.llm_backend` |
| fallback | 主端点失败或缺 Key 时退回离线剧本模型 | 不是「重试」；是换一个实现，保证可运行性 | `RoutedLLM` |

---

## 3. 原理

### 3.1 LLM 在做什么：一次吐出一个 token

大模型不会一次性写完一整段回答，它的核心工作方式就是**逐字接龙**：

1. 把当前输入的全部 token 一次性读入模型（这一步叫 **prefill**，可以整段并行算）；
2. 计算出下一个最可能出现的 token 候选清单，按设定选出 1 个 token 输出；
3. 把刚吐出的 token 拼回到输入末尾，继续算下一个，直到吐出结束标记或触及 `max_tokens` 上限（这一步叫 **decode**）。

```mermaid
flowchart LR
    In["完整输入文本 (system + 历史 + user)"] --> Pre["1. 并行读入 Prefill"]
    Pre --> Next["2. 选出下一个 token"]
    Next --> End{"遇到结束符或达到 max_tokens ?"}
    End -- "否" --> Append["3. 拼回输入末尾继续生成 (Decode 串行)"]
    Append --> Next
    End -- "是" --> Out["返回完整文本或工具调用请求"]
```

这直接解释了两件工程里最常见的现象：
- **输出比输入慢、也更贵**：输入可以整段并行消化；输出只能一个接一个串行吐出来，每吐一个都要重新读一遍历史计算缓存。
- **Agent 的「循环」是外部代码驱动的**：模型本身只会吐完一段文本就停；是外部代码把工具执行结果当作新消息重新拼进上下文、再发一次请求，才形成了「观察 → 再决策」的循环（`08` 讲手写实现）。

> **【R-1｜Anthropic《Building effective agents》】**「An agent can be defined in several ways. … we define *agentic systems* as a distinction between **workflows** — systems where LLMs and tools are orchestrated through predefined code paths — and **agents** — systems where LLMs dynamically direct their own process and tool usage.」该判据的完整展开与可运行实例在 `12` 讲 §3；这里只需记住：模型只会产出 token，循环与控制流都由外部代码提供。

### 3.2 注意力与长上下文：为什么塞得越多越容易「变笨」

生成每个新 token 时，模型并不是把前文死记硬背成一条摘要，而是把新词和前面所有 token 逐一比对相关性，按相关性高低分配权重，再把重点信息汇总起来决定下一个词说什么。

工程上必须知道的四个核心事实：
- **多组视角同时看**：模型会同时开启多组注意力视角，一组看语法指代，一组盯实体名称，一组盯格式约束；
- **位置标记辨顺序**：模型本身不知道词的先后顺序，需要靠位置编码告诉它哪段在前、哪段在后（通常最开头和最末尾更容易被盯紧）；
- **单向可见**：生成第 10 个词时只能参考前 9 个词，不能偷看后面的词；
- **注意力会被稀释**：总注意力额度是有限的。塞入上万字无关工具输出或冗长历史后，无关内容会分走大量权重，导致模型忽略中间的关键指令。

```mermaid
flowchart LR
    S["短而干净的上下文 (3K token)"] --> S1["关键指令与最新事实分到高权重 → 回答精准"]
    L["塞满冗长历史 (100K token)"] --> L1["无关噪声分摊大量权重 → 关键约束被稀释 (Context Rot)"]
```

**工程含义**：上下文不是「免费无限的内存」。控制好窗口里的信噪比，把没用的长结果及时裁掉或摘要（`13` 讲展开），比盲目买大窗口模型更管用。

> **【R-2｜Vaswani et al.《Attention Is All You Need》(2017)】** 论文提出了注意力机制的核心思路：用当前位置的查询去匹配前文各位置的键，按匹配度加权汇总对应的值，作为这一步的上下文理解。本讲不展开训练推导，工程上只要记住「相关性加权汇总、总权重会被长文摊薄」即可。

### 3.3 token、上下文窗口与项目里的估算口径

- 主流分词器用 BPE 类算法：高频片段合并成一个 token，罕见字符可能拆成多个字节 token。
- 中文常见情况约 1 字 ≈ 1 token，英文约 4 字符 ≈ 1 token；**这只是估算**。项目里的实现：

```python
def estimate_tokens(text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    return int(cjk + (len(text) - cjk) / 4) + 1
```

- **窗口是共享预算**：`输入 token + 输出 token ≤ 上下文窗口`。因此「把 10 轮工具结果全塞进去」会挤压留给答案的空间，甚至直接超限。
- 项目把预算显式配置化：`CFG.context_budget_tokens = 3000`（`AGENT_FORGE_CTX_BUDGET` 可改），`CFG.tool_result_max_chars = 800` 用于截断工具结果——这是 `13` 讲的前置。

### 3.4 训练三阶段：能力从哪来

| 阶段 | 数据 | 学到什么 | 与 Agent 的关系 |
|---|---|---|---|
| 预训练 | 海量文本，自监督 next-token | 语言规律、世界知识、基础推理 | 提供常识，但不会遵循指令 |
| SFT（监督微调） | 「指令 → 理想回答」对话样例 | 按角色作答、遵循格式、产出结构化输出 | **工具调用格式、JSON 输出、system 服从主要来自这一步** |
| RLHF / DPO | 人类对多候选回答的偏好排序 | 有用性、无害性、语气、拒答边界 | 决定模型会不会顺从恶意指令，但**不是安全护栏的替代品** |

关键推论：**「模型会调用工具」不是模型内置了执行器**，而是 SFT 让它学会了「遇到某类请求就输出一个约定格式的调用描述」。真正执行工具、检查参数、决定重试的永远是代码（`06` 讲）。

### 3.5 采样参数：为什么 Agent 要低温度

| 参数 | 作用 | Agent 场景建议 |
|---|---|---|
| `temperature` | 控制选词的随机度；越低越倾向挑最高分候选、输出越稳定 | 结构化输出 / 工具参数用 0–0.2；创意写作可更高 |
| `top_p` | 只从排在前面的高概率候选中抽选 | 与 temperature 二选一调，不要两个都乱动 |
| `max_tokens` | 本次生成上限 | **Anthropic Messages API 必填**；也是成本护栏第一道闸 |
| `stop` / `stop_reason` | 结束条件 | Anthropic 响应里 `stop_reason=tool_use` 表示模型要求调工具 |

本项目离线 Mock 不做采样（确定性剧本），因此不暴露这些参数；真实端点接入后由 `AGENT_FORGE_*` 变量按需扩展。

### 3.6 幻觉：为什么必须 RAG + 引用 + 护栏

模型优化的是「下一个 token 的概率」，不是「命题的真假」。当问题需要私有知识、最新数据或精确数字时，参数里没有可靠依据，模型仍会生成最流畅的续写 → 幻觉。

工程上分四段治理，对应本教程四讲：

| 环节 | 手段 | 讲义 |
|---|---|---|
| 给事实 | RAG：从企业知识库检索带 citation 的片段 | `07` |
| 限表达 | 输出契约：必含「事实依据」「风险标记」两栏 | `05`, `03b` |
| 做校验 | grounding check：答案里的断言能否在检索片段找到依据 | `07` |
| 兜底 | 护栏 + 人工终审：命中红线一票否决，高风险动作升级人 | `11`, `15` |

> **【R-3｜OpenAI《A practical guide to building agents》】** 指南把 Agent 的三个基座定义为 **model / tools / instructions**，并要求 instructions「use existing documents」「prompt agents to break down tasks」「define clear actions」「capture edge cases」；同时把 **human intervention** 列为关键护栏，用于高风险动作与失败升级。该结论在本项目对应 `context.py::SECTION_SYSTEM`（用现有 SOP 转写系统提示）、`planner.py`（拆任务）、`hitl.py`（人工门）。

### 3.7 推理成本结构：为什么 in / out 分价

| 阶段 | 计算特征 | 计费含义 |
|---|---|---|
| prefill（处理输入） | 整段并行，可缓存 K/V | 输入 token 单价低（默认演示值每千 token `$0.0015`） |
| decode（生成输出） | 逐 token 串行，每步读 KV cache | 输出 token 单价高（默认演示值每千 token `$0.006`），延迟随输出长度线性增长 |

计费按**输入千分比 × 输入单价 + 输出千分比 × 输出单价**分开折算（`config.py` 默认值为教学演示单价，非任何厂商真实报价）。

`04` 讲会在此基础上加：按 actor/stage 归属、模型分层、预算护栏、缓存节省估算。OWASP 把「无界消耗」列为 LLM10，所以 `08` 讲的 `max_turns`、`03b` 的 `BudgetGuard` 都是安全要求而非优化项。

> **【R-4｜OWASP Top 10 for LLM Applications 2025 · LLM10 Unbounded Consumption】** 该条目要求对推理请求设置配额 / 预算 / 速率限制，防止自主循环导致不可控的资源与费用消耗；LLM02 Sensitive Information Disclosure 则要求密钥与凭据不出现在输出与日志中。本项目对应 `BudgetGuard`（步数 / 成本 / 墙钟三重停止）与 `mask_secret` / `SecretScanner`。

### 3.8 消息角色：跨两家统一的数据契约

`types.py::Message` 用四个角色表达一次对话：

| role | 含义 | OpenAI | Anthropic |
|---|---|---|---|
| `system` | 角色、边界、业务红线 | messages 数组里的一条 | **顶层 `system` 字段** |
| `user` | 用户任务 / 工具结果回灌 | 原样 | 原样；工具结果是 `tool_result` block |
| `assistant` | 模型文本 / 工具调用 | `tool_calls` 字段 | `content[]` 里的 `text` / `tool_use` block |
| `tool` | 工具执行结果 | `role=tool` + `tool_call_id` | **不存在此角色**，需转成 `user` + `tool_result` |

项目内部统一用 OpenAI 风格 `Message`；`AnthropicMessagesLLM.build_payload()` 负责在边界处转换。这样上层的 `loop.py` / `agents.py` / `planner.py` 完全不感知后端差异。

### 3.9 两家 API 逐字段对照

| 维度 | OpenAI Chat Completions | Anthropic Messages API |
|---|---|---|
| 端点 | `POST {base}/chat/completions` | `POST {base}/v1/messages` |
| 鉴权头 | `Authorization: Bearer <key>` | `x-api-key: <key>` |
| 必填版本头 | 无 | `anthropic-version: 2023-06-01` |
| Content-Type | `application/json` | `application/json` |
| 系统提示 | `messages: [{"role":"system",...}]` | 顶层 `system` 字符串（多条需客户端拼接） |
| 模型字段 | `model` | `model` |
| 长度控制 | `max_tokens`（可省）/ `max_completion_tokens` | **`max_tokens` 必填** |
| 工具声明 | `tools:[{"type":"function","function":{name,description,parameters}}]` | `tools:[{name,description,input_schema}]` |
| 工具调用返回 | `message.tool_calls[]` → `{id, function.name, function.arguments(字符串 JSON)}` | `content[]` 中 `{type:"tool_use", id, name, input(对象)}`，`stop_reason="tool_use"` |
| 工具结果回灌 | `{"role":"tool","tool_call_id":...,"content":...}` | `{"role":"user","content":[{"type":"tool_result","tool_use_id":...,"content":...}]}`；**连续多个结果必须合并进同一条 user 消息** |
| 文本返回 | `choices[0].message.content` | `content[]` 中 `type="text"` 的 `text` 字段拼接 |
| 用量字段 | `usage.prompt_tokens` / `usage.completion_tokens` | `usage.input_tokens` / `usage.output_tokens` |
| 停止原因 | `finish_reason` | `stop_reason`（`end_turn` / `tool_use` / `max_tokens`） |

> **【R-5｜Anthropic Messages API 官方文档】** 请求示例明确为：`curl https://api.anthropic.com/v1/messages --header 'x-api-key: …' --header 'anthropic-version: 2023-06-01' --header 'content-type: application/json' --data '{"model":"…","max_tokens":1024,"messages":[{"role":"user","content":"Hello, world"}]}'`；响应形如 `{"content":[{"type":"text","text":"…"}],"usage":{"input_tokens":…,"output_tokens":…},"stop_reason":"end_turn"}`。上表即由该规范展开，无需打开链接即可完成适配。

> **【R-6｜Anthropic「OpenAI SDK 兼容性」官方文档】** 官方提供兼容层：把 `base_url` 改成 `https://api.anthropic.com/v1/`、把 `api_key` 换成 Claude Console 的 Key、把模型名换成 Claude 模型，即可用 OpenAI SDK 调用；但官方明确说明该层「主要用于测试与能力对比，不是长期生产方案」，且**函数调用的 `strict` 参数会被忽略**，PDF、citations、thinking、prompt caching 等完整能力需走原生 Claude API。**本项目因此选择原生 Messages API 适配，而不是把 Anthropic 伪装成 OpenAI 兼容端点。**

### 3.10 API Key 配置表（`python3 -m agent_forge --config` 显示的内容）

| 目的 | 环境变量 | 默认值 | 说明 |
|---|---|---|---|
| 选后端 | `AGENT_FORGE_LLM` | `mock` | `mock` / `openai` / `anthropic` |
| OpenAI Key | `OPENAI_API_KEY` | 空 | 也可用于任意 OpenAI 兼容网关 |
| OpenAI 端点 | `AGENT_FORGE_BASE_URL` | `https://api.openai.com/v1` | 别名 `AGENT_FORGE_OPENAI_BASE_URL` |
| OpenAI 模型 | `AGENT_FORGE_MODEL` | `gpt-4o-mini` | 按账号可用模型调整 |
| Anthropic Key | `ANTHROPIC_API_KEY` | 空 | `sk-ant-…` 形态 |
| Anthropic 端点 | `AGENT_FORGE_ANTHROPIC_BASE_URL` | `https://api.anthropic.com` | 代码自动拼 `/v1/messages` |
| Anthropic 模型 | `AGENT_FORGE_ANTHROPIC_MODEL` | `claude-sonnet-4-5-20250929` | 模型名会更新，以环境变量为准 |
| Anthropic 生成上限 | `AGENT_FORGE_ANTHROPIC_MAX_TOKENS` | `2048` | Messages API 必填字段 |
| 协议版本 | 代码固定 | `2023-06-01` | `CFG.anthropic_version` |
| 演示单价 | `AGENT_FORGE_PRICE_IN` / `AGENT_FORGE_PRICE_OUT` | 0.0015 / 0.006 | 每 1k token，非报价 |

三条切换命令（Git Bash / PowerShell 环境变量写法不同，Windows PowerShell 用 `$env:NAME="…";` 前缀）：

```bash
python3 -m agent_forge --config                                   # 脱敏查看当前配置（默认 mock）
AGENT_FORGE_LLM=openai    OPENAI_API_KEY=sk-...    python3 -m agent_forge --json
AGENT_FORGE_LLM=anthropic ANTHROPIC_API_KEY=sk-ant-... python3 -m agent_forge --json
```

**`--config` 输出的内容**：当前 backend / 协议 / base_url / model / 鉴权头名 / Key 环境变量名 / **脱敏预览** / 两家 `configured` 状态 / 路由说明 / 成本口径 / 三条切换示例 / 安全约定。`--config --json` 输出同一份结构化数据。

脱敏规则（`mask_secret`）：保留首尾各 4 字符 + 星号 + `len=`，短密钥全打码。例：`sk-ant-api03-abcd…` → `sk-a********cdef (len=27)`。**完整 Key 永远不会出现在 CLI 输出里。**

### 3.11 primary / fallback 路由

```
CFG.llm_backend == "anthropic" 且 ANTHROPIC_API_KEY 非空 → AnthropicMessagesLLM
CFG.llm_backend == "openai"    且 OPENAI_API_KEY     非空 → OpenAICompatibleLLM
其余情况（mock / 缺 Key）                              → 无 primary，直接用 MockLLM
primary.complete() 抛任何异常                          → fallback_count++，退回 MockLLM
```

设计意图：教程 17 个 Stage、全量单测（v2.3 为 66 项）、端到端全链路在任何环境下都能跑完，**不会因为没 Key、没网络、模型名过期而卡住**。真实端点接入后，`RoutedLLM.status()` 可以查到当前 primary 与 fallback 次数。

### 3.12 密钥安全边界

- Key 只用于构造 HTTP 请求头，不写入 `trace.jsonl`、`last_report.json`、`dashboard.json`、审计链或任何日志。
- `Config.describe()` / `active_provider()` / `integration_status()["llm"]` 全部只输出脱敏预览。
- `SecretScanner` 同时识别 `sk-ant-[A-Za-z0-9_-]{16,}` 与 `sk-[A-Za-z0-9_-]{16,}` 两类形态并替换为 `[REDACTED:…]`（Anthropic 模式必须排在通用 `sk-` 之前）。
- embedding 端点**固定走 OpenAI 兼容配置**，即使 LLM backend 选了 anthropic，也不会把 Messages 端点误当 embedding 服务。
- 建议：用环境变量或本地不入库的 `.env`，不要硬编码、不要提交；`11` 讲会把这些提升为系统级安全策略。

---

## 4. 流程

### 4.1 一次 LLM 调用（自回归 + 外部循环）

```mermaid
flowchart TD
    A["应用拼装 messages + tools"] --> B["分词器 → token id 序列"]
    B --> C["prefill：并行算全部输入位置的 K/V"]
    C --> D["得到下一 token 概率分布"]
    D --> E{"采样出结束符 / 达到 max_tokens ?"}
    E -- "否" --> F["追加 token，读 KV cache 继续 decode"]
    F --> D
    E -- "是" --> G["响应：text 或 tool_use / tool_calls"]
    G --> H{"返回了工具调用 ?"}
    H -- "是" --> I["代码执行工具 → 结果作为新消息回灌"]
    I --> A
    H -- "否" --> J["最终答案 → 护栏 / 评估 / 人工门"]
```

| 步 | 输入 | 动作 | 输出 | 失败处理 |
|---|---|---|---|---|
| 1 | 任务 + 历史 | 拼 messages、注入 system / skills | 请求体 | 超预算先裁剪（`13`） |
| 2–3 | 请求体 | 分词 + prefill | KV cache | 超窗口直接报错，需压缩 |
| 4–6 | cache | 逐 token decode 直到 stop | token 序列 | `max_tokens` 强制截断 |
| 7 | 响应 | 解析 text / 工具调用 | 统一 `LLMResponse` | 解析异常 → fallback |
| 8–9 | 工具调用 | **代码**执行、结果回灌 | 新一轮 messages | 工具失败压缩成短句（`08`） |

### 4.2 双后端路由时序

```mermaid
sequenceDiagram
    participant App as "loop.py / agents.py"
    participant R as "RoutedLLM"
    participant P as "真实端点 primary"
    participant M as "MockLLM fallback"
    App->>R: "complete(messages, tools, role)"
    alt "配置了 openai / anthropic 且有 Key"
        R->>P: "构造对应协议请求（§3.9）"
        P-->>R: "响应（协议 A 或 B）"
        R->>R: "折算成统一 LLMResponse"
    else "请求失败 / 缺 Key / backend=mock"
        R->>M: "complete(...)"
        M-->>R: "确定性剧本 + 真实 tool_calls"
    end
    R-->>App: "LLMResponse(content, tool_calls, tokens_in, tokens_out, model)"
```

### 4.3 配置决策流程

```mermaid
flowchart LR
    A["读取 AGENT_FORGE_LLM"] --> B{"取值 ?"}
    B -- "mock / 空" --> C["离线 Mock，无需 Key"]
    B -- "openai" --> D{"OPENAI_API_KEY 存在 ?"}
    B -- "anthropic" --> E{"ANTHROPIC_API_KEY 存在 ?"}
    D -- "是" --> F["OpenAICompatibleLLM"]
    D -- "否" --> C
    E -- "是" --> G["AnthropicMessagesLLM"]
    E -- "否" --> C
    F --> H["primary 失败 → Mock fallback"]
    G --> H
    C --> I["--config 显示状态：configured=false / 离线"]
```

---

## 5. 框架图

### 5.1 模型接入分层

```mermaid
flowchart TD
    subgraph CFG["配置层 config.py"]
        C1["AGENT_FORGE_LLM / 两家 KEY / BASE_URL / MODEL"]
        C2["describe() / mask_secret() / real_llm_enabled()"]
    end
    subgraph ROUTE["路由层 llm.py"]
        R1["RoutedLLM"]
        R2["OpenAICompatibleLLM"]
        R3["AnthropicMessagesLLM"]
        R4["MockLLM"]
    end
    subgraph CONTRACT["统一契约"]
        U1["LLMResponse(content, tool_calls, tokens_in, tokens_out, model, cost_usd)"]
        U2["Message / ToolCall（OpenAI 风格内部表示）"]
    end
    subgraph UP["上层（不感知后端）"]
        A1["loop.py / agents.py / planner.py"]
        A2["costing.py / tracing.py / evals.py"]
    end
    C1 --> R1
    C2 -. "脱敏状态" .-> A2
    R1 --> R2
    R1 --> R3
    R1 --> R4
    R2 --> U1
    R3 --> U1
    R4 --> U1
    U2 --> R2
    U2 --> R3
    U1 --> A1
    U1 --> A2
```

### 5.2 密钥流转边界（红色虚线外禁止出现明文）

```mermaid
flowchart LR
    E["环境变量<br/>OPENAI_API_KEY / ANTHROPIC_API_KEY"] --> C["CFG（进程内存）"]
    C --> H["HTTP 请求头<br/>Bearer / x-api-key"]
    C -. "脱敏预览" .-> V["--config / integrations / 面板"]
    C -. "× 禁止" .-> X["trace.jsonl / last_report.json / dashboard.json / 日志 / 版本库"]
    S["SecretScanner.redact()"] -. "兜底脱敏" .-> X
```

| 层 | 职责 | 关键不变量 |
|---|---|---|
| 配置层 | 集中读环境变量、选后端、脱敏输出 | `describe()` 不含明文 |
| 路由层 | 选择实现、失败降级 | 任何失败都不抛穿上层 |
| 协议层 | 两家请求/响应字段互转 | 输出统一 `LLMResponse` |
| 契约层 | 内部统一消息与调用结构 | 上层只依赖 `Message` / `ToolCall` |

---

## 6. 代码落点（真实签名与字段）

| 文件 | 关键符号 | 作用 |
|---|---|---|
| `config.py` | `mask_secret(value, head=4, tail=4) -> str` | 脱敏预览，短 key 全打码 |
| `config.py` | `Config.describe() / active_provider() / real_llm_enabled()` | 配置快照 / 当前后端 / 是否真发外网请求 |
| `config.py` | `Config.__post_init__()` | 按 backend 填充兼容三元组 `api_key / base_url / model` |
| `llm.py` | `estimate_tokens(text) / cost_usd(in, out)` | 估算 token 与成本（演示口径） |
| `llm.py` | `MockLLM.complete()` | 确定性剧本，产出真实 `ToolCall` 驱动 ReAct |
| `llm.py` | `OpenAICompatibleLLM.complete()` | `/chat/completions` + Bearer |
| `llm.py` | `AnthropicMessagesLLM.headers() / build_payload() / parse_response() / complete()` | 原生 Messages API 三段式，前两个是纯函数便于单测 |
| `llm.py` | `RoutedLLM.__init__() / status() / complete()` | primary / fallback 路由 |
| `types.py` | `Message(role, content, name, tool_call_id, tool_calls)` / `ToolCall(id, name, arguments)` | 内部统一契约 |
| `security.py` | `SECRET_PATTERNS` / `SecretScanner.redact()` | 识别并脱敏 `sk-` 与 `sk-ant-` |
| `vectorstore.py` | `OpenAICompatibleEmbedder` | embedding 固定用 OpenAI 兼容端点 |

关键片段（Anthropic 工具结果回灌，必须合并连续结果）：

```python
if role == "tool":
    pending_results.append({"type": "tool_result",
                            "tool_use_id": m.get("tool_call_id") or "tool_call",
                            "content": str(m.get("content") or "")})
    continue
flush_results()   # 把连续 tool_result 合并成一条 user 消息
```

---

## 7. 动手实验

| 命令 | 观察什么 | 对应知识点 |
|---|---|---|
| `python3 -m agent_forge --config` | 两家端点、`configured=false`、脱敏预览、三条切换示例 | K12, K14 |
| `python3 -m agent_forge --config --json` | 结构化字段；确认输出里没有明文 Key | K12, K14 |
| `AGENT_FORGE_LLM=anthropic ANTHROPIC_API_KEY=sk-ant-demo... python3 -m agent_forge --config` | `active.protocol=Messages API /v1/messages`、`auth_header=x-api-key`、状态「外部模型已启用」 | K10, K12 |
| `python3 labs/stage01_concepts.py` | 消息含 system/user、`tokens_in/out>0`、`cost_usd` 与公式一致 | K3, K7, K8 |
| `python3 -m unittest tests.test_model_and_controlflow -v` | 协议头、system 顶层、input_schema、tool_result 合并、响应解析、脱敏共 13 项 | K9–K14 |
| `python3 -m agent_forge --workflow-vs-agent` | 外部循环如何由 harness 提供（预告 `08`/`12`） | K1 |

**预期**：无任何 Key 时 `--config` 仍能完整输出且 `status=离线 Mock`；`py_compile` 与全量单测（v2.3 为 66 项）通过；主链路 `python3 -m agent_forge --json` 不因缺 Key 报错。

---

## 8. 验收标准

| 检查 | 判据 | 对应 |
|---|---|---|
| 配置自包含 | `--config` 同时显示 openai 与 anthropic 两行，含环境变量名与脱敏预览 | K12 |
| 无明文泄露 | `--config --json` 全文不含设置的假 Key 原文 | K14 |
| 协议字段正确 | headers 含 `x-api-key` + `anthropic-version` 且不含 `Authorization` | K10 |
| system 位置正确 | `build_payload` 顶层有 `system`，messages 里无 system role | K10, K11 |
| 工具 schema 正确 | `tools[0].input_schema.required == ["symbol"]`，无 `function` 包装 | K11 |
| 结果回灌正确 | 连续两个 tool 消息合并成一条 user，两个 `tool_result` 的 `tool_use_id` 对齐 | K11 |
| 响应解析正确 | `tool_use` → `ToolCall`、`input_tokens/output_tokens` → tokens | K10 |
| 脱敏兜底 | `SecretScanner.redact` 同时产出 `ANTHROPIC_API_KEY` 与 `OPENAI_API_KEY` 标签 | K14 |
| 零 Key 可跑 | 默认 backend=mock，`RoutedLLM.primary is None`，主链路 done | K13 |

---

## 9. 常见误区 / 边界 / 到生产的差距

| 误区 | 正确理解 |
|---|---|
| 「上下文窗口大就不用管历史」 | 窗口是共享预算，且长上下文会 context rot（`13`） |
| 「temperature=0 就可复现」 | 采样确定不等于系统确定；浮点、批处理、模型版本都会影响 |
| 「RLHF 之后模型就不会胡说」 | 偏好对齐改变倾向，不提供事实；事实要靠检索与校验 |
| 「工具调用是模型执行了函数」 | 模型只输出结构化调用描述，执行权在代码 |
| 「Anthropic 只要换个 base_url 就能当 OpenAI 用」 | 官方兼容层仅供测试对比，`strict` 被忽略、部分能力不可用；本项目走原生 API |
| 「把 Key 放进报告里方便排查」 | 任何落盘明文都是 LLM02 事件；一律脱敏 |
| 「缺 Key 教程就跑不了」 | 设计上零 Key 可跑完全部 17 讲，这是教学可复现性的前提 |

**诚实边界**：两家真实端点的**协议转换已实现并有单测**，但本环境**未用真实 Key 发起外网请求**，因此不宣称「已实连验证」；模型名、单价均为可替换的演示默认值。生产还需：密钥托管（KMS/Vault）、轮换、按租户配额、重试与限流、内容捕获开关、合规审计。

---

## 10. 动手验证题
1. 若把 `max_tokens` 从 2048 降到 256，对 Agent 的影响是成本下降还是任务失败率上升？在哪一层加兜底？（提示：`03b` 的 `StepSpec.acceptance` + `08` 的 `max_turns`）
2. 为什么连续多个工具结果在 Anthropic 里必须合并成一条 `user` 消息，而在 OpenAI 里可以各发一条 `role=tool`？（提示：协议要求 `tool_result` 紧跟含 `tool_use` 的 assistant 消息）
3. 你已有 Langfuse 逐节点成本经验：把本讲的 `cost_usd` 换成厂商真实 usage 字段时，哪些模块需要改、哪些完全不用改？（提示：只改 `llm.py` 两个协议类的用量映射）

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 本讲用到 |
|---|---|---|---|
| [R-1] | Anthropic《Building effective agents》 | https://www.anthropic.com/research/building-effective-agents | §3.1 定义、K1 |
| [R-2] | Vaswani et al.《Attention Is All You Need》(2017) | https://arxiv.org/abs/1706.03762 | §3.2 |
| [R-3] | OpenAI《A practical guide to building agents》 | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf | §3.6 三基座与 human intervention |
| [R-4] | OWASP Top 10 for LLM Applications 2025 | https://genai.owasp.org/llm-top-10/ | §3.7 LLM10 / LLM02 |
| [R-5] | Anthropic Messages API 官方文档 | https://platform.claude.com/docs/en/api/messages/create | §3.9 请求/响应字段、§3.10 |
| [R-6] | Anthropic「OpenAI SDK 兼容性」官方文档 | https://platform.claude.com/docs/en/cli-sdks-libraries/libraries/openai-sdk | §3.9 兼容层限制 |
| [R-7] | OpenAI API Reference · Chat Completions | https://platform.openai.com/docs/api-reference/chat/create | §3.9 左列 |
| [R-8] | 12-Factor Agents #2 Own your prompts | https://github.com/humanlayer/12-factor-agents | §3.12、K12 |

---

> 下一讲：[01 概念与最小闭环](01-概念与最小闭环.md) ｜ 返回 [讲义索引](README.md)

---

## 工程深化：GPU 显存并发笔算与跨厂商熔断容灾

### 1. 私有化部署 GPU 显存与并发估算

推理显存由三部分组成：`总显存 ≈ 模型权重 + KV Cache + 激活与框架开销（预留 10–15%）`。在高并发与长上下文场景下，线性增长的 KV Cache 往往先于算力触顶。

- **权重显存**：70B 模型在 FP16 下约 `70B × 2B = 140 GB`，FP8 约 `70 GB`，INT4 约 `38 GB`。
- **单请求 KV Cache 公式**：`2 × 层数(L) × KV 头数(H_kv) × 头维度(D) × 序列长 × 精度字节`。以 70B GQA（80 层、8 个 KV 头、128 维、FP16）为例，单 token 约 `320 KB`，8K 序列单请求约 `2.5 GB`。
- **单机并发估算**：8×80GB H100（共 640 GB）扣除 140 GB FP16 权重与 15% 预留后，剩余约 400 GB 给 KV Cache，8K 上下文理论峰值并发约 `160`。生产环境通常叠加 **vLLM PagedAttention**、**FP8 KV Cache** 与 **PD（Prefill / Decode）分离**，防止长 Prefill 阻塞正在逐字输出的 Decode 请求。

### 2. 三态熔断器与跨厂商 Fallback 链

同一云厂商的不同模型往往共享组织级限流池与底层推理集群，主模型故障或触发 429 时，降级到同厂商小模型大概率同时失效。

| 机制 | 生产设计要点 |
|---|---|
| **三态熔断器** | `Closed`（正常放行）→ 错误率/超时或**灰故障**（Schema 破损率飙升、TTFT 暴涨）超阈值跳 `Open`（直接走备路）→ 冷却后放 1 个探测请求进 `Half-Open` 验证恢复 |
| **跨厂商 Fallback 链** | 跨越独立故障域与限流池（如 OpenAI → Anthropic → Google Gemini），按任务最低能力门槛匹配备选模型 |
| **预发 Fallback 演练** | 定期在预发环境校验备选模型的 Prompt 与 Tool Schema 兼容性，并配置 Fallback 激活率告警，防止“真出故障时备路才发现不兼容” |
