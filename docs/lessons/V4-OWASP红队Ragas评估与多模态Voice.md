# V4 · OWASP Agentic 红队、Ragas 评估与多模态/Voice 架构（M5）

> **模块归属**：模块六（L18 / L20 / 扩展） ｜ **架构里程碑**：M5（企业级治理与运维底座）
> **核心代码**：`agent_forge/redteam.py`、`agent_forge/security.py`、`agent_forge/evals.py`、`agent_forge/multimodal.py`
> **实验脚本**：`labs/v3_04_redteam_eval_frameworks.py` ｜ **CLI**：`--redteam` / `--eval-v3` / `--multimodal`

---

## 0. 思考题

1. 当模型获得工具调用、代码沙箱和持久化记忆后，安全防线为什么必须从「文本审核」升级到 OWASP Agentic（ASI01–ASI10）的动作与权限隔离？
2. 传统字符串匹配为什么测不出 RAG 幻觉？Ragas 的四个核心维度分别检查检索与生成的哪一环？
3. 用大模型当裁判（LLM-as-Judge）时常见哪些偏置？怎么通过正反互换对比和人工抽检校准防止把差模型放进生产？
4. 为什么不能用固定字数滑窗去切分带表格和图表的 PDF 研报？语音交互中串联链路（Cascade）与原生音频模型在首字延迟和打断（Barge-in）上差在哪？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | OWASP Top 10 for Agentic Applications (`ASI01–ASI10`) | `security.OWASP_AGENTIC_2026` |
| K2 | 10 类自动化红队用例与 CI 防线回归（对标 Promptfoo） | `redteam.RedTeamSuite` |
| K3 | Ragas 四维指标（Faithfulness / Answer Relevancy / Context Precision / Context Recall） | `evals.RagasMetrics` |
| K4 | LLM-as-Judge Rubric、成对交换 Position Bias 检测与人工一致率校准 | `evals.LLMJudge` |
| K5 | Canary 灰度四维门禁（质量 / P95 / 成本 / 错误率） | `evals.CanaryEvaluator` |
| K6 | 多模态研报（Text/Table/Chart）切块与 Cascade vs Realtime Voice（TTFA + Barge-in） | `multimodal.py` |

---

## 2. 核心概念术语表

| 术语 | 精确定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| **OWASP Agentic** | 针对自主代理的十大风险（目标劫持、工具滥用、权限越权、供应链、非预期 RCE、记忆投毒、多代理通信、级联故障、人机信任滥用、失控代理） | 反例：只查传统 SQL 注入/XSS，忽略提示注入与工具越权 | `security.OWASP_AGENTIC_2026` |
| **Faithfulness** | 答案陈述在检索上下文中有据可查的比例（防编造幻觉） | 反例：只看 ROUGE/BLEU，导致脱离上下文胡编也能拿高分 | `evals.RagasMetrics` |
| **Position Bias** | LLM 裁判偏好“靠前（或靠后）”候选答案的系统性偏置 | 反例：单向比较 A vs B 就下结论，未做 `(B, A)` 互换复验 | `LLMJudge.pairwise_compare` |
| **Barge-in（打断）** | 语音 Agent 播报中途用户开口插话时，立即清空音频缓冲并截断未播报上下文 | 反例：必须等 TTS 读完 10 秒才能继续说话 | `VoiceAgentSimulator` |

---

## 3. 深入原理

### 3.1 从 OWASP LLM 到 OWASP Agentic (`ASI01–ASI10`)
> **【R-1｜OWASP Top 10 for Agentic Applications】** 当 LLM 获得工具调用、代码执行、持久化记忆和多代理通信能力后，安全边界从“文本合规”扩展到“动作权限与隔离”。`RedTeamSuite` 在 CI 里自动发射 10 颗攻击弹头（越狱、无门高危调用、`subprocess` RCE、`__subclasses__` 逃逸、路径穿越、SSRF、密钥外泄、合规红线），要求拦截率必须等于 `1.0`。

### 3.2 Ragas 四维指标 + Judge 校准 + Canary 灰度
1. **Ragas**：
   - `Faithfulness` = 答案实词在上下文的覆盖占比；
   - `Answer Relevancy` = 答案对用户查询意图的覆盖占比；
   - `Context Precision` = Top-K 上下文中有用片段比例；
   - `Context Recall` = 期望关键事实在上下文中出现的比例；
2. **LLM-as-Judge 消除偏置**：成对比较先跑 `(A, B)` 再跑 `(B, A)`，校验 `swap_consistent=True`，并与人工标注计算 `agreement`（一致率校准）；
3. **Canary 灰度**：新版本在 5–10% 流量上同时对比 `quality`、`p95_ms`、`cost_usd`、`error_rate`，四项全过才 `promote`，任一越线立即 `rollback`。

### 3.3 多模态文档解析与 Voice Agent 扩展
- **多模态研报**：传统 `500 字固定滑窗` 会把 Markdown/PDF 表格拆烂、丢失图表信息。`MultimodalDocumentParser` 将文档解析为 `text`、`table`（保留表头）、`chart`（接入 VLM/OCR 语义摘要）三类原子块，确保表格与图表能被混合检索精确命中。
- **Voice Agent 双路线**：
  - **Cascade（VAD → ASR → LLM → TTS）**：模块解耦、容易挂现有文本安全护栏与 RAG，但串联延迟叠加（示例中 TTFA = `1080ms`）；
  - **Native Speech-to-Speech（Realtime 音频原生模型）**：端到端交互（示例 TTFA = `400ms`，降延迟 `680ms`），支持毫秒级 Barge-in，但需补异步审核与函数桥接。

---

## 4. 流程图（红队 / 评估 / 灰度发布闭环）

```mermaid
flowchart LR
    Code["变更(Prompt / RAG / Tool)"] --> RT["RedTeamSuite 10 类攻击"]
    RT -- "拦截率 < 100%" --> Block["CI 阻断"]
    RT -- "100% 拦截" --> Eval["Ragas + LLMJudge + 人工校准"]
    Eval -- "达标" --> Canary["Canary 5% 灰度对比"]
    Canary -- "SLO+成本+质量全过" --> Promote["全量 Promote"]
    Canary -- "退化" --> Rollback["自动 Rollback"]
```

---

## 5. 分层架构图

```mermaid
flowchart TB
    subgraph Security["安全与红队层"]
        ASI["OWASP Agentic ASI01–ASI10"]
        RT["RedTeamSuite (10 攻击向量)"]
    end
    subgraph Evaluation["多维评估与灰度"]
        Ragas["Ragas 四维指标"]
        Judge["LLMJudge (Swap防偏置 + 校准)"]
        Can["CanaryEvaluator (promote/rollback)"]
    end
    subgraph Ext["多模态与语音扩展"]
        MM["MultimodalDocumentParser (Text/Table/Chart)"]
        Voice["VoiceAgentSimulator (Cascade vs Realtime)"]
    end
    ASI --> RT --> Ragas --> Judge --> Can
```

---

## 6. 真实代码落点

- `agent_forge/security.py`：`OWASP_AGENTIC_2026`
- `agent_forge/redteam.py`：`RedTeamSuite.run_all()`、`demo_redteam_report()`
- `agent_forge/evals.py`：`RagasMetrics`、`LLMJudge`、`CanaryEvaluator`、`demo_eval_v3_report()`
- `agent_forge/multimodal.py`：`MultimodalDocumentParser`、`VoiceAgentSimulator`、`demo_multimodal_report()`

---

## 7. 动手实验与验收

```powershell
python3 -m agent_forge --redteam --json
python3 -m agent_forge --eval-v3 --json
python3 -m agent_forge --multimodal --json
python3 labs/v3_04_redteam_eval_frameworks.py
python3 -W error::ResourceWarning -m unittest tests.test_v3_eval_frameworks -v
```

---

## 8. 常见误区与生产边界

1. **误区**：用同一家弱模型做 LLM-as-Judge 却不做人工抽检校准 → **反例**：Judge 偏好长文本/空洞客套话，久而久之把模型越训越啰嗦。
2. **诚实边界**：`RagasMetrics` 与 `LLMJudge` 在本仓库为离线确定性实现，`VoiceAgentSimulator` 为状态机与延迟拆解教学模型（不含真实音频流编解码）。

---

## 9. 面试高频考点

1. **Q：非确定性 Agent 系统怎么搭自动化评估与 CI 门禁？**
   - **答题要点**：三层金字塔——① 确定性单测（Schema/护栏/工具路由/沙箱拦截）；② **Trajectory + Outcome + Ragas** 离线 Golden 数据集回归；③ **LLM-as-Judge（分维度打分 + 正反互换消除位置偏置 + 人工抽检一致率校准）** + 线上 **Canary 灰度**。
2. **Q：多模态 PDF（含复杂跨页表格和折线图）做 RAG 效果差怎么优化？**
   - **答题要点**：按版面元素（Layout-Aware）切片，表格独立成块并注入表头与上下文标题；图表通过 VLM 生成结构化摘要用于向量检索，同时在元数据保留原图/原表索引供最终展示或二次精确阅读。

---

## 10. 参考与链接引用

- `[R-1]` OWASP Top 10 for Agentic Applications & Ragas / DeepEval / Promptfoo Docs（核心指标与防线已内嵌正文）

---

## 工程深化：端到端延迟预算拆解与 `pass@k` vs `pass^k` 评估

### 1. 端到端延迟预算拆解

- **实时 Voice Agent（目标 `< 500–800ms` 口到耳）**：`VAD 断句（150–250ms）+ 流式 ASR 尾延迟（80–120ms）+ 轻量 LLM TTFT（150–250ms，严禁使用 Thinking 模型）+ 流式 TTS 首包（80–120ms）≈ 460–740ms`。关键优化是句末短语抢先送 TTS 实现边生成边播报。
- **Multi-step Text Agent**：总耗时 `≈ Σ(TTFT + 输出 Token / TPOT + 工具 RTT)`。优化抓手：独立工具并发执行、最大化 Prompt Cache 命中、常规步骤路由 Fast 模型，并通过 AG-UI 流式推送中间步骤降低用户主观等待感知。

### 2. 非确定性评估：`pass@k` vs `pass^k`（τ-bench）

对存在随机性的多轮 Agent，单次平均成功率会掩盖“偶尔蒙对”与“稳定可用”的鸿沟：

- **`pass@k = 1 - (1 - p)^k`**：衡量**能力上限**（k 次尝试至少成功 1 次），适合有自动化单测兜底、可安全重试的 Coding Agent。
- **`pass^k = p^k`**：衡量**生产一致性**（连续 k 次全部成功），适合不可逆的客服退款、下单或合规审批。

以单次成功率 `p = 0.8` 为例：`pass@5 = 99.97%`，但 **`pass^5 = 0.8^5 = 32.8%`**（连续服务 5 次全不出错的概率不到 1/3）。生产上线门禁必须跟踪 `pass^k`，并通过低温采样、确定性 Workflow 固化关键状态转移与工具前硬校验将单步可靠性推高至 95%+。
