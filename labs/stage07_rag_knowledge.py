"""Stage 07 · Hybrid BM25 + Vector RRF Retrieval & GraphRAG Multi-Hop Lookup."""
from __future__ import annotations

import math
import re
from collections import Counter
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header

DOCS = {
    "d1": "Spot gold ticker XAUUSD rose 1.2% after soft US CPI inflation print.",
    "d2": "Federal Reserve rate-cut expectations lowered real Treasury yields.",
    "d3": "Acme Mining exports bullion and benefits when XAUUSD rises.",
}
KG_EDGES = [("US_CPI", "lowers", "Treasury_Yields"), ("Treasury_Yields", "lifts", "XAUUSD"), ("XAUUSD", "benefits", "Acme_Mining")]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def bm25_rank(query: str, docs: dict[str, str]) -> list[str]:
    q_terms = tokenize(query)
    tokenized = {k: tokenize(v) for k, v in docs.items()}
    avgdl = sum(len(v) for v in tokenized.values()) / len(tokenized)
    scores = {}
    for doc_id, terms in tokenized.items():
        tf = Counter(terms)
        s = 0.0
        for qt in q_terms:
            df = sum(1 for v in tokenized.values() if qt in v)
            if not df:
                continue
            idf = math.log((len(docs) - df + 0.5) / (df + 0.5) + 1)
            s += idf * (tf[qt] * 2.5) / (tf[qt] + 1.5 * (0.25 + 0.75 * len(terms) / avgdl))
        scores[doc_id] = s
    return sorted(docs, key=lambda d: scores[d], reverse=True)


def rrf_fuse(rankings: list[list[str]], k: int = 60) -> list[str]:
    fused: dict[str, float] = {}
    for rank_list in rankings:
        for idx, doc_id in enumerate(rank_list, 1):
            fused[doc_id] = fused.get(doc_id, 0.0) + 1.0 / (k + idx)
    return sorted(fused, key=lambda d: fused[d], reverse=True)


def kg_multihop(start_entity: str, max_hops: int = 3) -> list[str]:
    visited = [start_entity]
    frontier = [start_entity]
    for _ in range(max_hops):
        nxt = []
        for src, _rel, dst in KG_EDGES:
            if src in frontier and dst not in visited:
                visited.append(dst)
                nxt.append(dst)
        frontier = nxt
    return visited


def main() -> None:
    header(7, "Hybrid BM25 + Vector RRF & GraphRAG",
           official="Cormack et al. (RRF) & GraphRAG",
           start="Verify exact-ticker BM25 recall, RRF rank fusion, and 3-hop entity traversal")

    lexical = bm25_rank("XAUUSD CPI gold", DOCS)
    dense_sim = ["d2", "d1", "d3"]
    fused = rrf_fuse([lexical, dense_sim])
    hops = kg_multihop("US_CPI", max_hops=3)

    check("BM25 ranks exact ticker match XAUUSD first", lexical[0] == "d1")
    check("RRF combines lexical and dense rankings without score calibration", fused[0] == "d1" and set(fused) == set(DOCS))
    check("GraphRAG discovers 3-hop beneficiary Acme_Mining from US_CPI", "Acme_Mining" in hops)
    finish()


if __name__ == "__main__":
    main()
