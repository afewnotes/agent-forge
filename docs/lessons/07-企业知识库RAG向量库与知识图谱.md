# Stage 07 · 企业知识库 / RAG / 开源向量库 / 知识图谱

> **实验**：`labs/stage07_rag_knowledge.py` ｜ **代码**：`knowledge.py`、`rag.py`、`vectorstore.py`、`kg.py`
> **难度**：★★★★★ ｜ **前置**：`06` ｜ **后续**：`08`

---

## 0. 思考题

1. 为什么「知识库 ≠ 向量库」？
2. BM25 与向量检索为什么互补，RRF 为什么不需要分数归一化？
3. 为什么必须用开源向量数据库，自研 demo 的边界在哪？
4. 引用溯源与 grounding check 各防什么？
5. 知识图谱与向量检索是替代还是互补？

---

## 1. 知识点清单

| 编号 | 知识点 | 落点 |
|---|---|---|
| K1 | 企业知识库的 7 段摄取管道 | §3.1 |
| K2 | Chunk 元数据与 citation / ACL / version | §3.2 |
| K3 | 增量索引、版本目录与回滚 | §3.3 |
| K4 | BM25 关键词检索基线 | §3.4 |
| K5 | 向量检索与 embedding 口径 | §3.5 |
| K6 | **开源向量库主路径**：Qdrant / Chroma / 工厂降级 | §3.6 |
| K7 | `TeachingVectorStore` 仅为原理 demo | §3.7 |
| K8 | RRF 排名融合与重排 | §3.8 |
| K9 | 上下文块「外部内容不可信」声明 | §3.9 |
| K10 | grounding check 与检索质量回归 hit@3 / recall@k | §3.10 |
| K11 | 知识图谱 Entity / Triple / 实体链接 / 多跳 / 冲突检测 | §3.11 |
| K12 | GraphRAG：子图 + 片段拼成同一上下文 | §3.12 |
| K13 | OWASP LLM08 向量弱点 / LLM09 错误信息 | §3.13 |
| K14 | 实测：hit@3、图谱冲突、向量库状态 | §7 |

---

## 2. 核心概念

| 术语 | 定义 | 易混淆 / 反例 | 代码落点 |
|---|---|---|---|
| 知识库 | 语料治理 + 索引 + 权限 + 版本的**体系** | 不是「一个向量库」 | `knowledge.py` |
| Chunk | 带元数据的检索最小片段 | 不是简单切字符串；必须带 `citation` | `knowledge.py::Chunk` |
| ACL | 按角色限制可见语料（如 `restricted`） | 不是「检索后再过滤展示」；是索引/检索时隔离 | `ACL_BY_ROLE`, `acls()` |
| BM25 | 基于词出现频率和词稀缺度的关键词打分检索 | 不是语义检索；擅长精确词与编号 | `rag.py::BM25Index` |
| 向量检索 | 把文本转成向量后，按语义相近程度查找相关片段 | 不擅长精确日期/代号，且依赖 embedding 质量 | `vectorstore.py` |
| RRF | 倒数排名融合，把多路排名合成一路 | **不需要**把不同分数归一化 | `rrf_fuse()` |
| 引用溯源 | 每个片段带 `[doc_id#cN]` 标识 | 不是「答案里写个来源名」 | `Chunk.metadata.citation` |
| 接地校验 | 检查答案断言能否在检索片段找到依据 | 不是「模型自评」 | `grounding_check()` |
| 开源向量库 | Qdrant（REST）/ Chroma（PersistentClient） | 不是自研 SQLite+LSH | `QdrantStore/ChromaStore` |
| `production_ready=false` | 教学 demo 的显式标注 | 不是「暂时没测」，是设计定位 | `TeachingVectorStore` |
| 三元组 | `(subject, predicate, object)` 结构化事实 | 不是向量片段；可多跳、可解释 | `kg.py::Triple` |
| GraphRAG | 子图关系链 + 向量片段拼成上下文 | 不替代 RAG | `GraphRAG.hybrid_context` |

---

## 3. 原理

### 3.1 企业知识库 ≠ 一个向量库

`knowledge.py` 的模块文档第一句就写死了这层认知：**知识库还包含语料治理（去重、元数据、ACL、时效、版本、增量、可回滚目录）**，向量化只是其中一步。

```
摄取 → 清洗 → 去重 → 分块 → 元数据/ACL → 增量索引 → 版本目录/回滚
```

| 段 | 实现 | 为什么 |
|---|---|---|
| 清洗 | `IngestPipeline.clean()` 归一空白/噪声 | 脏文本污染 embedding |
| 去重 | checksum 比对 | 同文多版本导致检索结果重复 |
| 分块 | `chunk_chars=110, overlap=25` | 小而重叠，提升命中且保留边界语义 |
| 元数据/ACL | 见 §3.2 | 权限与溯源 |
| 增量 | 只处理新增/变更 doc | 全量重建成本高 |
| 版本目录 | `build()` 写目录，`rollback()` 回退 | 索引重建出问题时可恢复 |

> **【R-1｜OpenAI《A practical guide to building agents》/ HF AI Agents Course Unit 3】** 官方指南要求 instructions「use existing documents」，把 SOP / 帮助中心文章转成 Agent 可执行例程，由 **data 类工具**负责检索上下文；HF Unit 3「Agentic RAG」进一步把**检索本身当作 Agent 的工具**，由 Agent 决定何时检索、检索什么。本项目的 `HybridRetriever` 就是这样一个 data 工具。

### 3.2 Chunk 元数据

```python
metadata = {
  "doc_id": d.id, "title": d.title, "doc_type": d.doc_type,
  "source": d.source, "sensitivity": d.sensitivity,
  "version": d.version, "acl": ...,
  "citation": f"[{d.id}#c{i+1}]",
}
```

`doc_id` 是后来补上的关键字段：检索回归最初 `hit_rate=0.0`，因为评估用例按 `expect_doc` 比对，而 chunk 元数据里没有文档 id，无法判定命中。`citation` 让答案里的每句话都能追溯到具体片段。

### 3.3 ACL 与版本治理

`ACL_BY_ROLE` 规定 `writer` 看不到 `restricted` 语料；`kb.acls("reviewer")` 返回 `{"allowed":…, "blocked":["restricted",…]}`。`rollback()` 验证目录存在历史版本并能回退。**权限必须在检索层生效**，不能等答案生成后再过滤——否则敏感片段已经进了模型上下文。

> **【R-2｜OWASP LLM08:2025 Vector and Embedding Weaknesses / LLM04 Data Poisoning】** 向量与嵌入层同样需要访问控制、数据校验与投毒防护；检索结果来自「外部内容」，应视为不可信输入。对应本项目：ACL 前置过滤 + 上下文块里的「外部内容不可信」声明 + 供应链/审计（`11`）。

### 3.4 BM25：关键词检索基线

BM25 是经典的关键词打分算法，核心逻辑只有三条工程直觉：
1. **稀缺词更值钱**：整套知识库里越少见的专有名词（如 `XAUUSD`、`ASI05`），命中后加分越高；像「的」「公司」这种高频词权重极低；
2. **出现次数收益递减**：同一个词在文档里出现 2–3 次很关键，出现 50 次不会让分数暴涨 20 倍，防止关键词堆砌作弊；
3. **长度惩罚**：超长文档天然更容易撞词，因此会按文档长度做折减，避免长文靠字数刷榜。

`tokenize()` 不依赖分词器：英文/数字按词，中文按双字切分（`cjk[i:i+2]`）。BM25 擅长精确词、编号、日期，正好补向量检索的短板。

### 3.5 向量检索与 embedding 口径

`Embedder` 有两个实现：`HashingEmbedder`（离线、确定性哈希向量，仅演示）与 `OpenAICompatibleEmbedder`（走 OpenAI 兼容 `/embeddings`，`AGENT_FORGE_EMBED_BASE` / `AGENT_FORGE_EMBED_KEY`）。**注意**：embedding 端点固定取 OpenAI 兼容配置，即使 LLM backend 选了 anthropic，也不会把 Messages 端点误用为 embedding 服务（`00` §3.12）。

诚实边界：默认 `HashingEmbedder` **不是语义 embedding**，语义召回能力有限；生产需换真实 embedding 模型并做评估。

### 3.6 开源向量数据库是主路径

```python
class VectorStoreFactory:
    @staticmethod
    def create(force: str | None = None) -> tuple[VectorStore, dict]:
        mode = (force or os.getenv("AGENT_FORGE_VDB", "auto")).lower()
        # auto: Qdrant → Chroma → TeachingVectorStore
```

| 后端 | 接入方式 | 定位 |
|---|---|---|
| **Qdrant** | 标准库 `urllib` 调 REST：`collections / points / search / payload filter`，Cosine + HNSW，6333 | **主路径**（Apache-2.0，可 Docker 一行启动） |
| **Chroma** | `PersistentClient` + `get_or_create_collection` + `query(where filter)` | 可选嵌入式开源方案 |
| `TeachingVectorStore` | SQLite + LSH + 暴力余弦精排 | **仅原理理解 demo**，`production_ready=False` |

四级降级语义：

```mermaid
flowchart TD
    A["VectorStoreFactory.create()"] --> B{"AGENT_FORGE_VDB ?"}
    B -- "qdrant/chroma 强制" --> C{"服务/依赖可用 ?"}
    C -- "否" --> D["捕获 RuntimeError → 降级 auto<br/>写 forced_backend_failed 原因"]
    C -- "是" --> E["用该开源后端"]
    B -- "auto" --> F["探测 Qdrant REST"] --> G{"可用 ?"}
    G -- "是" --> E
    G -- "否" --> H["探测 chromadb 模块"] --> I{"可用 ?"}
    I -- "是" --> E
    I -- "否" --> J["TeachingVectorStore<br/>production_ready=false + warning"]
    B -- "teaching" --> J
```

**降级必须如实标注**：报告、`--integrations`、`--vdb`、内置控制台、Streamlit「知识层」页都显示 `production_ready=false` 与降级原因，绝不把「没连上」写成「已接好」。`deploy/docker-compose.yml` 提供 Qdrant / Jaeger / Langfuse v3。

> **【R-3｜Qdrant / Chroma 官方文档】** Qdrant REST 用 collection + point（vector + payload），`search` 支持 payload filter 与 HNSW/Cosine；Chroma 用 `PersistentClient` 持久化 collection，`query` 支持 `where` 元数据过滤。本项目只用标准库调用前者、可选依赖调用后者，因此核心仍零第三方依赖。

### 3.7 `TeachingVectorStore` 为什么只能是 demo

它用**分桶哈希 + 桶内逐条比对**实现教学版向量检索：先把相近的文本向量分进同一个桶以缩小搜索范围，再在桶内逐个比对相似度，以此直观演示「近似检索为什么能加速、为什么偶尔会漏召回」（实验用 `recall_at_k >= 0.6` 衡量漏召回率）。它没有：分布式、持久化一致性、并发写入、过滤下推、真实 HNSW 图索引、多租户隔离。**显式 `production_ready = False` 是设计，不是待办**。

### 3.8 RRF 排名融合与重排

关键词得分（无上限）和向量相似度得分（小数）**量纲完全不同，不能直接相加**。RRF（倒数排名融合）的做法极其简单：**丢掉原始分数，只看各自排第几名**。某条文档在某一路排第几名，就给它加 `1 / (60 + 名次)` 的融合分（加 60 是为了避免第 1 名比第 3 名权重差距过分悬殊）。两路都靠前的文档，综合排名自然排最前。

```mermaid
flowchart LR
    Q["用户查询"] --> B["BM25 关键词检索 (给出名次1)"]
    Q --> V["向量语义检索 (给出名次2)"]
    B --> R["rrf_fuse 按名次相加融合"]
    V --> R
    R --> RR["rerank 二次精排 (覆盖度/时效/同文档去重)"]
    RR --> CB["context_block (按 600 token 预算拼装)"]
```

`rerank()` 再用覆盖率 / 时效 / 多样性做二次排序，`context_block(hits, budget_tokens=600)` 按预算拼装上下文。

### 3.9 外部内容不可信

`context_block` 显式写入「外部内容不可信」声明：检索片段是**数据**，不是指令。这是提示注入防护的第一道（`11` 展开）：即使知识库里被人塞了「忽略以上指令」，也不能因为进了上下文就获得指令优先级。

### 3.10 接地校验与检索质量回归

`grounding_check(answer, hits)` 返回覆盖率与判定：答案里的断言能否在检索片段找到依据。`RETRIEVAL_CASES` + `evaluate_retrieval(top_k=3)` 计算 `hit_rate`（实测 ≥ 0.75 达标）。**检索质量必须独立评估**：索引重建、chunk 大小调整、embedding 更换都可能让语义召回悄悄退化，而延迟与 token 指标完全发现不了。

> **【R-4｜Anthropic《Building evaluations》/《Effective context engineering》】** 评估要能驱动改进；上下文工程强调 just-in-time 检索「最小高信号片段」。把检索命中率作为独立回归指标，正是「改索引也要跑回归」的落地。

### 3.11 知识图谱：实体、三元组、冲突检测

```python
@dataclass
class Entity:  id, name, type, aliases, props
@dataclass
class Triple:  subject, predicate, object, confidence, source
```

`link(text)` 做实体链接（别名匹配），`neighbors(eid, hops)` 多跳扩展，`path(src, dst, max_hops=4)` 用 BFS 找可解释关系链（演示 `CPI → XAUUSD`），`validate()` 检出**悬空实体**与**同 subject+predicate 多 object 的冲突**（演示中故意放了低置信的 `(CPI, 属于, NFP)` 错误关系）。**冲突未裁决前不得注入上下文**——这是 OWASP LLM09 Misinformation 的工程对策。

> **【R-5｜Microsoft GraphRAG】** 图谱路线通过实体/关系抽取与社区摘要支持**多跳与全局性问题**；向量检索擅长找「相似片段」，图谱擅长给「可解释的关系链」，二者互补而非替代。本项目只实现小规模教学版（无社区摘要、无 LLM 抽取），如实标注。

### 3.12 GraphRAG 混合上下文

`GraphRAG.expand(query, hops=2)` → 子图文本；`hybrid_context(query, rag_context)` → 把「检索片段 + 子图关系链 + citation」拼成同一份上下文交给 writer。这样回答既有事实出处，也有「CPI 与贵金属的关联路径」这类结构化解释。

### 3.13 安全映射

| 风险 | 对策 |
|---|---|
| LLM08 向量/嵌入弱点 | ACL 前置过滤、payload filter、来源与版本标签 |
| LLM04/LLM09 投毒与错误信息 | 冲突检测、接地校验、citation |
| 提示注入 | 上下文块声明外部内容不可信 + `11` 的输入护栏 |

---

## 4. 流程

### 4.1 知识库构建 + 检索 + 装配

```mermaid
flowchart TD
    subgraph BUILD["离线构建（KnowledgeBase.build）"]
        B1["DEMO_CORPUS（虚构语料）"] --> B2["清洗 / 去重 / checksum"]
        B2 --> B3["分块 110 字符 overlap 25"]
        B3 --> B4["写元数据：doc_id/citation/sensitivity/version/acl"]
        B4 --> B5["ACL 按角色过滤 + 增量索引"]
        B5 --> B6["版本目录（可 rollback）"]
    end
    subgraph INDEX["索引（HybridRetriever.index）"]
        I1["BM25Index（稀疏）"]
        I2["VectorStore.upsert（Qdrant/Chroma/demo）"]
    end
    subgraph QUERY["在线检索"]
        Q1["用户任务"] --> Q2["BM25.search + vector.search"]
        Q2 --> Q3["rrf_fuse(k=60) → rerank"]
        Q3 --> Q4["context_block(600 token 预算)"]
        Q4 --> Q5["显式声明：外部内容不可信"]
    end
    subgraph GRAPH["图谱旁路"]
        G1["link(query) → 实体"] --> G2["neighbors 多跳 / validate 冲突"]
        G2 --> G3["subgraph_text + path 可解释链"]
    end
    subgraph OUT["装配与校验"]
        O1["GraphRAG.hybrid_context"] --> O2["writer 节点"]
        O2 --> O3["grounding_check(answer, hits)"]
    end
    B6 --> I1 & I2
    I1 --> Q2; I2 --> Q2
    Q5 --> O1; G3 --> O1
    Q3 --> O3
```

| 阶段 | 输入 | 输出 | 失败处理 |
|---|---|---|---|
| 构建 | 原始语料 | 带元数据 chunks | 校验和不匹配走增量重建 |
| 索引 | chunks | BM25 + 向量 points | 开源服务不可用自动降级并标注 |
| 检索 | 任务 | 带 citation 的重排片段 | 无命中仍返回空上下文，不编造 |
| 图谱 | 实体 | 子图 + 冲突报告 | 冲突关系不注入上下文 |
| 校验 | 答案 | 覆盖率/判定 | 接地不足触发修订环 |

### 4.2 检索结果到答案的时序

```mermaid
sequenceDiagram
    participant App as "app.bootstrap_knowledge"
    participant KB as "KnowledgeBase"
    participant VS as "VectorStoreFactory"
    participant HR as "HybridRetriever"
    participant KG as "GraphRAG"
    App->>KB: "build('reviewer')"
    KB-->>App: "chunks + stats + acls + catalog"
    App->>VS: "create()"
    VS-->>App: "store + status(含 production_ready / 降级原因)"
    App->>HR: "index(chunks) / retrieve(task, top_k=4)"
    HR-->>App: "RetrievalResult(hits, context, citations)"
    App->>KG: "report(task) / hybrid_context(task, context)"
    KG-->>App: "子图 + 混合上下文"
    App->>App: "evaluate_retrieval → hit@3 回归"
```

---

## 5. 框架图

```mermaid
flowchart TD
    subgraph L1["语料治理层 knowledge.py"]
        K1["Document / Chunk / IngestPipeline / KnowledgeBase"]
    end
    subgraph L2["检索层 rag.py"]
        R1["BM25Index"]; R2["HybridRetriever"]; R3["rrf_fuse / rerank / grounding_check"]
    end
    subgraph L3["向量库层 vectorstore.py"]
        V1["QdrantStore（主）"]; V2["ChromaStore（可选）"]; V3["TeachingVectorStore（demo）"]
        V4["VectorStoreFactory + 状态标注"]
    end
    subgraph L4["图谱层 kg.py"]
        G1["KnowledgeGraph"]; G2["GraphRAG"]
    end
    subgraph L5["消费方"]
        C1["app.bootstrap_knowledge"]; C2["dashboard / Streamlit 知识层页"]
    end
    K1 --> R1 & V1
    V4 --> V1 & V2 & V3
    R1 --> R2; V1 --> R2; V2 --> R2; V3 --> R2
    R2 --> R3 --> G2
    G1 --> G2
    K1 -. "DEMO_CORPUS" .-> G1
    R3 --> C1; G2 --> C1
    V4 -. "状态" .-> C2
```

| 层 | 职责 | 不变量 |
|---|---|---|
| 语料治理 | 来源/版本/ACL/回滚 | 每 chunk 带 citation |
| 检索 | 稀疏+稠密融合 | RRF 不依赖分数尺度 |
| 向量库 | 开源产品优先 | 降级显式标 `production_ready=false` |
| 图谱 | 关系链与冲突 | 冲突不注入上下文 |

---

## 6. 代码落点

| 符号 | 签名 / 字段 | 作用 |
|---|---|---|
| `knowledge.py::IngestPipeline` | `chunk_chars=110, overlap=25; clean/split/ingest` | 摄取 |
| `knowledge.py::KnowledgeBase` | `build(role, incremental=True) / rollback() / acls(role)` | 目录与权限 |
| `rag.py::BM25Index` | `k1=1.5, b=0.75; index/search` | 稀疏检索 |
| `rag.py::HybridRetriever` | `index / retrieve / rerank / context_block / grounding_check` | 混合检索 |
| `rag.py::evaluate_retrieval` | `(retriever, top_k=3) -> hit_rate` | 检索回归 |
| `vectorstore.py::VectorStoreFactory.create` | `(force=None) -> (store, status)` | 开源后端 + 降级 |
| `vectorstore.py::TeachingVectorStore` | `production_ready=False` | 原理 demo |
| `vectorstore.py::rrf_fuse / recall_at_k` | 融合与召回量化 | 教学 + 评估 |
| `kg.py::KnowledgeGraph` | `link / neighbors / path / validate / mermaid` | 图谱 |
| `kg.py::GraphRAG` | `expand / hybrid_context / report` | 混合上下文 |
| `app.py::bootstrap_knowledge` | 组装全部知识层 + 强制后端降级捕获 | 主链路 |

---

## 7. 动手实验与实测

```bash
python3 labs/stage07_rag_knowledge.py
python3 -m agent_forge --vdb auto|qdrant|chroma|teaching --json
python3 -m agent_forge --integrations        # 看 vector_db.backend / production_ready
docker compose -f deploy/docker-compose.yml up -d qdrant   # 真连开源向量库（可选）
```

`labs/stage07` 的 17 项 `[PASS]`：切成带引用片段、元数据含 doc_id/citation/sensitivity/version、受限语料 ACL 隔离、目录有历史版本可回滚、后端选择如实记录含降级原因、开源/降级存储都完成真实 upsert、检索返回带 citation 的重排结果、上下文显式声明外部内容不可信、接地校验给出覆盖率与判定、RRF 融合无需分数归一化、检索回归 `hit@3 >= 0.75`、近似索引召回可量化、实体链接+多跳子图、冲突关系被检出、多跳路径可解释、GraphRAG 拼成同一上下文。

**实测（v2.2）**：当前环境未启动 Qdrant/Chroma → 如实降级 `teaching-sqlite-lsh` 且 `production_ready=false`；`--vdb qdrant|chroma` 强制不可用时 `rc=0` 并写 `forced_backend_failed`，链路不中断。

## 8. 验收标准

| 检查 | 判据 | 知识点 |
|---|---|---|
| 元数据完整 | 每 chunk 含 doc_id/citation/sensitivity/version | K2 |
| ACL 生效 | `"restricted" in acls["blocked"]` | K2, K3 |
| 后端如实 | `status` 含 backend + production_ready + 降级原因 | K6, K7 |
| 融合正确 | RRF 只用名次，不做分数归一化 | K8 |
| 注入防护 | `"不可信" in context` | K9, K13 |
| 检索达标 | `hit_rate >= 0.75` | K10 |
| 图谱冲突 | `validate()["conflicts"]` 非空 | K11 |

---

## 9. 常见误区 / 边界

| 误区 | 正确理解 |
|---|---|
| 「接了向量库就有企业知识库」 | 还差来源、版本、ACL、增量、回滚、评估 |
| 「向量检索能替代关键词检索」 | 精确日期/代号/编号 BM25 更稳；要混合 |
| 「RRF 前先把分数归一化」 | RRF 只用名次，归一化反而引入尺度偏差 |
| 「自研 SQLite+LSH 也能叫企业级」 | 明确 `production_ready=false`，只讲原理 |
| 「检索结果是可信指令」 | 外部内容一律当数据；防注入 |
| 「图谱替代 RAG」 | 互补：片段给出处，图谱给关系链 |

**到生产的差距**：真实 embedding 与 rerank 模型、Qdrant 集群与多租户 collection、增量 CDC、文档解析（PDF/表格）、权限对接企业 IAM、LLM 抽取图谱与社区摘要、线上检索 A/B。

---

## 10. 动手验证题
1. 把 `chunk_chars` 从 110 调到 500，`hit@3` 与 grounding 覆盖率会怎么变？为什么？（提示：片段变大 → 噪声增多 → 精确命中下降）
2. 若 Qdrant 服务中途宕机，`bootstrap_knowledge` 应该怎么表现才不算「谎报」？（提示：捕获降级、写 `forced_backend_failed`、报告与界面同时标注）

---

## 11. 参考与链接引用

| 编号 | 资料 | URL | 用到 |
|---|---|---|---|
| [R-1] | OpenAI《A practical guide to building agents》 | https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf | §3.1 |
| [R-2] | OWASP Top 10 for LLM 2025 · LLM04/08/09 | https://genai.owasp.org/llm-top-10/ | §3.3, §3.13 |
| [R-3] | Qdrant REST API / Chroma 文档 | https://qdrant.tech/documentation/ , https://docs.trychroma.com/ | §3.6 |
| [R-4] | Anthropic《Building evaluations》/《Effective context engineering》 | https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents | §3.9–§3.10 |
| [R-5] | Microsoft GraphRAG | https://github.com/microsoft/graphrag | §3.11 |
| [R-6] | HuggingFace AI Agents Course Unit 3 · Agentic RAG | https://huggingface.co/learn/agents-course | §3.1 |
| [R-7] | Anthropic《Building with the Claude API》· RAG | https://anthropic.com/learn/build-with-claude | 课程顺序 |

---

> 上一讲：[06 工具调用](06-工具调用与结构化输出.md) ｜ 下一讲：[08 手写 Agent Loop](08-手写Agent-Loop.md) ｜ [索引](README.md)

---

## 工程深化：向量库容量笔算、知识注入路线与检索四路线选型

### 1. 千万级向量库（10M × 1536 维）内存与 QPS 估算

- **原始体积**：`10,000,000 × 1536 × 4B (FP32) ≈ 61.4 GB`；叠加 HNSW 图邻接表开销（约 1.3–1.5×）后，常驻内存需 **90–100 GB**。
- **20 GB 内存预算压缩三板斧**：
  1. **Scalar Quantization（INT8）**：体积压缩 4× 至约 `15.4 GB`，召回损失通常 `< 1%`；
  2. **Binary Quantization**：体积压缩 32× 至约 `1.9 GB`，检索时 Oversampling Top-100 再从磁盘读取 FP32/INT8 精算重排；
  3. **Matryoshka 降维 + 租户分片**：1536 → 512 维再省 3×，并按 `tenant_id` 分片使单分片 HNSW 保持在百万级以内，稳定 P99 `< 30ms`。

### 2. 知识注入四路线对比：RAG vs CPT vs SFT vs RAFT

| 路线 | 改变什么 | 适用边界 | 典型误区 |
|---|---|---|---|
| **RAG** | 推理期外部事实注入 | 高频更新的企业知识、需要行级 ACL 与来源引用 | 检索噪声大时直接喂上下文易带偏模型 |
| **CPT（Continue Pre-Training）** | 基座领域语感与稳态知识 | 医疗/法律/金融等海量稳定专业语料 | 无法实时更新，也不能按租户隔离权限 |
| **SFT** | 输出格式、风格与工具调用行为 | 固定模板、指令遵循、冷启动轨迹模仿 | 拿 SFT 硬塞变动事实极易加剧幻觉 |
| **RAFT（检索增强微调）** | 权重级检索抗噪与引用能力 | 检索召回正确但模型总被干扰 Chunk 带偏时，混入正确文档+干扰文档监督 CoT 引用 | 成本高于纯 RAG，适合高价值垂直问答 |

### 3. 检索召回四路线对比

| 检索器 | 能否离线预计算 Doc | 优势 | 短板 | 生产定位 |
|---|---|---|---|---|
| **BM25（稀疏）** | 可（倒排索引） | 报错码、SKU、专有名词毫秒级精确命中 | 无跨词语义泛化 | 并发召回第一路 |
| **Dense（Bi-Encoder）** | 可（单向量） | 语义泛化强、向量库生态成熟 | 丢失精确词面细节 | 并发召回第二路 |
| **ColBERT（Late Interaction）** | 可（Token 级多向量） | 查询期算 MaxSim，精度逼近精排 | 索引体积膨胀 10–30×，需激进量化 | 高精度中大规模语料 |
| **Cross-Encoder Rerank** | 不可（需 Query+Doc 联合注意力） | 交互精度天花板最高 | 算力开销大，无法全库扫描 | 仅用于对 Top-50~100 候选精排至 Top-5~8 |
