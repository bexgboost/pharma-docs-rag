"""Run the eval for one setup: python -m evals.run <setup> [--limit N] [--held-out]

--held-out asks the 182 machine-written questions, which no choice was tuned on, with haiku only, and writes results/<setup>.held_out.json.

Resumes from results/<setup>.json when the settings hash matches; re-runs only unfinished pairs and pairs marked error.
"""
import argparse
import concurrent.futures as cf
import functools
import hashlib
import json
import statistics
import threading
from pathlib import Path

from evals import judge as jd
from evals import scores
from rag import answer as ans
from rag import dataset, llm

HAIKU = "anthropic/claude-haiku-5.5"
MODELS = ["openai/gpt-6-luna", HAIKU, "qwen/qwen3.8-flash"]
STRONG = "anthropic/claude-sonnet-5.6"  # 20 times the price of haiku, so not in MODELS, which the chat page offers
SETUPS = {
    "closed_book": {"kind": "closed_book", "effort": "low"},
    "web_search": {"kind": "web", "effort": "low"},
    "naive_rag": {"kind": "rag", "parser": "text_layer", "mode": "vector", "effort": "low"},
    "dataset_ocr": {"kind": "rag", "parser": "dataset_ocr", "mode": "vector", "effort": "low"},
    # naive RAG's search, but the model sees the 5 pages as pictures, not text
    "page_images": {"kind": "rag", "parser": "text_layer", "mode": "vector", "effort": "low", "pages": "image"},
    # the page images again, with a better search: vectors plus keywords, then the re-ranker picks the pages
    "reranked_page_images": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "rerank": True, "effort": "low", "pages": "image"},
    # the same search again, but the model sees the 10 best pages, not 5
    "reranked_10_page_images": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "rerank": True, "effort": "low", "pages": "image", "shown": 10},
    # the re-ranked page images with 5 pages, and a prompt that asks for every point the pages give
    "complete_page_images": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "rerank": True, "effort": "low", "pages": "image", "complete": True},
    # the re-ranked page images, made faster: 600-pixel images, each with the text of its page
    "small_images_and_text": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "rerank": True, "effort": "low", "pages": "image_and_text"},
    # no re-ranker, to save its time: 15 pages as text, the first 5 also as small images
    "hybrid_15_pages": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "effort": "low", "pages": "image_and_text", "shown": 15},
    # the same with keyword search only, which also saves the embedding call
    "keyword_15_pages": {"kind": "rag", "parser": "text_layer", "mode": "keyword", "effort": "low", "pages": "image_and_text", "shown": 15},
    # the hybrid 15 pages, and a prompt that allows an answer to combine sources, read charts and calculate
    "hybrid_15_combine": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "effort": "low", "pages": "image_and_text", "shown": 15, "combine": True},
    # the hybrid 15 pages, and a prompt that asks for a source on every sentence and list item
    "hybrid_15_cited": {"kind": "rag", "parser": "text_layer", "mode": "hybrid", "effort": "low", "pages": "image_and_text", "shown": 15, "cite_all": True},
    # no search: the model gets every evidence page of the question, as text. The score a perfect search would reach
    "gold_pages": {"kind": "oracle", "parser": "text_layer", "effort": "low"},
    # the same pages as pictures: the score a perfect search would reach with page images
    "gold_page_images": {"kind": "oracle", "parser": "text_layer", "effort": "low", "pages": "image"},
}
RESULTS = Path("results")
ADDED = Path("evals/added_questions.jsonl")


def models(name, held_out=False):
    """The answer models of a setup."""
    if held_out or name in ("reranked_10_page_images", "complete_page_images", "small_images_and_text", "hybrid_15_pages", "keyword_15_pages", "hybrid_15_combine", "hybrid_15_cited"):
        return [HAIKU]  # the cheap test first; the other models follow only if the change helps
    return MODELS + [STRONG] if name in ("reranked_page_images", "gold_page_images") else MODELS


def setup_hash(setup):
    h = hashlib.sha256(json.dumps(
        {"setup": setup, "prompt": ans.PROMPT_VERSION, "judge": [jd.JUDGE, jd.JUDGE_EFFORT, jd.JUDGE_VERSION]}, sort_keys=True
    ).encode())
    if "parser" in setup:
        for f in sorted(Path("data/parsed", setup["parser"]).glob("*.jsonl")):
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def load_questions(setup, held_out=False):
    if held_out:
        return list(dataset.questions("sdg"))
    qs = list(dataset.questions())
    if setup["kind"] == "rag":  # "not in the documents" only exists when there are documents
        qs += [q for q in map(json.loads, ADDED.read_text().splitlines()) if q["kind"].startswith("unanswerable")]
    return qs


@functools.cache
def _parsed(parser):
    return {(p["doc_id"], p["page"]): p["text"]
            for f in sorted(Path("data/parsed", parser).glob("*.jsonl")) for p in map(json.loads, f.read_text().splitlines())}


def gold_pages(q, parser):
    """Every evidence page of a question in document order, shaped like search hits. No cap: the paper's oracle has none."""
    return [{"doc_id": d, "page": n, "rank": i, "distance": None, "bm25": None, "text": _parsed(parser)[(d, n)]}
            for i, (d, n) in enumerate(sorted(q["evidence"]), 1)]


def cite_match(cited, invalid, evidence):
    n = len(cited) + invalid
    return None if n == 0 else sum(tuple(c) in evidence for c in cited) / n


def _mean(xs):
    xs = list(xs)
    return round(statistics.mean(xs), 4) if xs else None


def summarize(res):
    out = {}
    for m in models(res.get("setup"), res.get("held_out", False)):
        its = [i for i in res["items"].values() if i["model"] == m]
        lab = [i for i in its if i["kind"] == "labelled"]
        judged = [i for i in lab if i["verdict"] in ("pass", "fail")]
        out[m] = {
            "answered": len(its),
            "pass_rate": _mean(i["verdict"] == "pass" for i in judged),
            "pass": sum(i["verdict"] == "pass" for i in judged),
            "fail": sum(i["verdict"] == "fail" for i in judged),
            "errors": sum(bool(i["error"]) or i["verdict"] == "error" for i in its),
            "citation_match": _mean(i["citation_match"] for i in lab if i["citation_match"] is not None),
            "refusal_rate_far": _mean(i["refused"] for i in its if i["kind"] == "unanswerable_far" and not i["error"]),
            "refusal_rate_near": _mean(i["refused"] for i in its if i["kind"] == "unanswerable_near" and not i["error"]),
            "cost_per_question": _mean(i["cost"] + (i["judge_cost"] or 0) + (i.get("search_cost") or 0) for i in its if i["cost"] is not None),
            "seconds_per_question": _mean(i["seconds"] for i in its if i["seconds"] is not None),
        }
    if res["retrieval"]:
        s = [r["scores"] for r in res["retrieval"].values() if r["scores"]]
        out["retrieval"] = {k: _mean(x[k] for x in s) for k in s[0]} if s else {}
    return out


def run(name, limit=None, held_out=False):
    setup = SETUPS[name]
    path = RESULTS / (f"{name}.held_out.json" if held_out else f"{name}.json")
    h = setup_hash(setup)
    res = json.loads(path.read_text()) if path.exists() else {
        "setup": name, "settings": setup, "hash": h, "prompt_version": ans.PROMPT_VERSION,
        "judge": jd.JUDGE, "judge_effort": jd.JUDGE_EFFORT, "items": {}, "retrieval": {}, "held_out": held_out,
    }
    if res["hash"] != h:
        raise SystemExit(f"{path} was made with other settings ({res['hash']}, now {h}). Move it away to start over.")
    lock = threading.Lock()

    def save():
        res["summary"] = summarize(res)
        RESULTS.mkdir(exist_ok=True)
        path.write_text(json.dumps(res, indent=1))

    def todo(q, m):
        i = res["items"].get(f"{q['query_id']}|{m}")
        return i is None or i["error"] or i["verdict"] == "error"

    def one_question(q):
        left = [m for m in models(name, held_out) if todo(q, m)]
        if not left:
            return
        hits = None
        if setup["kind"] == "oracle":
            hits = gold_pages(q, setup["parser"])
        if setup["kind"] == "rag":
            from rag.search import search  # here, so the closed-book and web setups do not load LanceDB

            try:
                hits = search(q["question"], setup["parser"], setup["mode"], setup.get("rerank", False), max(10, setup.get("shown", 5)))
            except llm.CallError as e:
                print(f"{q['query_id']}: search failed: {e}")
                return
            found = [(x["doc_id"], x["page"]) for x in hits]
            with lock:
                res["retrieval"][str(q["query_id"])] = {
                    "hits": [{k: x[k] for k in ("doc_id", "page", "rank", "distance", "bm25", "rerank_score")} for x in hits],
                    "scores": scores.all_scores(found, q["evidence"]) if q["kind"] == "labelled" else None,
                }
        shown = hits if setup["kind"] == "oracle" else hits[:setup.get("shown", 5)] if hits is not None else None
        for m in left:
            a = ans.answer(q["question"], m, hits=shown, web=setup["kind"] == "web", effort=setup["effort"], images=setup.get("pages") in ("image", "image_and_text"),
                           page_text=setup.get("pages") == "image_and_text",
                           complete=setup.get("complete", False), combine=setup.get("combine", False), cite_all=setup.get("cite_all", False))
            a.pop("prompt")
            item = {**a, "query_id": q["query_id"], "kind": q["kind"], "question": q["question"], "gold": q.get("gold"),
                    "citation_match": cite_match(a["cited"], a["invalid_citations"], q["evidence"]) if q["kind"] == "labelled" else None,
                    "verdict": None, "judge_reason": None, "judge_cost": None,
                    "search_cost": hits[0].get("rerank_cost") if hits else None,
                    # the pages this model saw: a later re-run of another model can search again and change `retrieval`
                    "pages": [(x["doc_id"], x["page"]) for x in shown] if shown is not None else None}
            if a["error"]:
                item["verdict"] = "error"
            elif q["kind"] == "labelled":
                item.update(jd.judge(q["question"], q["gold"], a["answer"]))
            with lock:
                res["items"][f"{q['query_id']}|{m}"] = item
        print(f"{q['query_id']}: " + " ".join(str(res["items"][f"{q['query_id']}|{m}"]["verdict"]) for m in left))

    qs = load_questions(setup, held_out)[:limit]
    with cf.ThreadPoolExecutor(8) as pool:
        futures = [pool.submit(one_question, q) for q in qs]
        try:
            for n, f in enumerate(cf.as_completed(futures), 1):
                f.result()
                if n % 10 == 0:
                    with lock:
                        save()
        except llm.BudgetExhausted as e:
            print(f"stopped: key limit reached ({e}). Raise the limit and run again to resume.")
        finally:
            pool.shutdown(cancel_futures=True)  # on any stop (Ctrl-C too): drop queued questions, wait for the ones in flight
            with lock:
                save()
    print(json.dumps(res["summary"], indent=1))


def rejudge(name):
    """Grade the saved answers again with the current judge; the answers stay as they are.

    On a stale hash every judged answer is re-graded; after that, only judge errors. Run it again while `errors` is above 0.
    """
    path = RESULTS / f"{name}.json"
    res = json.loads(path.read_text())
    h = setup_hash(SETUPS[name])
    # trusts that only the judge changed since the file was made; a changed prompt or parse needs a full run
    todo = [i for i in res["items"].values()
            if i["kind"] == "labelled" and not i["error"] and (res["hash"] != h or i["verdict"] == "error")]
    with cf.ThreadPoolExecutor(8) as pool:
        for i, v in zip(todo, pool.map(lambda i: jd.judge(i["question"], i["gold"], i["answer"]), todo)):
            i.update(v)
    res.update(hash=h, judge=jd.JUDGE, judge_effort=jd.JUDGE_EFFORT, summary=summarize(res))
    path.write_text(json.dumps(res, indent=1))
    print(f"re-graded {len(todo)} answers")
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("setup", choices=SETUPS)
    p.add_argument("--limit", type=int)
    p.add_argument("--rejudge", action="store_true", help="grade the saved answers again with the current judge")
    p.add_argument("--held-out", action="store_true", help="ask the 182 machine-written questions, haiku only")
    a = p.parse_args()
    rejudge(a.setup) if a.rejudge else run(a.setup, a.limit, a.held_out)
