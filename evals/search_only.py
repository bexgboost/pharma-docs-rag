"""Score search alone, with no answers: python -m evals.search_only [--limit N]    writes results/search_only.json

Per question: the 50 best pages by vector and the 50 best by keyword, then one re-ranker call on all of them together.
Every ranking below is built from those saved lists. A re-run asks only for new and failed questions.
"""
import argparse
import concurrent.futures as cf
import json
import statistics
import time

import numpy as np

from evals import scores
from evals.run import RESULTS
from rag import dataset, llm
from rag.search import _table

POOL = 50
TABLE = "text_layer"
PATH = RESULTS / "search_only.json"


def rrf(*lists, k=60):
    """Reciprocal rank fusion, the formula of LanceDB's hybrid search."""
    total = {}
    for pages in lists:
        for i, p in enumerate(pages, 1):
            total[p] = total.get(p, 0) + 1 / (k + i)
    return sorted(total, key=total.get, reverse=True)


def rankings(item):
    vector, keyword = ([tuple(p) for p in item[k]] for k in ("vector", "keyword"))
    relevance = {tuple(p): s for p, s in item["rerank"]}

    def rerank(pages):
        return sorted(pages, key=relevance.get, reverse=True)

    return {"vector": vector, "keyword": keyword,
            "hybrid": rrf(vector[:10], keyword[:10]),  # what search(mode="hybrid") does: it joins two top-10 lists
            "vector + re-ranker": rerank(vector), "hybrid + re-ranker": rerank(rrf(vector, keyword))}


def ask(q):
    item = {"error": None}
    try:
        qv = np.asarray(llm.embed([q["question"]])[0], dtype=np.float32)
        found = {"vector": _table(TABLE).search(qv).distance_type("cosine").limit(POOL).to_list(),
                 "keyword": _table(TABLE).search(q["question"], query_type="fts").limit(POOL).to_list()}
        text = {(r["doc_id"], r["page"]): r["text"] for rows in found.values() for r in rows}
        start = time.time()
        relevance, cost = llm.rerank(q["question"], list(text.values()))
        item.update({k: [(r["doc_id"], r["page"]) for r in rows] for k, rows in found.items()},
                    rerank=list(zip(text, relevance)), cost=cost, rerank_seconds=round(time.time() - start, 2))
    except llm.CallError as e:
        item["error"] = str(e)
    return item


def summarize(items):
    evidence = {str(q["query_id"]): q["evidence"] for q in dataset.questions()}
    done = {i: rankings(x) for i, x in items.items() if not x["error"]}
    out = {"questions": len(done), "errors": len(items) - len(done), "cost": round(sum(x["cost"] or 0 for x in items.values() if not x["error"]), 4)}
    for name in next(iter(done.values()), {}):
        s = [scores.all_scores(r[name][:10], evidence[i]) for i, r in done.items()]
        out[name] = {k: round(statistics.mean(x[k] for x in s), 4) for k in s[0]}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int)
    qs = dataset.questions()[:p.parse_args().limit]
    res = json.loads(PATH.read_text()) if PATH.exists() else {"table": TABLE, "pool": POOL, "reranker": llm.RERANK_MODEL, "items": {}}
    todo = [q for q in qs if res["items"].get(str(q["query_id"]), {"error": "new"})["error"]]
    try:
        with cf.ThreadPoolExecutor(4) as pool:
            for q, item in zip(todo, pool.map(ask, todo)):
                res["items"][str(q["query_id"])] = item
    finally:
        res["summary"] = summarize(res["items"])
        PATH.write_text(json.dumps(res, indent=1))
    print(json.dumps(res["summary"], indent=1))
