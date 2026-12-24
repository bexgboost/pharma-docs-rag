"""search(question, table, mode, rerank, n) → the n best pages. Most setups answer from the top 5; the evals score the top 10."""
import functools

import lancedb
import numpy as np
from lancedb.rerankers import RRFReranker

from rag import index, llm

CANDIDATES = 50  # pages the re-ranker sorts; 30 and 100 gave the same scores (build-log.md, 23 Dec)


@functools.cache
def _table(name):
    return lancedb.connect(index.INDEX_DIR).open_table(name)  # one table object is safe across threads


def search(question, table, mode="vector", rerank=False, n=10, vector=None):
    """`vector`: the embedding of the question, when the caller already has it."""
    if mode == "keyword":  # no embedding call
        q = _table(table).search(question, query_type="fts")
    elif mode in ("vector", "hybrid"):
        qv = np.asarray(vector if vector is not None else llm.embed([question])[0], dtype=np.float32)
        q = _table(table).search(qv) if mode == "vector" else (
            _table(table).search(query_type="hybrid").vector(qv).text(question).rerank(RRFReranker(K=60, return_score="all")))
        q = q.distance_type("cosine")
    else:
        raise ValueError(f"unknown mode {mode}")
    rows = q.limit(CANDIDATES if rerank else n).to_list()
    cost = None
    if rerank:
        relevance, cost = llm.rerank(question, [r["text"] for r in rows])
        rows = [{**r, "rerank_score": s} for s, r in sorted(zip(relevance, rows), key=lambda x: x[0], reverse=True)][:n]
    # The hybrid RRF score is a rank sum near 0.016, not a similarity, so callers get the rank and both raw scores
    return [{"doc_id": r["doc_id"], "page": r["page"], "rank": i, "distance": r.get("_distance"), "bm25": r.get("_score"),
             "rerank_score": r.get("rerank_score"), "rerank_cost": cost, "text": r["text"]}
            for i, r in enumerate(rows, 1)]
