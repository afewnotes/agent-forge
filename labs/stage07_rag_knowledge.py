"""Stage 7 · 企业知识层：知识库构建 + RAG + 开源向量数据库 + 知识图谱(GraphRAG)。

官方依据：Anthropic《Building with the Claude API》RAG 模块、《Effective context
engineering》just-in-time 上下文与外部内容不可信；HF AI Agents Course Unit 3
「Use Case for Agentic RAG」；OpenAI 指南 data 类工具；Anthropic《Building evaluations》
检索质量要独立评估（避免索引重建后语义召回悄悄退化）。
社区依据：Microsoft GraphRAG（图索引+社区摘要）、Hello-Agents 第 8 章记忆与 RAG、
Qdrant / Chroma 官方文档；OWASP LLM04/LLM08（语料投毒与向量库权限）。

**重要口径**：向量库优先使用开源产品 Qdrant / Chroma；只有在两者都不可用时才降级到
TeachingVectorStore（SQLite+LSH），并明确标注 production_ready=false——自研仅用于
理解「向量持久化 + ANN 索引 + 过滤 + 重排」的原理。
"""
from _bootstrap import header, check  # noqa: E402
from findesk.kg import GraphRAG, KnowledgeGraph  # noqa: E402
from findesk.knowledge import KnowledgeBase  # noqa: E402
from findesk.rag import HybridRetriever, evaluate_retrieval  # noqa: E402
from findesk.vectorstore import (VectorStoreFactory, make_embedder,  # noqa: E402
                                  recall_at_k, rrf_fuse)

header(7, "企业知识库 / RAG / 向量数据库 / 知识图谱",
       "Anthropic Building with the Claude API·RAG；HF Agents Course Unit3；Effective context engineering",
       "Qdrant/Chroma 官方文档；Microsoft GraphRAG；Hello-Agents 第 8 章；OWASP LLM04/08",
       "你做过多源行情质量治理与对外数据接口：知识库的来源/版本/ACL 治理可直接迁移")

print("\n① 企业知识库构建（摄取→清洗→去重→分块→元数据/ACL→增量→目录）")
kb = KnowledgeBase()
built = kb.build("reviewer")
print(f"   {built['stats']}")
check("文档被切成带引用的片段", built["stats"]["chunks"] >= 8)
check("元数据含 doc_id/citation/sensitivity/version",
      all(k in built["chunks"][0].metadata
          for k in ("doc_id", "citation", "sensitivity", "version")))
acls = kb.acls("writer")
print(f"   writer ACL blocked={acls['blocked']}")
check("受限语料按 ACL 隔离", "restricted" in acls["blocked"])
# 第二次构建会把第一版目录存为 catalog.prev.json， rollback 才有的可回
again = kb.build("reviewer")
print(f"   增量复用：changed={again['stats']['changed']} reused={again['stats']['reused']}")
check("目录有历史版本且可回滚", kb.rollback()["ok"])

print("\n② 向量数据库：开源产品优先，原理 demo 兜底")
store, status = VectorStoreFactory.create()
embedder, enote = make_embedder()
print(f"   backend={status['backend']} production_ready={status['production_ready']}")
for a in status.get("attempts", []):
    print(f"   探测 {a['backend']}: {a['reason']}")
print(f"   embedder={embedder.name} ({enote})")
check("后端选择被如实记录（含降级原因）",
      "production_ready" in status and isinstance(status["attempts"], list))
if not status["production_ready"]:
    print("   ⚠ 当前为原理理解 demo：生产请启动 Qdrant 或 pip install chromadb")

print("\n③ 混合检索：BM25 + 向量 + RRF + 重排 + 引用溯源 + 接地校验")
retriever = HybridRetriever(store, embedder)
index = retriever.index(built["chunks"])
print(f"   index={index}")
check("开源向量库/降级存储都完成真实 upsert",
      index["vector_indexed"] == len(built["chunks"]))
r = retriever.retrieve("快讯 两栏附注 事实依据 风险标记", top_k=3,
                       where=None, context_budget=400)
print(f"   backend={r.vector_backend} latency={r.latency_ms}ms "
      f"citations={r.citations} grounded={r.grounded['coverage']}")
check("检索返回带 citation 的重排结果",
      0 < len(r.reranked) <= 3 and all(r.citations))
check("上下文显式声明外部内容不可信", "不可信" in r.context)
check("接地校验给出覆盖率与判定",
      "coverage" in r.grounded and isinstance(r.grounded["grounded"], bool))
fused = rrf_fuse(r.bm25_hits, r.vector_hits, top_k=3) if r.vector_hits else r.fused
check("RRF 融合无需分数归一化",
      all("RRF" in h.payload.get("fusion", "") for h in fused) or not r.vector_hits)

print("\n④ 检索质量回归（索引重建后必须复跑）")
ev = evaluate_retrieval(retriever)
print(f"   hit@3={ev['hit_rate']} cases={[(c['query'][:12], c['hit_at_k']) for c in ev['cases']]}")
check("检索回归 hit@3 达标", ev["hit_rate"] >= 0.75)

print("\n⑤ 原理理解 demo 专属：ANN 索引召回率")
if hasattr(store, "exact_search"):
    qv = embedder.embed(["XAUUSD CPI 行情 快照 日历 数据"])[0]
    exact = store.exact_search(retriever.collection, qv, top_k=3)
    approx = store.search(retriever.collection, qv, top_k=3)
    rec = recall_at_k(exact, approx, 3)
    print(f"   LSH 近似检索 recall@3={rec}（暴力精确解为基准）")
    check("近似索引召回可量化", rec >= 0.6)
else:
    print("   已接入开源向量库，跳过 LSH 原理评测（其索引由开源产品提供）")

print("\n⑥ 知识图谱 / GraphRAG")
g = GraphRAG()
report = g.report("XAUUSD CPI 财经日历 行情快照")
print(f"   entities={[e for e in report['query_entities']]} "
      f"triples={report['triple_count']} conflicts={report['validation']['conflicts']}")
check("实体链接 + 多跳子图扩展", report["query_entities"] and report["triple_count"] > 0)
check("冲突关系被检出（裁决前不得注入上下文）",
      len(report["validation"]["conflicts"]) >= 1)
check("多跳路径可解释", len(report["sample_path"]) >= 3)
hybrid = g.hybrid_context("CPI XAUUSD", r.context)
check("GraphRAG 把片段与子图拼成同一上下文",
      "检索上下文" in hybrid and "知识图谱子图" in hybrid)
print("\n生产提示：向量库找相似片段，图谱找可解释关系链；两者互补，不互相替代。")
