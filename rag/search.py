"""search(question, table, mode) → the 10 best pages. Callers answer from the top 5; the evals score all 10."""
import functools

import lancedb
import numpy as np
from lancedb.rerankers import RRFReranker

from rag import index, llm


@functools.cache
def _table(name):
    return lancedb.connect(index.INDEX_DIR).open_table(name)  # one table object is safe across threads


def search(question, table, mode="vector"):
    qv = np.asarray(llm.embed([question])[0], dtype=np.float32)
    if mode == "vector":
        q = _table(table).search(qv)
    elif mode == "hybrid":
        q = _table(table).search(query_type="hybrid").vector(qv).text(question).rerank(RRFReranker(K=60, return_score="all"))
    else:
        raise ValueError(f"unknown mode {mode}")
    rows = q.distance_type("cosine").limit(10).to_list()
    # The hybrid RRF score is a rank sum near 0.016, not a similarity, so callers get the rank and both raw scores
    return [{"doc_id": r["doc_id"], "page": r["page"], "rank": i, "distance": r.get("_distance"), "bm25": r.get("_score"), "text": r["text"]}
            for i, r in enumerate(rows, 1)]
