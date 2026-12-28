# V2 · Agentic RAG 自纠错、增量索引与可演化记忆（M2）

> **模块归属**：模块三（L07–L10 进阶） ｜ **架构里程碑**：M2（企业级数据与认知记忆中枢）
> **核心代码**：`agent_forge/rag.py`、`agent_forge/memory.py`
> **实验脚本**：`labs/v3_02_agentic_rag_memory.py` ｜ **CLI**：`--agentic-rag` / `--memory-evolve`

---

## 0. 思考题

1. 业务语料每小时甚至实时更新时，为什么不能全量重建向量索引？主索引 + 热缓冲 + 墓碑标记 + 后台合并怎么配合？
2. 用户用口语提问导致首次召回偏题，或者问了知识库里根本没有的内容，Agentic RAG 如何通过改写、相关性打分和主动拒答防止胡编？
3. 向量检索和精排（Rerank）各管哪一段？为什么只靠向量 Top-K 经常漏掉专有名词或塞进同一篇文档的重复段落？
4. 长期记忆里昨天和今天的实体事实冲突了，为什么不能直接 `UPDATE/DELETE` 覆盖？时序冲突链、TTL 过期和失败教训回流怎么设计？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 增量分层索引：Base 主索引 + Delta 热缓冲 + Tombstone 墓碑 + 后台 Compact | `rag.IncrementalIndexer` |
| K2 | Cross-Encoder 精排思想（词项覆盖 + 短语精确命中 + 时效 + 去重惩罚） | `rag.CrossEncoderReranker` |
| K3 | Agentic RAG 闭环：Query 改写 → 混合检索 → 相关性 Grading → 自纠错重试或拒答 | `rag.AgenticRAG` |
| K4 | 实体属性冲突消解与 `superseded_by` 时序链（对标 Zep / Graphiti） | `memory.EvolvingMemory` |
| K5 | TTL 生命周期遗忘清理与 Reflexion 失败教训回流（对标 Mem0 / Letta） | `memory.EvolvingMemory` |

---

## 2. 核心概念术语表

| 术语 | 精确定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| **Agentic RAG** | 把检索做成带“规划-评估-改写-重检/拒答”的闭环智能体，而非单次静态流水线 | 反例：一问一答直接把 Top-K 塞进 Prompt，哪怕全不相关也硬编答案 | `rag.AgenticRAG` |
| **增量分层索引** | 主索引只读 + 增量变更进热缓冲与墓碑集 + 查询双路归并 + 定期异步 Compact | 反例：每增删 1 篇文档就全量重建百万向量 HNSW 索引 | `rag.IncrementalIndexer` |
| **Rerank (精排)** | 对粗排 Top-N 候选做 Query 与文档的细粒度交叉打分，解决召回率与准确率冲突 | 反例：只靠向量相似度 Top-K，专有名词经常漏排 | `rag.CrossEncoderReranker` |
| **冲突时序链** | 同一实体属性更新时不直接物理覆盖，而是标记旧记录 `superseded_by=new_id` | 反例：直接 `DELETE/UPDATE` 丢掉历史状态演变，无法审计回溯 | `memory.EvolvingMemory.upsert_fact` |
| **Reflexion 闭环** | 运行失败或评审打回后提炼结构化教训写入存储，下次同场景自动召回注入 | 反例：每次都在同一个坑里重复报错 | `memory.EvolvingMemory.record_lesson` |

---

## 3. 深入原理

### 3.1 增量索引如何支撑实时/小时级语料更新
> **【R-1｜生产 RAG 索引工程】** 向量索引（尤其是 HNSW）删除和全量重建代价极高。工业界普遍采用 **LSM-Tree 思路的分层索引**：

1. **主索引（`base_chunks`）**：承载存量历史语料，稳定只读；
2. **热缓冲（`delta_chunks`）**：新写入/更新文档直接进增量缓冲并局部 upsert 到向量库；
3. **墓碑标记（`tombstones`）**：逻辑删除只记录 chunk ID，检索时过滤掉墓碑集即可实现毫秒级下线；
4. **后台合并（`compact()`）**：在低峰期合并 `base - tombstones + delta`，重建稀疏/稠密快照。

### 3.2 Agentic RAG 的「Query 改写 + Grading + 主动拒答」
当用户用口语提问 `"金价波动怎么写才不踩红线"` 时：
- **第 1 轮**：直接用原句检索，`CrossEncoderReranker` 评分发现未达阈值 `min_relevance=0.45`（因为口语里的 `"怎么写"` 稀释了核心匹配）；
- **第 2 轮（自纠错改写）**：`rewrite_query()` 将口语词消噪，扩展领域术语 `"XAUUSD 黄金 贵金属 合规红线 风险标记"`，命中热增量片段 `kb-delta-001` 与合规库，`grade_relevance()` 通过；
- **主动拒答（Abstention）**：对于 `"量子力学超导材料合成温度"` 等领域外查询，连续 3 轮评分均低于阈值，系统返回 `status="abstained"`，从根源阻断幻觉编造。

### 3.3 可演化记忆：对标 Mem0 / Zep / Letta
- **冲突消解**：`upsert_fact("XAUUSD", "volatility_regime", "振幅抬升")` 检测到旧事实 `"低波动"` 处于 active 状态，自动将其 `superseded_by` 指向新记录 ID；`get_active_facts()` 只返回最新未过期事实，`fact_history()` 可追溯完整时间线。
- **遗忘机制**：每条事实带 `expires_at`（TTL），`prune_expired()` 定期清理临时上下文，防止记忆库无限膨胀与过期污染。
- **Reflexion 经验回流**：`record_lesson()` 记录失败原因与改进准则，后续任务通过 `recall_lessons()` 提前注入警示。

---

## 4. 流程图（Agentic RAG 自纠错与记忆生命周期）

```mermaid
flowchart TD
    Q["用户查询 Query"] --> R1["混合检索(Base + Delta - Tombstones)"]
    R1 --> RR["CrossEncoderReranker 精排"]
    RR --> GR{"相关性 Grading >= 阈值?"}
    GR -- "通过" --> ANS["拼装带引用上下文并回答"]
    GR -- "未通过且 attempts < 3" --> RW["Query 改写/领域同义扩展"]
    RW --> R1
    GR -- "3 轮均未通过" --> ABS["主动拒答(Abstained)防幻觉"]
```

---

## 5. 分层架构图

```mermaid
flowchart LR
    subgraph RAG["Agentic RAG 闭环"]
        Inc["IncrementalIndexer (Base/Delta/Tombstone)"]
        Re["CrossEncoderReranker"]
        Ag["AgenticRAG (Rewrite/Grade/Abstain)"]
        Inc --> Re --> Ag
    end
    subgraph Mem["可演化记忆 (SQLite)"]
        Facts["memory_facts (superseded_by + TTL)"]
        Refl["reflexion_lessons (失败经验回流)"]
    end
```

---

## 6. 真实代码落点

- `agent_forge/rag.py`：`CrossEncoderReranker`、`IncrementalIndexer`、`AgenticRAG`、`demo_agentic_rag_report()`
- `agent_forge/memory.py`：`EvolvingMemory.upsert_fact()`、`get_active_facts()`、`fact_history()`、`prune_expired()`、`record_lesson()`、`recall_lessons()`

---

## 7. 动手实验与验收

```powershell
python3 -m agent_forge --agentic-rag --json
python3 -m agent_forge --memory-evolve --json
python3 labs/v3_02_agentic_rag_memory.py
python3 -W error::ResourceWarning -m unittest tests.test_v3_protocols_rag -v
```

---

## 8. 常见误区与生产边界

1. **误区**：Query 改写直接把原句和 10 个同义词全拼在一起 → **反例**：会严重拉低核心词的命中密度与排序打分；应当去掉口语废话，只保留高信息密度的领域词。
2. **诚实边界**：本模块 `CrossEncoderReranker` 为纯标准库确定性特征评分，生产应接入真实交叉编码模型（如 `bge-reranker-v2-m3`）并配合忠实度（Faithfulness）校验。

---

## 9. 面试高频考点

1. **Q：语料每小时甚至每分钟都在更新，向量检索怎么做到低延迟生效？**
   - **答题要点**：Flink-CDC 捕获变更 → 小批量流式写入 Delta 热层（内存/小分片 HNSW）+ 逻辑删除走 Tombstone 过滤 → 检索双路 Merge → 低峰期后台 Compact；不触碰全量重建。
2. **Q：召回率（Recall）和准确率（Precision）冲突怎么调优？**
   - **答题要点**：粗排阶段用 **BM25 + Dense Vector 多路召回 + RRF 融合** 保高召回（扩大候选池如 Top-50），精排阶段引入 **Cross-Encoder Rerank** 对 Query-Doc 进行深度注意力交互打分截取 Top-5，再加单文档上限去重（MMR）防信息冗余。
3. **Q：长期记忆越来越脏、出现新旧事实打架怎么办？**
   - **答题要点**：① 结构化实体抽取而非整段对话直接向量化；② 同 `(entity, attr)` 写入做冲突检测并建 `superseded_by` 时序链（类似 Zep Graphiti）；③ 引入 TTL 衰减与访问热度淘汰（类似 Mem0/OS 分层记忆）。

---

## 10. 参考与链接引用

- `[R-1]` Mem0 / Zep / Letta (MemGPT) 记忆架构文档与 HF Agentic RAG Unit 3（核心原理已内嵌正文）

---

## 工程深化：Long Context（1M+）vs 传统 RAG vs Agentic RAG 决策边界

百万上下文窗口 + Prompt Caching 改变了知识接入的经济性，但并未消灭检索系统：

| 方案 | 决策阈值与适用条件 | 优势 | 局限 |
|---|---|---|---|
| **Long Context + Prompt Cache** | 语料 `< 300K–500K` Token、更新频率低、高频复用（单份尽调合同、固定手册、单个中型代码库） | 零切块丢失、保留全局跨页引用与完整表格，命中 Cache 后输入降价 75–90% | 超大语料成本与 TTFT 不可控、难做细粒度行级 RBAC |
| **传统混合 RAG** | 百万级动态文档、严格租户/行级 ACL、低延迟刚性 SLA | 成本与延迟恒定、权限过滤精准 | 固定单轮 Top-K 易漏跨文档推理 |
| **Agentic RAG** | 复杂多跳研究、代码仓探索、需要按需 `grep`/检索/精读与主动拒答 | 召回自纠错、证据链完整 | 多轮步数增加延迟与 Token，需配预算护栏 |
