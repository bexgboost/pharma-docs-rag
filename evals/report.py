"""Tables for the Evaluations page, read from results/*.json. No Streamlit code, so the tests can call it."""
import json

import pandas as pd

from evals.run import MODELS, RESULTS, SETUPS, models
from rag import dataset

LABELS = {"closed_book": "Closed-book", "web_search": "Web search", "naive_rag": "Naive RAG", "dataset_ocr": "Dataset OCR",
          "page_images": "Page images", "reranked_page_images": "Re-ranked page images",
          "reranked_10_page_images": "Re-ranked page images (10 pages)",
          "complete_page_images": "Re-ranked page images (complete answers)",
          "small_images_and_text": "Re-ranked small images with text",
          "hybrid_15_pages": "Hybrid search (15 pages)", "keyword_15_pages": "Keyword search (15 pages)",
          "hybrid_15_combine": "Hybrid search (15 pages, combine sources)",
          "gold_pages": "Gold pages (text)", "gold_page_images": "Gold pages (images)"}


def load(name, kind=""):
    """results/<name>.json, or results/<name>.<kind>.json; None when it does not exist yet."""
    path = RESULTS / (f"{name}.{kind}.json" if kind else f"{name}.json")
    return json.loads(path.read_text()) if path.exists() else None


def metrics() -> pd.DataFrame:
    """One row per setup and answer model, in build order. Faithfulness exists for the RAG setups only."""
    rows = []
    for name in SETUPS:
        res, faith = load(name), load(name, "faithfulness")
        if res is None:
            continue
        for m in models(name):
            s, f = res["summary"][m], faith["summary"][m] if faith else {}
            rows.append({"setup": LABELS[name], "model": m.split("/")[1], "pass rate": s["pass_rate"],
                         "citation match": s["citation_match"], "refusal (far)": s["refusal_rate_far"],
                         "refusal (near miss)": s["refusal_rate_near"], "faithful answers": f.get("faithfulness"),
                         "cited sentences": f.get("cited"), "supported when cited": f.get("supported_when_cited"),
                         "errors": s["errors"], "cost per question ($)": s["cost_per_question"],
                         "seconds per question": s["seconds_per_question"]})
    return pd.DataFrame(rows)


def retrieval() -> pd.DataFrame:
    """One row per RAG setup with the search scores."""
    return pd.DataFrame([{"setup": LABELS[n], **r["summary"]["retrieval"]}
                         for n in SETUPS if (r := load(n)) and r["summary"].get("retrieval")])


def best_recall(k):
    """The highest plain Recall@k any search can reach: a question with more than k evidence pages caps it."""
    qs = dataset.questions()
    return sum(min(1, k / len(q["evidence"])) for q in qs) / len(qs)
